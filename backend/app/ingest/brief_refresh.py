"""Rebuild published briefs from their own facts, with no new research: `make brief-refresh`. Dry run unless APPLY=1."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from collections.abc import Callable
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.core.config import get_settings
from app.ingest.brief import entity_markdown, facts, publish_markdown, summary_ids
from app.ingest.brief_summary import PROMPT, SUMMARY_TOKENS, executive_summary, needs_call
from app.integrations import storage

logger = logging.getLogger(__name__)


AT_ONCE = 8  # briefs refreshed side by side; each is a storage read, a model call and a publish


async def refresh(by_slug: dict[str, list[dict[str, Any]]], apply: bool,
                  say: Callable[[str], None] = lambda line: print(line, flush=True)) -> dict[str, int]:
    """Counts of what a refresh changes; with apply, publishes each brief whose text changed."""
    counts = dict.fromkeys(("briefs", "changed", "calls", "input_tokens", "published", "unreadable", "failed"), 0)
    gate, done = asyncio.Semaphore(AT_ONCE), 0

    async def one(slug: str, history: list[dict[str, Any]]) -> None:
        nonlocal done
        async with gate:
            outcome = await refresh_one(slug, history, apply, counts)
        done += 1
        say(f"[{done}/{len(by_slug)}] {slug}: {outcome}")

    await asyncio.gather(*(one(slug, history) for slug, history in by_slug.items()))
    return counts


async def refresh_one(slug: str, history: list[dict[str, Any]], apply: bool, counts: dict[str, int]) -> str:
    """Refresh one brief, add it to counts, and say what happened to it."""
    counts["briefs"] += 1
    try:
        prior = await storage.read(storage.SOURCE_ARCHIVE, storage.brief_key(slug))
    except Exception:  # noqa: BLE001 - an unreadable brief is left as it was, never overwritten
        counts["unreadable"] += 1
        return "unreadable, left alone"
    text = prior.decode("utf-8") if prior else None
    ordered, findings, _, _ = facts(history, text)
    sheet, ids = summary_ids(ordered, findings)
    call = needs_call(sheet, ids, text)
    if call:
        counts["calls"] += 1
        counts["input_tokens"] += (len(PROMPT) + sum(len(x.text) + 8 for x in sheet)) // 4
    if not apply and call:
        counts["changed"] += 1
        return "would change"
    try:
        markdown = entity_markdown(history, text, summary=await executive_summary(sheet, ids, text))
        if markdown == text:
            return "unchanged"
        counts["changed"] += 1
        if not apply:
            return "would change"
        if await publish_markdown(slug, markdown):
            counts["published"] += 1
            return "published"
        return "changed, not published"
    except Exception:  # one failed brief is counted; the rest still refresh
        logger.warning("brief refresh failed for %s", slug, exc_info=True)
        counts["failed"] += 1
        return "failed"


async def main() -> int:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 1
    slug, apply = os.environ.get("SLUG", ""), os.environ.get("APPLY") == "1"
    async with await psycopg.AsyncConnection.connect(url, row_factory=dict_row) as conn:
        rows = await (await conn.execute(
            "SELECT * FROM entity_research " + ("WHERE slug = %s " if slug else "")
            + "ORDER BY slug, researched_on, researched_at", (slug,) if slug else ()
        )).fetchall()
    by_slug: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_slug.setdefault(r["slug"], []).append(dict(r))
    c = await refresh(by_slug, apply)
    model = get_settings().brief_summary_model or "off"
    done = "changed" if apply else "would change"
    print(f"{c['briefs']} brief(s): {c['changed']} {done}, {c['unreadable']} unreadable and left alone, "
          f"{c['failed']} failed.")
    print(f"{c['calls']} model call(s) on {model}: about {c['input_tokens']:,} input and at most "
          f"{c['calls'] * SUMMARY_TOKENS:,} output tokens.")
    print(f"Published {c['published']}." if apply else "Dry run: nothing published. APPLY=1 publishes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
