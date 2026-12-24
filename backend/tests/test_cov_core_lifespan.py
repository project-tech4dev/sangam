"""Lifespan: boot wiring, lazy agent build, the agent routes and the catalog check, all with fakes."""

from __future__ import annotations

import asyncio
import io
import logging
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from ag_ui.core import RunStartedEvent
from fastapi import FastAPI

from app.core import lifespan as ls
from app.core.config import Settings
from app.db import pool as db_pool

RUN = {"threadId": "t1", "runId": "r1", "state": {}, "messages": [], "tools": [], "context": [],
       "forwardedProps": {}}


class FakeConn:
    def __init__(self, tables):
        self.tables = tables

    async def execute(self, sql):
        tables = self.tables

        class Cur:
            async def fetchall(self_inner):
                return [{"table_name": t} for t in tables]

        return Cur()


class FakePool:
    def __init__(self, tables=("orgs",)):
        self.tables, self.opened, self.closed = list(tables), False, False

    async def open(self):
        self.opened = True

    async def close(self):
        self.closed = True

    @asynccontextmanager
    async def connection(self):
        yield FakeConn(self.tables)


async def test_verify_sql_catalog_raises_on_drift(monkeypatch, caplog):
    async def drift(conn):
        return ["orgs.name is missing"]

    monkeypatch.setattr(ls.sql_catalog, "verify_against_db", drift)
    with caplog.at_level(logging.ERROR), pytest.raises(RuntimeError, match=r"out of sync .*1 problem"):
        await ls._verify_sql_catalog(FakePool())
    assert "orgs.name is missing" in caplog.text


async def test_verify_sql_catalog_logs_undeclared_tables(monkeypatch, caplog):
    async def clean(conn):
        return []

    monkeypatch.setattr(ls.sql_catalog, "verify_against_db", clean)
    monkeypatch.setattr(ls.sql_catalog, "undeclared_tables", lambda names: sorted(names))
    with caplog.at_level(logging.INFO):
        await ls._verify_sql_catalog(FakePool(["brand_new"]))
    assert "brand_new" in caplog.text

    monkeypatch.setattr(ls.sql_catalog, "undeclared_tables", lambda names: [])
    caplog.clear()
    await ls._verify_sql_catalog(FakePool(["orgs"]))
    assert "not readable" not in caplog.text


def test_flush_telemetry_never_raises(monkeypatch, caplog):
    import langfuse

    shut: list[bool] = []
    monkeypatch.setattr(langfuse, "get_client", lambda: SimpleNamespace(shutdown=lambda: shut.append(True)))
    ls._flush_telemetry()
    assert shut == [True]

    def broken():
        raise RuntimeError("no client")

    monkeypatch.setattr(langfuse, "get_client", broken)
    with caplog.at_level(logging.WARNING):
        ls._flush_telemetry()
    assert "Langfuse flush on shutdown failed" in caplog.text


def test_process_age_reads_proc_and_is_none_without_it(monkeypatch):
    files = {"/proc/self/stat": "123 (python3 (x)) " + " ".join(["0"] * 19) + " 500 rest",
             "/proc/uptime": "12.5 3.0"}
    monkeypatch.setattr(ls, "open", lambda path: io.StringIO(files[path]), raising=False)
    monkeypatch.setattr(ls.os, "sysconf", lambda name: 100)
    assert ls._process_age() == pytest.approx(7.5)

    def missing(path):
        raise FileNotFoundError(path)

    monkeypatch.setattr(ls, "open", missing, raising=False)
    assert ls._process_age() is None


@pytest.fixture
def builders(monkeypatch):
    import app.ask.agent as ask_build
    import app.ingest.agent as ingest_agent
    import app.proposals.agent as proposal_agent
    from app.integrations import tracing

    made: list[dict] = []

    class Agent:
        def __init__(self, **kwargs):
            made.append(kwargs)

    state = {"live": False, "status": "LangSmith tracing OFF"}
    monkeypatch.setattr(ask_build, "build_agent", lambda s, c: "ask")
    monkeypatch.setattr(ingest_agent, "build_ingest_agent", lambda s, c: "ingest")
    monkeypatch.setattr(proposal_agent, "build_proposal_agent", lambda s, c: "proposal")
    monkeypatch.setattr(tracing, "configure_langfuse", lambda s: state["live"])
    monkeypatch.setattr(tracing, "langsmith_status", lambda: state["status"])
    monkeypatch.setattr(tracing, "masking_enabled", lambda: True)
    monkeypatch.setattr(tracing, "SessionScopedAGUIAgent", Agent)
    return state, made


@pytest.mark.parametrize("live, keys, words", [
    (True, True, "Langfuse tracing enabled"),
    (False, True, "configured but NOT tracing"),
    (False, False, "Langfuse tracing disabled"),
])
def test_build_agents_wires_three_graphs_and_logs_tracing(builders, caplog, live, keys, words):
    state, made = builders
    state["live"] = live
    if live:
        state["status"] = "LangSmith tracing on"
    settings = Settings(langfuse_public_key="pk" if keys else "", langfuse_secret_key="sk" if keys else "",
                        recursion_limit=77)
    with caplog.at_level(logging.INFO):
        agents = ls._build_agents(settings, checkpointer=object())
    assert (agents["ask_graph"], agents["ingest_graph"], agents["proposal_graph"]) == ("ask", "ingest", "proposal")
    assert [m["name"] for m in made] == ["sangam_agent", "sangam_ingest", "sangam_proposal"]
    assert all(m["config"] == {"recursion_limit": 77} for m in made)
    assert made[1]["emit_subagent_events"] is True and made[2]["emit_raw_events"] is False
    assert words in caplog.text


async def test_load_agents_is_none_outside_a_lifespan_and_builds_once(monkeypatch):
    import asyncio

    app = FastAPI()
    assert await ls.load_agents(app) is None

    built: list[int] = []

    def build(settings, checkpointer):
        built.append(1)
        return {"ask_graph": "ask"}

    monkeypatch.setattr(ls, "_build_agents", build)
    app.state.checkpointer, app.state.settings = object(), Settings()
    app.state.agents, app.state.agents_lock = None, asyncio.Lock()
    first, second = await asyncio.gather(ls.load_agents(app), ls.load_agents(app))
    assert first is second and built == [1]
    assert await ls.get_graph(app, "ask_graph") == "ask"

    app.state.ingest_graph = "already here"
    assert await ls.get_graph(app, "ingest_graph") == "already here"


async def test_get_graph_without_agents_is_none():
    assert await ls.get_graph(FastAPI(), "ask_graph") is None


async def test_an_agent_route_streams_a_cloned_agents_events(monkeypatch):
    runs: list[str] = []

    class Agent:
        def clone(self):
            return self

        async def run(self, input_data):
            runs.append(input_data.thread_id)
            yield RunStartedEvent(thread_id=input_data.thread_id, run_id=input_data.run_id)

    async def agents(app):
        return {"/agent": Agent()}

    monkeypatch.setattr(ls, "load_agents", agents)
    app = FastAPI()
    app.state.settings = SimpleNamespace(agent_run_timeout_s=0)
    for check in ls.AGENT_ACCESS["/agent"]:
        app.dependency_overrides[check] = lambda: None
    app.dependency_overrides[ls.take_slot] = lambda: None
    ls._add_agent_route(app, "/agent")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        streamed = await client.post("/agent", json=RUN)
        health = await client.get("/agent/health")
    assert streamed.status_code == 200 and "RUN_STARTED" in streamed.text and runs == ["t1"]
    assert health.json() == {"status": "ok", "agent": {"name": "sangam_agent"}}


async def test_an_agent_turn_holds_its_slot_while_streaming_and_frees_it_after(monkeypatch):
    from app.core.security import CurrentUser, get_principal

    slots = ls.AgentSlots(0)
    held: list[int] = []

    class Agent:
        def clone(self):
            return self

        async def run(self, input_data):
            held.append(len(slots.active))
            yield RunStartedEvent(thread_id=input_data.thread_id, run_id=input_data.run_id)

    async def agents(app):
        return {"/agent": Agent()}

    monkeypatch.setattr(ls, "load_agents", agents)
    app = FastAPI()
    app.state.agent_slots = slots
    app.state.settings = SimpleNamespace(agent_run_timeout_s=60)
    app.dependency_overrides[get_principal] = lambda: CurrentUser(id="u1", is_staff=False)
    for check in ls.AGENT_ACCESS["/agent"]:
        app.dependency_overrides[check] = lambda: None
    ls._add_agent_route(app, "/agent")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        streamed = await client.post("/agent", json=RUN)
    assert streamed.status_code == 200 and held == [1] and slots.active == set()


def test_slots_refuse_a_second_turn_of_the_same_user_and_agent_only():
    slots = ls.AgentSlots(0)
    assert slots.acquire(("/agent", "u1")) is None
    assert slots.acquire(("/agent", "u1")) == "user"
    assert slots.acquire(("/ingest", "u1")) is None  # another agent, same user
    assert slots.acquire(("/agent", "u2")) is None  # same agent, another user


def test_slots_refuse_past_the_global_cap_and_free_on_release():
    slots = ls.AgentSlots(2)
    assert slots.acquire(("/agent", "u1")) is None and slots.acquire(("/agent", "u2")) is None
    assert slots.acquire(("/agent", "u3")) == "global"
    slots.release(("/agent", "u1"))
    slots.release(("/agent", "u1"))  # a second release frees nothing more
    assert slots.acquire(("/agent", "u3")) is None
    assert slots.acquire(("/agent", "u4")) == "global"


async def test_take_slot_holds_it_for_the_request_and_refuses_a_second_with_429():
    from fastapi import HTTPException

    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(agent_slots=ls.AgentSlots(0))), scope={"path": "/agent"}
    )
    caller = SimpleNamespace(id="u1")
    first = ls.take_slot(request, caller)
    await anext(first)
    with pytest.raises(HTTPException) as refused:
        await anext(ls.take_slot(request, caller))
    assert refused.value.status_code == 429 and "already have a turn" in refused.value.detail
    await first.aclose()  # the request ended: the slot is free again
    again = ls.take_slot(request, caller)
    await anext(again)
    await again.aclose()


async def test_take_slot_says_busy_when_the_global_cap_is_reached():
    from fastapi import HTTPException

    slots = ls.AgentSlots(1)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(agent_slots=slots)), scope={"path": "/agent"})
    held = ls.take_slot(request, SimpleNamespace(id="u1"))
    await anext(held)
    with pytest.raises(HTTPException) as refused:
        await anext(ls.take_slot(request, SimpleNamespace(id="u2")))
    assert refused.value.status_code == 429 and "busy" in refused.value.detail
    await held.aclose()


@pytest.fixture
def boot(monkeypatch):
    pool = FakePool()
    seen: dict = {"graph": [], "flushed": 0}

    async def verify(p):
        seen["verified"] = p

    async def open_graph(settings):
        seen["graph"].append("open")

    async def close_graph():
        seen["graph"].append("close")

    @asynccontextmanager
    async def checkpointer(p):
        seen["checkpointer_pool"] = p
        yield "saver"

    monkeypatch.setattr(ls, "make_pool", lambda url, size: pool)
    monkeypatch.setattr(ls, "_verify_sql_catalog", verify)
    monkeypatch.setattr(ls.graphiti, "open_graph", open_graph)
    monkeypatch.setattr(ls.graphiti, "close_graph", close_graph)
    monkeypatch.setattr(ls, "open_checkpointer", checkpointer)
    monkeypatch.setattr(ls, "_flush_telemetry", lambda: seen.__setitem__("flushed", seen["flushed"] + 1))
    monkeypatch.setattr(ls, "_process_age", lambda: 1.25)
    return pool, seen


async def test_the_lifespan_opens_everything_and_closes_it(boot):
    pool, seen = boot
    app = FastAPI()
    settings = Settings(langfuse_public_key="pk", langfuse_secret_key="sk", allow_dev_user=True)
    async with ls.build_lifespan(settings)(app):
        assert db_pool.pool is pool and pool.opened and seen["verified"] is pool
        assert app.state.checkpointer == "saver" and app.state.agents is None and app.state.settings is settings
        paths = {r.path for r in app.routes}
        assert {"/agent", "/ingest", "/proposal", "/agent/health"} <= paths
        app.state.agents = {"built": True}
    assert db_pool.pool is None and pool.closed and seen["graph"] == ["open", "close"]
    assert seen["flushed"] == 1


async def test_no_flush_when_no_agent_was_built(boot, monkeypatch):
    pool, seen = boot
    monkeypatch.setattr(ls, "_process_age", lambda: None)
    monkeypatch.setattr(ls, "get_settings", lambda: Settings(langfuse_public_key="pk", langfuse_secret_key="sk", allow_dev_user=True))
    async with ls.build_lifespan()(FastAPI()):
        pass
    assert seen["flushed"] == 0 and pool.closed



@pytest.mark.parametrize("supabase_url, dev_auth, allow, refused", [
    ("", False, False, "SUPABASE_URL is empty"),
    ("https://proj.supabase.co", True, False, "DEV_AUTH is on"),
    ("", True, True, None),
    ("https://proj.supabase.co", False, False, None),
])
def test_the_boot_refuses_a_reachable_dev_user_without_the_switch(supabase_url, dev_auth, allow, refused):
    settings = Settings(_env_file=None, supabase_url=supabase_url, dev_auth=dev_auth, allow_dev_user=allow)
    if refused:
        with pytest.raises(RuntimeError, match=refused):
            ls.refuse_open_auth(settings)
    else:
        ls.refuse_open_auth(settings)


async def test_a_refused_boot_opens_nothing(boot):
    pool, seen = boot
    with pytest.raises(RuntimeError, match="SUPABASE_URL is empty"):
        async with ls.build_lifespan(Settings(_env_file=None, supabase_url=""))(FastAPI()):
            pass
    assert not pool.opened and "verified" not in seen


LOCAL_DB = "postgresql://sangam:sangam@localhost:5433/sangam"
POOLER_DB = "postgresql://postgres.proj:pw@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"


@pytest.mark.parametrize("database_url,suffix,warns", [
    (LOCAL_DB, "", True),
    (LOCAL_DB, "-local", False),
    (POOLER_DB, "", False),
    ("host=db.proj.supabase.co user=postgres dbname=postgres", "", False),
    ("postgresql://proj:proj@localhost:5433/proj", "", True),
])
def test_warns_when_a_local_database_shares_the_deployed_buckets(caplog, database_url, suffix, warns):
    settings = Settings(supabase_url="https://proj.supabase.co", supabase_service_key="svc",
                        database_url=database_url, storage_bucket_suffix=suffix)
    with caplog.at_level(logging.WARNING):
        ls._warn_on_shared_storage(settings)
    assert ("STORAGE_BUCKET_SUFFIX" in caplog.text) is warns


def test_no_warning_without_storage(caplog):
    with caplog.at_level(logging.WARNING):
        ls._warn_on_shared_storage(Settings(database_url=LOCAL_DB, supabase_url="", supabase_service_key=""))
    assert caplog.text == ""


class _Gone:
    def __init__(self, after: int) -> None:
        self.calls, self.after = 0, after

    async def is_disconnected(self) -> bool:
        self.calls += 1
        return self.calls > self.after


async def test_a_silent_run_is_stopped_once_the_client_is_gone():
    closed = []

    async def silent():
        try:
            await asyncio.sleep(60)
            yield "never"
        finally:
            closed.append(True)

    seen = [e async for e in ls._until_gone(silent(), _Gone(after=1), poll=0.01)]
    assert seen == [] and closed == [True]


async def test_events_pass_through_while_the_client_stays():
    async def two():
        yield "a"
        yield "b"

    assert [e async for e in ls._until_gone(two(), _Gone(after=10**6), poll=0.01)] == ["a", "b"]


async def test_the_source_keeps_one_context_across_events_and_errors_reach_the_caller():
    import contextvars

    var: contextvars.ContextVar[int] = contextvars.ContextVar("var", default=0)

    async def source():
        var.set(7)
        yield var.get()
        await asyncio.sleep(0)
        yield var.get()
        raise ValueError("boom")

    seen = []
    with pytest.raises(ValueError, match="boom"):
        async for event in ls._until_gone(source(), _Gone(after=10**6), poll=0.01):
            seen.append(event)
    assert seen == [7, 7]


async def test_a_run_past_the_turn_cap_is_cancelled_and_frees_its_slot(monkeypatch, caplog):
    from app.core.security import CurrentUser, get_principal

    slots = ls.AgentSlots(0)

    class Agent:
        def clone(self):
            return self

        async def run(self, input_data):
            await asyncio.sleep(60)
            yield RunStartedEvent(thread_id=input_data.thread_id, run_id=input_data.run_id)

    async def agents(app):
        return {"/agent": Agent()}

    monkeypatch.setattr(ls, "load_agents", agents)
    app = FastAPI()
    app.state.agent_slots = slots
    app.state.settings = SimpleNamespace(agent_run_timeout_s=0.05)
    app.dependency_overrides[get_principal] = lambda: CurrentUser(id="u1", is_staff=False)
    for check in ls.AGENT_ACCESS["/agent"]:
        app.dependency_overrides[check] = lambda: None
    ls._add_agent_route(app, "/agent")
    with caplog.at_level(logging.WARNING):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
            done = await client.post("/agent", json=RUN)
    assert done.status_code == 200 and slots.active == set() and "exceeded" in caplog.text
