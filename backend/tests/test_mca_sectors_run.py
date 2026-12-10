"""The sectors backfill and the hooks that call sync, with no database."""

from __future__ import annotations

import csv
from contextlib import asynccontextmanager
from types import SimpleNamespace

from app.ingest.catalog import save as catalog_save
from app.ingest.funder_data import sectors
from app.ingest.pool import queue
from tests.cov_ingest_fakes import ScriptPool
from tests.test_cov_ingest_tools_catalog import _no_rows
from tests.test_funder_pool_flow import FakeConn


class Conn:
    def __init__(self, replies):
        self.replies, self.ran = replies, []

    async def execute(self, sql, params=None):
        self.ran.append((sql, params))
        rows = self.replies.get(sql, [])

        async def fetchall():
            return rows

        return SimpleNamespace(fetchall=fetchall)

    @asynccontextmanager
    async def transaction(self):
        yield


class Pool:
    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def connection(self):
        yield self.conn


def _stub(monkeypatch, results):
    calls = {"sync": [], "finish": []}

    async def start(conn, research_id, slug, user_id):
        return 5

    async def finish(conn, promotion_id):
        calls["finish"].append(promotion_id)

    async def sync(conn, funder_id):
        calls["sync"].append(funder_id)
        return results[funder_id]

    monkeypatch.setattr(sectors.undo, "start", start)
    monkeypatch.setattr(sectors.undo, "finish", finish)
    monkeypatch.setattr(sectors, "sync", sync)
    return calls


async def test_a_run_counts_each_funder_by_what_sync_did(monkeypatch):
    calls = _stub(monkeypatch, {1: 2, 2: -1, 3: 0})
    conn = Conn({sectors.CANDIDATES: [{"funder_id": 1}, {"funder_id": 2}, {"funder_id": 3}],
                 sectors.WITHOUT: [{"id": 9, "name": "Nine", "filed_sectors": None}]})
    stats = await sectors.run(Pool(conn), funder=None, apply=True)
    assert stats == {"funders tagged": 1, "tags added": 2, "funders dropped": 1, "tags dropped": 1,
                     "funders unchanged": 1, "funders still without a theme or place": 1}
    assert calls == {"sync": [1, 2, 3], "finish": [5]}


async def test_a_run_for_one_funder_skips_the_candidate_list(monkeypatch):
    calls = _stub(monkeypatch, {7: 0})
    conn = Conn({})
    await sectors.run(Pool(conn), funder=7, apply=False)
    assert calls["sync"] == [7]
    assert not [s for s, _ in conn.ran if s == sectors.CANDIDATES]
    assert conn.ran[-1] == (sectors.WITHOUT, {"f": 7})


async def test_a_run_can_write_the_funders_without_a_theme_or_place(monkeypatch, tmp_path):
    _stub(monkeypatch, {})
    conn = Conn({sectors.CANDIDATES: [],
                 sectors.WITHOUT: [{"id": 9, "name": "Nine", "filed_sectors": "education; other"},
                                   {"id": 10, "name": "Ten", "filed_sectors": None}]})
    await sectors.run(Pool(conn), funder=None, apply=False, out=str(tmp_path))
    text = (tmp_path / "funders_without_theme_or_place.csv").read_text()
    assert list(csv.reader(text.splitlines())) == [["funder_id", "name", "filed_sectors"],
                                                   ["9", "Nine", "education; other"], ["10", "Ten", ""]]


async def test_sync_adds_one_tag_per_clause_with_the_filed_sectors_as_the_note():
    class Script(Conn):
        async def execute(self, sql, params=None):
            res = await super().execute(sql, params)
            if sql == sectors.THEMED:
                async def fetchone():
                    return {"themed": False}
                res.fetchone = fetchone
            res.rowcount = 1
            return res

    conn = Script({sectors.FILED: [{"sector": "education"}, {"sector": "vocational skills"},
                                   {"sector": "other"}, {"sector": "sanitation"}]})
    assert await sectors.sync(conn, 4) == 2
    adds = [p for s, p in conn.ran if s == sectors.ADD]
    assert [(a["slug"], a["note"]) for a in adds] == [
        ("csr-education-and-livelihoods", "MCA filed sector: education; vocational skills"),
        ("csr-hunger-poverty-health", "MCA filed sector: sanitation")]


async def test_sync_drops_ours_once_the_funder_has_a_theme():
    class Script(Conn):
        async def execute(self, sql, params=None):
            res = await super().execute(sql, params)
            if sql == sectors.THEMED:
                async def fetchone():
                    return {"themed": True}
                res.fetchone = fetchone
            res.rowcount = 3
            return res

    conn = Script({})
    assert await sectors.sync(conn, 4) == -3
    assert [s for s, _ in conn.ran] == [sectors.THEMED, sectors.DROP]


async def test_a_save_that_finishes_a_pool_row_syncs_its_funder(monkeypatch):
    seen = []

    async def sync(conn, funder_id):
        seen.append(funder_id)

    monkeypatch.setattr(catalog_save.sectors, "sync", sync)
    monkeypatch.setattr(catalog_save, "_rows_now", _no_rows)
    monkeypatch.setattr(catalog_save.coverage, "saved_record", lambda prior, report, after: None)
    pool = ScriptPool()
    pool.conn.on("UPDATE funder_pool", {"id": 3})
    await catalog_save._record_save(pool.conn, {"id": 31, "slug": "acme"}, {"entity": {"kind": "funder", "id": 9}})
    assert seen == [9]


async def test_the_worker_syncs_the_funder_a_finished_row_is_linked_to(monkeypatch):
    seen = []

    async def sync(conn, funder_id):
        seen.append(funder_id)

    monkeypatch.setattr(queue.sectors, "sync", sync)
    row = {"id": 1, "locked_by": "w1", "attempts": 1}
    conn = FakeConn({"RETURNING last_run_id": [{"last_run_id": 9, "funder_id": 12}]})
    await queue.finish(conn, row, "done")
    await queue.finish(conn, row, "failed")  # an unfinished row has nothing to tag yet
    assert seen == [12]


async def test_an_undo_resyncs_each_funder_the_save_touched(monkeypatch):
    synced = []

    async def sync(conn, funder_id):
        synced.append(funder_id)

    monkeypatch.setattr(sectors, "sync", sync)
    conn = Conn({sectors.TOUCHED: [{"id": 4}, {"id": 7}]})
    await sectors.resync(conn, 31)
    assert synced == [4, 7]
    assert conn.ran == [(sectors.TOUCHED, (31, 31, sectors.BACKFILL))]
