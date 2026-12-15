"""make bench-match: Funder Match's old and new queries on one database, per role and per org, read-only.
Exits 1 if any rows differ, 2 if they match but a load is over BUDGET_S."""

from __future__ import annotations

import argparse
import asyncio
import json
import time
import uuid
from collections import Counter

import psycopg
from psycopg.rows import dict_row

from app.core.config import get_settings
from app.core.security import CurrentUser, _db_identity
from app.db.pool import set_caller
from app.matching.match import match
from app.matching.rules import Location, Places
from app.matching.service import rows
from app.repositories import matching
from app.repositories.matching import INDIA_GRANTS, NOT_STATED, RANK, WHERE, counted_line

# The per-line queries the set-based ones replaced, verbatim: the oracle for the parity test and this bench.
ONE_SOURCE = f"""NOT EXISTS (
          SELECT 1 FROM funder_activity i WHERE i.funder_id = funder_activity.funder_id
             AND i.fiscal_year = funder_activity.fiscal_year AND i.kind = 'spend'
             AND i.amount IS NOT NULL AND {INDIA_GRANTS}
             AND {RANK.format('i.')} < {RANK.format('funder_activity.')})"""
OLD = {
    "TAGS": f"""
        SELECT ft.funder_id, t.id AS tag_id, t.slug, t.label, t.kind
        FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id
        WHERE ft.role <> 'stated' AND {WHERE.format(col='ft.funder_id')}
        UNION
        SELECT a.funder_id, t.id, t.slug, t.label, t.kind
        FROM funder_activity a, LATERAL (VALUES (a.domain_tag_id), (a.theme_tag_id), (a.csr_sector_id)) AS c(tag_id)
        JOIN tags t ON t.id = c.tag_id
        WHERE (a.recipient_country IS NULL OR a.recipient_country = 'IN') AND (a.flow_type IS NULL OR a.flow_type = 'grant')
          AND {counted_line('a')} AND {NOT_STATED.format(tag='t.id')}
          AND {WHERE.format(col='a.funder_id')}""",
    "BREADTH": f"""
        SELECT funder_id, count(DISTINCT tag_id) AS n FROM (
            SELECT ft.funder_id, ft.tag_id FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id
            WHERE t.kind = 'sub_theme' AND ft.role <> 'stated' AND {WHERE.format(col='ft.funder_id')}
            UNION
            SELECT a.funder_id, a.theme_tag_id FROM funder_activity a JOIN tags t ON t.id = a.theme_tag_id
            WHERE t.kind = 'sub_theme' AND (a.recipient_country IS NULL OR a.recipient_country = 'IN')
              AND (a.flow_type IS NULL OR a.flow_type = 'grant') AND {counted_line('a')}
              AND {NOT_STATED.format(tag='t.id')} AND {WHERE.format(col='a.funder_id')}
        ) x GROUP BY funder_id""",
    "SPEND": f"""
        SELECT funder_id, amount, theme_tag_id, csr_sector_id, location_id, state_location_id FROM funder_activity
        WHERE kind = 'spend' AND amount > 0 AND {INDIA_GRANTS} AND {ONE_SOURCE}
          AND {WHERE.format(col='funder_id')}""",
}
TIMEOUT_MS = 120_000  # well past compare_fit's 5 s, so the old queries are measured rather than stopped
RUNS = 5
BUDGET_S = 2.5


async def _reader(conn, who: str):
    await conn.execute("SET TRANSACTION READ ONLY")
    await conn.execute(f"SET LOCAL statement_timeout = {TIMEOUT_MS}")
    if who == "owner":
        return
    if who == "staff":
        row = await (await conn.execute("SELECT auth_user_id FROM users WHERE is_staff AND auth_user_id IS NOT NULL "
                                        "LIMIT 1")).fetchone()
        if row is None:
            raise SystemExit("no staff user with a Supabase login to read as")
        auth = row["auth_user_id"]
    else:  # signed in, no organisation, not staff
        auth = uuid.uuid4()
    await set_caller(conn, *_db_identity(CurrentUser(id=uuid.uuid4(), is_staff=who == "staff", auth_user_id=auth,
                                                     email="bench@sangam.invalid")))


async def _timed(conn, sql: str, ids) -> tuple[Counter, float]:
    start = time.perf_counter()
    got = await (await conn.execute(sql, {"ids": ids})).fetchall()
    return Counter(tuple(r.values()) for r in got), time.perf_counter() - start


async def parity(dsn: str) -> tuple[bool, bool]:
    """(every query returns the old rows, every load is under BUDGET_S)."""
    ok, fast = True, True
    async with await psycopg.AsyncConnection.connect(dsn, row_factory=dict_row) as conn:
        for who in ("owner", "staff", "no-role"):
            async with conn.transaction(force_rollback=True):
                await _reader(conn, who)
                one = (await (await conn.execute("SELECT funder_id FROM funder_activity WHERE kind = 'spend' "
                                                 "GROUP BY 1 ORDER BY count(*) DESC LIMIT 1")).fetchone())
                for name, old_sql in OLD.items():
                    # New first, so a warm cache favours the old query, not the new.
                    new, new_s = await _timed(conn, getattr(matching, name), None)
                    old, old_s = await _timed(conn, old_sql, None)
                    same = old == new
                    ok &= same
                    print(f"{who:8} {name:8} rows {sum(old.values()):>7} -> {sum(new.values()):>7}  "
                          f"{'same' if same else f'DIFFER -{sum((old - new).values())} +{sum((new - old).values())}'}"
                          f"  {old_s:6.2f}s -> {new_s:6.2f}s")
                tax = await matching._taxonomy(conn)
                for label, ids in (("all", None), ("one pair", [one["funder_id"]] if one else [])):
                    times = []
                    for _ in range(RUNS):
                        start = time.perf_counter()
                        await matching._funders(conn, ids, tax)
                        times.append(time.perf_counter() - start)
                    worst = max(times)
                    fast &= worst < BUDGET_S
                    print(f"{who:8} _funders {label:8} worst of {RUNS}: {worst:.2f}s "
                          f"{'ok' if worst < BUDGET_S else f'OVER {BUDGET_S}s'}")
    return ok, fast


async def _funders(conn, tax, sql: dict[str, str]) -> list:
    """_funders over every funder with the given queries in place of the module's."""
    kept = {name: getattr(matching, name) for name in sql}
    for name, text in sql.items():
        setattr(matching, name, text)
    try:
        return await matching._funders(conn, None, tax)
    finally:
        for name, text in kept.items():
            setattr(matching, name, text)


async def match_diff(dsn: str) -> bool:
    """Every org's rows from the old queries and the new, as make match would save them."""
    differ, failed = [], []
    conn = await psycopg.AsyncConnection.connect(dsn, row_factory=dict_row)
    async with conn, conn.transaction(force_rollback=True):
        await _reader(conn, "owner")
        tax = await matching._taxonomy(conn)
        old_f, new_f = await _funders(conn, tax, OLD), await _funders(conn, tax, {})
        places = Places([Location(**r) for r in
                         await matching._rows(conn, "SELECT id, kind, name, parent_id FROM locations")])
        orgs = await (await conn.execute("SELECT id, slug FROM orgs ORDER BY id")).fetchall()
        for o in orgs:
            try:
                async with conn.transaction():  # a savepoint: one org's SQL error leaves the rest readable
                    org = await matching._org(conn, o["id"], tax)
                old, new = ({r["funder_id"]: json.dumps(r, sort_keys=True, default=str)
                             for r in rows([match(org, f, places) for f in fs], fs)} for fs in (old_f, new_f))
            except Exception as exc:  # noqa: BLE001 - one org failing must not hide the rest
                failed.append(o["slug"])
                print(f"{o['slug']}: FAILED {type(exc).__name__}: {exc}")
                continue
            if old == new:
                print(f"{o['slug']}: {len(new)} funders, same")
                continue
            differ.append(o["slug"])
            fid = min(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
            print(f"{o['slug']}: DIFFER on funder {fid}\n  old {old.get(fid)}\n  new {new.get(fid)}")
    print(f"{len(orgs) - len(differ) - len(failed)} of {len(orgs)} orgs match the old queries exactly"
          + (f"; differ: {', '.join(differ)}" if differ else "") + (f"; failed: {', '.join(failed)}" if failed else ""))
    return not differ and not failed


async def main(skip_orgs: bool) -> None:
    dsn = get_settings().database_url
    same, fast = await parity(dsn)
    if not skip_orgs:
        same &= await match_diff(dsn)
    raise SystemExit(1 if not same else 0 if fast else 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-orgs", action="store_true", help="queries and timings only, no per-org match diff")
    asyncio.run(main(parser.parse_args().skip_orgs))
