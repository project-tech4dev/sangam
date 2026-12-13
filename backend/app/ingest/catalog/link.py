"""make link-partners: link funder partner and grant lines to the Registry organisation the matcher resolves. No model."""

from __future__ import annotations

import argparse
import asyncio
import collections
from typing import Any

from app.core.config import get_settings
from app.db.checkpointer import make_pool
from app.ingest.catalog import undo
from app.ingest.catalog.matcher import (
    Match,
    csr1_key,
    csr1_key_sql,
    link_names,
    resolve_org,
    spelt_alike,
)
from app.ingest.catalog.promote_records import MERGEABLE

LINES = (
    f"SELECT id, partner_name, partner_canonical, {csr1_key_sql('partner_csr1')} AS csr1, partner_org_id "
    "FROM funder_activity WHERE (kind = 'partner' OR (kind = 'spend' AND (flow_type IS NULL OR flow_type = 'grant'))) "
    "AND (recipient_country IS NULL OR recipient_country = 'IN') AND duplicate_of IS NULL "
    "AND (partner_name IS NOT NULL OR partner_canonical IS NOT NULL OR partner_csr1 IS NOT NULL) "
)


async def resolve_partner(conn: Any, name: str | None, csr1: str | None) -> tuple[int | None, str]:
    """The org a partner line names and how, or None and why not: its CSR-1 when one org holds it, else the
    matcher on the name, never to an org whose CSR-1 differs from the line's."""
    key = csr1_key(csr1)
    if key:
        holders = await (await conn.execute(
            f"SELECT DISTINCT org_id FROM org_identifiers WHERE id_type = 'csr1' AND {csr1_key_sql('id_value')} = %s",
            (key,),
        )).fetchall()
        if len(holders) == 1:
            return holders[0]["org_id"], "identifier"
    match = await resolve_org(conn, name) if name and name.strip() else Match("none")
    if match.method not in MERGEABLE:
        return None, "proposed only" if match.method == "trigram" else "no match"
    if key and await (await conn.execute(
        f"SELECT 1 FROM org_identifiers WHERE org_id = %s AND id_type = 'csr1' AND {csr1_key_sql('id_value')} <> '' "
        f"AND NOT EXISTS (SELECT 1 FROM org_identifiers WHERE org_id = %s AND id_type = 'csr1' "
        f"AND {csr1_key_sql('id_value')} = %s) LIMIT 1",
        (match.entity_id, match.entity_id, key),
    )).fetchone():
        return None, "org's csr1 differs"
    return match.entity_id, match.method


async def partner_org(conn: Any, name: str, csr1: str | None) -> tuple[int, str] | None:
    """(id, orgs.name) of the organisation a partner line names, only on a match the matcher would merge."""
    org_id, _ = await resolve_partner(conn, name, csr1)
    if org_id is None:
        return None
    found = await (await conn.execute("SELECT name FROM orgs WHERE id = %s", (org_id,))).fetchone()
    return org_id, found["name"]


async def _resolve_line(conn: Any, name: str | None, canonical: str | None, csr1: str | None) -> tuple[int | None, str]:
    """A line's name, then its canonical name when that differs and the name did not resolve."""
    org_id, why = await resolve_partner(conn, name or canonical, csr1)
    if org_id is None and canonical and canonical != name:
        org_id, why = await resolve_partner(conn, canonical, csr1)
    return org_id, why


async def _lines(conn: Any, linked: bool) -> list[dict[str, Any]]:
    sql = LINES + ("AND partner_org_id IS NOT NULL" if linked else "AND partner_org_id IS NULL")
    return await (await conn.execute(sql)).fetchall()


async def _candidates(conn: Any, names: list[str], org_ids: list[int] | None) -> tuple[set[str], set[str]]:
    """Names an org holds in some spelling or the scorer links, and the CSR-1s orgs hold: the lines worth resolving."""
    where = "" if org_ids is None else "AND org_id = ANY(%(ids)s)"
    orgs = await (await conn.execute(
        "SELECT id, name, aliases FROM orgs" + ("" if org_ids is None else " WHERE id = ANY(%(ids)s)"),
        {"ids": org_ids})).fetchall()
    csr1s = await (await conn.execute(
        f"SELECT {csr1_key_sql('id_value')} AS v FROM org_identifiers WHERE id_type = 'csr1' {where}",
        {"ids": org_ids})).fetchall()
    held = {o["id"]: [o["name"], *(o["aliases"] or [])] for o in orgs}
    return spelt_alike(names, held) | set(await link_names(conn, held, names)), {r["v"] for r in csr1s if r["v"]}


async def link_lines(conn: Any, org_ids: list[int] | None = None, apply: bool = False) -> collections.Counter:
    """Counts by outcome. Scoped to org_ids, only links to those orgs count; the matcher still weighs every org."""
    lines = await _lines(conn, linked=False)
    names = sorted({n for r in lines for n in (r["partner_name"], r["partner_canonical"]) if n})
    scored, csr1s = await _candidates(conn, names, org_ids)
    groups: dict[tuple, list[int]] = collections.defaultdict(list)
    for r in lines:
        groups[(r["partner_name"], r["partner_canonical"], r["csr1"] or None)].append(r["id"])
    counts: collections.Counter = collections.Counter()
    ids, targets = [], []
    for (name, canonical, csr1), line_ids in groups.items():
        if not (csr1 in csr1s or name in scored or canonical in scored):
            if org_ids is None:
                counts["unlinked: not near any org"] += len(line_ids)
            continue
        org_id, why = await _resolve_line(conn, name, canonical, csr1)
        if org_ids is not None and org_id not in org_ids:
            continue
        counts[f"linked: {why}" if org_id else f"unlinked: {why}"] += len(line_ids)
        if org_id:
            ids += line_ids
            targets += [org_id] * len(line_ids)
    if apply and ids:
        await conn.execute(
            "UPDATE funder_activity a SET partner_org_id = v.org_id FROM unnest(%s::bigint[], %s::bigint[]) "
            "AS v(id, org_id) WHERE a.id = v.id AND a.partner_org_id IS NULL", (ids, targets))
    return counts


async def link_csr1(conn: Any, org_id: int, csr1: str) -> int:
    """Link the unlinked lines carrying this CSR-1 to org_id, which a person said it is; how many were linked."""
    key = csr1_key(csr1)
    if not key:
        return 0
    done = await conn.execute(
        f"UPDATE funder_activity SET partner_org_id = %s WHERE id IN (SELECT id FROM ({LINES}) l WHERE l.csr1 = %s) "
        "AND partner_org_id IS NULL", (org_id, key))
    return done.rowcount


async def recheck(conn: Any, org_ids: list[int] | None = None) -> list[tuple[dict[str, Any], int | None, str]]:
    """Existing links the matcher would not make: the line, the org it picks (or None), and why."""
    out = []
    for r in await _lines(conn, linked=True):
        if org_ids is not None and r["partner_org_id"] not in org_ids:
            continue
        got = await _resolve_line(conn, r["partner_name"], r["partner_canonical"], r["csr1"])
        if got[0] != r["partner_org_id"]:
            out.append((r, *got))
    return out


async def main(org: str | None, apply: bool, check: bool) -> None:
    pool = make_pool(get_settings().database_url, max_size=1)
    await pool.open()
    try:
        async with pool.connection() as conn, conn.transaction():
            org_ids = None
            if org:
                found = await (await conn.execute(
                    "SELECT id FROM orgs WHERE slug = %(v)s OR id::text = %(v)s", {"v": org})).fetchone()
                if not found:
                    raise SystemExit(f"no org {org}")
                org_ids = [found["id"]]
            promotion = await undo.start(conn, None, "link-partners", None) if apply else None
            counts = await link_lines(conn, org_ids, apply=apply)
            if promotion:
                await undo.finish(conn, promotion)
            for k, v in sorted(counts.items()):
                print(f"{v:>7}  {k}")
            print("applied" if apply else "dry run: nothing written (APPLY=1 writes)")
            if check:
                differ = await recheck(conn, org_ids)
                print(f"\n{len(differ)} existing links the matcher would not make:")
                for r, picks, why in differ:
                    print(f"  line {r['id']}: org {r['partner_org_id']} -> {picks or '-'} ({why}) {r['partner_name']!r}")
    finally:
        await pool.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--org", help="one org's slug or id; every org when omitted")
    parser.add_argument("--apply", action="store_true", help="write the links; a dry run without it")
    parser.add_argument("--recheck", action="store_true", help="also list existing links the matcher would not make")
    args = parser.parse_args()
    asyncio.run(main(args.org, args.apply, args.recheck))
