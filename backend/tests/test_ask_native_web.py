"""Ask's web: Anthropic's own search and fetch, on by default, off by ASK_WEB=off or a compat: model."""

from types import SimpleNamespace

import pytest
from langchain_core.exceptions import ContextOverflowError
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.agentkit.middleware import THINKING_LOST
from app.ask import middleware as mw
from app.ask.agent import NATIVE_WEB, build_agent
from app.ask.prompt import NO_WEB, WEB, render_prompt, without_web
from app.core.config import get_settings
from app.db.pool import agent_caller
from tests.test_thinking_refusal import thinking_400

NATIVE = get_settings().model_copy(update={"ask_web": "native", "model": "anthropic:claude-opus-5-5"})
OFF = NATIVE.model_copy(update={"ask_web": "off"})
SEARCHED = AIMessage([{"type": "server_tool_use", "id": "srv1", "name": "web_search", "input": {"query": "q"}},
                      {"type": "web_search_tool_result", "tool_use_id": "srv1", "content": []}])


class TestTheSetting:
    def test_native_has_the_web_rule(self):
        prompt = render_prompt(NATIVE)
        assert "web_search and web_fetch" in prompt and NO_WEB not in prompt
        assert "public_research" not in prompt

    def test_off_says_there_is_no_web(self):
        prompt = render_prompt(OFF)
        assert NO_WEB in prompt and "web_search and web_fetch" not in prompt

    def test_signing_out_swaps_the_whole_web_section_whatever_it_says(self):
        assert WEB in render_prompt(NATIVE) and without_web(render_prompt(NATIVE)) == render_prompt(OFF)

    def test_a_compat_model_runs_without_it(self):
        compat = NATIVE.model_copy(update={"model": "compat:some-open-model"})
        assert not compat.ask_web_enabled and NO_WEB in render_prompt(compat)

    def test_a_spare_tier_off_anthropic_runs_without_it(self):
        spare = NATIVE.model_copy(update={"research_model": "openai:gpt-5"})
        assert not spare.ask_web_enabled and NO_WEB in render_prompt(spare)

    @pytest.mark.parametrize("raw", ["OFF", " Off ", "off"])
    def test_off_in_any_case_is_off(self, raw):
        assert get_settings().__class__(ask_web=raw).ask_web == "off"

    @pytest.mark.parametrize(("settings", "has_web"), [(NATIVE, True), (OFF, False)])
    def test_the_middleware_follows_the_setting(self, settings, has_web, monkeypatch):
        seen = {}
        monkeypatch.setattr("app.ask.agent.create_deep_agent",
                            lambda **kw: seen.update(kw) or SimpleNamespace(with_config=lambda c: None))
        build_agent(settings, None)
        assert any(isinstance(m, mw.NativeWeb) for m in seen["middleware"]) is has_web
        assert [t for t in seen["tools"] if isinstance(t, dict)] == (NATIVE_WEB if has_web else [])

    def test_fetch_is_capped_in_uses_and_page_size(self):
        fetch = next(t for t in NATIVE_WEB if t["name"] == "web_fetch")
        assert fetch["max_uses"] and fetch["max_content_tokens"]


def _with_override(request):
    request.override = lambda **kw: _with_override(SimpleNamespace(**{**vars(request), **kw}))
    return request


def _request(messages=(), system=f"rules\n\n{WEB}\n\nMore."):
    return _with_override(SimpleNamespace(tools=["db_query", *NATIVE_WEB], messages=list(messages),
                                          system_message=SystemMessage(system)))


def _as(role, request):
    token = agent_caller.set((role, "{}"))
    try:
        return mw.NativeWeb().wrap_model_call(request, lambda r: r)
    finally:
        agent_caller.reset(token)


class TestSignedOut:
    def test_anon_gets_no_web_tools_and_no_web_rule(self):
        got = _as("anon", _request())
        assert got.tools == ["db_query"]
        assert NO_WEB in got.system_message.content and "More." in got.system_message.content
        assert WEB not in got.system_message.content

    def test_the_rule_is_swapped_in_a_text_block_too(self):
        request = _request()
        request.system_message = SystemMessage([{"type": "text", "text": WEB}])
        assert _as("anon", request).system_message.content[0]["text"] == NO_WEB

    def test_a_signed_in_caller_keeps_them(self):
        got = _as("authenticated", _request())
        assert [t if isinstance(t, str) else t["name"] for t in got.tools] == ["db_query", "web_search", "web_fetch"]

    async def test_the_async_path_strips_them_too(self):
        token = agent_caller.set(("anon", ""))
        try:
            async def handler(r):
                return r.tools
            assert await mw.NativeWeb().awrap_model_call(_request(), handler) == ["db_query"]
        finally:
            agent_caller.reset(token)


class TestOneQuestionsBudget:
    def _uses(self, got):
        return {t["name"]: t["max_uses"] for t in got.tools if isinstance(t, dict)}

    def test_a_fresh_question_has_the_full_budget(self):
        assert self._uses(_as("authenticated", _request([HumanMessage("q")]))) == {"web_search": 8, "web_fetch": 5}

    def test_searches_this_question_come_off_the_next_call(self):
        got = _as("authenticated", _request([HumanMessage("q"), SEARCHED, SEARCHED, SEARCHED]))
        assert self._uses(got) == {"web_search": 5, "web_fetch": 5}

    def test_a_spent_budget_leaves_one_and_keeps_the_tool_declared(self):
        got = _as("authenticated", _request([HumanMessage("q"), *[SEARCHED] * 9]))
        assert self._uses(got)["web_search"] == 1

    def test_an_earlier_question_does_not_count(self):
        got = _as("authenticated", _request([HumanMessage("old"), *[SEARCHED] * 8, AIMessage("a"), HumanMessage("q")]))
        assert self._uses(got)["web_search"] == 8

    def test_a_summary_does_not_reset_the_budget(self):
        summary = HumanMessage("summary", additional_kwargs={"lc_source": "summarization"})
        request = _request([summary])
        request.state = {"messages": [HumanMessage("q"), *[SEARCHED] * 3]}
        assert self._uses(_as("authenticated", request))["web_search"] == 5

    def test_the_declared_tools_are_not_changed(self):
        _as("authenticated", _request([HumanMessage("q"), SEARCHED]))
        assert NATIVE_WEB[0]["max_uses"] == 8


class TestAnsweredQuestionsDropTheirWebBlocks:
    FETCHED = AIMessage([{"type": "text", "text": "Let me look."}, *SEARCHED.content,
                         {"type": "text", "text": "Found it.", "citations": [{"url": "u"}]}])

    # The real shape of a web answer: thinking, a search, more thinking, then text split at its citations.
    ANSWERED = AIMessage([
        {"type": "thinking", "thinking": "plan", "signature": "sig-a"},
        *SEARCHED.content,
        {"type": "thinking", "thinking": "read", "signature": "sig-b"},
        {"type": "text", "text": "Two different organisations", "citations": [{"url": "u"}]},
        {"type": "text", "text": ". Bottom line: no."},
    ])

    def _sent(self, messages):
        return _as("authenticated", _request(messages)).messages

    def test_an_earlier_questions_blocks_and_citations_go(self):
        sent = self._sent([HumanMessage("old"), self.FETCHED, HumanMessage("mid"), AIMessage("ok"), HumanMessage("q")])
        assert sent[1].content == [{"type": "text", "text": "Let me look."}, {"type": "text", "text": "Found it."}]

    def test_the_previous_answer_goes_as_its_text_alone(self):
        # The #609 shape: dropping only the search blocks moved the second thinking block, a 400 on every later call.
        sent = self._sent([HumanMessage("old"), self.ANSWERED, HumanMessage("q")])
        assert sent[1].content == [{"type": "text", "text": "Two different organisations"},
                                   {"type": "text", "text": ". Bottom line: no."}]

    def test_any_answered_questions_thinking_is_left_out(self):
        # A paused search splits an answer in two; the half with no web blocks must not keep its thinking.
        resumed = AIMessage([{"type": "thinking", "thinking": "read", "signature": "sig"}, {"type": "text", "text": "Two."}])
        sent = self._sent([HumanMessage("old"), SEARCHED, resumed, HumanMessage("q")])
        assert [m.content for m in sent[1:-1]] == [[{"type": "text", "text": "Two."}]]

    def test_this_questions_thinking_stays(self):
        call = AIMessage([{"type": "thinking", "thinking": "plan", "signature": "sig"}],
                         tool_calls=[{"name": "db_query", "args": {}, "id": "c1"}])
        messages = [HumanMessage("q"), call, ToolMessage("rows", tool_call_id="c1")]
        assert self._sent(messages) == messages

    def test_this_questions_blocks_stay(self):
        messages = [HumanMessage("q"), SEARCHED]
        assert self._sent(messages) == messages

    def test_a_message_of_nothing_else_is_dropped_unless_it_calls_a_tool(self):
        call = AIMessage(SEARCHED.content, tool_calls=[{"name": "db_query", "args": {}, "id": "c1"}])
        sent = self._sent([HumanMessage("old"), SEARCHED, call, AIMessage("done"), HumanMessage("q")])
        assert [m.content for m in sent[1:-1]] == [[], "done"]

    def test_a_latest_message_that_called_a_tool_goes_back_whole(self):
        call = AIMessage([{"type": "thinking", "thinking": "plan", "signature": "sig"}, {"type": "text", "text": "Checking."}],
                         tool_calls=[{"name": "db_query", "args": {}, "id": "c1"}])
        messages = [HumanMessage("old"), call, ToolMessage("rows", tool_call_id="c1"), HumanMessage("q")]
        assert self._sent(messages) == messages

    def test_a_tool_call_left_last_by_a_thinking_only_close_goes_back_whole(self):
        call = AIMessage([{"type": "thinking", "thinking": "plan", "signature": "sig"}, {"type": "text", "text": "Checking."}],
                         tool_calls=[{"name": "db_query", "args": {}, "id": "c1"}])
        close = AIMessage([{"type": "thinking", "thinking": "done", "signature": "sig-2"}])
        sent = self._sent([HumanMessage("old"), call, ToolMessage("rows", tool_call_id="c1"), close, HumanMessage("q")])
        assert sent[1] is call and close not in sent

    def test_an_older_tool_call_still_loses_its_thinking(self):
        call = AIMessage([{"type": "thinking", "thinking": "plan", "signature": "sig"}, {"type": "text", "text": "Checking."}],
                         tool_calls=[{"name": "db_query", "args": {}, "id": "c1"}])
        sent = self._sent([HumanMessage("old"), call, ToolMessage("rows", tool_call_id="c1"), AIMessage("done"), HumanMessage("q")])
        assert sent[1].content == [{"type": "text", "text": "Checking."}]

    def test_the_stored_messages_are_not_changed(self):
        self._sent([HumanMessage("old"), self.FETCHED, HumanMessage("mid"), AIMessage("ok"), HumanMessage("q")])
        assert len(self.FETCHED.content) == 4


class TestAHugeFetch:
    def _ask(self, tools):
        calls = []

        def handler(request):
            calls.append([t["name"] for t in request.tools if isinstance(t, dict)])
            if len(calls) == 1:
                raise ContextOverflowError("prompt is too long")
            return "answered"

        token = agent_caller.set(("authenticated", "{}"))
        try:
            return mw.NativeWeb().wrap_model_call(_request(), handler), calls
        finally:
            agent_caller.reset(token)

    def test_an_overflow_is_asked_again_without_fetch(self):
        got, calls = self._ask(NATIVE_WEB)
        assert got == "answered" and calls == [["web_search", "web_fetch"], ["web_search"]]

    async def test_the_async_path_does_too(self):
        calls = []

        async def handler(request):
            calls.append([t["name"] for t in request.tools if isinstance(t, dict)])
            if len(calls) == 1:
                raise ContextOverflowError("prompt is too long")
            return "answered"

        token = agent_caller.set(("authenticated", "{}"))
        try:
            assert await mw.NativeWeb().awrap_model_call(_request(), handler) == "answered"
        finally:
            agent_caller.reset(token)
        assert calls[1] == ["web_search"]


class TestAfterTheModel:
    def _paused(self, id=None):
        return AIMessage("", id=id, response_metadata={"stop_reason": "pause_turn"})

    def test_a_paused_search_resumes(self):
        state = {"messages": [HumanMessage("q"), self._paused()]}
        assert mw.NativeWeb().after_model(state, None) == {"jump_to": "model"}

    def test_after_three_resumes_it_says_it_stopped(self):
        state = {"messages": [HumanMessage("q"), *[self._paused(f"p{i}") for i in range(mw.WEB_RESUMES + 1)]]}
        out = mw.NativeWeb().after_model(state, None)
        assert out["jump_to"] == "end" and out["messages"][0].content == mw._WEB_STOPPED
        # It replaces the paused message, whose trailing search must not be replayed next turn.
        assert out["messages"][0].id == f"p{mw.WEB_RESUMES}"

    def test_a_blank_reply_gets_words(self):
        state = {"messages": [HumanMessage("q"), AIMessage("", id="r1", response_metadata={"stop_reason": "refusal"})]}
        reply = mw.NativeWeb().after_model(state, None)["messages"][0]
        assert reply.content == mw._EMPTY and reply.id == "r1"

    def test_an_empty_close_after_words_is_left_alone(self):
        said = AIMessage("I'll save that.", tool_calls=[{"name": "remember", "args": {}, "id": "c1"}])
        state = {"messages": [HumanMessage("remember Bihar"), said, ToolMessage("saved", tool_call_id="c1"),
                              AIMessage([], id="r2", response_metadata={"stop_reason": "end_turn"})]}
        assert mw.NativeWeb().after_model(state, None) is None

    def test_a_finished_answer_is_left_alone(self):
        state = {"messages": [HumanMessage("q"), AIMessage("done", response_metadata={"stop_reason": "end_turn"})]}
        assert mw.NativeWeb().after_model(state, None) is None

    def test_a_tool_call_is_left_alone(self):
        call = AIMessage("", tool_calls=[{"name": "db_query", "args": {}, "id": "c1"}],
                         response_metadata={"stop_reason": "tool_use"})
        assert mw.NativeWeb().after_model({"messages": [HumanMessage("q"), call]}, None) is None

    def test_canned_stops_are_not_audited(self, monkeypatch):
        audited = []
        monkeypatch.setattr(mw, "audit_turn", lambda *a: audited.append(a))
        audit = mw.answer_audit("anthropic:claude-haiku-5-5")
        for text in (mw._WEB_STOPPED, mw._EMPTY, mw.THINKING_LOST):
            audit.after_agent({"messages": [HumanMessage("q"), AIMessage(text)]}, None)
        assert audited == []


class TestPageTextTaintsAScan:
    def _scan(self, name):
        return AIMessage("", tool_calls=[{"name": "quick_scan_funder", "args": {"funder_name": name}, "id": "s1"}])

    def test_after_a_native_search_a_scan_needs_a_typed_name(self):
        messages = [HumanMessage("who funds health in Perambalur?"), SEARCHED, self._scan("Secret Trust")]
        assert "a name the user typed" in mw.quick_scan_refusal(messages, {"id": "s1", "name": "quick_scan_funder",
                                                                           "args": {"funder_name": "Secret Trust"}})

    def test_a_search_in_an_earlier_question_still_counts(self):
        messages = [HumanMessage("who funds health?"), SEARCHED, AIMessage("a"), HumanMessage("scan that one"),
                    self._scan("Secret Trust")]
        assert "a name the user typed" in mw.quick_scan_refusal(messages, {"id": "s1", "name": "quick_scan_funder",
                                                                           "args": {"funder_name": "Secret Trust"}})

    def test_without_web_results_it_runs(self):
        messages = [HumanMessage("who funds health in Perambalur?"), ToolMessage("rows", tool_call_id="x"),
                    self._scan("Secret Trust")]
        assert mw.quick_scan_refusal(messages, {"id": "s1", "name": "quick_scan_funder",
                                                "args": {"funder_name": "Secret Trust"}}) is None


CALLS: list[dict] = []
PAUSE: list = []
REFUSE: list = []


class _Recorder(BaseChatModel):
    """A chat model that records each call's tools and system prompt, and answers at once."""

    @property
    def _llm_type(self) -> str:
        return "recorder"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"bound": list(tools)})

    bound: list = []

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        system = next((m.text for m in messages if isinstance(m, SystemMessage)), "")
        CALLS.append({"tools": self.bound, "system": system})
        if REFUSE:
            raise REFUSE[0]
        # With PAUSE set, the first call searches once and pauses, as a long server-side search loop does.
        reply = AIMessage(SEARCHED.content, response_metadata={"stop_reason": "pause_turn"}) \
            if PAUSE and len(CALLS) == 1 else AIMessage("done")
        return ChatResult(generations=[ChatGeneration(message=reply)])


class TestThroughTheRealAgent:
    """The built graph, its real ModelRequest and middleware order, with a model that records what it was sent."""

    async def _ask(self, role, monkeypatch, pause=False, refuse=None):
        CALLS.clear()
        PAUSE[:] = [True] if pause else []
        REFUSE[:] = [refuse] if refuse else []
        monkeypatch.setattr("app.ask.agent.resolve_model", lambda spec: _Recorder())
        monkeypatch.setattr("app.ask.memory.ask_memory.for_turn", _private_and_empty)
        monkeypatch.setattr("app.ask.memory.get_pool", lambda: None)
        graph = build_agent(NATIVE.model_copy(update={"sql_audit_model": ""}), None)
        token = agent_caller.set((role, "{}"))
        try:
            self.state = await graph.ainvoke({"messages": [HumanMessage("who funds health in Perambalur?")]})
        finally:
            agent_caller.reset(token)
            REFUSE.clear()
        return CALLS[-1]

    def _web(self, call):
        return {t["name"]: t["max_uses"] for t in call["tools"] if isinstance(t, dict) and "max_uses" in t}

    async def test_a_signed_out_call_has_no_web_and_says_so(self, monkeypatch):
        call = await self._ask("anon", monkeypatch)
        assert self._web(call) == {} and NO_WEB in call["system"]

    async def test_a_signed_in_call_has_both_tools_and_the_rule(self, monkeypatch):
        call = await self._ask("authenticated", monkeypatch)
        assert self._web(call) == {"web_search": 8, "web_fetch": 5} and NO_WEB not in call["system"]

    async def test_a_paused_search_resumes_with_one_search_fewer(self, monkeypatch):
        call = await self._ask("authenticated", monkeypatch, pause=True)
        assert len(CALLS) == 2 and self._web(call) == {"web_search": 7, "web_fetch": 5}

    async def test_a_thinking_refusal_is_answered_in_words_and_never_reaches_the_fallback(self, monkeypatch):
        await self._ask("authenticated", monkeypatch, refuse=thinking_400())
        assert len(CALLS) == 1 and self.state["messages"][-1].content == THINKING_LOST


async def _private_and_empty(pool, caller, thread):
    return False, []
