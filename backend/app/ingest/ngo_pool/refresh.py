"""make ngo-refresh: top up the NGOs Sangam holds whose saved research a scanned page blocked, now that OCR reads them,
and save each onto its NGO. A dry run lists them; --apply runs them."""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from typing import Any

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db import pool as db_pool
from app.db.checkpointer import make_pool
from app.ingest.catalog.save import research_rows, save_to_catalog, saved_since_research
from app.ingest.ngo_pool.spec import NGO
from app.ingest.pool.job import WORKER
from app.ingest.pool.worker import MAX_JOBS, Scout
from app.ingest.research.contract import loaded_from_mca, no_longer_asked, rescannable
from app.ingest.research.saved import gap_line
from app.integrations.tracing import configure_langfuse, flush_traces

# The newest row per slug, then only those saved onto an NGO: an older row's gaps never decide what is due.
LATEST = """
SELECT * FROM (
  SELECT DISTINCT ON (slug) slug, coalesce(canonical_name, entity_name) AS name, resolved_org_id, gaps
  FROM entity_research
  WHERE entity_kind = 'org' AND (%(slugs)s::text[] IS NULL OR slug = ANY(%(slugs)s))
  ORDER BY slug, researched_on DESC, researched_at DESC
) newest WHERE resolved_org_id IS NOT NULL
"""


def due(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each NGO with the gaps a scanned page blocked, those without any left out."""
    out = []
    for row in rows:
        gaps = [g for g in row["gaps"] or [] if rescannable(g) and not loaded_from_mca(g)
                and not no_longer_asked("org", g)]
        if gaps:
            out.append({**row, "reopened": gaps})
    return out


def ask(row: dict[str, Any]) -> str:
    """What a staff member would type into Scout: a top-up naming the fields a scanned page blocked."""
    fields = "; ".join(dict.fromkeys(gap_line(g).split(" (")[0] for g in row["reopened"]))
    return (f"Top up the saved research for the NGO {row['name']} ({row['slug']}), which Sangam already holds as "
            f"[org:{row['resolved_org_id']}]. Its earlier research could not read these because a page was scanned; "
            f"scanned pages are now transcribed, so pass them to check_changes as asked: {fields}. Read its annual "
            "reports and audited accounts for them. No staff files are chosen for this run: do not call "
            "read_source_rows, and a staff file is never a gap. Research this one organisation only and report back.")


async def refresh_one(row: dict[str, Any], research: Any) -> str:
    """Researches one NGO as a top-up, then saves the research onto it, as a person's Save in Review would: autosave
    holds an NGO Sangam already has, so without this the new figures would wait for Review."""
    summaries = await research({NGO.key: f"refresh-{row['slug']}", "attempts": 0, **row})
    if not any(s.get("slug") == row["slug"] and s.get("saved") is not False for s in summaries):
        return "nothing new saved by the researcher"
    rows = await research_rows(db_pool.get_pool(), row["slug"], WORKER)
    if rows and rows[0].get("saved_at") and saved_since_research(rows[0]):
        return "saved"  # autosave already saved this research
    try:
        await save_to_catalog(row["slug"], WORKER)
    except Exception as exc:  # noqa: BLE001 - the research is saved either way; Review can save it
        return f"researched, not saved ({type(exc).__name__}: {exc})"
    return "saved"


async def run(apply: bool, limit: int | None, slugs: list[str] | None, jobs: int) -> Counter:
    configure_logging()
    settings = get_settings()
    configure_langfuse(settings)
    pool = make_pool(settings.database_url)
    await pool.open()
    db_pool.pool = pool  # Scout's tools and the save read it through get_pool()
    tally: Counter = Counter()
    try:
        async with pool.connection() as conn:
            rows = due([dict(r) for r in await (await conn.execute(LATEST, {"slugs": slugs})).fetchall()])
        rows = rows[:limit] if limit else rows
        for row in rows:
            print(f"{row['slug']} [org:{row['resolved_org_id']}]: {len(row['reopened'])} gaps")
            for g in row["reopened"]:
                print(f"    {gap_line(g)[:160]}")
        tally["due"] = len(rows)
        if not apply:
            return tally
        scout = Scout(settings, NGO, ask)  # its ask builds each NGO's top-up request
        gate = asyncio.Semaphore(jobs)

        async def one(row: dict[str, Any]) -> None:
            async with gate:
                try:
                    outcome = await refresh_one(row, scout.research)
                except Exception as exc:  # noqa: BLE001 - one NGO's failure never stops the rest
                    outcome = f"failed ({type(exc).__name__}: {exc})"
                finally:
                    flush_traces()
                print(f"{row['slug']}: {outcome}"[:300])
                tally["saved" if outcome == "saved" else "not saved"] += 1

        await asyncio.gather(*(one(row) for row in rows))
    finally:
        db_pool.pool = None
        await pool.close()
    return tally


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="research and save; without it, only list")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--slugs", default="", help="comma-separated research slugs; default every NGO due")
    parser.add_argument("--jobs", type=int, default=MAX_JOBS)
    args = parser.parse_args()
    slugs = [s.strip() for s in args.slugs.split(",") if s.strip()] or None
    tally = asyncio.run(run(args.apply, args.limit, slugs, args.jobs))
    print(dict(tally))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
