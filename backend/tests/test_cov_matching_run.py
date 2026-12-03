"""make match: one org or every org, each saved with run_by NULL, and the pool always closed."""

from __future__ import annotations

from contextlib import asynccontextmanager

import psycopg
import pytest

from app.matching import run as match_run

ORGS = [{"id": 1, "slug": "kabil"}, {"id": 2, "slug": "pratham"}]


class FakePool:
    def __init__(self, rows):
        self.rows, self.sql, self.params = rows, None, None
        self.opened = self.closed = False

    async def open(self):
        self.opened = True

    async def close(self):
        self.closed = True

    @asynccontextmanager
    async def connection(self):
        pool = self

        class Conn:
            async def execute(self, sql, params):
                pool.sql, pool.params = sql, params

                class Cur:
                    async def fetchall(self_inner):
                        return pool.rows

                return Cur()

        yield Conn()


@pytest.fixture
def harness(monkeypatch):
    saved: list[tuple] = []

    def install(rows):
        pool = FakePool(rows)
        monkeypatch.setattr(match_run, "make_pool", lambda url, max_size: pool)

        async def run_and_save(reader, writer, org_id, run_by):
            saved.append((org_id, run_by, reader is pool and writer is pool))
            return {"funders_checked": 12, "tiers": {"strong": 2}, "run_id": f"r{org_id}"}

        monkeypatch.setattr(match_run, "run_and_save", run_and_save)
        return pool

    return install, saved


async def test_every_org_is_matched(harness, capsys):
    install, saved = harness
    pool = install(ORGS)
    await match_run.main(None)
    assert saved == [(1, None, True), (2, None, True)]
    assert "WHERE" not in pool.sql and pool.opened and pool.closed
    assert "kabil: 12 funders, {'strong': 2} run r1" in capsys.readouterr().out


async def test_one_org_by_slug_or_id(harness):
    install, saved = harness
    pool = install(ORGS[:1])
    await match_run.main("kabil")
    assert "slug = %(v)s OR id::text = %(v)s" in pool.sql and pool.params == {"v": "kabil"}
    assert saved == [(1, None, True)]


async def test_an_unknown_org_exits_and_still_closes_the_pool(harness):
    install, saved = harness
    pool = install([])
    with pytest.raises(SystemExit, match="no org nobody"):
        await match_run.main("nobody")
    assert saved == [] and pool.closed


async def test_a_failed_org_does_not_stop_the_rest_and_the_run_exits_with_the_failures(harness, monkeypatch, capsys):
    install, saved = harness
    pool = install([*ORGS, {"id": 3, "slug": "third"}])
    monkeypatch.setattr(match_run, "RETRY_AFTER_S", 0)
    real = match_run.run_and_save
    calls = []

    async def flaky(reader, writer, org_id, run_by):
        calls.append(org_id)
        if org_id == 1:
            raise ValueError("a bug")
        if org_id == 2 and calls.count(2) == 1:
            raise psycopg.OperationalError("connection dropped")
        return await real(reader, writer, org_id, run_by)

    monkeypatch.setattr(match_run, "run_and_save", flaky)
    with pytest.raises(SystemExit, match="1 of 3 orgs failed.*kabil"):
        await match_run.main(None)
    assert calls == [1, 2, 2, 3]  # the bug is not retried; the dropped connection is, once
    assert [s[0] for s in saved] == [2, 3] and pool.closed
    assert "kabil: FAILED ValueError: a bug" in capsys.readouterr().out


async def test_a_second_transient_failure_is_not_retried_again(harness, monkeypatch):
    install, _ = harness
    install(ORGS[:1])
    monkeypatch.setattr(match_run, "RETRY_AFTER_S", 0)
    calls = []

    async def down(reader, writer, org_id, run_by):
        calls.append(org_id)
        raise psycopg.OperationalError("still down")

    monkeypatch.setattr(match_run, "run_and_save", down)
    with pytest.raises(SystemExit, match="1 of 1 orgs failed"):
        await match_run.main(None)
    assert calls == [1, 1]
