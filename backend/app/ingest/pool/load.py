"""make pool-load: upsert a pool export into its table (funder_pool by default). Safe to run twice."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.db.checkpointer import make_pool
from app.ingest.pool.spec import FUNDER, PoolSpec


def upsert(spec: PoolSpec = FUNDER) -> str:
    """A newer export refreshes only spec.refresh, what ranks and describes a row; ingest state and links stay the
    worker's."""
    return f"""
INSERT INTO {spec.table} ({", ".join(spec.columns)})
VALUES ({", ".join("%s::jsonb" if c == "signals" else "%s" for c in spec.columns)})
ON CONFLICT ({spec.key}) DO UPDATE SET
  {spec.refresh}, updated_at = now()
RETURNING (xmax = 0) AS inserted
"""


COUNTS = "SELECT category, ingest_status, count(*) AS n FROM {table} GROUP BY 1, 2 ORDER BY 1, 2"


def _blank(value: str | None) -> str | None:
    return None if value is None or value.strip() == "" else value.strip()


def row_values(row: dict[str, str], spec: PoolSpec = FUNDER) -> tuple[Any, ...]:
    """One CSV row as upsert parameters: blanks are NULL, signals is JSON text and an empty one is {}."""
    if missing := [c for c in spec.columns if c not in row]:
        raise ValueError(f"the file has no column {', '.join(missing)}")
    values = {c: _blank(row[c]) for c in spec.columns}
    values["signals"] = json.dumps(json.loads(values["signals"]) if values["signals"] else {})
    values["ingest_status"] = values["ingest_status"] or "pending"
    if values["rank_in_category"] is not None:
        values["rank_in_category"] = int(values["rank_in_category"])
    return tuple(values[c] for c in spec.columns)


def read_rows(path: Path, spec: PoolSpec = FUNDER) -> list[tuple[Any, ...]]:
    with path.open(newline="", encoding="utf-8") as f:
        return [row_values(r, spec) for r in csv.DictReader(f)]


async def load(pool: Any, rows: list[tuple[Any, ...]],
               spec: PoolSpec = FUNDER) -> tuple[int, int, list[dict[str, Any]]]:
    """(inserted, updated, counts by category and status) after upserting every row in one transaction."""
    async with pool.connection() as conn, conn.transaction():
        async with conn.cursor() as cur:
            await cur.executemany(upsert(spec), rows, returning=True)
            inserted = 0
            while True:
                if (r := await cur.fetchone()) and r["inserted"]:
                    inserted += 1
                if not cur.nextset():
                    break
        counts = await (await conn.execute(COUNTS.format(table=spec.table))).fetchall()
    return inserted, len(rows) - inserted, counts


async def main(path: Path, spec: PoolSpec = FUNDER) -> int:
    rows = read_rows(path, spec)
    pool = make_pool(get_settings().database_url, max_size=2)
    await pool.open()
    try:
        inserted, updated, counts = await load(pool, rows, spec)
    finally:
        await pool.close()
    print(f"read {len(rows)} rows: {inserted} inserted, {updated} updated")
    for c in counts:
        print(f"  {c['category']:<24} {c['ingest_status']:<13} {c['n']:>7}")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path, help="funder_pool_load.csv from the funder-pool export")
    raise SystemExit(asyncio.run(main(p.parse_args().file)))
