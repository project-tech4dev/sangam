"""Tracing helpers and the handler's overrides, with a fake Langfuse SDK in place of the real one."""

from __future__ import annotations

import asyncio
import sys
import types
from types import SimpleNamespace

import pytest
from ag_ui.core.types import RunAgentInput
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from opentelemetry.trace import NonRecordingSpan, SpanContext, use_span

from app.core.config import Settings
from app.integrations import tracing

ENABLED = {"langfuse_public_key": "pk", "langfuse_secret_key": "sk"}


def _install(monkeypatch, **attrs):
    mod = types.ModuleType("langfuse")
    for k, v in attrs.items():
        setattr(mod, k, v)
    monkeypatch.setitem(sys.modules, "langfuse", mod)
    return mod


# --- masking -----------------------------------------------------------------

def test_masking_reads_the_env(monkeypatch):
    monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "yes")
    assert tracing.masking_enabled()
    monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "0")
    assert not tracing.masking_enabled()


@pytest.mark.parametrize("text", ["no header here", "columns: id, name", "columns: id\n   \n"])
def test_redact_leaves_text_without_rows(text):
    assert tracing._redact_rows(text) == text


def test_mask_clips_long_strings_and_walks_lists(monkeypatch):
    monkeypatch.delenv("LANGFUSE_MASK_TOOL_RESULTS", raising=False)
    out = tracing.mask_payload(data=["x" * (tracing.MAX_IO_CHARS + 5), 3, {"k": "v"}])
    assert len(out[0]) == tracing.MAX_IO_CHARS and out[1:] == [3, {"k": "v"}]


def test_mask_failure_drops_the_payload_rather_than_sending_it(monkeypatch):
    def boom():
        raise RuntimeError

    monkeypatch.setattr(tracing, "masking_enabled", boom)
    assert tracing.mask_payload(data="raw") == "[redacted: the trace mask failed]"


# --- export filter, flush, configure -------------------------------------------

def test_export_drops_empty_hooks(monkeypatch):
    sf = types.ModuleType("langfuse.span_filter")
    sf.is_default_export_span = lambda span: True
    monkeypatch.setitem(sys.modules, "langfuse.span_filter", sf)
    assert tracing.export_span(SimpleNamespace(name="model")) is True
    assert tracing.export_span(SimpleNamespace(name="sql_retry_limiter.before_model")) is False
    assert tracing.export_span(SimpleNamespace(name="_ParentNotifierMiddleware.after_agent")) is False
    assert tracing.export_span(SimpleNamespace(name="ModelCallCap.before_model")) is False
    graph = SimpleNamespace(name="OpenAI-generation", attributes={"langfuse.trace.tags": ("graph",)})
    agent = SimpleNamespace(name="OpenAI-generation", attributes={"langfuse.trace.tags": ("sangam",)})
    assert tracing.export_span(graph) is True
    assert tracing.export_span(agent) is False
    assert tracing.export_span(SimpleNamespace(name="OpenAI-embedding")) is False
    assert tracing.export_span(SimpleNamespace(name="answer_audit.after_agent")) is True
    assert tracing.export_span(SimpleNamespace(name=None)) is True


def test_export_drops_the_anthropic_sdks_copy_of_each_call(monkeypatch):
    sf = types.ModuleType("langfuse.span_filter")
    sf.is_default_export_span = lambda span: True
    monkeypatch.setitem(sys.modules, "langfuse.span_filter", sf)
    sdk = SimpleNamespace(name="com.anthropic.sdk.python")
    assert tracing.export_span(SimpleNamespace(name="anthropic.messages.create", instrumentation_scope=sdk)) is False
    ours = SimpleNamespace(name="langfuse-sdk")
    assert tracing.export_span(SimpleNamespace(name="ChatAnthropic", instrumentation_scope=ours)) is True


@pytest.mark.parametrize(("metadata", "name"), [
    ({"langgraph_checkpoint_ns": "model:6e1e", "lc_agent_name": "None"}, "sangam_import/model"),
    ({"langgraph_checkpoint_ns": "tools:0101|model:f580", "lc_agent_name": "entity-researcher"},
     "entity-researcher/model"),
    ({"langgraph_checkpoint_ns": "tools:0101|ResearchRubric.after_agent:9a|model:33", "lc_agent_name": "entity-researcher"},
     "entity-researcher/ResearchRubric.after_agent/model"),
    ({"langgraph_checkpoint_ns": "answer_audit.after_agent:1", "lc_agent_name": None}, "sangam_import/answer_audit.after_agent"),
    ({"langgraph_checkpoint_ns": "tools:1|tools:2|model:3", "lc_agent_name": "workbook-reader"}, "workbook-reader/model"),
    ({}, None),
    (None, None),
])
def test_a_model_call_is_named_by_its_agent_and_node(metadata, name):
    assert tracing.model_call_name(metadata, "sangam_import") == name


def test_flush_calls_the_client_and_swallows_errors(monkeypatch):
    flushed = []
    _install(monkeypatch, get_client=lambda: SimpleNamespace(flush=lambda: flushed.append(1)))
    tracing.flush_traces()
    assert flushed == [1]

    def broken():
        raise RuntimeError("down")

    _install(monkeypatch, get_client=broken)
    tracing.flush_traces()  # does not raise


def test_configure_is_off_without_keys():
    assert tracing.configure_langfuse(Settings(langfuse_public_key="", langfuse_secret_key="")) is False


def test_configure_passes_vercel_env_and_succeeds(monkeypatch):
    seen = {}

    class Client:
        _mask = staticmethod(tracing.mask_payload)

        def auth_check(self):
            return True

    def build(**kwargs):
        seen.update(kwargs)
        return Client()

    monkeypatch.delenv("LANGFUSE_TRACING_ENVIRONMENT", raising=False)
    monkeypatch.delenv("LANGFUSE_RELEASE", raising=False)
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "abc123")
    _install(monkeypatch, Langfuse=build)
    assert tracing.configure_langfuse(Settings(**ENABLED)) is True
    assert seen["environment"] == "production" and seen["release"] == "abc123"
    assert seen["mask"] is tracing.mask_payload


def test_configure_refuses_a_client_built_without_the_mask(monkeypatch, caplog):
    _install(monkeypatch, Langfuse=lambda **k: SimpleNamespace(_mask=None))
    with caplog.at_level("ERROR"):
        assert tracing.configure_langfuse(Settings(**ENABLED)) is False
    assert "without a mask" in caplog.text


def test_configure_reports_rejected_credentials(monkeypatch, caplog):
    client = SimpleNamespace(_mask=tracing.mask_payload, auth_check=lambda: False)
    _install(monkeypatch, Langfuse=lambda **k: client)
    with caplog.at_level("ERROR"):
        assert tracing.configure_langfuse(Settings(**ENABLED)) is False
    assert "credentials rejected" in caplog.text


def test_configure_survives_a_broken_sdk(monkeypatch):
    def broken(**k):
        raise ImportError("no sdk")

    _install(monkeypatch, Langfuse=broken)
    assert tracing.configure_langfuse(Settings(**ENABLED)) is False


def test_configure_builds_the_client_and_checks_it_once(monkeypatch):
    built = []

    def client(**k):
        built.append(k["public_key"])
        return SimpleNamespace(_mask=tracing.mask_payload, auth_check=lambda: True)

    _install(monkeypatch, Langfuse=client)
    assert all(tracing.configure_langfuse(Settings(**ENABLED)) for _ in range(5))
    assert built == ["pk"]
    tracing.configure_langfuse(Settings(**{**ENABLED, "langfuse_public_key": "pk2"}))
    assert built == ["pk", "pk2"]


# --- naming a call outside any graph, and a job's attributes ------------------

def test_a_call_named_through_its_metadata_keeps_that_name():
    named = {tracing.GENERATION_NAME: "source-check/judge"}
    assert tracing.model_call_name(named, "sangam_source_check") == "source-check/judge"
    assert tracing.model_call_name({}, "sangam_source_check") is None


async def test_a_job_puts_its_user_session_and_tags_on_every_observation(monkeypatch):
    seen = {}

    class Attributes:
        def __init__(self, **kw):
            seen.update(kw)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    _install(monkeypatch, propagate_attributes=Attributes)
    monkeypatch.setattr(tracing, "trace_config", lambda settings, name, tags: {"metadata": {}})

    async def work():
        return {"decision": "refresh"}

    out = await tracing.traced_job(Settings(**ENABLED), "sangam_source_check", work, inputs={"slug": "axis"},
                                   session_id="source-check-1", tags=("source-check", "full"), user_id="staff@x.org")
    assert out == {"decision": "refresh"}
    assert seen == {"user_id": "staff@x.org", "session_id": "source-check-1", "trace_name": "sangam_source_check",
                    "tags": ["source-check", "full"]}


async def test_a_job_still_runs_when_attributes_cannot_be_propagated(monkeypatch):
    _install(monkeypatch)  # an SDK without propagate_attributes
    monkeypatch.setattr(tracing, "trace_config", lambda settings, name, tags: {"metadata": {}})

    async def work():
        return 1

    assert await tracing.traced_job(Settings(**ENABLED), "job", work, inputs={}, session_id="s") == 1


# --- current observation and scores ------------------------------------------

def test_current_observation_finds_our_handler_run():
    from langchain_core.runnables.config import var_child_runnable_config

    ours = SimpleNamespace(_node_runs={}, _runs={"p1": "obs"})
    manager = SimpleNamespace(parent_run_id="p1", handlers=[SimpleNamespace(), ours])
    token = var_child_runnable_config.set({"callbacks": manager})
    try:
        assert tracing.current_observation() == "obs"
        manager.handlers = [SimpleNamespace()]
        assert tracing.current_observation() is None
    finally:
        var_child_runnable_config.reset(token)
    assert tracing.current_observation() is None


def test_score_goes_to_the_current_run_or_the_client(monkeypatch):
    scored = []
    run = SimpleNamespace(score_trace=lambda **kw: scored.append(("run", kw)))
    client = SimpleNamespace(score_current_trace=lambda **kw: scored.append(("client", kw)))
    _install(monkeypatch, get_client=lambda: client)
    monkeypatch.setattr(tracing, "current_observation", lambda: run)
    tracing.score_answer("a", 1.0, "c", {"check": "grain"})
    monkeypatch.setattr(tracing, "current_observation", lambda: None)
    tracing.score_answer("x", 0.5)  # no run and no span: a command-line job, so nothing is sent
    with use_span(NonRecordingSpan(SpanContext(trace_id=1, span_id=1, is_remote=False))):
        tracing.score_answer("b", 0.0)
    tracing.score_answer("d", 2.0, run=run)  # a run that has ended, taken before
    assert scored == [("run", {"name": "a", "value": 1.0, "comment": "c", "metadata": {"check": "grain"}}),
                      ("client", {"name": "b", "value": 0.0, "comment": None, "metadata": None}),
                      ("run", {"name": "d", "value": 2.0, "comment": None, "metadata": None})]

    def broken():
        raise RuntimeError

    monkeypatch.setattr(tracing, "current_observation", broken)
    tracing.score_answer("c", 1.0)  # swallowed


# --- shaping root input/output -----------------------------------------------

def test_observation_type():
    assert tracing.observation_type("x", is_root=True, metadata=None) == "agent"
    assert tracing.observation_type("researcher", is_root=False, metadata={"lc_agent_name": "researcher"}) == "agent"
    assert tracing.observation_type(tracing.AUDIT_HOOK, is_root=False, metadata=None) == "evaluator"
    assert tracing.observation_type("model", is_root=False, metadata={}) == "chain"


def test_root_input_is_the_last_question():
    state = {"messages": [{"role": "user", "content": "first"}, AIMessage("a"),
                          HumanMessage(content=[{"type": "text", "text": "second"}, {"type": "image"}])]}
    assert tracing.root_input(state) == "second"
    assert tracing.root_input("raw") == "raw"
    assert tracing.root_input({"messages": [{"role": "user", "content": None}]}) == ""


def test_root_output_is_the_replies_after_the_last_question():
    state = {"messages": [HumanMessage("q"), AIMessage("", tool_calls=[{"name": "t", "args": {}, "id": "1"}]),
                          ToolMessage("r", tool_call_id="1"), AIMessage("part one"),
                          {"role": "assistant", "content": "part two"}]}
    assert tracing.root_output(state) == "part one\n\npart two"


def test_root_output_names_a_pending_approval():
    state = {"messages": [HumanMessage("q"), AIMessage("Planning"),
                          {"type": "ai", "content": "", "tool_calls": [{"name": "run_import_now", "args": {"n": 2}}]}]}
    assert tracing.root_output(state) == 'Planning\n\nWaiting for a person to approve: run_import_now({"n": 2})'


def test_root_output_prefers_a_structured_response():
    model = SimpleNamespace(model_dump=lambda: {"ok": True})
    assert tracing.root_output({"structured_response": model}) == {"ok": True}
    assert tracing.root_output({"structured_response": {"x": 1}}) == {"x": 1}
    assert tracing.root_output({"messages": []}) == {"messages": []}


# --- the handler -------------------------------------------------------------

@pytest.fixture
def handler(monkeypatch):
    calls = []

    class CallbackHandler:
        def __init__(self, **kwargs):
            self._runs = {}

        def get_langchain_run_name(self, serialized, **kwargs):
            return kwargs.get("name") or serialized.get("name")

        def _get_observation_type_from_serialized(self, serialized, callback_type, **kwargs):
            return "sdk-guess"

        def _detach_observation(self, run_id):
            return None

    def recorder(attr):
        return lambda self, *a, **kw: calls.append((attr, a, kw))

    for attr in ("on_chain_start", "on_chat_model_start", "on_llm_start", "on_tool_start", "on_chain_end",
                 "on_tool_end", "on_chain_error", "on_llm_end"):
        setattr(CallbackHandler, attr, recorder(attr))

    sub = types.ModuleType("langfuse.langchain")
    sub.CallbackHandler = CallbackHandler
    _install(monkeypatch, langchain=sub)
    monkeypatch.setitem(sys.modules, "langfuse.langchain", sub)
    h = tracing._build_handler(Settings(**ENABLED))
    h.calls = calls
    return h


def test_a_model_call_reaches_langfuse_with_its_name(handler):
    meta = {"langgraph_checkpoint_ns": "tools:1|model:2", "lc_agent_name": "entity-researcher"}
    handler.on_chat_model_start({}, [], run_id="m1", metadata=meta)
    assert handler.calls[-1][2]["name"] == "entity-researcher/model"
    handler.on_chat_model_start({}, [], run_id="m2", metadata=meta, name="mine")
    assert handler.calls[-1][2]["name"] == "mine"


def test_cached_tokens_reach_langfuse_under_one_name(handler):
    from langchain_core.outputs import ChatGeneration, LLMResult

    raw = {"input_tokens": 2, "cache_read_input_tokens": 17101, "cache_creation_input_tokens": 705}
    # langchain-anthropic's shape when the TTL split is reported: cache_creation zeroed, the writes in ephemeral_*.
    message = AIMessage("hi", response_metadata={"usage": raw, "model_name": "claude"}, usage_metadata={
        "input_tokens": 17808, "output_tokens": 360, "total_tokens": 18168,
        "input_token_details": {"cache_read": 17101, "cache_creation": 0,
                                "ephemeral_5m_input_tokens": 705, "ephemeral_1h_input_tokens": 0}})
    handler.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]), run_id="m1")

    sent = handler.calls[-1][1][0].generations[0][0].message
    assert "usage" not in sent.response_metadata and sent.response_metadata["model_name"] == "claude"
    assert sent.usage_metadata["input_token_details"] == {"cache_read": 17101, "cache_creation": 705}
    assert message.response_metadata["usage"] == raw  # the agent's own message is untouched


def test_a_streamed_call_without_the_ttl_split_keeps_its_cache_write(handler):
    from langchain_core.outputs import ChatGeneration, LLMResult

    message = AIMessage("hi", usage_metadata={"input_tokens": 9, "output_tokens": 1, "total_tokens": 10,
                                              "input_token_details": {"cache_read": 4, "cache_creation": 3}})
    handler.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]), run_id="m1")
    sent = handler.calls[-1][1][0].generations[0][0].message
    assert sent.usage_metadata["input_token_details"] == {"cache_read": 4, "cache_creation": 3}


def test_a_call_without_usage_metadata_keeps_the_raw_usage(handler):
    from langchain_core.outputs import ChatGeneration, LLMResult

    message = AIMessage("hi", response_metadata={"usage": {"input_tokens": 2}})
    handler.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]), run_id="m1")
    assert handler.calls[-1][1][0].generations[0][0].message.response_metadata["usage"] == {"input_tokens": 2}


def test_root_chain_gets_the_question_and_is_an_agent(handler):
    handler.on_chain_start({"name": "sangam_ask"}, {"messages": [HumanMessage("hi")]}, run_id="r0")
    name, args, kw = handler.calls[-1]
    assert name == "on_chain_start" and args[1] == "hi" and kw["sangam_type"] == "agent"


def test_a_node_run_becomes_the_parent_of_orphans(handler):
    meta = {"langgraph_node": "model", "langgraph_checkpoint_ns": "model:1"}
    handler._runs["root"] = object()
    handler.on_chain_start({"name": "model"}, {}, run_id="n1", parent_run_id="root", metadata=meta)
    assert handler.calls[-1][2]["parent_run_id"] == "root" and handler._node_runs == {"model:1": "n1"}

    orphan_meta = {"langgraph_checkpoint_ns": "model:1"}
    handler.on_chat_model_start({}, [], run_id="m1", parent_run_id="langsmith-only", metadata=orphan_meta)
    handler.on_llm_start({}, [], run_id="m2", parent_run_id="langsmith-only", metadata=orphan_meta)
    handler.on_tool_start({}, "x", run_id="t1", parent_run_id="unknown", metadata={})
    parents = [c[2]["parent_run_id"] for c in handler.calls[-3:]]
    assert parents == ["n1", "n1", "unknown"]

    handler.on_chain_end({"x": 1}, run_id="n1", parent_run_id="root")
    assert handler._node_runs == {} and handler.calls[-1][1] == ({"x": 1},)


def test_root_end_carries_the_answer(handler):
    handler.on_chain_end({"messages": [HumanMessage("q"), AIMessage("a")]}, run_id="r0")
    assert handler.calls[-1][1] == ("a",)


def test_observation_type_uses_ours_or_the_sdks(handler):
    assert handler._get_observation_type_from_serialized({}, "chain", sangam_type="agent") == "agent"
    assert handler._get_observation_type_from_serialized({}, "chain") == "sdk-guess"


def test_tool_end_redacts_rows_when_masking(handler, monkeypatch):
    monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "1")
    handler.on_tool_end("1 row(s)\ncolumns: id\n1", run_id="t")
    assert handler.calls[-1][1][0].endswith("[1 row(s) redacted: LANGFUSE_MASK_TOOL_RESULTS is on]")
    handler.on_tool_end(SimpleNamespace(content=7), run_id="t")
    assert handler.calls[-1][1][0].content == 7


def test_tool_end_redaction_failure_passes_output_through(handler, monkeypatch):
    monkeypatch.setenv("LANGFUSE_MASK_TOOL_RESULTS", "1")

    def boom(text):
        raise RuntimeError

    monkeypatch.setattr(tracing, "_redact_rows", boom)
    handler.on_tool_end("columns: id\n1", run_id="t")
    assert handler.calls[-1][1][0] == "columns: id\n1"


def test_chain_error_cancelled_without_an_observation_and_real_errors(handler):
    assert handler.on_chain_error(asyncio.CancelledError(), run_id="r") is None
    handler.on_chain_error(ValueError("x"), run_id="r")
    assert handler.calls[-1][0] == "on_chain_error"


def test_trace_config_degrades_when_the_handler_fails(monkeypatch):
    def broken(settings):
        raise RuntimeError("bad")

    monkeypatch.setattr(tracing, "_build_handler", broken)
    assert tracing.trace_config(Settings(**ENABLED), name="n") == {"run_name": "n"}


# --- AG-UI agent pieces ------------------------------------------------------

async def test_run_flushes_even_when_the_stream_fails(monkeypatch):
    from copilotkit import LangGraphAGUIAgent

    flushed = []

    async def stream(self, input):
        yield "e1"
        raise RuntimeError("stream broke")

    monkeypatch.setattr(LangGraphAGUIAgent, "run", stream)
    monkeypatch.setattr(tracing, "flush_traces", lambda: flushed.append(1))
    agent = object.__new__(tracing.SessionScopedAGUIAgent)
    agent.graph = object()
    seen = []
    with pytest.raises(RuntimeError):
        async for event in agent.run(RunAgentInput(thread_id="t", run_id="r", messages=[])):
            seen.append(event)
    assert seen == ["e1"] and flushed == [1]


def test_collect_interrupts_skips_answered_tasks():
    tasks = [SimpleNamespace(result=None, interrupts=["i1", "i2"]), SimpleNamespace(result="done", interrupts=["x"]),
             SimpleNamespace(result=None, interrupts=None)]
    assert tracing.SessionScopedAGUIAgent._collect_interrupts(tasks) == ["i1", "i2"]
    assert tracing.SessionScopedAGUIAgent._collect_interrupts(None) == []


def test_merge_state_drops_tool_results_already_answered(monkeypatch):
    from copilotkit import LangGraphAGUIAgent

    captured = {}
    monkeypatch.setattr(LangGraphAGUIAgent, "langgraph_default_merge_state",
                        lambda self, state, messages, input: captured.setdefault("m", messages))
    agent = object.__new__(tracing.SessionScopedAGUIAgent)
    state = {"messages": [ToolMessage("done", tool_call_id="a")]}
    incoming = [ToolMessage("again", tool_call_id="a"), ToolMessage("new", tool_call_id="b"), HumanMessage("q")]
    agent.langgraph_default_merge_state(state, incoming, None)
    assert [getattr(m, "tool_call_id", None) for m in captured["m"]] == ["b", None]


def test_key_resume_passes_bad_json_through():
    assert tracing.key_resume("not json", []) == "not json"


# --- sql spans ---------------------------------------------------------------

def test_sql_span_yields_none_when_it_cannot_start(monkeypatch):
    def broken():
        raise RuntimeError

    _install(monkeypatch, get_client=broken)
    monkeypatch.setattr(tracing, "current_observation", lambda: None)
    with tracing.sql_span("q", "SELECT 1") as span:
        assert span is None


@pytest.mark.parametrize("env, expected", [
    ({"LANGSMITH_TRACING": "true", "LANGSMITH_API_KEY": "k", "LANGSMITH_PROJECT": "p"}, "enabled: project=p"),
    ({"LANGSMITH_TRACING": "true"}, "will be DROPPED"),
    ({"LANGCHAIN_API_KEY": "k"}, "tracing is OFF"),
    ({}, "LangSmith tracing disabled"),
])
def test_langsmith_status(monkeypatch, env, expected):
    for var in ("LANGSMITH_TRACING", "LANGSMITH_API_KEY", "LANGCHAIN_API_KEY", "LANGSMITH_PROJECT"):
        monkeypatch.delenv(var, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert expected in tracing.langsmith_status()
