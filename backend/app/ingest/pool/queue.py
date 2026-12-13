"""A research pool's queue: settings, stale locks, free slots, claims and how a row ends, for any PoolSpec."""

from __future__ import annotations

from typing import Any

from app.ingest.pool.spec import FUNDER, PoolSpec

SETTINGS = "SELECT * FROM {settings} WHERE enabled ORDER BY category"

# A lock older than the timeout was cut off: retry it, or fail it once it has used its attempts.
RECOVER = """
WITH stale AS (
  UPDATE {table} p SET
    ingest_status = CASE WHEN p.attempts >= s.max_attempts THEN 'failed' ELSE 'pending' END,
    last_error = 'lock expired after ' || s.lock_timeout_min || ' min', locked_at = NULL, locked_by = NULL,
    updated_at = now()
  FROM {settings} s
  WHERE s.category = p.category AND p.category = %(category)s AND p.ingest_status = 'running'
    AND p.locked_at < now() - make_interval(mins => s.lock_timeout_min)
  RETURNING p.last_run_id)
UPDATE ingest_runs SET status = 'failed', finished_at = now(), notes = coalesce(notes, '') || ' · lock expired'
 WHERE id IN (SELECT last_run_id FROM stale) AND status = 'running'
"""

# max_parallel minus what is running, within what is left of today's cap.
FREE = """
SELECT greatest(0, least(
  s.max_parallel - (SELECT count(*) FROM {table} WHERE category = s.category AND ingest_status = 'running'),
  coalesce(s.daily_cap - (SELECT count(*) FROM {table} WHERE category = s.category
                           AND last_attempt_at >= date_trunc('day', now())), 2147483647))) AS free
FROM {settings} s WHERE s.category = %(category)s
"""

CLAIM = """
UPDATE {table} SET ingest_status = 'running', locked_at = now(), locked_by = %(worker)s,
       attempts = attempts + 1, last_attempt_at = now(), updated_at = now()
WHERE id IN (
  SELECT p.id FROM {table} p JOIN {settings} s USING (category)
  WHERE p.category = %(category)s AND p.ingest_status = 'pending'
    {claim_filter}
  ORDER BY p.priority_override NULLS LAST, p.rank_in_category
  LIMIT %(free)s FOR UPDATE OF p SKIP LOCKED)
RETURNING *
"""


def sql(template: str, spec: PoolSpec = FUNDER) -> str:
    return template.format(table=spec.table, settings=spec.settings, claim_filter=spec.claim_filter)


async def enabled_settings(conn: Any, spec: PoolSpec = FUNDER) -> list[dict[str, Any]]:
    return await (await conn.execute(sql(SETTINGS, spec))).fetchall()


async def claim(conn: Any, category: str, worker: str, limit: int | None = None, *,
                spec: PoolSpec = FUNDER) -> list[dict[str, Any]]:
    """Recover this category's stale locks, then claim as many rows as it has free slots, at most limit."""
    async with conn.transaction():
        # Serialises count-then-claim, so two workers cannot each take a full max_parallel.
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"{spec.name}:{category}",))
        await conn.execute(sql(RECOVER, spec), {"category": category})
        free = (await (await conn.execute(sql(FREE, spec), {"category": category})).fetchone())["free"]
        free = free if limit is None else min(free, limit)
        if free <= 0:
            return []
        return await (await conn.execute(
            sql(CLAIM, spec), {"category": category, "worker": worker, "free": free})).fetchall()


async def start_run(conn: Any, row: dict[str, Any], spec: PoolSpec = FUNDER) -> int:
    run = await (await conn.execute(
        f"INSERT INTO ingest_runs (requested_sources, subjects, notes) VALUES ('{{{spec.name}}}', %s, %s) RETURNING id",
        ([row["name"]], f"{spec.name} {row[spec.key]}"))).fetchone()
    await conn.execute(f"UPDATE {spec.table} SET last_run_id = %s WHERE id = %s", (run["id"], row["id"]))
    return run["id"]


async def finish(conn: Any, row: dict[str, Any], status: str, *, error: str | None = None, refund: bool = False,
                 research_slug: str | None = None, spec: PoolSpec = FUNDER, **fill: Any) -> None:
    """End this claim and its run, unless lock recovery took it back. fill (spec.fill's columns) and research_slug
    only fill in, never clear; refund gives the attempt back, since a shutdown is not a failure."""
    if unknown := set(fill) - set(spec.fill):
        raise TypeError(f"{spec.name} has no column {', '.join(sorted(unknown))} to fill")
    completed = status in ("done", "not_saved", "skipped")
    fills = "".join(f"{c} = coalesce(%s, {c}), " for c in spec.fill)
    ended = await (await conn.execute(
        f"UPDATE {spec.table} SET ingest_status = %s, {fills}"
        "last_error = %s, research_slug = coalesce(%s, research_slug), last_completed_at = CASE WHEN %s THEN now() ELSE last_completed_at END, "
        "attempts = attempts - %s, locked_at = NULL, locked_by = NULL, updated_at = now() "
        f"WHERE id = %s AND locked_by = %s AND attempts = %s RETURNING last_run_id, {spec.entity}",
        (status, *(fill.get(c) for c in spec.fill), error, research_slug, completed, int(refund),
         row["id"], row["locked_by"], row["attempts"]),
    )).fetchone()
    if not ended:
        return
    if completed and ended.get(spec.entity) and spec.on_complete:
        await spec.on_complete(conn, ended[spec.entity])
    await conn.execute(
        "UPDATE ingest_runs SET status = %s, finished_at = now(), notes = coalesce(notes, '') || %s "
        "WHERE id = %s AND status = 'running'",
        ("failed" if status in ("pending", "failed") else "finished", f" · {status}", ended["last_run_id"]))


async def fail(conn: Any, row: dict[str, Any], error: str, spec: PoolSpec = FUNDER) -> str:
    """An attempt that raised: back to pending, or failed once it has used max_attempts. Returns the new status."""
    limit = await (await conn.execute(
        f"SELECT max_attempts FROM {spec.settings} WHERE category = %s", (row["category"],))).fetchone()
    status = "failed" if row["attempts"] >= (limit["max_attempts"] if limit else 3) else "pending"
    await finish(conn, row, status, error=error[:1000], spec=spec)
    return status
