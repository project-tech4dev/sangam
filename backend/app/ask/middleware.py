"""Middleware for the deep agent."""

from __future__ import annotations

import logging
import re
from collections import Counter

from langchain.agents.middleware import (
    AgentMiddleware,
    after_agent,
    before_model,
    hook_config,
)
from langchain_core.exceptions import ContextOverflowError
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage

from app.agentkit.middleware import THINKING_LOST
from app.ask.audit import audit_turn
from app.ask.prompt import without_web
from app.ask.tools.sql.errors import (
    FAILED_PREFIX,
    PROFILE_FAILED_PREFIX,
    PROFILE_REJECTED_PREFIX,
    REJECTED_PREFIX,
)
from app.db.pool import agent_caller
from app.integrations.tracing import score_answer

logger = logging.getLogger(__name__)

# Failed SQL attempts allowed per user question. The system prompt is told the same number so the model
# stops gracefully first; this is the deterministic backstop for when it does not.
MAX_SQL_ATTEMPTS = 5

# A wrong column in db_profile_column is the same failed attempt as in db_query, so both count.
COUNTED = {
    "db_query": (FAILED_PREFIX, REJECTED_PREFIX),
    "db_profile_column": (PROFILE_FAILED_PREFIX, PROFILE_REJECTED_PREFIX),
}


_GIVE_UP = (
    "I tried a few ways to query this but couldn't get a working result. Could you "
    "rephrase the question, or tell me which table it should come from? You can also "
    "ask me what data is available."
)


def count_failed_sql_attempts(messages: list[BaseMessage]) -> int:
    """Failed db_query and db_profile_column calls since the user's most recent message."""
    failures = 0
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        if (
            isinstance(message, ToolMessage)
            and message.name in COUNTED
            and isinstance(message.content, str)
            and message.content.startswith(COUNTED[message.name])
        ):
            failures += 1
    return failures


@before_model(can_jump_to=["end"])
def sql_retry_limiter(state, runtime):
    """Stop the loop after MAX_SQL_ATTEMPTS failed queries for one question."""
    failures = count_failed_sql_attempts(state["messages"])
    if failures < MAX_SQL_ATTEMPTS:
        return None
    logger.info("sql retry budget exhausted after %d failed db_query calls", failures)
    return {"messages": [AIMessage(content=_GIVE_UP)], "jump_to": "end"}


_CAPPED = (
    "I've spent the steps I allow myself on one question without finishing it. Could you ask a narrower "
    "question, or one part of it at a time?"
)


def _this_turn(messages: list[BaseMessage]) -> list[BaseMessage]:
    """The messages since the user's most recent one."""
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], HumanMessage):
            return messages[i + 1:]
    return messages


def model_call_cap(limit: int):
    """End a turn that has made `limit` model calls: a runaway question stops here, not at recursion_limit."""

    @before_model(can_jump_to=["end"], name="ModelCallCap")
    def _cap(state, runtime):
        calls = sum(isinstance(m, AIMessage) for m in _this_turn(state["messages"]))
        if calls < limit:
            return None
        logger.info("model call cap reached after %d calls", calls)
        return {"messages": [AIMessage(content=_CAPPED)], "jump_to": "end"}

    return _cap


# compare_fit's own description allows a second call, for weak funders in full; four calls is the trace 5bfdbc85 loop.
MAX_COMPARE_FIT_CALLS = 3
COMPARE_FIT = "compare_fit"


def _fit_key(args: dict) -> tuple:
    def key(name: str):
        ids = args.get(name)
        return tuple(sorted(ids)) if isinstance(ids, list) else ids

    return args.get("org_id"), *(key(n) for n in ("funder_ids", "places", "themes", "populations"))


def compare_fit_refusal(messages: list[BaseMessage], call: dict) -> str | None:
    """Why this compare_fit call is refused: the same arguments again this turn, or one call too many."""
    seen: list[tuple] = []
    for message in _this_turn(messages):
        for tc in getattr(message, "tool_calls", None) or []:
            if tc["name"] != COMPARE_FIT:
                continue
            if tc["id"] == call.get("id"):
                if _fit_key(tc["args"]) in seen:
                    return ("compare_fit refused a repeat: it already ran with these arguments this turn. "
                            "Answer from that result; it has not changed.")
                if len(seen) >= MAX_COMPARE_FIT_CALLS:
                    return (f"compare_fit refused: {MAX_COMPARE_FIT_CALLS} calls is the most for one question. "
                            "Answer from the results you have.")
                return None
            seen.append(_fit_key(tc["args"]))
    return None


QUICK_SCAN = "quick_scan_funder"
QUICK_SCAN_ORG = "quick_scan_org"
WEB_TOOLS = {QUICK_SCAN, QUICK_SCAN_ORG}
NAME_ARG = {QUICK_SCAN: "funder_name", QUICK_SCAN_ORG: "org_name"}


def _letters(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.lower()))


def quick_scan_refusal(messages: list[BaseMessage], call: dict) -> str | None:
    """One web call of each kind per question; after page text, a scan sends only a name the user typed,
    so a page cannot steer the name to carry a row db_query read."""
    calls = [tc for m in _this_turn(messages) for tc in getattr(m, "tool_calls", None) or []]
    tool = call.get("name", QUICK_SCAN)
    before = calls[:next((i for i, tc in enumerate(calls) if tc["id"] == call.get("id")), len(calls))]
    same = [tc for tc in calls if tc["name"] == tool]
    if same and same[0]["id"] != call.get("id"):
        return f"{tool} refused: it runs once per question. Answer from the result you have."
    # The whole thread: page text from an earlier question is still in the model's context.
    read_the_web = (any(isinstance(m, ToolMessage) and m.name in WEB_TOOLS for m in messages)
                    or any(tc["name"] in WEB_TOOLS for tc in before)
                    or read_web_natively(messages))
    if tool in NAME_ARG and read_the_web:
        args = call.get("args") or next((tc["args"] for tc in calls if tc["id"] == call.get("id")), {})
        asked = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), None)
        name = _letters(str((args or {}).get(NAME_ARG[tool], "")))
        if not name or asked is None or name not in _letters(str(asked.content)):
            return f"{tool} refused: after a web result, a scan runs only on a name the user typed. Ask the user to name it."
    return None


# Anthropic's own search and fetch run inside the model call: their results are blocks of the AIMessage.
NATIVE_RESULTS = {"web_search_tool_result", "web_fetch_tool_result"}


def read_web_natively(messages: list[BaseMessage]) -> bool:
    return any(isinstance(m, AIMessage) and isinstance(m.content, list) and any(
        isinstance(b, dict) and b.get("type") in NATIVE_RESULTS for b in m.content) for m in messages)


REFUSALS = {COMPARE_FIT: compare_fit_refusal, QUICK_SCAN: quick_scan_refusal, QUICK_SCAN_ORG: quick_scan_refusal}


class CompareFitBudget(AgentMiddleware):
    """Refuses a repeated or surplus compare_fit, and a second quick scan, in code, where the rules only ask."""

    def _refusal(self, request) -> ToolMessage | None:
        call = request.tool_call
        check = REFUSALS.get(call.get("name"))
        if check is None:
            return None
        state = request.state
        messages = state["messages"] if isinstance(state, dict) else state.messages
        why = check(messages, call)
        return ToolMessage(content=why, tool_call_id=call.get("id") or "", name=call["name"], status="error") \
            if why else None

    def wrap_tool_call(self, request, handler):
        return self._refusal(request) or handler(request)

    async def awrap_tool_call(self, request, handler):
        return self._refusal(request) or await handler(request)


def answer_audit(model_spec: str):
    """Score each answer with a cheap second opinion; the verdict goes to Langfuse, never into the answer."""

    @after_agent(name="answer_audit")
    def _audit(state, runtime):
        last = state["messages"][-1] if state["messages"] else None
        if isinstance(last, AIMessage) and last.content in CANNED_STOPS:
            return  # a canned stop, not an answer: scoring it would mix runaway turns into answer quality
        verdict = audit_turn(state["messages"], model_spec)
        if verdict is None:
            return
        # Scored either way: a dashboard showing only the failures cannot tell
        # you whether the rate is improving.
        score_answer(
            "answer_audit",
            1.0 if verdict.verdict == "ok" else 0.0,
            comment=verdict.caveat,
            metadata={"check": verdict.check} if verdict.check else None,
        )
        # Not shown: most production caveats were wrong. Back in the answer only once it is shown to be right.
        if verdict.verdict == "warn":
            logger.info("answer audit flagged: %s", verdict.caveat)

    return _audit


# A long server-side search loop stops with pause_turn; Ask resumes it at most this many times per question.
WEB_RESUMES = 3
_WEB_STOPPED = ("I searched the web as far as one question allows and did not finish. Could you ask a narrower "
                "question, or one part of it at a time?")
_EMPTY = "I have no answer to give to that. Could you put the question another way?"
# Replies that are a stop, not an answer: the audit skips them and the improvement loop reads them as failures.
CANNED_STOPS = (_GIVE_UP, _CAPPED, _WEB_STOPPED, _EMPTY, THINKING_LOST)


def _without_web(message: SystemMessage | None) -> SystemMessage | None:
    if message is None:
        return None
    if isinstance(message.content, str):
        return SystemMessage(without_web(message.content))
    return SystemMessage([{**b, "text": without_web(b["text"])} if isinstance(b, dict) and b.get("type") == "text"
                          else b for b in message.content])


WEB_BLOCKS = {"server_tool_use", "web_search_tool_result", "web_fetch_tool_result"}
# Left out of an answered question, never moved: a dropped search block beside it moved it, a 400 on every later call.
DROPPED_BLOCKS = WEB_BLOCKS | {"thinking", "redacted_thinking"}


def _answered_without_web_blocks(messages: list[BaseMessage]) -> list[BaseMessage]:
    """Earlier questions' fetched pages, results and thinking: the edits clear ToolMessages only, so these would be resent."""
    last = next((i for i in range(len(messages) - 1, -1, -1) if isinstance(messages[i], HumanMessage)), 0)

    def kept_of(m: AIMessage) -> list:
        return [{k: v for k, v in b.items() if k != "citations"} if isinstance(b, dict) else b
                for b in m.content if not (isinstance(b, dict) and b.get("type") in DROPPED_BLOCKS)]

    answered = [i for i in range(last) if isinstance(messages[i], AIMessage)
                and (not isinstance(messages[i].content, list) or kept_of(messages[i]) or messages[i].tool_calls)]
    # The last assistant message left on the wire, if it called a tool, goes back whole: its tool_use needs its thinking.
    whole = answered[-1] if answered and messages[answered[-1]].tool_calls else -1
    out: list[BaseMessage] = []
    for i, m in enumerate(messages):
        if i >= last or i == whole or not isinstance(m, AIMessage) or not isinstance(m.content, list):
            out.append(m)
            continue
        kept = kept_of(m)
        if kept or m.tool_calls:
            out.append(m.model_copy(update={"content": kept}))
    return out


def _web_used(messages: list[BaseMessage]) -> Counter:
    return Counter(b.get("name") for m in _this_turn(messages) if isinstance(m, AIMessage) and isinstance(m.content, list)
                   for b in m.content if isinstance(b, dict) and b.get("type") == "server_tool_use")


class NativeWeb(AgentMiddleware):
    """Keeps the web tools to signed-in callers, spends each tool's max_uses once per question, and resumes a pause."""

    def _request(self, request):
        caller = agent_caller.get()
        request = request.override(messages=_answered_without_web_blocks(request.messages))
        if not (caller and caller[0] == "authenticated"):
            # A signed-out caller's question costs the same, and the prompt must not promise a search.
            return request.override(tools=[t for t in request.tools if not isinstance(t, dict)],
                                    system_message=_without_web(request.system_message))
        # max_uses binds one model call; what the question has used comes off it. The tools stay declared, as
        # the turn's history holds their blocks, so the floor is one. State, not the request: a summary resets neither.
        used = _web_used((getattr(request, "state", None) or {}).get("messages", request.messages))
        return request.override(tools=[
            {**t, "max_uses": max(t["max_uses"] - used[t["name"]], 1)} if isinstance(t, dict) and "max_uses" in t
            else t for t in request.tools])

    @staticmethod
    def _without_fetch(request):
        return request.override(tools=[t for t in request.tools
                                       if not (isinstance(t, dict) and t.get("name") == "web_fetch")])

    def wrap_model_call(self, request, handler):
        request = self._request(request)
        try:
            return handler(request)
        except ContextOverflowError:
            # A fetched PDF can come back whole, past the context: ask again with search alone, as the brief does.
            logger.warning("Ask's web_fetch overflowed the context; asking again without fetch")
            return handler(self._without_fetch(request))

    async def awrap_model_call(self, request, handler):
        request = self._request(request)
        try:
            return await handler(request)
        except ContextOverflowError:
            logger.warning("Ask's web_fetch overflowed the context; asking again without fetch")
            return await handler(self._without_fetch(request))

    @hook_config(can_jump_to=["model", "end"])
    def after_model(self, state, runtime):
        turn = _this_turn(state["messages"])
        last = turn[-1] if turn else None
        if not isinstance(last, AIMessage):
            return None
        stop = (last.response_metadata or {}).get("stop_reason")
        if stop != "pause_turn":
            # A refusal mid-search ends with no text. A closing call after a tool may add none, so only a turn
            # that said nothing at all is blank. The same id replaces it, so no later turn replays it.
            blank = not last.tool_calls and not any(isinstance(m, AIMessage) and m.text.strip() for m in turn)
            return {"messages": [AIMessage(_EMPTY, id=last.id)], "jump_to": "end"} if blank else None
        paused = sum(isinstance(m, AIMessage) and m.response_metadata.get("stop_reason") == "pause_turn" for m in turn)
        if paused <= WEB_RESUMES:
            return {"jump_to": "model"}
        return {"messages": [AIMessage(_WEB_STOPPED, id=last.id)], "jump_to": "end"}
