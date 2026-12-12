"""Save again the pool funders held as too thin, now that MCA spend lines lift the auto-save floor.
Run once after the deploy: `python -m app.ingest.pool.resave --dry-run`, then without it."""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from typing import Any

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db import pool as db_pool
from app.db.checkpointer import make_pool
from app.ingest.catalog import save as catalog_save
from app.ingest.catalog.autosave import autosave
from app.ingest.catalog.matcher import resolve_funder
from app.ingest.pool.job import WORKER, fills_stub

THIN = """
SELECT id, name, cin, signals, research_slug FROM funder_pool
WHERE ingest_status = 'not_saved' AND research_slug IS NOT NULL AND last_error LIKE '%complete (%'
ORDER BY id
"""

HELD = "UPDATE funder_pool SET last_error = %s, updated_at = now() WHERE id = %s AND ingest_status = 'not_saved'"


async def stub_of(conn: Any, row: dict[str, Any]) -> int | None:
    """The placeholder a row was loaded to fill, found as the worker finds it, so its research saves onto it."""
    if not (row["signals"] or {}).get("research_existing"):
        return None
    website, ein = (row["signals"] or {}).get("website"), (row["signals"] or {}).get("ein")
    match = await resolve_funder(conn, row["name"], cin=row["cin"], website=website,
                                 external_ids={"ein": ein} if ein else None)
    return match.entity_id if match.resolved and await fills_stub(conn, row, match.entity_id) else None


async def resave(pool: Any, dry_run: bool) -> Counter:
    """Each thin row's research goes through autosave again; a row that saves is marked done by the save itself."""
    async with pool.connection() as conn:
        rows = await (await conn.execute(THIN)).fetchall()
    tally: Counter = Counter(found=len(rows))
    if dry_run:
        return tally
    for row in rows:
        try:
            async with pool.connection() as conn:
                stub = await stub_of(conn, row)
            outcome = await autosave(row["research_slug"], WORKER, stub=stub, filed_lifts_floor=True)
            if outcome and outcome.outcome == "held":  # the pool screen shows the new reason, not the thin one
                async with pool.connection() as conn:
                    await conn.execute(HELD, (f"held for Review: {outcome.reason}"[:1000], row["id"]))
        except Exception as exc:  # noqa: BLE001 - one bad row never stops the rest
            print(f"  {row['id']}: failed: {type(exc).__name__}")
            tally["failed"] += 1
            continue
        tally[outcome.outcome if outcome else "skipped"] += 1
    await asyncio.gather(*catalog_save.PENDING, return_exceptions=True)  # the filed lines' theming, before the pool closes
    return tally


async def main(dry_run: bool) -> int:
    configure_logging()
    settings = get_settings()
    if not dry_run and not settings.scout_auto_save:
        print("SCOUT_AUTO_SAVE is off on this host: nothing would save.")
        return 1
    pool = make_pool(settings.database_url, max_size=2)
    await pool.open()
    db_pool.pool = pool  # autosave reads it through get_pool()
    try:
        tally = await resave(pool, dry_run)
    finally:
        db_pool.pool = None
        await pool.close()
    print(" · ".join(f"{k} {v}" for k, v in tally.items()))
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true", help="count the thin rows and save nothing")
    raise SystemExit(asyncio.run(main(p.parse_args().dry_run)))
