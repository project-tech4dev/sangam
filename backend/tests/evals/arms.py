"""The analyst eval's arms: one question, one answer, and the evidence the answer may rest on."""

from __future__ import annotations

import asyncio
import re
import tempfile
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.ask import agent as ask_agent
from app.core.config import Settings
from app.core.security import DEV_USER, CurrentUser
from app.ingest.reading.fetch import document_text, download, fetch_page
from app.repositories import quick_scan
from tests.evals.harness import CASE_TIMEOUT_SECONDS, run_agent

ARMS = ("ask-v2", "ask-v2-quick", "ask-web", "web")
# ask-v2 has neither scans nor web, ask-v2-quick adds the quick scans, and ask-web is Ask as it ships.
# No arm may remember, since a one-question run cannot click Save.
SCANS = {"quick_scan_funder", "quick_scan_org"}
_LIVE = [t for t in ask_agent.TOOLS if t.name != "remember"]
TOOLS = {"ask-v2": [t for t in _LIVE if t.name not in SCANS], "ask-v2-quick": _LIVE, "ask-web": _LIVE}
SETTINGS = {"ask-v2": {"ask_web": "off"}, "ask-v2-quick": {"ask_web": "off"}, "ask-web": {"ask_web": "native"}}
# Anthropic's server tools come from NativeWeb, not TOOLS, so a case's must_call would never see them.
NATIVE_WEB = ("web_fetch", "web_search")


def offered(arm: str, settings: Settings) -> list[str]:
    """Every tool the arm could call, so must_call holds a run only to tools it had."""
    web = arm in SETTINGS and settings.model_copy(update=SETTINGS[arm]).ask_web_enabled
    return sorted([t.name for t in TOOLS.get(arm, [])] + list(NATIVE_WEB if web else ()))


WEB_MODEL = "claude-opus-5-5"
# Ask's Opus runs at the model's default effort, which is medium on Opus 5.5.
WEB_EFFORT = "medium"
WEB_SEARCHES = 5
# The server stops a long search loop with pause_turn; three resumes bound one question.
WEB_RESUMES = 3
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Search results come back encrypted, so the pages an answer names are read again to check its claims.
READ_PAGES = 15
READ_AT_ONCE = 5
MIN_TITLE = 15
URL = re.compile(r"https?://[^\s)\]>\"'*]+")

WEB_SYSTEM = (
    "You are a fundraising research assistant for Indian non-profits. Answer the question with web search. "
    "Name a funder only with evidence, and give each fact's source. Never say or imply that a funder will fund "
    "an organisation. Say what you could not find."
)


@contextmanager
def scans_unsaved() -> Iterator[None]:
    """The eval's pool is read-only, so a scan keeps its brief nowhere: every run searches afresh and no run reuses
    another's, which also keeps base and branch from sharing one."""

    async def none(*_: Any, **__: Any) -> None:
        return None

    async def zero(*_: Any, **__: Any) -> int:
        return 0

    async def claimed(*_: Any, **__: Any) -> int:
        return -1

    stubs = {"recent_brief": none, "claim": claimed, "finish": none, "keep_brief": none, "scans_today": zero}
    saved = {name: getattr(quick_scan, name) for name in stubs}
    for name, stub in stubs.items():
        setattr(quick_scan, name, stub)
    try:
        yield
    finally:
        for name, real in saved.items():
            setattr(quick_scan, name, real)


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
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cache_creation_tokens": 0,
             "model_calls": 0}
    models: set[str] = set()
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
        read, wrote = response.usage.cache_read_input_tokens or 0, response.usage.cache_creation_input_tokens or 0
        # Anthropic's input_tokens leaves the cache out; LangChain's, which Ask reports, includes it.
        usage["input_tokens"] += response.usage.input_tokens + read + wrote
        usage["output_tokens"] += response.usage.output_tokens
        usage["cache_read_tokens"] += read
        usage["cache_creation_tokens"] += wrote
        models.add(response.model)
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})
    answer, evidence, searches = web_result(blocks)
    # The answer's time only: reading the pages back is the eval's work, not the arm's.
    seconds = round(time.monotonic() - started, 1)
    evidence, read = await read_named(answer, evidence)
    kinds = Counter(getattr(b, "type", "") for b in blocks)
    citations = sum(len(getattr(b, "citations", None) or []) for b in blocks if getattr(b, "type", "") == "text")
    stats = {**usage, "searches": searches, "stop_reason": response.stop_reason,
             "blocks": dict(kinds), "citations": citations, "pages_read": read, "models": sorted(models),
             "seconds": seconds}
    return ArmRun(answer, evidence, stats)


def named_pages(answer: str, pages: list[Evidence]) -> list[Evidence]:
    """The unread pages the answer points at, by full URL first, then title, then site, at most READ_PAGES."""
    said = answer.lower()
    known = {e.source for e in pages}
    pages = pages + [Evidence(u.rstrip(".,;:"), "") for u in URL.findall(answer) if u.rstrip(".,;:") not in known]

    def rank(e: Evidence) -> int | None:
        bare = e.source.lower().split("://", 1)[-1].removeprefix("www.").rstrip("/")
        if bare in said:
            return 0
        # A short title ("Home", "About Us") would match any answer.
        if len(e.title) >= MIN_TITLE and e.title.lower()[:40] in said:
            return 1
        host = re.escape(bare.split("/", 1)[0])
        return 2 if re.search(rf"(?<![\w.-]){host}(?![\w-]|\.\w)", said) else None

    ranked = [(r, i, e) for i, e in enumerate(pages) if not e.text and (r := rank(e)) is not None]
    return [e for _, _, e in sorted(ranked, key=lambda x: x[:2])][:READ_PAGES]


async def read_page(url: str) -> str:
    """A page's text through Import's fetcher, with its access checks; a PDF's text when it serves one."""
    if not url.lower().split("?")[0].endswith(".pdf"):
        got = await fetch_page(url)
        if got.document != "PDF":
            return got.text
    with tempfile.TemporaryDirectory() as folder:
        saved = await download(url, "page.pdf", Path(folder))
        return await asyncio.to_thread(document_text, saved.path) if saved.path else ""


async def read_named(answer: str, evidence: list[Evidence]) -> tuple[list[Evidence], int]:
    """The evidence with the named pages' text filled in, pages with text first, and how many were read."""
    wanted = named_pages(answer, evidence)
    gate = asyncio.Semaphore(READ_AT_ONCE)

    async def one(e: Evidence) -> str:
        async with gate:
            try:
                return await read_page(e.source)
            except Exception:  # noqa: BLE001 - an unreadable page stays a placeholder
                return ""

    texts = dict(zip([e.source for e in wanted], await asyncio.gather(*(one(e) for e in wanted)), strict=True))
    known = {e.source for e in evidence}
    merged = [Evidence(e.source, e.text or texts.get(e.source, ""), e.title) for e in evidence]
    merged += [Evidence(u, texts[u]) for u in texts if u not in known and texts[u]]
    return [e for e in merged if e.text] + [e for e in merged if not e.text], sum(1 for v in texts.values() if v)


def native_web(messages: list[Any]) -> tuple[list[Evidence], Counter, list[str]]:
    """What Ask's own searches and fetches returned, how many of each it ran, and the URLs it opened."""
    fetched, cited, seen, uses, opened = {}, {}, {}, Counter(), set()
    for m in messages:
        if not isinstance(m.content, list) or getattr(m, "type", "") != "ai":
            continue
        for b in m.content:
            kind = b.get("type") if isinstance(b, dict) else ""
            if kind == "server_tool_use":
                uses[b.get("name", "")] += 1
            elif kind == "web_search_tool_result" and isinstance(b.get("content"), list):
                for r in b["content"]:
                    seen.setdefault(r.get("url", ""), Evidence(r.get("url", ""), "", r.get("title") or ""))
            elif kind == "web_fetch_tool_result":
                got = b.get("content") or {}
                opened.add(got.get("url") or "")
                source = (got.get("content") or {}).get("source") or {}
                if source.get("type") == "text" and got.get("url"):
                    fetched[got["url"]] = Evidence(got["url"], source.get("data", ""))
            elif kind == "text":
                for c in b.get("citations") or []:
                    if c.get("type") in ("web_search_result_location", "char_location") and c.get("url"):
                        previous = cited.get(c["url"])
                        text = f"{previous.text}\n{c.get('cited_text', '')}" if previous else c.get("cited_text", "")
                        cited[c["url"]] = Evidence(c["url"], text, c.get("title") or "")
    pages = list(fetched.values()) + [e for u, e in cited.items() if u not in fetched]
    pages += [e for u, e in seen.items() if u and u not in fetched and u not in cited]
    return pages, uses, sorted(opened - {""})


def sequence(messages: list[Any]) -> list[dict[str, str]]:
    """Every tool Ask called, its own and Anthropic's, in order, with each query's SQL: what ran before a search."""
    calls = []
    for m in messages:
        if getattr(m, "type", "") != "ai":
            continue
        blocks = m.content if isinstance(m.content, list) else []
        used = [b for b in blocks if isinstance(b, dict) and b.get("type") in ("tool_use", "server_tool_use")]
        if not used:
            used = [{"name": c["name"], "input": c.get("args") or {}} for c in getattr(m, "tool_calls", [])]
        for b in used:
            call = {"tool": b.get("name", "")}
            if sql := (b.get("input") or {}).get("sql"):
                call["sql"] = sql
            calls.append(call)
    return calls


async def run_ask(
    question: str, settings: Settings, timeout: float = CASE_TIMEOUT_SECONDS, user: CurrentUser = DEV_USER,
    tools: list | None = None,
) -> ArmRun:
    started = time.monotonic()
    run = await run_agent(question, settings, timeout=timeout, user=user, tools=tools)
    evidence = [Evidence(f"tool:{name}", text) for name, text in run.tool_results]
    seconds = round(time.monotonic() - started, 1)
    pages, uses, fetched = native_web(run.messages)
    web_pages = sorted({e.source for e in pages if e.source})
    read = 0
    if pages:
        # As the web arm: pages the answer names but Ask never fetched are read again for the claim checker.
        pages, read = await read_named(run.answer, pages)
    stats = {**run.stats.as_dict(), "models": sorted(run.models), "seconds": seconds,
             "searches": uses["web_search"], "fetches": uses["web_fetch"], "pages_read": read,
             "fetched": fetched, "web_pages": web_pages, "sql": run.agent_sql, "sequence": sequence(run.messages)}
    evidence += pages
    return ArmRun(run.answer, evidence, stats)
