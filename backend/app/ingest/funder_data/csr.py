"""make csr-funder-data: held funders' MCA filings from mca_csr_lines, activity themes, filed-sector themes, re-run Match.
STEPS=load first reads the MCA CSR workbook into mca_csr_lines; only a new workbook needs it.
STEPS=retag rewrites every funder's inferred tags from its lines, with no model; themes already does it for those it asks about.

Dry run unless --apply."""

from __future__ import annotations

import argparse
import asyncio
import csv
import logging
from datetime import UTC, datetime

from app.core.config import get_settings
from app.db.checkpointer import make_pool
from app.ingest.funder_data import mca, mca_load, sectors, themes
from app.matching import run as match

STEPS = ("load", "mca", "themes", "retag", "sectors", "match")
DEFAULT = ("mca", "themes", "sectors", "match")  # load and retag run only when asked


def _report(name: str, result: dict, out: str | None) -> None:
    print(f"\n== {name}")
    for k, v in result.items():
        if not isinstance(v, list):
            print(f"  {k}: {v}")
    if out and "held" in result:
        with open(f"{out}/mca_held.csv", "w", newline="") as f:
            csv.writer(f).writerows([("funder_id", "fy", "field", "sangam", "mca", "why"), *result["held"]])
        with open(f"{out}/mca_skipped.csv", "w", newline="") as f:
            csv.writer(f).writerows([("why", "funder_id", "companies"), *result["skipped"]])
        with open(f"{out}/mca_fuzzy.csv", "w", newline="") as f:
            csv.writer(f).writerows([("funder_id", "company", "score"), *result["fuzzy"]])


async def main(steps: list[str], funder: int | None, org: str | None, apply: bool, out: str | None,
               year: str | None = None, file: str | None = None, reask: bool = False) -> None:
    today = datetime.now(UTC).date().isoformat()
    pool = make_pool(get_settings().database_url, max_size=themes.PARALLEL + 1)
    await pool.open()
    try:
        if "load" in steps:
            _report("load", await mca_load.load(pool, year=year, path=file, apply=apply), out)
        if "mca" in steps:
            _report("mca", await mca.run(pool, funder=funder, apply=apply, today=today), out)
        if "themes" in steps:
            _report("themes", await themes.run(pool, funder=funder, apply=apply, today=today, reask=reask), out)
        if "retag" in steps:
            _report("retag", await themes.retag_all(pool, funder=funder, apply=apply), out)
        if "sectors" in steps:
            _report("sectors", await sectors.run(pool, funder=funder, apply=apply, out=out), out)
    finally:
        await pool.close()
    if "match" in steps:
        if apply:
            await match.main(org)
        else:
            print("\n== match: skipped in a dry run")
    if not apply:
        print("\nDry run: nothing was written. Add APPLY=1 to write.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--steps", default=",".join(DEFAULT), help="comma-separated, from: " + ", ".join(STEPS))
    p.add_argument("--funder", type=int, help="limit the mca, themes and sectors steps to this funder; match still re-runs per --org")
    p.add_argument("--org", help="match only this org's slug or id")
    p.add_argument("--apply", action="store_true", help="write; without it nothing is saved and no match runs")
    p.add_argument("--year", help="load only this year, as FY2024-25")
    p.add_argument("--file", help="load this workbook instead of the one in staff storage")
    p.add_argument("--out", help="a folder for the MCA held and skipped figures and the funders without a theme or place, as CSV")
    p.add_argument("--reask", action="store_true", help="themes: ask again, once, the lines marked no fit that have no domain or only the filed clause's")
    a = p.parse_args()
    chosen = [s.strip() for s in a.steps.split(",") if s.strip()]
    if bad := set(chosen) - set(STEPS):
        p.error(f"unknown step(s): {', '.join(sorted(bad))}")
    asyncio.run(main(chosen, a.funder, a.org, a.apply, a.out, a.year, a.file, a.reask))
