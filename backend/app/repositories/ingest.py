from __future__ import annotations

from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from app.ingest.research.source_guards import PRIVATE_URL_LIKE

_COUNTS = """
SELECT r.id, r.started_at, r.finished_at, r.status,
       count(*) FILTER (WHERE i.status = 'added')    AS added,
       count(*) FILTER (WHERE i.status = 'updated')  AS updated,
       count(*) FILTER (WHERE i.status = 'matched')  AS matched,
       count(*) FILTER (WHERE i.status = 'queued')   AS queued,
       count(*) FILTER (WHERE i.status = 'failed')   AS failed,
       count(*) FILTER (WHERE i.status = 'refused')  AS refused
FROM ingest_runs r
LEFT JOIN ingest_run_items i ON i.run_id = r.id
"""


async def list_runs(pool: AsyncConnectionPool, *, limit: int = 10) -> list[dict]:
    async with pool.connection() as conn:
        rows = await (
            await conn.execute(
                f"{_COUNTS} GROUP BY r.id ORDER BY r.started_at DESC LIMIT %s", (limit,)
            )
        ).fetchall()
    return [dict(r) for r in rows]


async def get_run(pool: AsyncConnectionPool, run_id: int) -> dict | None:
    async with pool.connection() as conn:
        row = await (
            await conn.execute(f"{_COUNTS} WHERE r.id = %s GROUP BY r.id", (run_id,))
        ).fetchone()
    return dict(row) if row else None


async def list_items(pool: AsyncConnectionPool, run_id: int, *, limit: int = 200) -> list[dict]:
    async with pool.connection() as conn:
        rows = await (
            await conn.execute(
                "SELECT id, source, record_kind, status, subject, reason, target_table, changes, "
                "match_method, match_score, source_url FROM ingest_run_items "
                "WHERE run_id = %s ORDER BY id LIMIT %s",
                (run_id, limit),
            )
        ).fetchall()
    return [dict(r) for r in rows]


async def list_queue(pool: AsyncConnectionPool, *, limit: int = 50) -> list[dict]:
    async with pool.connection() as conn:
        rows = await (
            await conn.execute(
                "SELECT id, raw_name, entity_kind, source, candidates, source_url, notes, created_at "
                "FROM resolution_queue WHERE status = 'pending' ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        ).fetchall()
    return [dict(r) for r in rows]


async def list_proposals(pool: AsyncConnectionPool, *, limit: int = 50) -> list[dict]:
    async with pool.connection() as conn:
        rows = await (
            await conn.execute(
                "SELECT id, host, first_seen_url, robots_result, times_seen, status, "
                "first_seen_at, last_seen_at FROM ingest_source_proposals "
                "WHERE status = 'proposed' ORDER BY last_seen_at DESC LIMIT %s",
                (limit,),
            )
        ).fetchall()
    return [dict(r) for r in rows]


async def list_research(
    pool: AsyncConnectionPool, *, limit: int = 50, mine: tuple[UUID | None, list[int]] | None = None
) -> list[dict]:
    """The newest row per entity: re-researching supersedes, it does not stack.
    `mine` is (user, stewarded org ids): only rows that user saved or about those orgs."""
    where = "WHERE e.researched_by = %(user)s OR e.resolved_org_id = ANY(%(orgs)s)" if mine is not None else ""
    params = {"like": PRIVATE_URL_LIKE, "limit": limit, "user": mine and mine[0], "orgs": mine and mine[1]}
    async with pool.connection() as conn:
        rows = await (
            await conn.execute(
                # Limit first, so findings are scanned only on the rows returned.
                f"""
                SELECT e.*,
                       EXISTS (SELECT 1 FROM entity_research x, jsonb_array_elements(x.findings) f
                               WHERE x.id = e.id AND f->>'source_url' LIKE %(like)s) AS has_private,
                       p.id AS promotion_id, coalesce(u.display_name, u.email) AS saved_by,
                       (SELECT count(DISTINCT s.url) FROM entity_research r
                               CROSS JOIN LATERAL unnest(r.snapshot_ids) AS sid
                               JOIN source_snapshots s ON s.id = sid
                         WHERE r.slug = e.slug AND r.status <> 'wrong_entity') AS tracked_sources
                FROM (SELECT * FROM (
                        SELECT DISTINCT ON (e.slug)
                               e.id, e.entity_name, e.canonical_name, e.entity_kind, e.slug, e.status,
                               e.stopped_reason, e.summary, e.fact_count, e.sources_read, e.not_found,
                               e.researched_at, e.saved_at, e.resolved_org_id, e.resolved_funder_id
                        FROM entity_research e
                        {where}
                        ORDER BY e.slug, e.researched_at DESC) latest
                      ORDER BY researched_at DESC, slug LIMIT %(limit)s) e
                LEFT JOIN LATERAL (SELECT id, promoted_by FROM promotions
                                   WHERE slug = e.slug AND undone_at IS NULL
                                   ORDER BY promoted_at DESC LIMIT 1) p ON true
                LEFT JOIN users u ON u.id = p.promoted_by
                ORDER BY e.researched_at DESC, e.slug
                """,
                params,
            )
        ).fetchall()
    return [dict(r) for r in rows]


# A queued name joins the entity as an alias, which is how the matcher resolves it next run.
_ALIAS_TABLE = {"funder": "funders", "org": "orgs", "location": "locations"}

# An answered close name goes back to the pool worker: accepted is skipped, rejected is researched. By name, since
# every pool row of that name shares the one queue item; the close-name claim's attempt is given back.
REQUEUE_POOL_ROWS = """
UPDATE funder_pool SET ingest_status = 'pending', last_error = NULL, attempts = greatest(attempts - 1, 0),
       updated_at = now()
 WHERE name = %s AND ingest_status = 'needs_review' AND last_error LIKE 'a close name in Sangam%%'
"""
# An NGO row also waits on a card when the org of its name holds another CSR-1.
REQUEUE_NGO_ROWS = REQUEUE_POOL_ROWS.replace("UPDATE funder_pool", "UPDATE ngo_pool").replace(
    "AND last_error LIKE 'a close name in Sangam%%'",
    "AND (last_error LIKE 'a close name in Sangam%%' OR last_error LIKE 'the Registry org of this name holds%%')")


async def answer_queue(
    pool: AsyncConnectionPool, item_id: int, *, same: bool, candidate_id: int | None, user_id: object
) -> dict | None:
    """Accept (as an alias of the candidate) or reject one pending name. None if not pending or not a candidate."""
    async with pool.connection() as conn, conn.transaction():
        item = await (
            await conn.execute(
                "SELECT id, raw_name, entity_kind, candidates, source FROM resolution_queue "
                "WHERE id = %s AND status = 'pending' FOR UPDATE",
                (item_id,),
            )
        ).fetchone()
        if item is None:
            return None
        resolved = {"org": None, "funder": None, "location": None}
        if same:
            if candidate_id not in {c.get("id") for c in item["candidates"] or []}:
                return None
            table = _ALIAS_TABLE.get(item["entity_kind"])
            if table:
                # Table name from the constant above; values are parameterised.
                await conn.execute(
                    f"UPDATE {table} SET aliases = array_append(aliases, %s) WHERE id = %s "
                    "AND name <> %s AND NOT %s = ANY(aliases)",
                    (item["raw_name"], candidate_id, item["raw_name"], item["raw_name"]),
                )
                resolved[item["entity_kind"]] = candidate_id
        row = await (
            await conn.execute(
                "UPDATE resolution_queue SET status = %s, resolved_org_id = %s, resolved_funder_id = %s, "
                "resolved_location_id = %s, reviewed_by = %s, reviewed_at = now() "
                "WHERE id = %s RETURNING id, status",
                ("accepted" if same else "rejected", resolved["org"], resolved["funder"],
                 resolved["location"], user_id, item_id),
            )
        ).fetchone()
        if item["source"] == "funder_pool":
            await conn.execute(REQUEUE_POOL_ROWS, (item["raw_name"],))
        elif item["source"] == "ngo_pool":
            await conn.execute(REQUEUE_NGO_ROWS, (item["raw_name"],))
    return dict(row)
