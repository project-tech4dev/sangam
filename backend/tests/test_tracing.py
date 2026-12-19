"""Tracing wiring: what reaches Langfuse, and what happens when it can't load."""

from __future__ import annotations

import re
import sys
import types
from contextlib import nullcontext
from pathlib import Path
from uuid import UUID

import pytest
from ag_ui.core.types import RunAgentInput

from app.core.config import Settings
from app.core.security import DEV_USER_ID, CallerScope, chat_proposal, chat_scope
from app.integrations.tracing import TRACE_NAME, SessionScopedAGUIAgent, caller_trace, release, trace_config

ENABLED = {"langfuse_public_key": "pk", "langfuse_secret_key": "sk"}


@pytest.fixture
def fake_langfuse(monkeypatch):
    """Stand in for the SDK so the success path is testable without it installed."""
    seen: dict = {}

    class CallbackHandler:
        def __init__(self, **kwargs):
            seen.update(kwargs)

    mod = types.ModuleType("langfuse.langchain")
    mod.CallbackHandler = CallbackHandler
    parent = types.ModuleType("langfuse")
    parent.langchain = mod
    monkeypatch.setitem(sys.modules, "langfuse", parent)
    monkeypatch.setitem(sys.modules, "langfuse.langchain", mod)
    return seen


def test_names_the_run_even_when_tracing_is_off():
    # Without a run name every trace is called "LangGraph"; the name is set
    # whether or not Langfuse is configured so the graph is identified either way.
    config = trace_config(Settings(langfuse_public_key="", langfuse_secret_key=""))
    assert config == {"run_name": TRACE_NAME}
    assert "callbacks" not in config


def test_attaches_handler_and_names_the_trace(fake_langfuse):
    config = trace_config(Settings(**ENABLED))
    assert config["run_name"] == TRACE_NAME
    assert len(config["callbacks"]) == 1
    # v4 has no update_trace; the root chain's metadata names the trace.
    assert config["metadata"]["langfuse_trace_name"] == TRACE_NAME


def test_handler_is_bound_to_the_configured_client(fake_langfuse):
    """The mask lives on the client configure_langfuse() registered under our public key. A handler
    built without that key makes its own client from the"""
    trace_config(Settings(**ENABLED))
    assert fake_langfuse["public_key"] == "pk"


def test_tags_carry_the_model(fake_langfuse):
    config = trace_config(Settings(**ENABLED, model="anthropic:claude-sonnet-5"))
    assert config["metadata"]["langfuse_tags"] == ["sangam", "anthropic:claude-sonnet-5"]


def test_broken_sdk_degrades_instead_of_raising(monkeypatch):
    """A missing or broken langfuse must not stop the app from booting."""
    broken = types.ModuleType("langfuse.langchain")

    def explode(*_a, **_k):
        raise RuntimeError("no SDK here")

    broken.__getattr__ = explode
    monkeypatch.setitem(sys.modules, "langfuse.langchain", broken)

    config = trace_config(Settings(**ENABLED))
    assert config == {"run_name": TRACE_NAME}


async def test_run_is_tagged_with_its_conversation(monkeypatch):
    """Langfuse groups by langfuse_session_id and ignores thread_id, so the
    AG-UI thread has to be mapped onto it or each turn is an orphan trace."""
    captured: dict = {}

    async def fake_super(self, *, input, agent_state, config):
        captured.update(config)

    monkeypatch.setattr(
        "app.integrations.tracing.LangGraphAGUIAgent.prepare_stream", fake_super, raising=True
    )
    agent = SessionScopedAGUIAgent.__new__(SessionScopedAGUIAgent)
    await agent.prepare_stream(
        input=RunAgentInput(thread_id="thread-42", run_id="run-1", messages=[]),
        agent_state={},
        config={"metadata": {"langfuse_tags": ["sangam"]}},
    )

    assert captured["metadata"]["langfuse_session_id"] == "thread-42"
    assert captured["metadata"]["langfuse_user_id"] == str(DEV_USER_ID)
    assert captured["metadata"]["agui_run_id"] == "run-1"
    # existing metadata survives the merge
    assert captured["metadata"]["langfuse_tags"] == ["sangam"]


async def test_graph_and_request_metadata_both_survive():
    """The design splits trace attributes across two layers: static tags are bound to the graph,
    session/user are added per request. LangChain has to"""
    from langchain_core.callbacks import AsyncCallbackHandler
    from langchain_core.runnables import RunnableLambda

    seen: dict = {}

    class Spy(AsyncCallbackHandler):
        async def on_chain_start(self, serialized, inputs, **kwargs):
            seen.setdefault("metadata", kwargs.get("metadata") or {})
            seen.setdefault("name", kwargs.get("name"))

    bound = RunnableLambda(lambda x: x, name="LangGraph").with_config(
        {**trace_config(Settings(langfuse_public_key="", langfuse_secret_key="")),
         "callbacks": [Spy()],
         "metadata": {"langfuse_tags": ["sangam"]}}
    )
    await bound.ainvoke({}, config={"metadata": {"langfuse_session_id": "thread-42"}})

    assert seen["name"] == TRACE_NAME  # not "LangGraph"
    assert seen["metadata"]["langfuse_tags"] == ["sangam"]
    assert seen["metadata"]["langfuse_session_id"] == "thread-42"


STEWARD = CallerScope(
    user_id=UUID("3f2a0000-0000-0000-0000-000000000001"), is_staff=False,
    org_roles={412: "steward", 7: "member"}, org_names={412: "SeSTA", 7: "FFRH"}, email="asha@sesta.org",
)


def test_a_trace_names_the_caller_by_email_and_tags_their_orgs():
    user, tags, metadata = caller_trace(STEWARD, STEWARD.user_id)
    assert user == "asha@sesta.org"
    assert tags == ["role:member", "role:steward", "org:FFRH", "org:SeSTA"]
    assert metadata == {"sangam_user_id": str(STEWARD.user_id), "org_roles": {"412": "steward", "7": "member"}}


def test_staff_are_tagged_as_staff_and_no_scope_falls_back_to_the_user_id():
    staff = CallerScope(user_id=DEV_USER_ID, is_staff=True, email="dev@sangam.local")
    assert caller_trace(staff, DEV_USER_ID)[:2] == ("dev@sangam.local", ["role:staff"])
    assert caller_trace(None, None) == (str(DEV_USER_ID), [], {})


async def test_the_caller_reaches_the_root_run_beside_the_graph_tags(monkeypatch):
    """Request tags must add to the graph's langfuse_tags, not replace them: Langfuse unions the two."""
    from langchain_core.callbacks import AsyncCallbackHandler
    from langchain_core.runnables import RunnableLambda

    seen: dict = {}

    class Spy(AsyncCallbackHandler):
        async def on_chain_start(self, serialized, inputs, **kwargs):
            seen.setdefault("tags", kwargs.get("tags"))
            seen.setdefault("metadata", kwargs.get("metadata") or {})

    graph = RunnableLambda(lambda x: x).with_config(
        {"callbacks": [Spy()], "metadata": {"langfuse_tags": ["sangam", "proposal"]}}
    )

    async def fake_super(self, *, input, agent_state, config):
        await graph.ainvoke({}, config=config)

    monkeypatch.setattr("app.integrations.tracing.LangGraphAGUIAgent.prepare_stream", fake_super, raising=True)
    tokens = chat_scope.set(STEWARD), chat_proposal.set(55)
    try:
        await SessionScopedAGUIAgent.__new__(SessionScopedAGUIAgent).prepare_stream(
            input=RunAgentInput(thread_id="proposal-55-x", run_id="run-1", messages=[]), agent_state={}, config={},
        )
    finally:
        chat_scope.reset(tokens[0])
        chat_proposal.reset(tokens[1])

    assert "org:SeSTA" in seen["tags"] and "role:steward" in seen["tags"]
    assert seen["metadata"]["langfuse_tags"] == ["sangam", "proposal"]
    assert seen["metadata"]["langfuse_user_id"] == "asha@sesta.org"
    assert seen["metadata"]["proposal_id"] == 55


class _FakeCursor:
    def __init__(self, rows): self._rows = rows
    async def fetchall(self): return self._rows


class _FakeConn:
    def __init__(self, rows): self._rows = rows; self.calls = []
    async def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return _FakeCursor(self._rows)


async def test_traced_fetch_returns_rows_without_tracing():
    """No Langfuse in the process must not stop a query from running."""
    from app.integrations.tracing import traced_fetch

    conn = _FakeConn([{"id": 1}, {"id": 2}])
    rows = await traced_fetch(conn, "SELECT 1", {"q": "x"}, name="t.q")
    assert rows == [{"id": 1}, {"id": 2}]
    assert conn.calls == [("SELECT 1", {"q": "x"})]


async def test_traced_fetch_records_sql_and_row_count(monkeypatch):
    """The trace has to carry the statement — a tool's args and its formatted
    output do not tell you which query produced the rows."""
    import contextlib
    import types

    from app.integrations import tracing

    recorded: dict = {}

    class FakeSpan:
        def update(self, **kw): recorded.update(kw)

    class FakeClient:
        @contextlib.contextmanager
        def start_as_current_observation(self, *, name, as_type, input):
            recorded["name"] = name
            recorded["as_type"] = as_type
            recorded["input"] = input
            yield FakeSpan()

    mod = types.ModuleType("langfuse")
    mod.get_client = lambda: FakeClient()
    monkeypatch.setitem(sys.modules, "langfuse", mod)

    conn = _FakeConn([{"id": 1}])
    await tracing.traced_fetch(
        conn, "\n    SELECT o.id\n    FROM orgs o\n    ", {"q": "kabil"}, name="query-orgs"
    )

    assert recorded["name"] == "query-orgs"
    # retrieval-typed so Langfuse's retrieval evaluators can see these
    assert recorded["as_type"] == "retriever"
    # dedented, so the SQL reads as SQL rather than as indented Python
    assert recorded["input"]["sql"] == "SELECT o.id\nFROM orgs o"
    assert recorded["input"]["params"] == {"q": "kabil"}
    assert recorded["output"] == {"row_count": 1}


def test_recursion_limit_reaches_the_graph():
    """Settings.recursion_limit existed for months without being bound to the graph, so LangGraph
    silently used its default of 25. Nothing caught it while"""
    from langgraph.checkpoint.memory import InMemorySaver

    from app.ask.agent import build_agent

    settings = Settings(recursion_limit=137)
    graph = build_agent(settings, InMemorySaver())
    assert graph.config["recursion_limit"] == 137


def test_binding_a_limit_to_the_graph_is_not_enough_on_its_own():
    """The assertion above is true and was never sufficient, which is how a
    six-funder research run died on `Recursion limit of 25 reached`.

    CompiledStateGraph.with_config stores the value on the graph, but a config
    passed at invocation replaces it — and unlike langchain's merge_configs,
    Pregel applies no "ignore an incoming default 25" guard. AG-UI builds every
    request's config with ensure_config(), which stamps 25 explicitly, so the
    bound value was discarded on every single request.

    This pins the trap itself, so nobody 'simplifies' the config= argument in
    lifespan.py back out again.
    """
    from typing import TypedDict

    from langchain_core.runnables import ensure_config
    from langgraph.graph import END, START, StateGraph

    class S(TypedDict):
        seen: int

    graph = (
        StateGraph(S)
        .add_node("n", lambda s: {"seen": ensure_config()["recursion_limit"]})
        .add_edge(START, "n")
        .add_edge("n", END)
        .compile()
        .with_config({"recursion_limit": 137})
    )
    assert graph.invoke({"seen": 0})["seen"] == 137, "bound config applies with no config passed"
    assert graph.invoke({"seen": 0}, ensure_config({}))["seen"] == 25, (
        "if this now returns 137, langgraph has started guarding the default and "
        "the config= argument in lifespan.py is no longer load-bearing"
    )


def test_the_agui_agent_carries_the_limit_into_every_request():
    """The actual fix: AG-UI reads self.config to build each request's config
    (ag_ui_langgraph/agent.py, `ensure_config(self.config.copy())`), so the
    limit has to live on the agent, not only on the graph.
    """
    from langgraph.checkpoint.memory import InMemorySaver

    from app.ask.agent import build_agent
    from app.integrations.tracing import SessionScopedAGUIAgent

    settings = Settings(recursion_limit=137)
    agent = SessionScopedAGUIAgent(
        name="sangam_agent",
        description="test",
        graph=build_agent(settings, InMemorySaver()),
        config={"recursion_limit": settings.recursion_limit},
    )
    assert agent.config["recursion_limit"] == 137


def test_import_steps_stay_attributed_after_the_per_request_clone():
    """The endpoint clones the agent per request; a flag lost there reverts the board to unattributed steps."""
    from langgraph.checkpoint.memory import InMemorySaver

    from app.ask.agent import build_agent
    from app.integrations.tracing import SessionScopedAGUIAgent

    graph = build_agent(Settings(), InMemorySaver())
    attributed = SessionScopedAGUIAgent(name="a", graph=graph, emit_subagent_events=True).clone()
    assert attributed.emit_subagent_events is True
    assert attributed.subagent_visibility == "attributed"
    assert SessionScopedAGUIAgent(name="b", graph=graph).clone().subagent_visibility == "inline"


def test_recursion_limit_leaves_room_for_a_real_sql_turn():
    """Twelve tool calls was the worst observed (a full funder profile), and each model-then-tool cycle
    costs several graph steps because every middleware hook"""
    assert Settings().recursion_limit >= 150


class TestMasking:
    """Tool outputs carry real warehouse rows — org records, contact names, grant amounts. A trace
    holding those is only acceptable on a Langfuse"""

    RESULT = (
        "3 row(s). tables: orgs.\n"
        "adjusted: no LIMIT was given, so LIMIT 50 was applied.\n"
        "caveats: All 10 districts currently parent to Assam.\n"
        'executed: SELECT "o"."id", "o"."name" FROM "orgs" AS "o" LIMIT 51\n'
        "sources: 1\n"
        "  orgs · https://ngodarpan.gov.in/home/profile/ABC · NGO Darpan · 2026-09-12\n"
        "columns: name\n"
        "[org:9] KABIL\n"
        "[org:1] AJAGAR SOCIAL CIRCLE\n"
        "[org:8] THE ANT"
    )

    def test_off_by_default(self, monkeypatch):
        monkeypatch.delenv("LANGFUSE_MASK_TOOL_RESULTS", raising=False)
        from app.integrations.tracing import mask_payload, masking_enabled

        assert masking_enabled() is False
        assert mask_payload(data=self.RESULT) == self.RESULT

    def test_rows_are_redacted_when_on(self, monkeypatch):
        monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "true")
        from app.integrations.tracing import mask_payload

        out = mask_payload(data=self.RESULT)
        for row in ("KABIL", "AJAGAR SOCIAL CIRCLE", "THE ANT"):
            assert row not in out, f"{row} reached the trace"
        assert "3 row(s) redacted" in out

    def test_what_you_debug_with_survives(self, monkeypatch):
        """Redacting the SQL too would make the trace useless — the query is
        the thing you read a trace to see."""
        monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "true")
        from app.integrations.tracing import mask_payload

        out = mask_payload(data=self.RESULT)
        assert "SELECT" in out and "orgs" in out
        assert "3 row(s)." in out
        assert "caveats:" in out

    def test_sources_survive_because_they_sit_above_the_cut(self, monkeypatch):
        """Why db_query puts the block before `columns:` — _redact_rows cuts everything after
        it, and a source is debugging material like the SQL, not a warehouse row."""
        monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "true")
        from app.integrations.tracing import mask_payload

        out = mask_payload(data=self.RESULT)
        assert "https://ngodarpan.gov.in/home/profile/ABC" in out
        assert "tables: orgs." in out

    def test_nested_payloads_are_masked(self, monkeypatch):
        """The handler sends dicts and lists, not just strings."""
        monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "true")
        from app.integrations.tracing import mask_payload

        out = mask_payload(data={"output": [self.RESULT], "sql": "SELECT 1"})
        assert "KABIL" not in str(out)
        assert out["sql"] == "SELECT 1"

    def test_long_payloads_are_clipped_regardless(self, monkeypatch):
        monkeypatch.delenv("LANGFUSE_MASK_TOOL_RESULTS", raising=False)
        from app.integrations.tracing import MAX_IO_CHARS, mask_payload

        assert len(mask_payload(data="x" * 50_000)) == MAX_IO_CHARS

    def test_a_broken_mask_drops_the_payload_not_the_batch(self, monkeypatch):
        from app.integrations import tracing

        monkeypatch.setattr(
            tracing, "masking_enabled", lambda: (_ for _ in ()).throw(RuntimeError("boom"))
        )
        assert tracing.mask_payload(data="payload") == "[redacted: the trace mask failed]"


async def test_a_cancelled_turn_is_not_an_error(fake_langfuse):
    """A browser disconnect cancels the streaming task mid-turn. The SDK exempts LangGraph's
    GraphBubbleUp but not asyncio.CancelledError, so every"""
    import asyncio

    from app.integrations.tracing import _build_handler

    handler = _build_handler(Settings(**ENABLED))
    ended: dict = {}

    class FakeObservation:
        def update(self, **kw):
            ended.update(kw)
            return self

        def end(self):
            ended["ended"] = True

    handler._detach_observation = lambda run_id: FakeObservation()
    handler.on_chain_error(asyncio.CancelledError(), run_id="r1")

    assert ended.get("ended") is True
    assert "cancelled" in ended.get("status_message", "")
    assert ended.get("level") != "ERROR"


class TestRedactionIsShapeAware:
    """Redaction must recognise DATA, not guess at not-metadata. An earlier version stubbed every line
    that did not look like metadata, which destroyed"""

    def test_bare_sql_survives(self, monkeypatch):
        monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "true")
        from app.integrations.tracing import mask_payload

        sql = 'SELECT "o"."id" FROM "orgs" AS "o" LIMIT 51'
        assert mask_payload(data={"sql": sql, "params": None})["sql"] == sql

    def test_prose_survives(self, monkeypatch):
        """Model inputs and answers have no grid header and must pass through."""
        monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "true")
        from app.integrations.tracing import mask_payload

        prose = "Which organisations work in Assam?\nSeven, per org_locations."
        assert mask_payload(data=prose) == prose

    def test_profile_values_are_redacted(self, monkeypatch):
        """db_profile_column prints real stored values, which are data too."""
        monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "true")
        from app.integrations.tracing import mask_payload

        out = mask_payload(
            data="orgs.legal_form — 3 most common value(s), as stored:\n"
            "  Society  (7)\n  Trust  (1)"
        )
        assert "Society" not in out and "Trust" not in out
        assert "as stored:" in out
        assert "2 row(s) redacted" in out


def test_bad_credentials_report_instead_of_failing_silently(monkeypatch, caplog):
    """Wrong keys for the configured host produce a 401 on a background thread
    that nobody reads — which cost five separate debugging sessions."""
    import types

    from app.integrations import tracing

    class Client:
        _mask = staticmethod(tracing.mask_payload)

        def auth_check(self):
            raise RuntimeError("status_code: 401")

    mod = types.ModuleType("langfuse")
    mod.Langfuse = lambda **kwargs: Client()
    monkeypatch.setitem(sys.modules, "langfuse", mod)

    with caplog.at_level("ERROR"):
        assert tracing.configure_langfuse(Settings(**ENABLED)) is False
    assert "DROPPED" in caplog.text
    assert "LANGFUSE_HOST" in caplog.text


class TestComposeForwardsTheDocumentedEnvironment:
    """A variable compose does not forward is a variable that silently does
    nothing, however carefully it is set in .env.

    That is exactly what happened: .env.example documented LANGSMITH_TRACING,
    LANGSMITH_API_KEY and LANGSMITH_PROJECT, the code read them, and the
    backend service never passed them in. Setting them looked correct and
    changed nothing.
    
    SUPABASE_* is covered by the same rule for the same reason: the Storage
    archive is off unless both variables reach the process.
    """

    ROOT = Path(__file__).resolve().parents[2]

    def documented(self) -> set[str]:
        example = self.ROOT / ".env.example"
        if not example.exists():
            pytest.skip(".env.example not reachable from here")
        return {
            line.split("=", 1)[0].strip()
            for line in example.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#") and "=" in line
        }

    def forwarded(self) -> set[str]:
        compose = self.ROOT / "docker-compose.yml"
        if not compose.exists():
            pytest.skip("docker-compose.yml not reachable from here")
        backend = compose.read_text(encoding="utf-8").split("  frontend:")[0]
        return set(re.findall(r"^\s{6}([A-Z][A-Z0-9_]+):", backend, re.MULTILINE))

    @pytest.mark.parametrize("prefix", ["LANGSMITH_", "LANGFUSE_", "SUPABASE_"])
    def test_every_documented_variable_reaches_the_container(self, prefix):
        documented = {v for v in self.documented() if v.startswith(prefix)}
        assert documented, f"no {prefix}* variables in .env.example — did it move?"
        missing = sorted(documented - self.forwarded())
        assert not missing, (
            f"documented in .env.example but not forwarded to the backend container: "
            f"{missing}. Setting them would do nothing."
        )


class TestParallelPauses:
    """Import's writers pause together; each Review answer must reach its own save, once."""

    @staticmethod
    def _graph(saved):
        from typing import TypedDict

        from langchain.agents import create_agent
        from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
        from langchain_core.messages import AIMessage
        from langchain_core.tools import tool
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.graph import END, START, StateGraph
        from langgraph.types import interrupt

        class S(TypedDict):
            slug: str
            out: object

        def ask(s):
            return {"out": interrupt({"action_requests": [{"name": "promote_research", "args": {"slug": s["slug"]}}]})}

        def save(s):
            saved.append((s["slug"], s["out"]["decisions"][0]))
            return {}

        sub = StateGraph(S)
        sub.add_node("ask", ask)
        sub.add_node("save", save)
        sub.add_edge(START, "ask")
        sub.add_edge("ask", "save")
        sub.add_edge("save", END)
        writer = sub.compile()

        @tool
        async def task(slug: str) -> str:
            """Write one organisation."""
            await writer.ainvoke({"slug": slug, "out": None})
            return "ok"

        class Fake(GenericFakeChatModel):
            def bind_tools(self, tools, **kw):
                return self

        calls = [{"name": "task", "args": {"slug": s}, "id": f"c-{s}"} for s in ("a", "b", "c")]
        model = Fake(messages=iter([AIMessage("", tool_calls=calls), AIMessage("done")]))
        return create_agent(model, [task], checkpointer=InMemorySaver())

    async def test_each_answer_reaches_its_own_save(self):
        from langgraph.types import Command

        from app.integrations.tracing import key_resume

        saved: list = []
        graph, cfg = self._graph(saved), {"configurable": {"thread_id": "t"}}

        async def answer(resume):
            state = await graph.aget_state(cfg)
            open_ = SessionScopedAGUIAgent._collect_interrupts(state.tasks)
            return await graph.ainvoke(Command(resume=key_resume(resume, open_)), cfg)

        await graph.ainvoke({"messages": [("user", "go")]}, cfg)
        with pytest.raises(RuntimeError, match="multiple pending interrupts"):
            await graph.ainvoke(Command(resume={"decisions": ["x"]}), cfg)
        await answer({"decisions": ["yes-b"], "slug": "b"})
        await answer({"decisions": ["last"]})  # no slug: the last open one, never the answered b
        final = await answer({"decisions": ["only"]})
        assert saved == [("b", "yes-b"), ("c", "last"), ("a", "only")]
        assert final["messages"][-1].content == "done"

    def test_key_resume(self):
        from app.integrations.tracing import key_resume

        a = types.SimpleNamespace(id="ia", value={"action_requests": [{"name": "promote_research", "args": {"slug": "a"}}]})
        b = types.SimpleNamespace(id="ib", value={"action_requests": [{"name": "list_bucket_files", "args": {}}]})
        assert key_resume({"decisions": [1], "slug": "a"}, [a, b]) == {"ia": {"decisions": [1]}}
        assert key_resume('{"decisions": [1]}', [a, b]) == {"ib": {"decisions": [1]}}
        assert key_resume({"decisions": [1], "slug": "a"}, []) == {"decisions": [1]}
        assert key_resume({"ia": {"decisions": [1]}}, [a, b]) == {"ia": {"decisions": [1]}}


async def test_every_span_of_a_run_carries_the_caller(monkeypatch):
    """Langfuse v4 reads user and tags per observation, so cost per org needs them on each generation."""
    from contextlib import contextmanager

    import langfuse
    from langchain_core.runnables import RunnableLambda

    seen: dict = {}

    @contextmanager
    def fake_propagate(**kwargs):
        seen.update(kwargs, inside=True)
        yield
        seen["inside"] = False

    async def fake_run(self, input):
        yield seen.get("inside")

    monkeypatch.setattr(langfuse, "propagate_attributes", fake_propagate)
    monkeypatch.setattr("app.integrations.tracing.LangGraphAGUIAgent.run", fake_run)
    monkeypatch.setattr("app.integrations.tracing.flush_traces", lambda: None)
    agent = SessionScopedAGUIAgent.__new__(SessionScopedAGUIAgent)
    agent.graph = RunnableLambda(lambda x: x).with_config(
        metadata={"langfuse_trace_name": "sangam_ask", "langfuse_tags": ["sangam", "ask"]}
    )
    token = chat_scope.set(STEWARD)
    try:
        events = [e async for e in agent.run(RunAgentInput(thread_id="thread-42", run_id="run-1", messages=[]))]
    finally:
        chat_scope.reset(token)

    assert events == [True]  # the graph streamed inside the context
    assert seen["inside"] is False
    assert seen["user_id"] == "asha@sesta.org"
    assert seen["session_id"] == "thread-42"
    assert seen["trace_name"] == "sangam_ask"
    assert seen["version"] == "FFRH + SeSTA"
    assert seen["tags"] == ["sangam", "ask", "role:member", "role:steward", "org:FFRH", "org:SeSTA"]


async def test_a_run_still_streams_when_attributes_cannot_be_propagated(monkeypatch):
    import langfuse

    def broken(**kwargs):
        raise ValueError("bad attribute")

    async def fake_run(self, input):
        yield "event"

    monkeypatch.setattr(langfuse, "propagate_attributes", broken)
    monkeypatch.setattr("app.integrations.tracing.LangGraphAGUIAgent.run", fake_run)
    monkeypatch.setattr("app.integrations.tracing.flush_traces", lambda: None)
    agent = SessionScopedAGUIAgent.__new__(SessionScopedAGUIAgent)
    agent.graph = object()

    events = [e async for e in agent.run(RunAgentInput(thread_id="t", run_id="r", messages=[]))]
    assert events == ["event"]


def test_a_reader_run_is_named_and_tagged_from_its_own_trace_config(monkeypatch):
    """Pitch's readers run outside a chat turn, so they pass their trace config straight in."""
    import langfuse

    from app.integrations.tracing import propagate_caller

    seen: dict = {}
    monkeypatch.setattr(langfuse, "propagate_attributes", lambda **kw: seen.update(kw) or nullcontext())
    config = trace_config(Settings(**ENABLED), name="sangam_proposal_reader", tags=("proposal", "reader"))
    token = chat_scope.set(STEWARD)
    try:
        with propagate_caller(config):
            pass
    finally:
        chat_scope.reset(token)
    assert seen["trace_name"] == "sangam_proposal_reader"
    assert seen["session_id"] is None
    assert seen["tags"][:3] == ["sangam", "proposal", "reader"] and "org:SeSTA" in seen["tags"]


def test_the_org_label_is_one_groupable_name_for_the_callers_organisations():
    from app.integrations.tracing import org_label

    assert org_label(STEWARD) == "FFRH + SeSTA"
    assert org_label(CallerScope(user_id=DEV_USER_ID, is_staff=True)) == "Sangam staff"
    assert org_label(CallerScope(user_id=DEV_USER_ID, is_staff=False)) == "No organisation"
    assert org_label(None) is None


class TestTracedJob:
    """A job outside any agent is one trace: model calls inside nest under it, its return value is the output."""

    async def test_without_langfuse_it_just_runs(self, monkeypatch):
        from app.integrations import tracing

        monkeypatch.setattr(tracing, "trace_config", lambda *a, **k: pytest.fail("built a handler"))
        settings = types.SimpleNamespace(langfuse_enabled=False)
        assert await tracing.traced_job(settings, "job", lambda: _value({"ok": 1}), inputs={},
                                        session_id="s") == {"ok": 1}

    async def test_model_calls_nest_under_one_root_with_the_session(self, monkeypatch):
        from langchain_core.callbacks import AsyncCallbackHandler
        from langchain_core.language_models.fake_chat_models import FakeListChatModel

        from app.integrations import tracing

        class Recorder(AsyncCallbackHandler):
            def __init__(self):
                self.events = []

            async def on_chain_start(self, serialized, inputs, *, run_id, parent_run_id=None, metadata=None, **kw):
                self.events.append(("root", parent_run_id is None, inputs, (metadata or {}).get("langfuse_session_id")))

            async def on_chat_model_start(self, serialized, messages, *, run_id, parent_run_id=None, **kw):
                self.events.append(("model", parent_run_id is not None))

        recorder = Recorder()
        monkeypatch.setattr(tracing, "trace_config", lambda settings, name, tags: {
            "run_name": name, "callbacks": [recorder], "metadata": {"langfuse_tags": list(tags)}})
        model = FakeListChatModel(responses=["judged", "updated"])

        async def work():
            await model.ainvoke("judge this")
            await model.ainvoke("update this")
            return {"decision": "refresh"}

        out = await tracing.traced_job(types.SimpleNamespace(langfuse_enabled=True), "sangam_source_check", work,
                                       inputs={"slug": "axis"}, session_id="source-check-1", tags=("source-check",))
        assert out == {"decision": "refresh"}
        assert recorder.events == [("root", True, {"slug": "axis"}, "source-check-1"), ("model", True), ("model", True)]


async def _value(v):
    return v


class TestRelease:
    def test_a_hand_set_release_wins_then_the_image_then_vercel(self, monkeypatch):
        for name in ("LANGFUSE_RELEASE", "SANGAM_RELEASE", "VERCEL_GIT_COMMIT_SHA"):
            monkeypatch.delenv(name, raising=False)
        assert release() is None
        monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "vercel1")
        assert release() == "vercel1"
        monkeypatch.setenv("SANGAM_RELEASE", "abc1234")
        monkeypatch.setenv("LANGFUSE_RELEASE", "")  # an empty line in .env must not hide the image's
        assert release() == "abc1234"
        monkeypatch.setenv("LANGFUSE_RELEASE", "v0.6.0")
        assert release() == "v0.6.0"
