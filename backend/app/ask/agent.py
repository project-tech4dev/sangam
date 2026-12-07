"""Sangam deep agent: LangGraph deep agent wired for CopilotKit via AG-UI."""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends.composite import CompositeBackend
from deepagents.backends.filesystem import FilesystemBackend
from deepagents.backends.state import StateBackend
from langgraph.checkpoint.base import BaseCheckpointSaver

from app.agentkit.harness import SKILL_READING_TOOLS
from app.agentkit.harness import filesystem as filesystem_tools
from app.agentkit.harness import install as install_harness
from app.agentkit.middleware import cheap_summarizer, clear_old_tool_results, fallback, tool_errors
from app.agentkit.models import resolve_model
from app.ask.memory import AskMemory
from app.ask.middleware import CompareFitBudget, NativeWeb, answer_audit, model_call_cap, sql_retry_limiter
from app.ask.prompt import render_prompt
from app.ask.tools.graph_tools import search_graph
from app.ask.tools.matching_tools import compare_fit, quick_scan_funder, quick_scan_org
from app.ask.tools.memory_tools import remember
from app.ask.tools.public_tools import public_research
from app.ask.tools.sql_tools import (
    db_describe_table,
    db_list_tables,
    db_profile_column,
    db_query,
)
from app.core.config import Settings
from app.integrations.tracing import trace_config

# The agent reaches the database ONE way: it discovers the schema, then writes a SELECT. There used to be
# four hand-written tools alongside these (search_orgs, get_funder, get_grants, get_fit_scores) wrapping.
# compare_fit is the one exception: funder matching is a fixed checklist, so its queries are fixed too.
# The quick scans read a funder or an organisation Sangam lacks from two web searches; they send out a name only.
# public_research searches by theme and place ids, so it sends out only Sangam's own labels.
TOOLS = [
    db_list_tables,
    db_describe_table,
    db_profile_column,
    db_query,
    search_graph,
    compare_fit,
    quick_scan_funder,
    quick_scan_org,
    public_research,
    remember,
]
# ASK_WEB=native swaps public_research for Anthropic's own search and fetch, which run inside the model call.
# Fetch opens only a URL the user gave or a search or fetch returned, so Ask cannot write a row into a URL.
# The basic versions, as Pitch's brief: the 20260209 ones filter in server code whose results LangChain drops (a 400).
NATIVE_WEB = [
    {"type": "web_search_20250305", "name": "web_search", "max_uses": 8},
    {"type": "web_fetch_20250910", "name": "web_fetch", "max_uses": 5, "max_content_tokens": 15000},
]
# The one write Ask has: the person sees what would be saved and clicks Save, Edit or No.
INTERRUPT_ON = {"remember": {"allowed_decisions": ["approve", "edit", "reject"],
                             "description": "Save this to what Ask remembers?"}}

# Procedures the supervisor loads on demand; the rules they rely on stay in instructions.md.
SKILLS_DIR = Path(str(files("app.ask") / "skills"))
SKILLS_ROUTE = "/skills/"


def _backend() -> CompositeBackend:
    """Virtual state for everything, real disk for /skills/ alone — read-only, as on Import."""
    # virtual_mode roots it: without it, /skills/../../etc/passwd reads the host. Ask has no auth.
    return CompositeBackend(
        default=StateBackend(),
        routes={SKILLS_ROUTE: FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True)},
    )


def build_agent(settings: Settings, checkpointer: BaseCheckpointSaver):
    # Before create_deep_agent: the profile is read while the graph is built,
    # so registering afterwards would leave this agent with the preset's tools.
    install_harness()
    # CopilotKitMiddleware was here: it serves frontend-declared tools, setState and
    # generative UI, none of which this app uses. Removing it cost 4 fewer graph nodes.
    # Replaces the preset's FilesystemMiddleware, which brings eight tools.
    # read_file and ls are what loading a skill needs; nothing that writes.
    backend = _backend()
    strong = resolve_model(settings.model)
    middleware = [
        filesystem_tools(backend, keep=SKILL_READING_TOOLS),
        tool_errors(),
        sql_retry_limiter,
        model_call_cap(settings.ask_model_call_limit),
        CompareFitBudget(),
        # Memory is added to each call's request, never to state, so no checkpoint holds it.
        AskMemory(),
        clear_old_tool_results(answered_turns=True),
        # Import and Pitch already have both: the next tier when a call fails, and summaries on the cheap tier.
        *fallback(settings.model, settings.research_model),
        cheap_summarizer(resolve_model(settings.utility_model), backend),
    ]
    if settings.sql_audit_model and settings.langfuse_enabled:
        # Its verdict is only a Langfuse score, so without Langfuse the call would buy nothing.
        middleware.append(answer_audit(settings.sql_audit_model))

    tools = TOOLS
    if settings.ask_web == "native":
        tools = [t for t in TOOLS if t.name != "public_research"] + NATIVE_WEB
        middleware.insert(0, NativeWeb())

    agent = create_deep_agent(
        model=strong,
        tools=tools,
        backend=backend,
        skills=[SKILLS_ROUTE],
        # sql_retry_limiter and the model-call cap come before the hooks that do work: both can jump to the
        # end of the graph. The filesystem only adds tools, so its place is free.
        middleware=middleware,
        system_prompt=render_prompt(settings),
        interrupt_on=INTERRUPT_ON,
        checkpointer=checkpointer,
    )
    # The handler at graph level traces every run, tool call and generation without touching the AG-UI
    # endpoint; see trace_config().
    return agent.with_config(
        {
            **trace_config(settings, name="sangam_ask", tags=("ask",)),
            "recursion_limit": settings.recursion_limit,
        }
    )
