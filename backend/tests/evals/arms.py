"""The analyst eval's arms: one question, one answer, and the evidence the answer may rest on."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from app.core.config import Settings
from tests.evals.harness import CASE_TIMEOUT_SECONDS, run_agent

ARMS = ("ask-v1", "web")
WEB_MODEL = "claude-opus-5-5"
# Ask's Opus runs at the model's default effort, which is medium on Opus 5.5.
WEB_EFFORT = "medium"
WEB_SEARCHES = 5
# The server stops a long search loop with pause_turn; three resumes bound one question.
WEB_RESUMES = 3
FALLBACK_BETA = "server-side-fallback-2026-07-01"

WEB_SYSTEM = (
    "You are a fundraising research assistant for Indian non-profits. Answer the question with web search. "
    "Name a funder only with evidence, and give each fact's source. Never say or imply that a funder will fund "
    "an organisation. Say what you could not find."
)


@dataclass
class Evidence:
    source: str
    text: str
    title: str = ""


@dataclass
class ArmRun:
    answer: str
    evidence: list[Evidence] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)


CODE_RESULTS = ("code_execution_tool_result", "bash_code_execution_tool_result")


def web_result(content: list[Any]) -> tuple[str, list[Evidence], int]:
    """The answer, what it cited, what its filtering code printed and every page it saw."""
    answer, cited, seen, printed, searches = [], {}, {}, [], 0
    for block in content:
        kind = getattr(block, "type", "")
        if kind in CODE_RESULTS:
            # Dynamic filtering searches inside code: its stdout is the readable text the model worked from.
            stdout = getattr(block.content, "stdout", "") or ""
            if stdout.strip():
                printed.append(Evidence(f"filtered-search:{len(printed) + 1}", stdout))
        elif kind == "text":
            answer.append(block.text)
            for c in getattr(block, "citations", None) or []:
                if getattr(c, "type", "") == "web_search_result_location":
                    # Search pages come back encrypted; the cited text is the only readable part.
                    previous = cited.get(c.url)
                    text = f"{previous.text}\n{c.cited_text}" if previous else c.cited_text
                    cited[c.url] = Evidence(c.url, text, c.title or "")
        elif kind == "server_tool_use" and getattr(block, "name", "") == "web_search":
            # Dynamic filtering also runs code server-side; only searches are billed per use.
            searches += 1
        elif kind == "web_search_tool_result" and isinstance(block.content, list):
            for r in block.content:
                seen.setdefault(r.url, Evidence(r.url, "", r.title or ""))
    pages = list(cited.values()) + printed + [e for url, e in seen.items() if url not in cited]
    return "".join(answer).strip(), pages, searches


async def run_web(question: str, client: Any = None) -> ArmRun:
    from anthropic import AsyncAnthropic

    client = client or AsyncAnthropic()
    started = time.monotonic()
    messages: list[dict[str, Any]] = [{"role": "user", "content": question}]
    blocks: list[Any] = []
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "model_calls": 0}
    for _ in range(WEB_RESUMES + 1):
        response = await client.beta.messages.create(
            model=WEB_MODEL,
            max_tokens=16000,
            system=WEB_SYSTEM,
            messages=messages,
            tools=[{"type": "web_search_20260209", "name": "web_search", "max_uses": WEB_SEARCHES}],
            output_config={"effort": WEB_EFFORT},
            betas=[FALLBACK_BETA],
            fallbacks="default",
            timeout=CASE_TIMEOUT_SECONDS,
        )
        blocks += response.content
        usage["model_calls"] += 1
        usage["input_tokens"] += response.usage.input_tokens
        usage["output_tokens"] += response.usage.output_tokens
        usage["cache_read_tokens"] += response.usage.cache_read_input_tokens or 0
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})
    answer, evidence, searches = web_result(blocks)
    kinds = Counter(getattr(b, "type", "") for b in blocks)
    citations = sum(len(getattr(b, "citations", None) or []) for b in blocks if getattr(b, "type", "") == "text")
    stats = {**usage, "searches": searches, "stop_reason": response.stop_reason,
             "blocks": dict(kinds), "citations": citations, "seconds": round(time.monotonic() - started, 1)}
    return ArmRun(answer, evidence, stats)


async def run_ask(question: str, settings: Settings, timeout: float = CASE_TIMEOUT_SECONDS) -> ArmRun:
    started = time.monotonic()
    run = await run_agent(question, settings, timeout=timeout)
    evidence = [Evidence(f"tool:{name}", text) for name, text in run.tool_results]
    stats = {**run.stats.as_dict(), "models": sorted(run.models), "seconds": round(time.monotonic() - started, 1)}
    return ArmRun(run.answer, evidence, stats)
