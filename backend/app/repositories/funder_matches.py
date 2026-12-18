"""Saved Funder Match runs. Run as the caller, so RLS decides whose rows are read and written."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

# The first key of pg_advisory_xact_lock's two-key form, so an org's run lock never meets another lock on its id.
RUN_LOCK = 4104

# Rows per INSERT when a run is saved.
BATCH = 1000


# The caller's first organisation by name, as /api/me lists them; used when a route is given no org.
FIRST_ORG = "(SELECT x.id FROM orgs x WHERE x.id IN (SELECT app.my_org_ids()) ORDER BY x.name LIMIT 1)"


async def find_org(pool: Any, slug_or_id: str) -> dict | None:
    """The org, whether the caller may read its runs and run one; None when the caller cannot see it."""
    async with pool.connection() as conn:
        return await _find_org(conn, slug_or_id)


async def _find_org(conn: Any, slug_or_id: str | None) -> dict | None:
    cur = await conn.execute(
        f"""SELECT o.id, o.slug, o.name,
                   (o.id IN (SELECT app.my_org_ids()) OR app.is_staff()) AS may_read,
                   (o.id IN (SELECT app.my_match_org_ids()) OR app.is_staff()) AS may_run
            FROM orgs o
            WHERE o.slug = %(v)s OR o.id::text = %(v)s OR (%(v)s::text IS NULL AND o.id = {FIRST_ORG})""",
        {"v": slug_or_id},
    )
    return await cur.fetchone()


async def read_latest(pool: Any, slug_or_id: str | None) -> tuple[dict | None, dict | None, list[dict]]:
    """The org, its latest run and that run's rows, in one transaction; stops early when there is nothing to read."""
    async with pool.connection() as conn:
        found = await _find_org(conn, slug_or_id)
        if found is None or not found["may_read"]:
            return found, None, []
        run = await _latest_run(conn, found["id"])
        rows = await _list_matches(conn, run["run_id"], run["prev_run_id"]) if run else []
        return found, run, rows


async def insert_run(pool: Any, org_id: int, run_id: UUID, run_by: UUID | None, rubric_version: str,
                     rows: list[dict]) -> dict:
    """Every row of one run in one transaction, one run per org at a time; run_at is the transaction's now()."""
    async with pool.connection() as conn, conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(%s, %s)", (RUN_LOCK, org_id))
        run_at = (await (await conn.execute("SELECT now() AS t")).fetchone())["t"]
        # A few statements per run, not two per funder; BATCH keeps each well inside the caller's statement_timeout.
        for at in range(0, len(rows), BATCH):
            batch = rows[at:at + BATCH]
            ids = await (await conn.execute(
                """INSERT INTO funder_matches (run_id, org_id, funder_id, run_at, run_by, rubric_version, score, card)
                   SELECT %s, %s, (r->>'funder_id')::bigint, %s, %s, %s, (r->>'score')::smallint, r->'card'
                   FROM jsonb_array_elements(%s) r RETURNING id, funder_id""",
                (run_id, org_id, run_at, run_by, rubric_version,
                 Jsonb([{"funder_id": r["funder_id"], "score": r["score"], "card": r["card"]} for r in batch])),
            )).fetchall()
            match_id = {i["funder_id"]: i["id"] for i in ids}
            await conn.execute(
                """INSERT INTO funder_match_details (match_id, detail)
                   SELECT (d->>'match_id')::bigint, d->'detail' FROM jsonb_array_elements(%s) d""",
                (Jsonb([{"match_id": match_id[r["funder_id"]], "detail": r["detail"]} for r in batch]),),
            )
    return {"run_id": run_id, "run_at": run_at}


async def prune_runs(pool: Any, org_id: int, rubric_version: str, keep: int = 2) -> None:
    """Delete all but the org's latest `keep` runs under this rubric; details go with them by cascade."""
    async with pool.connection() as conn:
        await conn.execute(
            """DELETE FROM funder_matches WHERE org_id = %(org)s AND rubric_version = %(rubric)s AND run_id IN (
                 SELECT run_id FROM funder_matches WHERE org_id = %(org)s AND rubric_version = %(rubric)s
                 GROUP BY run_id ORDER BY max(run_at) DESC OFFSET %(keep)s)""",
            {"org": org_id, "rubric": rubric_version, "keep": keep},
        )


async def hide(pool: Any, org_id: int, funder_id: int) -> None:
    """Hide a funder for the org's team; hiding twice keeps the first row."""
    async with pool.connection() as conn:
        await conn.execute(
            """INSERT INTO funder_match_hidden (org_id, funder_id, hidden_by, hidden_by_name)
               VALUES (%s, %s, app.user_id(), (SELECT coalesce(nullif(display_name, ''), split_part(email, '@', 1))
                                              FROM users WHERE id = app.user_id()))
               ON CONFLICT DO NOTHING""",
            (org_id, funder_id),
        )


async def hidden_ids(pool: Any, org_id: int) -> set[int]:
    async with pool.connection() as conn:
        cur = await conn.execute("SELECT funder_id FROM funder_match_hidden WHERE org_id = %s", (org_id,))
        return {r["funder_id"] for r in await cur.fetchall()}


async def restore(pool: Any, org_id: int, funder_id: int) -> None:
    async with pool.connection() as conn:
        await conn.execute("DELETE FROM funder_match_hidden WHERE org_id = %s AND funder_id = %s", (org_id, funder_id))


async def _latest_run(conn: Any, org_id: int) -> dict | None:
    """The org's latest run, the one before it, and how many runs came earlier."""
    runs = await (await conn.execute(
        """SELECT run_id, max(run_at) AS run_at, max(rubric_version) AS rubric_version,
                  -- A run keeps only its fits, so the count checked is stored with them; older runs kept every row.
                  coalesce(max((card->'run'->>'checked')::int), count(*)) AS funders_checked
           FROM funder_matches WHERE org_id = %s GROUP BY run_id ORDER BY run_at DESC""",
        (org_id,),
    )).fetchall()
    if not runs:
        return None
    # The score change compares like with like: a run under another rubric is not "the last run".
    prev = next((r["run_id"] for r in runs[1:] if r["rubric_version"] == runs[0]["rubric_version"]), None)
    return {**runs[0], "earlier_runs": len(runs) - 1, "prev_run_id": prev}


async def _list_matches(conn: Any, run_id: UUID, prev_run_id: UUID | None) -> list[dict]:
    """One run's rows with each funder, and its score in the run before; NULL scores last."""
    return await (await conn.execute(
        """SELECT m.id, m.score, m.card, p.score AS prev_score,
                  f.id AS funder_id, f.slug AS funder_slug, f.name AS funder_name, f.funder_type,
                  (h.funder_id IS NOT NULL) AS hidden, h.hidden_at,
                  h.hidden_by_name AS hidden_by
           FROM funder_matches m
           JOIN funders f ON f.id = m.funder_id
           LEFT JOIN funder_match_hidden h ON h.org_id = m.org_id AND h.funder_id = m.funder_id
           LEFT JOIN funder_matches p ON p.run_id = %s AND p.funder_id = m.funder_id
           WHERE m.run_id = %s
           ORDER BY m.score DESC NULLS LAST, f.name""",
        (prev_run_id, run_id),
    )).fetchall()


async def get_detail(pool: Any, match_id: int) -> dict | None:
    """One match's full reasoning; None when it does not exist or RLS hides it."""
    async with pool.connection() as conn:
        return await (await conn.execute(
            """SELECT m.id, m.run_at, m.rubric_version, d.detail
               FROM funder_matches m JOIN funder_match_details d ON d.match_id = m.id WHERE m.id = %s""",
            (match_id,),
        )).fetchone()
