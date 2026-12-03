"""make foreign-load: IATI projects into funders and funder_activity, the IRS 990-PF list into us_foundations.

Two passes, so a person decides every close name before anything is written:

    python -m app.ingest.bulk.load --iati <dir> --irs <dir> --matches matches.csv           # writes the list
    python -m app.ingest.bulk.load --iati <dir> --irs <dir> --matches matches.csv --apply   # reads it back

The first pass resolves each IATI publisher against Sangam's funders and writes matches.csv. `use_funder_id` is
filled for an ID, exact name or alias match and is "new" when nothing matched; a close name leaves it blank for a
person to fill with a funder ID or "new". The second pass refuses while any is blank, then writes in one
transaction. Safe to re-run: lines upsert on the table's key, so their IDs (and Ask's citations) stay; an IATI line
no longer in the files is deleted; us_foundations is refilled whole. A line whose key a researched line already
holds is left to the researched one.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.db.checkpointer import make_pool
from app.ingest.bulk.foreign import (
    PUBLISHER_SOURCE_NAME,
    SOURCE_KEY,
    SOURCE_NAME,
    Line,
    Publisher,
    read_iati,
    read_irs,
)
from app.ingest.catalog.matcher import resolve_funder
from app.ingest.catalog.writer import free_slug, slugify

MATCH_COLUMNS = ("iati_org_id", "iati_name", "funder_type", "projects", "match", "funder_id", "funder_name",
                 "candidates", "use_funder_id")

KEY = "funder_id, kind, fiscal_year, program_id, csr_sector_id, state_location_id, location_id, designation, " \
      "project_name, partner_name"
UPSERT = f"""
INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, partner_name, amount, amount_original,
  currency, is_ongoing, as_of, notes, source_key, source_name, source_url, fetched_at, external_ref, flow_type,
  amount_basis, india_share, recipient_country)
VALUES (%s, 'spend', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'IN')
ON CONFLICT ({KEY}) DO UPDATE SET
  amount = EXCLUDED.amount, amount_original = EXCLUDED.amount_original, currency = EXCLUDED.currency,
  is_ongoing = EXCLUDED.is_ongoing, as_of = EXCLUDED.as_of, notes = EXCLUDED.notes,
  source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at, external_ref = EXCLUDED.external_ref,
  flow_type = EXCLUDED.flow_type, amount_basis = EXCLUDED.amount_basis, india_share = EXCLUDED.india_share,
  recipient_country = EXCLUDED.recipient_country
WHERE funder_activity.source_key = '{SOURCE_KEY}'
RETURNING id
"""

# A project re-pulled under a new title or year keeps its IATI ID but not its key: its old line goes first, since
# either unique index would refuse the new one.
REKEYED = f"""
DELETE FROM funder_activity WHERE source_key = '{SOURCE_KEY}' AND external_ref = %s
   AND NOT (funder_id = %s AND fiscal_year = %s AND project_name IS NOT DISTINCT FROM %s
            AND partner_name IS NOT DISTINCT FROM %s)
"""

FOUNDATION_COLUMNS = ("ein", "name", "latest_tax_period", "tax_periods", "latest_object_id", "latest_xml_batch_id",
                      "source_url", "fetched_at")


async def resolve(pool: Any, publishers: dict[str, Publisher], lines: list[Line]) -> list[dict[str, Any]]:
    """One row per publisher: what Sangam's funder matcher found for it, and the decision to review."""
    projects: dict[str, int] = {}
    for ln in lines:
        projects[ln.publisher] = projects.get(ln.publisher, 0) + 1
    out = []
    async with pool.connection() as conn:
        for p in sorted(publishers.values(), key=lambda p: -projects[p.key]):
            ids = {"iati_org_id": p.iati_org_id} if p.iati_org_id else None
            m = await resolve_funder(conn, p.name, external_ids=ids)
            name = None
            if m.entity_id is not None:
                row = await (await conn.execute("SELECT name FROM funders WHERE id = %s", (m.entity_id,))).fetchone()
                name = row["name"]
            out.append({
                "iati_org_id": p.iati_org_id or "", "iati_name": p.name, "funder_type": p.funder_type,
                "projects": projects[p.key], "match": m.method, "funder_id": m.entity_id or "",
                "funder_name": name or "",
                "candidates": " | ".join(f"{c['id']}: {c['name']} ({c['score']})" for c in m.candidates),
                "use_funder_id": m.entity_id if m.entity_id is not None else ("" if m.candidates else "new"),
            })
    return out


def write_matches(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MATCH_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def read_matches(path: Path, publishers: dict[str, Publisher]) -> dict[str, int | None]:
    """Publisher key → the funder ID a person chose, or None for a new funder. Refuses a blank or unknown row."""
    by_name = {(p.iati_org_id or "", p.name): p.key for p in publishers.values()}
    decided: dict[str, int | None] = {}
    problems = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = by_name.get((row["iati_org_id"], row["iati_name"]))
            use = (row["use_funder_id"] or "").strip().lower()
            if key is None:
                problems.append(f"{row['iati_name']!r} is not a publisher in these files")
            elif use == "new":
                decided[key] = None
            elif use.isdigit():
                decided[key] = int(use)
            else:
                problems.append(f"{row['iati_name']!r}: use_funder_id is {use!r}; give a funder ID or 'new'")
    problems += [f"{p.name!r} is missing from {path.name}" for p in publishers.values() if p.key not in decided]
    if problems:
        raise SystemExit("matches file not ready:\n  " + "\n  ".join(problems))
    return decided


async def _funder(conn: Any, p: Publisher, chosen: int | None, refs: Sequence[str] = ()) -> tuple[int, str]:
    """The funder for a publisher: the chosen one, with its IATI ID added, or a new placeholder."""
    if p.iati_org_id:
        holder = await (await conn.execute(
            "SELECT id FROM funders WHERE external_ids->>'iati_org_id' = %s", (p.iati_org_id,))).fetchone()
        if holder and chosen is not None and holder["id"] != chosen:
            raise SystemExit(f"{p.name!r}: IATI ID {p.iati_org_id} is held by funder {holder['id']}, not {chosen}")
        if holder and chosen is None:
            chosen = holder["id"]  # a re-run: the funder this load created last time
    elif chosen is None and refs:
        earlier = await (await conn.execute(
            "SELECT DISTINCT f.id FROM funder_activity a JOIN funders f ON f.id = a.funder_id "
            "WHERE a.source_key = %s AND a.external_ref = ANY(%s) AND lower(f.name) = lower(%s) "
            "AND NOT f.external_ids ? 'iati_org_id' ORDER BY f.id LIMIT 1", (SOURCE_KEY, refs, p.name))).fetchone()
        if earlier:
            chosen = earlier["id"]  # a re-run: the same-name funder holding its lines, not one a person picked
    if chosen is not None:
        await conn.execute(
            "UPDATE funders SET funder_type = coalesce(funder_type, %s), "
            "external_ids = CASE WHEN %s::text IS NULL OR external_ids ? 'iati_org_id' THEN external_ids "
            "ELSE external_ids || jsonb_build_object('iati_org_id', %s::text) END WHERE id = %s",
            (p.funder_type, p.iati_org_id, p.iati_org_id, chosen),
        )
        return chosen, "matched"
    slug = await free_slug(conn, slugify(p.name))
    row = await (await conn.execute(
        "INSERT INTO funders (slug, name, funder_type, india_csr, money_origin, external_ids, registry_status, "
        "source_url, source_name, fetched_at) "
        "VALUES (%s, %s, %s, false, 'unknown', %s::jsonb, 'placeholder', %s, %s, %s) RETURNING id",
        (slug, p.name, p.funder_type, json.dumps({"iati_org_id": p.iati_org_id} if p.iati_org_id else {}),
         p.source_url, PUBLISHER_SOURCE_NAME, p.fetched_at),
    )).fetchone()
    return row["id"], "added"


async def apply(pool: Any, publishers: dict[str, Publisher], lines: list[Line], decided: dict[str, int | None],
                foundations: list[Any]) -> dict[str, int]:
    counts = {"funders added": 0, "funders matched": 0, "lines written": 0, "lines a researched line holds": 0,
              "old IATI lines deleted": 0, "us_foundations": 0}
    async with pool.connection() as conn, conn.transaction():
        funder_ids = {}
        refs: dict[str, list[str]] = {}
        for ln in lines:
            refs.setdefault(ln.publisher, []).append(ln.iati_id)
        for p in publishers.values():
            funder_ids[p.key], what = await _funder(conn, p, decided[p.key], refs.get(p.key, []))
            counts[f"funders {what}"] += 1
        kept: list[int] = []
        async with conn.cursor() as cur:
            await cur.executemany(REKEYED, [
                (ln.iati_id, funder_ids[ln.publisher], ln.fiscal_year, ln.project_name, ln.partner_name)
                for ln in lines])
            await cur.executemany(UPSERT, [
                (funder_ids[ln.publisher], ln.fiscal_year, ln.project_name, ln.partner_name, ln.amount,
                 ln.amount_original, ln.currency, ln.is_ongoing, ln.as_of, ln.notes, SOURCE_KEY, SOURCE_NAME,
                 ln.source_url, ln.fetched_at, ln.iati_id, ln.flow_type, ln.amount_basis, ln.india_share)
                for ln in lines
            ], returning=True)
            while True:
                if (r := await cur.fetchone()) is not None:
                    kept.append(r["id"])
                if not cur.nextset():
                    break
        counts["lines written"] = len(kept)
        counts["lines a researched line holds"] = len(lines) - len(kept)
        gone = await conn.execute(
            "DELETE FROM funder_activity WHERE source_key = %s AND NOT (id = ANY(%s))", (SOURCE_KEY, kept))
        counts["old IATI lines deleted"] = gone.rowcount
        await conn.execute("TRUNCATE us_foundations")
        async with conn.cursor().copy(f"COPY us_foundations ({', '.join(FOUNDATION_COLUMNS)}) FROM STDIN") as copy:
            for fd in foundations:
                await copy.write_row(tuple(getattr(fd, c) for c in FOUNDATION_COLUMNS))
        counts["us_foundations"] = len(foundations)
    return counts


async def main(iati: Path, irs: Path, matches: Path, write: bool) -> int:
    publishers, lines, skipped = read_iati(iati)
    print(f"IATI: {len(lines)} lines from {len(publishers)} funders; left out:")
    for why, n in skipped.most_common():
        print(f"  {n:>6}  {why}")
    pool = make_pool(get_settings().database_url, max_size=2)
    await pool.open()
    try:
        if not write:
            rows = await resolve(pool, publishers, lines)
            write_matches(matches, rows)
            undecided = sum(1 for r in rows if r["use_funder_id"] == "")
            print(f"wrote {matches}: {sum(r['use_funder_id'] == 'new' for r in rows)} new, "
                  f"{sum(isinstance(r['use_funder_id'], int) for r in rows)} matched, {undecided} close names to "
                  "decide. Fill use_funder_id, then run again with --apply.")
            return 0
        decided = read_matches(matches, publishers)
        foundations = read_irs(irs)
        counts = await apply(pool, publishers, lines, decided, foundations)
    finally:
        await pool.close()
    for what, n in counts.items():
        print(f"  {n:>7}  {what}")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--iati", type=Path, required=True, help="folder of activity_*.csv with their .meta.json")
    p.add_argument("--irs", type=Path, required=True, help="folder of the IRS index_<year>.csv files")
    p.add_argument("--matches", type=Path, required=True, help="the funder match list: written, then read")
    p.add_argument("--apply", action="store_true", help="write to the database (default: write the match list)")
    a = p.parse_args()
    raise SystemExit(asyncio.run(main(a.iati, a.irs, a.matches, a.apply)))
