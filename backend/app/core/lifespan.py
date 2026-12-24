"""Application lifespan: everything with a startup and a shutdown."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Annotated, Any

from ag_ui.core.types import RunAgentInput
from ag_ui.encoder import EventEncoder
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.ask.tools.sql import catalog as sql_catalog
from app.core.config import Settings, get_settings
from app.core.security import (
    CurrentUser,
    ask_access,
    chat_access,
    proposal_chat_access,
    require_principal,
    require_scout,
)
from app.db import pool as db_pool
from app.db.checkpointer import make_pool, open_checkpointer
from app.integrations import graphiti

logger = logging.getLogger(__name__)

AGENT_DESCRIPTION = (
    "Grant-intelligence agent over the sangam Postgres database: "
    "CSO/NGO registry, funder profiles, and rubric-based fit scores."
)
INGEST_DESCRIPTION = (
    "Imports funder data from permitted external sources into the catalog, "
    "matches it against what is already there, and reports what it could not process."
)
PROPOSAL_DESCRIPTION = "Sangam Pitch: works on one grant proposal with the NGO's team, step by step, inside rules the code checks."
AGENT_NAMES = {"/agent": "sangam_agent", "/ingest": "sangam_ingest", "/proposal": "sangam_proposal"}
# Who may post to each agent, and as whom its tools read. Ask Sangam's SQL runs as the caller; Import keeps
# the owner, since it writes the catalog. A proposal chat is one person's, like an Ask chat.
# A path missing here fails at boot rather than fall back to another.
AGENT_ACCESS = {
    "/agent": (ask_access,),
    "/ingest": (require_scout, chat_access),
    "/proposal": (proposal_chat_access,),
}


def _flush_telemetry() -> None:
    """Best-effort Langfuse flush. Telemetry must never block shutdown."""
    try:
        from langfuse import get_client

        get_client().shutdown()
    except Exception:
        logger.warning("Langfuse flush on shutdown failed", exc_info=True)


def _process_age() -> float | None:
    """Seconds since this process started (Linux only), so a cold start's import time reaches the log."""
    try:
        with open("/proc/self/stat") as stat, open("/proc/uptime") as uptime:
            started = int(stat.read().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
            return float(uptime.read().split()[0]) - started
    except (OSError, ValueError, IndexError):
        return None


def _build_agents(settings: Settings, checkpointer: Any) -> dict[str, Any]:
    """Every agent-stack import lives here: a REST cold start never pays for deepagents, models or tracing."""
    from app.ask.agent import build_agent
    from app.ingest.agent import build_ingest_agent
    from app.integrations.tracing import (
        SessionScopedAGUIAgent,
        configure_langfuse,
        langsmith_status,
        masking_enabled,
    )
    from app.proposals.agent import build_proposal_agent

    # Before build_agent: building the client is what registers the
    # mask, and a handler created first would bind to an unmasked one.
    tracing_live = configure_langfuse(settings)
    ask_graph = build_agent(settings, checkpointer)
    ingest_graph = build_ingest_agent(settings, checkpointer)
    proposal_graph = build_proposal_agent(settings, checkpointer)
    # Not redundant with the graph's own with_config. AG-UI builds each
    # request's config from THIS one, and a config passed at invocation beats
    # the one bound to the graph — see the comment on the test in tests/test_tracing.py.
    config = {"recursion_limit": settings.recursion_limit}

    if tracing_live:
        logger.info(
            "Langfuse tracing enabled: host=%s env=%s query-results=%s",
            settings.langfuse_host,
            os.environ.get("LANGFUSE_TRACING_ENVIRONMENT", "default"),
            "masked" if masking_enabled() else "IN TRACES",
        )
    elif settings.langfuse_enabled:
        logger.warning("Langfuse is configured but NOT tracing — see the error above")
    else:
        logger.info("Langfuse tracing disabled (set LANGFUSE_PUBLIC_KEY/SECRET_KEY to enable)")
    # LangSmith needs no wiring for a LangGraph app: env vars switch the
    # tracer on. It is logged for the same reason Langfuse is — a tracing
    # backend that is quietly off looks exactly like one that is working.
    status = langsmith_status()
    (logger.warning if "DROPPED" in status or "OFF" in status else logger.info)(status)

    return {
        "ask_graph": ask_graph,
        "ingest_graph": ingest_graph,
        "proposal_graph": proposal_graph,
        "/agent": SessionScopedAGUIAgent(
            name=AGENT_NAMES["/agent"], description=AGENT_DESCRIPTION, graph=ask_graph, config=config,
        ),
        # Sangam Import: a separate graph and a separate conversation. It shares
        # the checkpointer, so its threads live beside Ask Sangam's and are told
        # apart by thread_id, not by table.
        "/ingest": SessionScopedAGUIAgent(
            name=AGENT_NAMES["/ingest"], description=INGEST_DESCRIPTION, graph=ingest_graph, config=config,
            # Each researcher's steps arrive tagged with its run, so the board can tell them apart.
            emit_subagent_events=True,
        ),
        # No raw events: the drawer reads messages only, and they were most of an answer's SSE bytes.
        "/proposal": SessionScopedAGUIAgent(
            name=AGENT_NAMES["/proposal"], description=PROPOSAL_DESCRIPTION, graph=proposal_graph, config=config,
            emit_raw_events=False,
        ),
    }


async def load_agents(app: FastAPI) -> dict[str, Any] | None:
    """Every agent, built once on the first request that needs one. None outside a lifespan."""
    state = app.state
    if getattr(state, "agents", None) is None:
        if getattr(state, "checkpointer", None) is None:
            return None
        async with state.agents_lock:
            if state.agents is None:
                started = time.perf_counter()
                # Synchronous on purpose: imports and graph compiles are not safe to move off the loop.
                state.agents = _build_agents(state.settings, state.checkpointer)
                logger.info("Agents built on first use in %.2fs", time.perf_counter() - started)
    return state.agents


async def get_graph(app: FastAPI, name: str) -> Any | None:
    """A compiled graph by name (`ask_graph`, `ingest_graph`, `proposal_graph`), building the agents if needed."""
    graph = getattr(app.state, name, None)
    if graph is None:
        agents = await load_agents(app)
        graph = agents[name] if agents else None
    return graph


class AgentSlots:
    """In-memory concurrency slots for agent turns: one per user per agent, plus a global cap. One process, so no lock."""

    def __init__(self, global_max: int) -> None:
        self.global_max = global_max
        self.active: set[tuple[str, Any]] = set()

    def acquire(self, key: tuple[str, Any]) -> str | None:
        """None if a slot was taken; otherwise "user" or "global" to say which cap refused it."""
        if key in self.active:
            return "user"
        if self.global_max > 0 and len(self.active) >= self.global_max:
            return "global"
        self.active.add(key)
        return None

    def release(self, key: tuple[str, Any]) -> None:
        self.active.discard(key)


async def take_slot(request: Request, principal: Annotated[CurrentUser, Depends(require_principal)]):
    """Holds the caller's slot for the whole request, taken before any access check meters a question."""
    slots: AgentSlots = request.app.state.agent_slots
    key = (request.scope["path"], principal.id)
    refused = slots.acquire(key)
    if refused == "user":
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "You already have a turn running. Wait for it to finish, then try again.",
            headers={"Retry-After": "5"},
        )
    if refused == "global":
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Sangam is busy right now. Please try again in a few seconds.",
            headers={"Retry-After": "10"},
        )
    try:
        yield
    finally:
        slots.release(key)


async def _until_gone(source: AsyncIterator[Any], request: Request, poll: float = 1.0) -> AsyncIterator[Any]:
    """Yields from `source` but cancels it once the client is gone, even mid-silence, so its slot frees."""
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue(maxsize=1)

    async def pump() -> None:  # one task, so the source keeps one context (tracing attaches and detaches in it)
        try:
            async for item in source:
                await queue.put(("item", item))
        except Exception as exc:  # noqa: BLE001 - handed to the caller, which re-raises it
            await queue.put(("error", exc))
        else:
            await queue.put(("end", None))

    pumping = asyncio.create_task(pump())
    gone = asyncio.create_task(_wait_gone(request, poll))
    try:
        while True:
            got = asyncio.ensure_future(queue.get())
            await asyncio.wait({got, gone}, return_when=asyncio.FIRST_COMPLETED)
            if not got.done():
                got.cancel()
                return
            kind, value = got.result()
            if kind == "end":
                return
            if kind == "error":
                raise value
            yield value
    finally:
        pumping.cancel()
        gone.cancel()
        await asyncio.gather(pumping, gone, return_exceptions=True)


async def _wait_gone(request: Request, poll: float) -> None:
    while not await request.is_disconnected():
        await asyncio.sleep(poll)


def _add_agent_route(app: FastAPI, path: str) -> None:
    """The AG-UI route add_langgraph_fastapi_endpoint registers, minus its need for a built agent."""

    @app.post(path, dependencies=[Depends(take_slot), *(Depends(check) for check in AGENT_ACCESS[path])])
    async def run_agent(input_data: RunAgentInput, request: Request) -> StreamingResponse:
        agents = await load_agents(request.app)
        # Cloned per request: LangGraphAgent keeps per-run state on the instance.
        agent = agents[path].clone()
        encoder = EventEncoder(accept=request.headers.get("accept"))

        timeout = request.app.state.settings.agent_run_timeout_s

        async def events():
            try:
                if timeout > 0:
                    async with asyncio.timeout(timeout):
                        async for event in _until_gone(agent.run(input_data), request):
                            yield encoder.encode(event)
                else:
                    async for event in _until_gone(agent.run(input_data), request):
                        yield encoder.encode(event)
            except TimeoutError:
                logger.warning("agent turn on %s exceeded %ss and was cancelled", path, timeout)

        return StreamingResponse(events(), media_type=encoder.get_content_type())

    @app.get(f"{path}/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "agent": {"name": AGENT_NAMES[path]}}


def build_lifespan(settings: Settings | None = None):
    """Build the lifespan context manager for an app built with `settings`."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        resolved = settings or get_settings()
        refuse_open_auth(resolved)
        started = time.perf_counter()
        async with AsyncExitStack() as stack:
            pool = make_pool(resolved.database_url, resolved.db_pool_max_size)
            await pool.open()
            stack.push_async_callback(pool.close)
            db_pool.pool = pool  # shared by agent tools and REST endpoints

            await _verify_sql_catalog(pool)
            _warn_on_shared_storage(resolved)
            connected = time.perf_counter()

            await graphiti.open_graph(resolved)  # no-op (logged) when graph is not configured
            stack.push_async_callback(graphiti.close_graph)

            app.state.settings = resolved
            app.state.checkpointer = await stack.enter_async_context(open_checkpointer(pool))
            app.state.agents = None
            app.state.agents_lock = asyncio.Lock()
            app.state.agent_slots = AgentSlots(resolved.agent_max_concurrent)
            for path in AGENT_NAMES:
                _add_agent_route(app, path)

            age = _process_age()
            logger.info(
                "Sangam backend ready: process age %s, connect+catalog %.2fs, boot %.2fs; "
                "model=%s research-at-once=%d db-pool=%d gate=%d",
                f"{age:.2f}s" if age is not None else "n/a",
                connected - started,
                time.perf_counter() - started,
                resolved.model,
                resolved.max_parallel_research,
                resolved.db_pool_max_size,
                resolved.db_gate_slots,
            )

            yield

            if resolved.langfuse_enabled and app.state.agents is not None:
                _flush_telemetry()
            db_pool.pool = None

    return lifespan


def refuse_open_auth(settings: Settings) -> None:
    """Fail the boot where the staff dev user would be reachable without ALLOW_DEV_USER."""
    if settings.allow_dev_user:
        return
    if not settings.auth_enabled:
        raise RuntimeError(
            "SUPABASE_URL is empty, so sign-in is off. Set SUPABASE_URL on this host. ALLOW_DEV_USER is for "
            "local development only; setting it on a deployed host makes every request staff."
        )
    if settings.dev_auth:
        raise RuntimeError(
            "DEV_AUTH is on, so `Bearer dev` would sign in as staff. Unset DEV_AUTH on this host. ALLOW_DEV_USER "
            "is for local development only; setting it on a deployed host makes every request staff."
        )


def _warn_on_shared_storage(settings: Settings) -> None:
    """Storage is one global project: a backend on another database writes into the deployed buckets."""
    if settings.storage_enabled and not settings.storage_bucket_suffix and not settings.database_in_storage_project:
        logger.warning(
            "Storage is Supabase project %s but the database is not, so files land in the deployed buckets "
            "while rows stay here. Set STORAGE_BUCKET_SUFFIX (e.g. -local) to use separate buckets.",
            settings.storage_project or settings.supabase_url,
        )


async def _verify_sql_catalog(pool) -> None:
    """Fail the boot if the SQL tool's allowlist disagrees with the database."""
    async with pool.connection() as conn:
        problems = await sql_catalog.verify_against_db(conn)
        if problems:
            for problem in problems:
                logger.error("SQL catalog drift: %s", problem)
            raise RuntimeError(
                f"SQL catalog is out of sync with the database ({len(problems)} problem(s)); "
                "see the errors above"
            )

        rows = await (
            await conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            )
        ).fetchall()
        undeclared = sql_catalog.undeclared_tables({r["table_name"] for r in rows})
        if undeclared:
            # Not an error: a new table stays invisible to the agent until someone adds it to the catalog or
            # to KNOWN_EXCLUDED. Logged so the decision actually gets made.
            logger.info(
                "tables not readable by the SQL tool and not declared as excluded: %s",
                ", ".join(undeclared),
            )
