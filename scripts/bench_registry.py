"""make bench-registry: the Registry's old and new queries on one database, per role and filter, read-only.
Exits 1 if any page, total or dropdown differs, 2 if they match but a first page is over BUDGET_MS."""

from __future__ import annotations

import asyncio
import json
import statistics
import time
import uuid

import psycopg
from psycopg.rows import dict_row

from app.core.config import get_settings
from app.core.security import CurrentUser, _db_identity
from app.db.pool import set_caller
from app.repositories import registry as r
from app.repositories.public_sql import entity_sdgs, entity_tag_domains
from app.repositories.registry import NORTH_EAST, Filters

BUDGET_MS = 1500
RUNS = 3


def _any(sql: str, table: str) -> str:
    return sql.replace("%(ids)s", f"ARRAY(SELECT id FROM {table})")


# The query the restructure replaced, verbatim: the oracle for this bench and tests/test_registry_parity.py.
OLD_INDEX = f"""
places AS MATERIALIZED (
  SELECT 'org' AS kind, p.id, p.role, p.district, p.state FROM ({_any(r._ORG_PLACES, "orgs")}) p
  UNION ALL
  SELECT 'funder', p.id, p.role, p.district, p.state FROM ({_any(r._FUNDER_PLACES, "funders")}) p
),
worked AS (
  SELECT kind, id, state, count(DISTINCT district) AS n
  FROM (SELECT *, bool_or(role IS DISTINCT FROM 'registered') OVER (PARTITION BY kind, id) AS any_worked
        FROM places) p
  WHERE state <> '' AND (role IS DISTINCT FROM 'registered' OR NOT any_worked)
  GROUP BY 1, 2, 3
),
st AS (SELECT kind, id, array_agg(state ORDER BY n DESC, state COLLATE "C") AS states FROM worked GROUP BY 1, 2),
ds AS (
  SELECT kind, id, array_agg(DISTINCT (district COLLATE "C") ORDER BY (district COLLATE "C")) AS districts
  FROM places WHERE district <> '' GROUP BY 1, 2
),
tg AS (
  SELECT kind, id, array_agg(domain) FILTER (WHERE tkind IN ('theme', 'sub_theme')) AS domains,
         array_agg(label) FILTER (WHERE tkind = 'population') AS populations
  FROM (SELECT 'org' AS kind, t.id, t.kind AS tkind, t.label, t.domain
        FROM ({_any(entity_tag_domains("org_id", "org_tags"), "orgs")}) t
        UNION ALL
        SELECT 'funder', t.id, t.kind, t.label, t.domain
        FROM ({_any(entity_tag_domains("funder_id", "funder_tags"), "funders")}) t) x
  GROUP BY 1, 2
),
sd AS (
  SELECT kind, id, array_agg(code) AS sdgs
  FROM (SELECT 'org' AS kind, s.id, s.code FROM ({_any(entity_sdgs("org_id", "org_tags"), "orgs")}) s
        UNION ALL
        SELECT 'funder', s.id, s.code FROM ({_any(entity_sdgs("funder_id", "funder_tags"), "funders")}) s) x
  GROUP BY 1, 2
),
names AS (
  SELECT 'org' AS kind, p.id, p.names AS progs, NULL AS partners
  FROM ({_any(r._PROGRAMS.format(owner="org_id"), "orgs")}) p
  UNION ALL SELECT 'funder', p.id, p.names, NULL FROM ({_any(r._PROGRAMS.format(owner="funder_id"), "funders")}) p
  UNION ALL SELECT 'org', p.id, NULL, p.names FROM ({_any(r._ORG_FUNDERS, "orgs")}) p
  UNION ALL SELECT 'funder', p.id, NULL, p.names FROM ({_any(r._FUNDER_PARTNERS, "funders")}) p
),
nm AS (SELECT kind, id, max(progs) AS progs, max(partners) AS partners FROM names GROUP BY 1, 2),
ent AS (
  SELECT 'org' AS kind, o.id, o.slug, o.name, o.aliases, dl.name AS district, sl.name AS state,
         NULL::text AS funder_type, NULL::text AS intake_mode, false AS open_call
  FROM orgs o
  LEFT JOIN locations dl ON dl.id = o.registered_location_id
  LEFT JOIN locations sl ON sl.id = dl.parent_id
  UNION ALL
  SELECT 'funder', f.id, f.slug, f.name, f.aliases, NULL, NULL, f.funder_type::text, f.intake_mode::text,
         f.id IN (SELECT oc.id FROM ({_any(r._OPEN_CALLS, "funders")}) oc)
  FROM funders f
),
idx AS MATERIALIZED (
  SELECT e.*, coalesce(st.states, '{{}}') AS states, coalesce(tg.domains, '{{}}') AS domains,
         coalesce(tg.populations, '{{}}') AS populations, coalesce(sd.sdgs, '{{}}') AS sdgs,
         lower(array_to_string(array_remove(
           ARRAY[e.name] || coalesce(e.aliases, '{{}}') || coalesce(ds.districts, '{{}}')
           || coalesce(st.states, '{{}}') || ARRAY[nm.progs, nm.partners], ''), ' ')) AS search
  FROM ent e
  LEFT JOIN st USING (kind, id) LEFT JOIN ds USING (kind, id) LEFT JOIN tg USING (kind, id)
  LEFT JOIN sd USING (kind, id) LEFT JOIN nm USING (kind, id)
)"""

OLD_FACETS = """
SELECT 'kind' AS facet, kind AS value, count(*) AS n FROM idx GROUP BY 2
UNION ALL SELECT 'theme', v, count(DISTINCT (kind, id)) FROM idx, unnest(domains) v WHERE v <> '' GROUP BY 2
UNION ALL SELECT 'population', v, count(DISTINCT (kind, id)) FROM idx, unnest(populations) v WHERE v <> '' GROUP BY 2
UNION ALL SELECT 'sdg', v, count(DISTINCT (kind, id)) FROM idx, unnest(sdgs) v WHERE v <> '' GROUP BY 2
UNION ALL SELECT 'where', v, count(DISTINCT (kind, id)) FROM idx, unnest(states) v WHERE v <> '' GROUP BY 2
UNION ALL SELECT 'ftype', funder_type, count(*) FROM idx WHERE kind = 'funder' AND funder_type <> '' GROUP BY 2
UNION ALL SELECT 'approach', 'open', count(*) FROM idx WHERE open_call HAVING count(*) > 0
UNION ALL SELECT 'approach', 'invites', count(*) FROM idx WHERE intake_mode = 'invitation_only' HAVING count(*) > 0
"""


def old_where(f: Filters, reg_ids: list[int] | None) -> tuple[str, dict]:
    """The old filters, as a WHERE clause over idx."""
    conds = ["true"]
    q = f.q.strip().lower()
    params = {"kind": f.kind, "theme": f.theme, "population": f.population, "sdg": f.sdg, "where": f.where,
              "ftype": f.ftype, "q": q, "ne": list(NORTH_EAST)}
    if f.kind != "all":
        conds.append("kind = %(kind)s")
    if f.theme != "all":
        conds.append("%(theme)s = ANY(domains)")
    if f.population != "all":
        conds.append("%(population)s = ANY(populations)")
    if f.sdg != "all":
        conds.append("%(sdg)s = ANY(sdgs)")
    if f.where == "ne":
        conds.append("states && %(ne)s::text[]")
    elif f.where == "out":
        conds.append("EXISTS (SELECT 1 FROM unnest(states) s WHERE s <> ALL(%(ne)s::text[]))")
    elif f.where != "any":
        conds.append("%(where)s = ANY(states)")
    if reg_ids is not None:
        conds.append("id = ANY(%(reg_ids)s::bigint[])")
        params["reg_ids"] = reg_ids
    if f.kind == "funder":
        if f.ftype != "all":
            conds.append("funder_type = %(ftype)s")
        if f.approach == "open":
            conds.append("open_call")
        elif f.approach == "invites":
            conds.append("intake_mode = 'invitation_only'")
    if q:
        conds.append("strpos(search, %(q)s) > 0")
    return " AND ".join(conds), params


def old_sql(f: Filters, reg_ids: list[int] | None) -> tuple[str, dict]:
    where, params = old_where(f, reg_ids)
    return f"""
WITH {OLD_INDEX.lstrip()},
kept AS (SELECT * FROM idx WHERE {where}),
page AS (
  SELECT kind, id, slug, name, aliases, district, state, funder_type, intake_mode,
         kind <> 'org' AS k1, lower(name) COLLATE "C" AS k2
  FROM kept ORDER BY k1, k2, id LIMIT %(limit)s OFFSET %(offset)s
),
facets AS (SELECT * FROM ({OLD_FACETS}) f WHERE %(with_facets)s)
SELECT (SELECT count(*) FROM kept) AS total,
       (SELECT coalesce(json_agg(page ORDER BY k1, k2, id), '[]') FROM page) AS page,
       (SELECT coalesce(json_agg(facets), '[]') FROM facets) AS facets""", params


def answer(row: dict) -> tuple:
    """What a page shows: the total, the entities in order, and every dropdown count."""
    return (row["total"], [(p["kind"], p["id"]) for p in row["page"]],
            sorted((x["facet"], str(x["value"]), x["n"]) for x in row["facets"]))


async def as_caller(conn, who: str, staff_auth: uuid.UUID | None) -> None:
    """Read only, as the owner, a signed-out visitor or a staff member."""
    await conn.execute("SET TRANSACTION READ ONLY")
    if who == "anon":
        await set_caller(conn, "anon", json.dumps({"role": "anon"}))
    elif who == "staff":
        await set_caller(conn, *_db_identity(CurrentUser(id=uuid.uuid4(), is_staff=True, auth_user_id=staff_auth,
                                                         email="bench@sangam.invalid")))


def scenarios(top: dict[str, str]) -> list[tuple[str, Filters, int]]:
    """Every filter on a first page, the common ones on a later page too, where the dropdowns are skipped."""
    theme, pop, sdg, ftype = (top.get(k, "none") for k in ("theme", "population", "sdg", "ftype"))
    return [("default", Filters(), 0), ("default p2", Filters(), 30), ("csos", Filters(kind="org"), 0),
            ("funders", Filters(kind="funder"), 0), ("theme", Filters(theme=theme), 0),
            ("theme p2", Filters(theme=theme), 30), ("population", Filters(population=pop), 0),
            ("sdg", Filters(sdg=sdg), 0), ("state", Filters(where=top.get("where", "Assam")), 0),
            ("north-east p2", Filters(where="ne"), 30), ("outside north-east", Filters(where="out"), 0),
            ("csos with fcra", Filters(kind="org", reg="fcra"), 0), ("funder type", Filters(kind="funder", ftype=ftype), 0),
            ("open calls", Filters(kind="funder", approach="open"), 0),
            ("invitation only", Filters(kind="funder", approach="invites"), 0),
            ("theme in the north-east", Filters(theme=theme, where="ne"), 0),
            ("theme, population and sdg", Filters(theme=theme, population=pop, sdg=sdg), 0),
            ("theme outside, searched", Filters(theme=theme, where="out", q="india"), 0),
            ("search", Filters(q="education"), 0), ("search p2", Filters(q="education"), 30)]


async def _run(conn, who: str, staff_auth, sql: str, params: dict) -> tuple[tuple, float]:
    """One execution, timed on the client, so the bench reads production once per measurement."""
    async with conn.transaction(force_rollback=True):
        await as_caller(conn, who, staff_auth)
        start = time.perf_counter()
        row = await (await conn.execute(sql, params)).fetchone()
        return answer(row), (time.perf_counter() - start) * 1000


async def main() -> None:
    same, fast = True, True
    async with await psycopg.AsyncConnection.connect(get_settings().database_url, row_factory=dict_row) as conn:
        # The most common value of each dropdown, so no filter is tried on an empty list.
        sql, params = old_sql(Filters(), None)
        everything, _ = await _run(conn, "owner", None, sql, {**params, "limit": 1, "offset": 0, "with_facets": True})
        top = {}
        for facet, value, _n in sorted(everything[2], key=lambda x: -x[2]):
            top.setdefault(facet, value)
        staff = await (await conn.execute("SELECT auth_user_id FROM users WHERE is_staff AND auth_user_id IS NOT NULL "
                                          "LIMIT 1")).fetchone()
        for who in ("anon", "staff", "owner") if staff else ("anon", "owner"):
            staff_auth = staff["auth_user_id"] if staff else None
            for name, f, offset in scenarios(top):
                reg_ids = None
                if f.kind == "org" and f.reg in r._REG_NEEDS:
                    async with conn.transaction(force_rollback=True):  # as the owner, as registry_page_sql does
                        await conn.execute("SET TRANSACTION READ ONLY")
                        reg_ids = [x["id"] for x in await (await conn.execute(
                            r._REGISTERED, {"needs": r._REG_NEEDS[f.reg]})).fetchall()]
                paging = {"limit": 30, "offset": offset, "with_facets": offset == 0}
                (o_sql, o_p), (n_sql, n_p) = old_sql(f, reg_ids), r.registry_sql(f, reg_ids)
                times: dict[str, list[float]] = {"old": [], "new": []}
                got = {}
                for _ in range(RUNS):
                    got["old"], t_old = await _run(conn, who, staff_auth, o_sql, {**o_p, **paging})
                    got["new"], t_new = await _run(conn, who, staff_auth, n_sql, {**n_p, **paging})
                    times["old"].append(t_old)
                    times["new"].append(t_new)
                old_ms, new_ms = statistics.median(times["old"]), statistics.median(times["new"])
                ok = got["old"] == got["new"]
                same &= ok
                fast &= offset > 0 or new_ms < BUDGET_MS
                print(f"{who:6} {name:24} total {got['new'][0]:>6}  old {old_ms:7.0f} ms  new {new_ms:7.0f} ms  "
                      f"{'same' if ok else 'DIFFERS'}", flush=True)
                if not ok:
                    a, b = got["old"], got["new"]
                    print(f"       total {a[0]} vs {b[0]}; page same: {a[1] == b[1]}; dropdowns only old "
                          f"{[x for x in a[2] if x not in b[2]][:5]}, only new {[x for x in b[2] if x not in a[2]][:5]}")
    raise SystemExit(1 if not same else 0 if fast else 2)


if __name__ == "__main__":
    asyncio.run(main())
