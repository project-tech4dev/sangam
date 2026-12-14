"""The pool's claim SQL against a migrated Postgres, inside a transaction that is rolled back."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

import psycopg
import pytest
from psycopg.rows import dict_row

from app.ingest.pool import job, queue
from app.repositories import ingest as ingest_repo

DSN = os.environ.get("TEST_DATABASE_URL", "postgresql://sangam:sangam@localhost:5433/sangam")
CAT = "test_category"

pytestmark = pytest.mark.integration


class Rollback(Exception):
    pass


async def _run(check) -> None:
    try:
        conn = await psycopg.AsyncConnection.connect(DSN, connect_timeout=3, row_factory=dict_row, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("no Postgres on :5433")
    async with conn:
        try:
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO funder_ingest_settings (category, enabled, max_parallel, min_csr_spend_cr, daily_cap)"
                    " VALUES (%s, true, 2, 10, 3)", (CAT,))
                for slug, rank, spend, prio in [("a", 1, 50, None), ("b", 2, 5, None), ("c", 3, 20, None),
                                                ("d", 4, 30, 1), ("e", 5, 40, None)]:
                    await conn.execute(
                        "INSERT INTO funder_pool (pool_funder_id, category, name, rank_in_category, "
                        "csr_spend_3y_avg_cr, priority_override) VALUES (%s, %s, %s, %s, %s, %s)",
                        (f"{slug}-{CAT}", CAT, slug.upper(), rank, spend, prio))
                await check(conn)
                raise Rollback
        except Rollback:
            pass


async def test_claims_priority_first_then_rank_above_the_floor_within_max_parallel():
    async def check(conn):
        claimed = await queue.claim(conn, CAT, "w1")
        assert {r["name"] for r in claimed} == {"D", "A"}  # D is overridden up over C; B is under the floor
        assert all(r["ingest_status"] == "running" and r["attempts"] == 1 for r in claimed)
        assert await queue.claim(conn, CAT, "w1") == []  # both slots are taken

    await _run(check)


async def test_the_daily_cap_counts_today_s_claims():
    async def check(conn):
        first = await queue.claim(conn, CAT, "w1")
        for row in first:
            await queue.start_run(conn, row)
            await queue.finish(conn, row, "done")
        assert [r["name"] for r in await queue.claim(conn, CAT, "w1")] == ["C"]  # 3 a day: one left

    await _run(check)


async def test_a_stale_lock_returns_to_pending_and_its_run_fails():
    async def check(conn):
        row = (await queue.claim(conn, CAT, "w1"))[0]
        run_id = await queue.start_run(conn, row)
        await conn.execute("UPDATE funder_pool SET locked_at = now() - interval '2 hours' WHERE id = %s",
                           (row["id"],))
        await conn.execute(queue.sql(queue.RECOVER), {"category": CAT})
        back = await (await conn.execute("SELECT ingest_status, last_error FROM funder_pool WHERE id = %s",
                                         (row["id"],))).fetchone()
        assert back["ingest_status"] == "pending" and "lock expired" in back["last_error"]
        run = await (await conn.execute("SELECT status FROM ingest_runs WHERE id = %s", (run_id,))).fetchone()
        assert run["status"] == "failed"
        again = (await queue.claim(conn, CAT, "w2"))[0]
        assert again["id"] == row["id"]
        await queue.finish(conn, row, "done")  # the first claim ends late: it must not touch w2's
        now = await (await conn.execute("SELECT ingest_status, locked_by FROM funder_pool WHERE id = %s",
                                        (row["id"],))).fetchone()
        assert now["ingest_status"] == "running" and now["locked_by"] == "w2"

    await _run(check)


async def test_a_shutdown_gives_the_attempt_back():
    async def check(conn):
        row = (await queue.claim(conn, CAT, "w1"))[0]
        await queue.start_run(conn, row)
        await queue.finish(conn, row, "pending", error="stopped", refund=True)
        back = await (await conn.execute("SELECT attempts FROM funder_pool WHERE id = %s", (row["id"],))).fetchone()
        assert back["attempts"] == 0

    await _run(check)


async def test_a_failure_retries_until_max_attempts():
    async def check(conn):
        row = (await queue.claim(conn, CAT, "w1"))[0]
        await queue.start_run(conn, row)
        assert await queue.fail(conn, row, "boom") == "pending"
        assert await queue.fail(conn, {**row, "attempts": 3}, "boom") == "failed"

    await _run(check)


class _OnePool:
    """answer_queue's pool, over the test's own connection so the rollback covers it."""

    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def connection(self):
        yield self.conn


@pytest.mark.parametrize("same", [False, True])
async def test_answering_a_pool_close_name_requeues_its_row(same):
    async def check(conn):
        await conn.execute("UPDATE funder_pool SET ingest_status = 'needs_review', attempts = 1, "
                           "last_error = 'a close name in Sangam; a person decides' WHERE name = 'A'")
        funder = await (await conn.execute("INSERT INTO funders (slug, name) VALUES ('pool-test-funder', 'Pool test funder') "
                                       "RETURNING id")).fetchone()
        item = await (await conn.execute(
            "INSERT INTO resolution_queue (raw_name, entity_kind, context, candidates, source) "
            "VALUES ('A', 'funder', %s::jsonb, %s::jsonb, 'funder_pool') RETURNING id",
            (f'{{"pool_funder_id": "a-{CAT}", "category": "{CAT}"}}', f'[{{"id": {funder["id"]}}}]'))).fetchone()
        answered = await ingest_repo.answer_queue(_OnePool(conn), item["id"], same=same,
                                                  candidate_id=funder["id"] if same else None, user_id=None)
        assert answered["status"] == ("accepted" if same else "rejected")
        back = await (await conn.execute("SELECT ingest_status, last_error, attempts FROM funder_pool "
                                         "WHERE pool_funder_id = %s", (f"a-{CAT}",))).fetchone()
        assert back == {"ingest_status": "pending", "last_error": None, "attempts": 0}

    await _run(check)


async def test_answering_a_close_name_from_elsewhere_leaves_the_pool_alone():
    async def check(conn):
        await conn.execute("UPDATE funder_pool SET ingest_status = 'needs_review', "
                           "last_error = 'a close name in Sangam; a person decides' WHERE name = 'A'")
        item = await (await conn.execute(
            "INSERT INTO resolution_queue (raw_name, entity_kind, candidates, source) "
            "VALUES ('A', 'funder', '[]'::jsonb, 'scout') RETURNING id")).fetchone()
        await ingest_repo.answer_queue(_OnePool(conn), item["id"], same=False, candidate_id=None, user_id=None)
        back = await (await conn.execute("SELECT ingest_status FROM funder_pool WHERE pool_funder_id = %s",
                                         (f"a-{CAT}",))).fetchone()
        assert back["ingest_status"] == "needs_review"

    await _run(check)


async def test_a_filer_is_one_with_a_latest_year_mca_return_or_a_funder_the_pool_researched():
    async def check(conn):
        ids = {}
        for key in ("latest", "older", "pool_done", "pool_skipped"):
            ids[key] = (await (await conn.execute(
                "INSERT INTO funders (slug, name) VALUES (%s, %s) RETURNING id", (f"filer-{key}", key))).fetchone())["id"]
        for key, year, source in [("latest", "FY2098-99", "mca_csr"), ("older", "FY2097-98", "MCA CSR data")]:
            await conn.execute("INSERT INTO funder_csr_years (funder_id, fiscal_year, source_name) VALUES (%s, %s, %s)",
                               (ids[key], year, source))
        for key, status in [("pool_done", "done"), ("pool_skipped", "skipped")]:
            await conn.execute(
                "INSERT INTO funder_pool (pool_funder_id, category, name, funder_id, ingest_status, csr_spend_3y_avg_cr, "
                "signals) VALUES (%s, %s, %s, %s, %s, 5, '{\"sources\": [\"mca_csr\"]}')",
                (f"filer-{key}", CAT, key, ids[key], status))
        every = list(ids.values())
        rows = await (await conn.execute(job.RECENT_FILERS, (every, every))).fetchall()
        assert {r["funder_id"] for r in rows} == {ids["latest"], ids["pool_done"]}

    await _run(check)
