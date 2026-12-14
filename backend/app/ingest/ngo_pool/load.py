"""make ngo-pool-load: upsert the NGO package's priorities 1-4 into ngo_pool. Safe to run twice."""

from __future__ import annotations

import argparse
import asyncio
import collections
import csv
import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.db.checkpointer import make_pool
from app.ingest.catalog.matcher import csr1_key, name_key
from app.ingest.ngo_pool.spec import NGO
from app.ingest.pool.load import load, row_values

# The package's priority, by its leading digit; 5 (check first) and 6 (out) are not researched.
CATEGORIES = {"1": "ngo_p1", "2": "ngo_p2", "3": "ngo_p3", "4": "ngo_p4"}
TEXT = ("source", "pasted_mentions", "kind_check", "notes", "partner_lines", "partner_lines_linked",
        "funders_naming_n", "partner_amount_inr_cr", "address", "first_year", "last_year")


def pool_id(name: str, csr1: str) -> str:
    """A row's key: its CSR-1 when it has one, else its name's comparison key."""
    return f"csr1:{csr1_key(csr1)}" if csr1_key(csr1) else f"name:{name_key(name)}"


def _split(value: str | None, sep: str) -> list[str]:
    return [v.strip() for v in (value or "").split(sep) if v.strip()]


def pool_rows(rows: list[dict[str, str]], version: str) -> tuple[list[dict[str, str]], collections.Counter]:
    """Package rows as ngo_pool rows, ranked by file order within each category, and what was left out.
    A key seen before is the same NGO spelt again: it folds into the first row as another spelling."""
    kept: dict[str, dict[str, Any]] = {}
    left, ranks = collections.Counter(), collections.Counter()
    for r in rows:
        category = CATEGORIES.get((r.get("priority") or "").strip()[:1])
        if not category:
            left[(r.get("priority") or "blank").strip()] += 1
            continue
        key = pool_id(r.get("name") or "", r.get("csr1") or "")
        if key == "name:":  # every nameless row would share this key and fold into the first
            left["no name or CSR-1"] += 1
            continue
        if first := kept.get(key):
            spellings = first["signals"].setdefault("spellings", [])
            spellings += [s for s in [r["name"], *_split(r.get("spellings"), "|")] if s not in spellings]
            left["folded into an earlier row"] += 1
            continue
        ranks[category] += 1
        signals: dict[str, Any] = {k: v.strip() for k in TEXT if (v := r.get(k) or "").strip()}
        if funders := _split(r.get("funders_naming"), ";"):
            signals["funders"] = funders
        if spellings := _split(r.get("spellings"), "|"):
            signals["spellings"] = spellings
        kept[key] = {"pool_ngo_id": key, "category": category, "name": r["name"], "csr1": r.get("csr1") or "",
                     "state": r.get("state") or "", "rank_in_category": str(ranks[category]), "ingest_status": "",
                     "export_version": version, "signals": signals}
    return [{**r, "signals": json.dumps(r["signals"])} for r in kept.values()], left


async def main(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as f:
        rows, left = pool_rows(list(csv.DictReader(f)), path.stem)
    pool = make_pool(get_settings().database_url, max_size=2)
    await pool.open()
    try:
        inserted, updated, counts = await load(pool, [row_values(r, NGO) for r in rows], NGO)
    finally:
        await pool.close()
    print(f"read {len(rows)} rows: {inserted} inserted, {updated} updated")
    for priority, n in sorted(left.items()):
        print(f"  not loaded: {priority:<24} {n:>7}")
    for c in counts:
        print(f"  {c['category']:<24} {c['ingest_status']:<13} {c['n']:>7}")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path, help="the NGO package's pool CSV")
    raise SystemExit(asyncio.run(main(p.parse_args().file)))
