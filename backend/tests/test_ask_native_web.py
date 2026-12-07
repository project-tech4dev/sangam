"""ASK_WEB=native: Anthropic's own search and fetch in place of public_research, behind a setting."""

from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.ask import middleware as mw
from app.ask.agent import NATIVE_WEB, build_agent
from app.ask.prompt import render_prompt
from app.core.config import get_settings
from app.db.pool import agent_caller

NATIVE = get_settings().model_copy(update={"ask_web": "native"})
SEARCHED = AIMessage([{"type": "server_tool_use", "id": "srv1", "name": "web_search", "input": {"query": "q"}},
                      {"type": "web_search_tool_result", "tool_use_id": "srv1", "content": []}])


class TestTheSetting:
    def test_the_default_keeps_public_research(self):
        tools = build_agent(get_settings(), None).nodes["tools"].bound.tools_by_name
        assert "public_research" in tools
        assert "public_research(" in render_prompt(get_settings())

    def test_native_drops_public_research_and_its_rule(self):
        tools = build_agent(NATIVE, None).nodes["tools"].bound.tools_by_name
        assert "public_research" not in tools
        prompt = render_prompt(NATIVE)
        assert "public_research" not in prompt and "web_search and web_fetch" in prompt

    def test_fetch_is_capped_in_uses_and_page_size(self):
        fetch = next(t for t in NATIVE_WEB if t["name"] == "web_fetch")
        assert fetch["max_uses"] and fetch["max_content_tokens"]


class TestSignedOut:
    def _request(self):
        seen = {}
        request = SimpleNamespace(tools=["db_query", *NATIVE_WEB])
        request.override = lambda **kw: SimpleNamespace(**{**vars(request), **kw})
        return request, seen

    def test_anon_gets_no_web_tools(self):
        request, _ = self._request()
        token = agent_caller.set(("anon", ""))
        try:
            got = mw.NativeWeb().wrap_model_call(request, lambda r: r.tools)
        finally:
            agent_caller.reset(token)
        assert got == ["db_query"]

    def test_a_signed_in_caller_keeps_them(self):
        request, _ = self._request()
        token = agent_caller.set(("authenticated", "{}"))
        try:
            got = mw.NativeWeb().wrap_model_call(request, lambda r: r.tools)
        finally:
            agent_caller.reset(token)
        assert got == ["db_query", *NATIVE_WEB]

    async def test_the_async_path_strips_them_too(self):
        request, _ = self._request()
        token = agent_caller.set(None)

        async def handler(r):
            return r.tools

        try:
            got = await mw.NativeWeb().awrap_model_call(request, handler)
        finally:
            agent_caller.reset(token)
        assert got == ["db_query"]


class TestPauseTurn:
    def _paused(self):
        return AIMessage("", response_metadata={"stop_reason": "pause_turn"})

    def test_a_paused_search_resumes(self):
        state = {"messages": [HumanMessage("q"), self._paused()]}
        assert mw.NativeWeb().after_model(state, None) == {"jump_to": "model"}

    def test_it_resumes_at_most_three_times(self):
        state = {"messages": [HumanMessage("q"), *[self._paused() for _ in range(mw.WEB_RESUMES + 1)]]}
        assert mw.NativeWeb().after_model(state, None) is None

    def test_a_finished_answer_is_left_alone(self):
        state = {"messages": [HumanMessage("q"), AIMessage("done", response_metadata={"stop_reason": "end_turn"})]}
        assert mw.NativeWeb().after_model(state, None) is None


class TestPageTextTaintsAScan:
    def _scan(self, name):
        return AIMessage("", tool_calls=[{"name": "quick_scan_funder", "args": {"funder_name": name}, "id": "s1"}])

    def test_after_a_native_search_a_scan_needs_a_typed_name(self):
        messages = [HumanMessage("who funds health in Perambalur?"), SEARCHED, self._scan("Secret Trust")]
        assert "a name the user typed" in mw.quick_scan_refusal(messages, {"id": "s1", "name": "quick_scan_funder",
                                                                           "args": {"funder_name": "Secret Trust"}})

    def test_without_web_results_it_runs(self):
        messages = [HumanMessage("who funds health in Perambalur?"), ToolMessage("rows", tool_call_id="x"),
                    self._scan("Secret Trust")]
        assert mw.quick_scan_refusal(messages, {"id": "s1", "name": "quick_scan_funder",
                                                "args": {"funder_name": "Secret Trust"}}) is None
