from __future__ import annotations

import asyncio
import csv
import json
import os
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.ingest.catalog import identity
from app.ingest.catalog.matcher import Match
from app.ingest.pool import job, load, queue, worker
from app.ingest.pool.spec import FUNDER
from app.ingest.reading import search_health


class _Result:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    async def fetchone(self):
        return self.rows[0] if self.rows else None

    async def fetchall(self):
        return self.rows


class FakeConn:
    """Replies by SQL substring; every statement is recorded."""

    def __init__(self, replies: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.replies = replies or {}
        self.executed: list[tuple[str, Any]] = []

    async def execute(self, sql: str, params: Any = None) -> _Result:
        self.executed.append((sql, params))
        for needle, rows in self.replies.items():
            if needle in sql:
                return _Result(rows)
        return _Result([])

    @asynccontextmanager
    async def transaction(self):
        yield

    def ran(self, needle: str) -> list[Any]:
        return [p for s, p in self.executed if needle in s]


class FakePool:
    def __init__(self, conn: FakeConn) -> None:
        self.conn = conn

    @asynccontextmanager
    async def connection(self):
        yield self.conn


def _row(**over: Any) -> dict[str, Any]:
    row = {"id": 1, "pool_funder_id": "acme--indian_csr", "category": "indian_csr", "name": "Acme Ltd", "cin": None,
           "signals": {}, "attempts": 1, "locked_by": "w1", "rank_in_category": 1}
    row.update(over)
    return row


class TestQueue:
    async def test_enabled_settings(self):
        conn = FakeConn({"funder_ingest_settings": [{"category": "indian_csr"}]})
        assert await queue.enabled_settings(conn) == [{"category": "indian_csr"}]

    async def test_no_free_slot_claims_nothing(self):
        conn = FakeConn({"AS free": [{"free": 0}]})
        assert await queue.claim(conn, "indian_csr", "w1") == []
        assert not conn.ran("UPDATE funder_pool SET ingest_status = 'running'")

    async def test_claims_up_to_the_free_slots(self):
        conn = FakeConn({"AS free": [{"free": 2}], "RETURNING *": [_row(), _row(id=2)]})
        rows = await queue.claim(conn, "indian_csr", "w1")
        assert len(rows) == 2
        assert conn.ran("RETURNING *")[0]["free"] == 2
        assert conn.ran("pg_advisory_xact_lock")[0] == ("funder_pool:indian_csr",)

    async def test_a_cap_limits_the_claim_below_the_free_slots(self):
        conn = FakeConn({"AS free": [{"free": 5}], "RETURNING *": [_row()]})
        await queue.claim(conn, "indian_csr", "w1", limit=1)
        assert conn.ran("RETURNING *")[0]["free"] == 1
        zero = FakeConn({"AS free": [{"free": 5}]})
        assert await queue.claim(zero, "indian_csr", "w1", limit=0) == []

    async def test_start_run_links_the_row(self):
        conn = FakeConn({"INSERT INTO ingest_runs": [{"id": 7}]})
        assert await queue.start_run(conn, _row()) == 7
        assert conn.ran("SET last_run_id")[0] == (7, 1)

    @pytest.mark.parametrize(("status", "run_status"), [("done", "finished"), ("not_saved", "finished"),
                                                         ("failed", "failed"),
                                                         ("pending", "failed"), ("needs_review", "finished")])
    async def test_finish_ends_the_run_with_the_row(self, status, run_status):
        conn = FakeConn({"RETURNING last_run_id": [{"last_run_id": 9}]})
        await queue.finish(conn, _row(), status)
        assert conn.ran("UPDATE ingest_runs")[0] == (run_status, f" · {status}", 9)

    async def test_finish_leaves_a_reclaimed_row_alone(self):
        conn = FakeConn()
        await queue.finish(conn, _row(), "done")
        assert not conn.ran("UPDATE ingest_runs")

    async def test_finish_refunds_an_attempt_on_request(self):
        conn = FakeConn({"RETURNING last_run_id": [{"last_run_id": 9}]})
        await queue.finish(conn, _row(), "pending", refund=True)
        assert conn.ran("attempts = attempts - %s")[0][6] == 1

    @pytest.mark.parametrize(("attempts", "limit", "expected"), [(1, 3, "pending"), (3, 3, "failed")])
    async def test_fail_retries_until_the_attempts_are_used(self, attempts, limit, expected):
        conn = FakeConn({"max_attempts FROM": [{"max_attempts": limit}], "RETURNING last_run_id": [{"last_run_id": 9}]})
        assert await queue.fail(conn, _row(attempts=attempts), "boom") == expected

    async def test_fail_without_settings_uses_three_attempts(self):
        conn = FakeConn({"RETURNING last_run_id": [{"last_run_id": 9}]})
        assert await queue.fail(conn, _row(attempts=3), "boom") == "failed"
        assert await queue.fail(conn, _row(attempts=2), "boom") == "pending"


class TestProcess:
    @pytest.fixture
    def conn(self):
        return FakeConn({"INSERT INTO ingest_runs": [{"id": 7}], "RETURNING last_run_id": [{"last_run_id": 7}]})

    async def _no_research(self, row):
        raise AssertionError("researched a funder that Sangam already has")

    async def test_a_funder_already_in_sangam_is_skipped(self, conn, monkeypatch):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            assert website == "acme.org"
            return Match("website", entity_id=5)

        monkeypatch.setattr(job, "resolve_funder", resolve)
        row = _row(signals={"website": "acme.org"})
        assert await job.process(FakePool(conn), row, self._no_research) == ("skipped", None)
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][0] == "skipped"

    async def test_a_us_foundation_is_matched_by_its_ein(self, conn, monkeypatch):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            assert external_ids == {"ein": "54-2048512"}
            return Match("identifier", entity_id=5)

        monkeypatch.setattr(job, "resolve_funder", resolve)
        row = _row(signals={"ein": "54-2048512"})
        assert await job.process(FakePool(conn), row, self._no_research) == ("skipped", None)

    @pytest.mark.parametrize(("signals", "stub", "researched"), [
        ({"research_existing": True}, True, True),     # a placeholder this row was loaded to fill
        ({"research_existing": True}, False, False),   # filled since: skipped like any other
        ({}, True, False),                             # a placeholder no one asked to fill
    ])
    async def test_a_placeholder_is_researched_only_when_the_row_asks(self, monkeypatch, signals, stub, researched):
        conn = FakeConn({"INSERT INTO ingest_runs": [{"id": 7}], "RETURNING last_run_id": [{"last_run_id": 7}],
                         "AS stub FROM funders": [{"stub": stub}],
                         "SELECT r.slug": [{"slug": "acme", "entity_name": "Acme Ltd", "canonical_name": None,
                                            "status": "complete", "auto_save": {"outcome": "saved"},
                                            "resolved_funder_id": 5, "cin": None}]})

        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("exact", entity_id=5)

        async def research(row):
            return [{"slug": "acme"}]

        async def autosave(slug, caller, *, stub=None, filed_lifts_floor=False):
            return None

        monkeypatch.setattr(job, "resolve_funder", resolve)
        monkeypatch.setattr(job, "autosave", autosave)
        status, _ = await job.process(FakePool(conn), _row(signals=signals), research if researched else self._no_research)
        assert status == ("done" if researched else "skipped")

    @pytest.fixture
    def stub(self, monkeypatch):
        """A row loaded to fill placeholder 5, whose research Scout held as already in Sangam."""
        conn = FakeConn({"INSERT INTO ingest_runs": [{"id": 7}], "RETURNING last_run_id": [{"last_run_id": 7}],
                         "AS stub FROM funders": [{"stub": True}],
                         "SELECT r.slug": [{"slug": "acme", "entity_name": "Acme Ltd", "canonical_name": None,
                                            "status": "complete", "auto_save": {"outcome": "saved"},
                                            "resolved_funder_id": 5, "cin": "L1"}]})
        filled = []

        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("exact", entity_id=5)

        async def autosave(slug, caller, *, stub=None, filed_lifts_floor=False):
            assert filed_lifts_floor  # the pool's filer names are the filer's own
            filled.append((slug, caller, stub))

        monkeypatch.setattr(job, "resolve_funder", resolve)
        monkeypatch.setattr(job, "autosave", autosave)
        return SimpleNamespace(conn=conn, filled=filled)

    async def test_a_placeholder_row_s_research_is_saved_onto_it(self, stub):
        async def research(row):
            return [{"slug": "acme", "saved": True}, {"slug": "acme-group", "saved": True}]

        stub.conn.replies["SELECT r.slug"].append({"slug": "acme-group", "entity_name": "Acme Group", "canonical_name": None,
                                                   "status": "complete", "auto_save": {}, "resolved_funder_id": None,
                                                   "cin": "L9"})
        assert await job.process(FakePool(stub.conn), _row(signals={"research_existing": True}), research) == ("done", None)
        assert stub.filled == [("acme", job.WORKER, 5)]  # never the parent's research
        assert stub.conn.ran("INSERT INTO ingest_run_items")[-1][3] == "added"

    async def test_a_failed_fill_leaves_the_row_held_for_review(self, stub, monkeypatch):
        stub.conn.replies["SELECT r.slug"][0].update(auto_save={"outcome": "held", "reason": "already in Sangam."},
                                                     resolved_funder_id=None, cin=None)

        async def autosave(slug, caller, *, stub=None, filed_lifts_floor=False):
            raise RuntimeError("database went away")

        async def research(row):
            return [{"slug": "acme", "saved": True}]

        monkeypatch.setattr(job, "autosave", autosave)
        status, error = await job.process(FakePool(stub.conn), _row(signals={"research_existing": True}), research)
        assert (status, error) == ("not_saved", "held for Review: already in Sangam.")

    @pytest.mark.parametrize("summaries, research_status", [
        ([{"slug": "acme", "saved": False}, {"slug": "acme-group", "saved": True}], "complete"),  # own save failed
        ([{"slug": "acme", "saved": True}], "not_found"),                                         # funder not found
    ])
    async def test_no_fill_when_the_research_is_not_the_row_s_own_find(self, stub, summaries, research_status):
        stub.conn.replies["SELECT r.slug"] = [{"slug": "acme-group", "entity_name": "Acme Group", "canonical_name": None,
                                               "status": research_status, "auto_save": {}, "resolved_funder_id": None,
                                               "cin": None}]

        async def research(row):
            return summaries

        try:
            await job.process(FakePool(stub.conn), _row(signals={"research_existing": True}), research)
        except RuntimeError:
            pass
        assert stub.filled == []

    async def test_the_placeholder_s_own_cin_is_not_a_clash(self, stub, monkeypatch):
        stub.conn.replies["SELECT r.slug"][0].update(auto_save={"outcome": "held", "reason": "23% complete."},
                                                     resolved_funder_id=None)

        async def holder(c, cin):
            return {"id": 5, "name": "Acme Ltd"}

        async def research(row):
            return [{"slug": "acme", "saved": True}]

        monkeypatch.setattr(job, "cin_holder", holder)
        status, error = await job.process(FakePool(stub.conn), _row(signals={"research_existing": True}), research)
        assert (status, error) == ("not_saved", "held for Review: 23% complete.")

    async def test_a_row_that_fills_no_stub_saves_nothing_itself(self, conn, monkeypatch):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("none")

        async def no_holder(c, cin):
            return None

        async def autosave(slug, caller, *, stub=None, filed_lifts_floor=False):
            raise AssertionError("only a placeholder row saves from the job")

        async def research(row):
            return [{"slug": "acme", "saved": True}]

        monkeypatch.setattr(job, "resolve_funder", resolve)
        monkeypatch.setattr(job, "cin_holder", no_holder)
        monkeypatch.setattr(job, "autosave", autosave)
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme", "entity_name": "Acme Ltd", "status": "complete", "cin": None}]
        assert (await job.process(FakePool(conn), _row(), research))[0] == "not_saved"

    async def test_a_close_name_goes_to_review_not_research(self, conn, monkeypatch):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("trigram", score=0.8, candidates=[{"id": 3}])

        monkeypatch.setattr(job, "resolve_funder", resolve)
        status, error = await job.process(FakePool(conn), _row(), self._no_research)
        assert status == "needs_review" and "close name" in error
        assert conn.ran("INSERT INTO resolution_queue")

    @pytest.fixture
    def unmatched(self, monkeypatch):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("none")

        async def no_holder(c, cin):
            return None

        monkeypatch.setattr(job, "resolve_funder", resolve)
        monkeypatch.setattr(job, "cin_holder", no_holder)

    async def test_saved_research_is_done_and_linked_to_the_run(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": "L1"}]

        async def research(row):
            return [{"slug": "acme-ltd"}]

        assert await job.process(FakePool(conn), _row(), research) == ("not_saved", "research saved; not saved to Sangam")
        assert conn.ran("SET run_id")[0] == (7, ["acme-ltd"])
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][2] == "L1"
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][4] == "acme-ltd"  # a save from Review finds the row

    async def test_no_researcher_falls_back_to_the_earlier_research(self, conn, unmatched):
        conn.replies["SELECT slug, entity_name"] = [
            {"slug": "acme-group", "entity_name": "Acme Group", "canonical_name": None},
            {"slug": "acme-old", "entity_name": "ACME LIMITED", "canonical_name": None}]
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-old", "entity_name": "Acme Ltd", "status": "partial", "cin": None}]

        async def research(row):
            return []

        assert (await job.process(FakePool(conn), _row(), research))[0] == "not_saved"
        assert conn.ran("SET run_id")[0] == (7, ["acme-old"])
        assert conn.ran("SELECT slug, entity_name")[0] == {"name": "Acme Ltd"}

    async def test_earlier_research_still_finishes_a_row_during_an_outage(self, conn, unmatched, monkeypatch):
        monkeypatch.setattr(job, "HEALTH", search_health.Health(failed=search_health.FAILS_TO_PAUSE))
        conn.replies["SELECT slug, entity_name"] = [{"slug": "acme-old", "entity_name": "Acme Ltd"}]
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-old", "entity_name": "Acme Ltd", "status": "partial", "cin": None}]

        async def research(row):
            return []

        assert (await job.process(FakePool(conn), _row(), research))[0] == "not_saved"

    async def test_research_during_a_search_outage_goes_back_to_the_queue(self, conn, unmatched, monkeypatch):
        health = search_health.Health(failed=search_health.FAILS_TO_PAUSE, last_error="Exception: Error 503: down")
        monkeypatch.setattr(job, "HEALTH", health)

        async def research(row):
            return [{"slug": "acme-ltd", "saved": False}]

        status, error = await job.process(FakePool(conn), _row(), research)
        assert (status, error) == ("pending", "search outage: Exception: Error 503: down")
        ended = conn.ran("UPDATE funder_pool SET ingest_status")[0]
        assert ended[0] == "pending" and ended[6] == 1  # the attempt is given back
        assert not conn.ran("SET run_id")

    async def test_a_row_put_back_for_an_outage_before_is_charged_the_next_time(self, conn, unmatched, monkeypatch):
        monkeypatch.setattr(job, "HEALTH", search_health.Health(failed=search_health.FAILS_TO_PAUSE, last_error="down"))
        conn.replies["SELECT max_attempts"] = [{"max_attempts": 3}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": False}]

        again = _row(attempts=2, last_error="search outage: earlier")
        assert await job.process(FakePool(conn), again, research) == ("pending", "search outage: down")
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][6] == 0  # no refund: the attempt counts
        last = _row(attempts=3, last_error="search outage: earlier")
        assert (await job.process(FakePool(conn), last, research))[0] == "failed"  # so a partial outage ends

    async def test_research_that_saved_before_an_outage_is_not_requeued(self, conn, unmatched, monkeypatch):
        monkeypatch.setattr(job, "HEALTH", search_health.Health(failed=search_health.FAILS_TO_PAUSE))

        async def research(row):
            return [{"slug": "acme-ltd"}]

        with pytest.raises(RuntimeError, match="research saved nothing"):  # past the outage gate, to the save check
            await job.process(FakePool(conn), _row(), research)
        assert not [p for _, p in conn.executed if p and "pending" in map(str, p)]

    async def test_research_that_saved_nothing_raises(self, conn, unmatched):
        async def research(row):
            return []

        with pytest.raises(RuntimeError, match="saved nothing"):
            await job.process(FakePool(conn), _row(), research)

    async def test_a_cin_held_by_another_funder_waits_for_review(self, conn, monkeypatch, unmatched):
        async def holder(c, cin):
            return {"id": 4, "name": "Other Ltd"}

        monkeypatch.setattr(job, "cin_holder", holder)
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": "L1"}]

        async def research(row):
            return [{"slug": "acme-ltd"}]

        status, error = await job.process(FakePool(conn), _row(), research)
        assert status == "needs_review" and "[funder:4]" in error

    async def test_a_rejected_close_name_is_researched(self, conn, monkeypatch, unmatched):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("trigram", score=0.8, candidates=[{"id": 3}])

        monkeypatch.setattr(job, "resolve_funder", resolve)
        conn.replies["FROM resolution_queue"] = [{"status": "rejected", "resolved_funder_id": None}]
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": None}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}]

        assert await job.process(FakePool(conn), _row(), research) == ("not_saved", "research saved; not saved to Sangam")
        assert not conn.ran("INSERT INTO resolution_queue")

    async def test_an_accepted_close_name_is_skipped_with_its_funder(self, conn, monkeypatch):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("trigram", score=0.8, candidates=[{"id": 3}])

        monkeypatch.setattr(job, "resolve_funder", resolve)
        conn.replies["FROM resolution_queue"] = [{"status": "accepted", "resolved_funder_id": 3}]
        assert await job.process(FakePool(conn), _row(), self._no_research) == ("skipped", None)
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][1] == 3

    async def test_a_pending_close_name_is_not_queued_twice_but_waits(self, conn, monkeypatch):
        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("trigram", score=0.8, candidates=[])

        monkeypatch.setattr(job, "resolve_funder", resolve)
        conn.replies["FROM resolution_queue"] = [{"status": "pending", "resolved_funder_id": None}]
        assert (await job.process(FakePool(conn), _row(), self._no_research))[0] == "needs_review"

    async def test_research_that_did_not_save_is_not_credited(self, conn, unmatched):
        async def research(row):
            return [{"slug": "acme-ltd", "saved": False}]

        with pytest.raises(RuntimeError, match="saved nothing"):
            await job.process(FakePool(conn), _row(), research)
        assert not conn.ran("SET run_id")

    async def test_a_failed_save_of_the_row_s_own_research_is_not_covered_by_the_parent_s(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-group", "entity_name": "Acme Group", "status": "complete", "cin": "L9"}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": False}, {"slug": "acme-group", "saved": True}]

        with pytest.raises(RuntimeError, match="none saved is this funder's"):
            await job.process(FakePool(conn), _row(), research)
        assert not conn.ran("SET run_id")

    async def test_a_parent_s_failed_save_does_not_discard_the_row_s_research(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": "L1"}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}, {"slug": "acme-group", "saved": False}]

        assert (await job.process(FakePool(conn), _row(), research))[0] == "not_saved"

    async def test_a_researcher_relaunched_after_a_failed_save_is_not_a_failure(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-limited", "entity_name": "Acme Limited", "status": "complete", "cin": "L1"}]

        async def research(row):
            return [{"slug": "acme-limited", "saved": False}, {"slug": "acme-limited", "saved": True}]

        assert (await job.process(FakePool(conn), _row(), research))[0] == "not_saved"

    async def test_a_parent_s_cin_is_never_stored_on_the_row(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-group", "entity_name": "Acme Group", "status": "complete", "cin": "L9"},
            {"slug": "acme-fdn", "entity_name": "Acme Foundation", "status": "partial", "cin": None}]

        async def research(row):
            return [{"slug": "acme-group", "saved": True}, {"slug": "acme-fdn", "saved": True}]

        status, error = await job.process(FakePool(conn), _row(), research)
        assert status == "needs_review" and "none matching" in error
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][2] is None

    @pytest.fixture
    def names(self, monkeypatch):
        """The name-only check's answer, None (off or failed) unless a test sets one."""
        seen = SimpleNamespace(answer=None, asked=0)

        async def name_only(name, ids, pool=None):
            seen.asked += 1
            return seen.answer

        monkeypatch.setattr(job.identity, "name_only", name_only)
        return seen

    @pytest.fixture
    def close(self, monkeypatch, names):
        """A close name to funders 3 and 4; returns the verdicts the model gives, by funder id."""
        answers: dict[int, str] = {}

        async def resolve(c, name, cin=None, website=None, external_ids=None):
            return Match("trigram", score=0.8, candidates=[{"id": 3, "name": "Funder 3"}, {"id": 4, "name": "Funder 4"}])

        async def stored(c, table, entity_id):
            return {"name": f"Funder {entity_id}"}

        async def decide(research, held):
            return identity.Verdict(decision=answers[int(held["name"].split()[1])], reason="CINs compared.")

        monkeypatch.setattr(job, "resolve_funder", resolve)
        monkeypatch.setattr(job.identity, "stored", stored)
        monkeypatch.setattr(job.identity, "decide", decide)
        return answers

    async def test_a_close_name_the_model_calls_the_same_is_skipped_with_that_funder(self, conn, close):
        close.update({3: "DIFFERENT", 4: "SAME"})
        assert await job.process(FakePool(conn), _row(cin="L1"), self._no_research) == ("skipped", None)
        assert conn.ran("UPDATE funder_pool SET ingest_status = %s")[0][1] == 4
        assert conn.ran("INSERT INTO resolution_queue")[0][2:4] == ("accepted", 4)

    async def test_a_close_name_different_from_every_candidate_is_researched(self, conn, close):
        close.update({3: "DIFFERENT", 4: "DIFFERENT"})
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": None}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}]

        assert await job.process(FakePool(conn), _row(cin="L1"), research) == ("not_saved", "research saved; not saved to Sangam")
        assert conn.ran("INSERT INTO resolution_queue")[0][2:4] == ("rejected", None)

    async def test_a_close_name_the_model_is_unsure_of_waits_for_a_person(self, conn, close):
        close.update({3: "DIFFERENT", 4: "UNSURE"})
        status, error = await job.process(FakePool(conn), _row(cin="L1"), self._no_research)
        assert status == "needs_review" and "close name" in error

    async def test_a_close_name_with_nothing_to_compare_is_not_asked(self, conn, close):
        close.update({3: "DIFFERENT", 4: "DIFFERENT"})
        status, _ = await job.process(FakePool(conn), _row(), self._no_research)
        assert status == "needs_review" and not conn.ran("resolved_funder_id, notes")
        assert conn.ran("candidates, notes")[0][3] == "identity check: no CIN or website to compare."

    async def test_a_close_name_with_a_cin_never_asks_on_names_alone(self, conn, close, names):
        close.update({3: "DIFFERENT", 4: "UNSURE"})
        await job.process(FakePool(conn), _row(cin="L1"), self._no_research)
        assert names.asked == 0

    async def test_names_confidently_different_reject_and_research(self, conn, close, names):
        names.answer = identity.NameVerdict(verdict="different", confidence=0.95, reason="only 'India' shared.")
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": None}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}]

        assert (await job.process(FakePool(conn), _row(), research))[0] == "not_saved"
        decided = conn.ran("resolved_funder_id, notes")[0]
        assert decided[2:4] == ("rejected", None) and decided[4].startswith("identity check: (name only) different")

    async def test_a_re_judged_pending_name_refreshes_its_candidates_with_its_note(self, conn, close):
        sql = "DO UPDATE SET notes = excluded.notes, candidates = excluded.candidates"
        await job.process(FakePool(conn), _row(), self._no_research)
        assert any(sql in s for s, _ in conn.executed)

    async def test_a_model_decision_sends_the_other_rows_of_that_name_back_to_the_worker(self, conn, names):
        names.answer = identity.NameVerdict(verdict="different", confidence=0.95, reason="unrelated.")
        await job.decided_by_model(conn, _row(), "rejected", None, "identity check: x")
        assert conn.ran("UPDATE funder_pool SET ingest_status = 'pending'") == [("Acme Ltd",)]

    @pytest.mark.parametrize(("answer", "named"), [
        (identity.NameVerdict(verdict="different", confidence=0.85, reason="probably unrelated."), None),
        (identity.NameVerdict(verdict="same", candidate_id=4, confidence=0.99, reason="Ltd vs Limited."), "Funder 4"),
        (identity.NameVerdict(verdict="related", candidate_id=3, confidence=0.8, reason="its foundation."), "Funder 3"),
        (identity.NameVerdict(verdict="unsure", confidence=0.4, reason="cannot tell."), None),
        (identity.NameVerdict(verdict="different", confidence=85, reason="read as a percentage."), None),
        (identity.NameVerdict(verdict="same", candidate_id=99, confidence=0.9, reason="not a candidate."), None),
    ])
    async def test_names_alone_never_link_and_the_reason_reaches_the_reviewer(self, conn, close, names, answer, named):
        names.answer = answer
        status, _ = await job.process(FakePool(conn), _row(), self._no_research)
        assert status == "needs_review" and not conn.ran("resolved_funder_id, notes")
        notes = conn.ran("candidates, notes")[0][3]
        assert notes.startswith(f"identity check: (name only) {answer.verdict}") and answer.reason in notes
        assert (f"{answer.verdict} to {named}" in notes) if named else " to " not in notes
        first = json.loads(conn.ran("candidates, notes")[0][2])[0]["name"]
        assert first == (named or "Funder 3")  # the card asks about the named candidate

    async def test_a_re_run_of_a_funder_saved_earlier_still_links_it(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": None,
             "auto_save": {"outcome": "held", "reason": "already in Sangam as Acme Ltd [funder:9]."},
             "resolved_funder_id": 9}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}]

        assert await job.process(FakePool(conn), _row(), research) == (
            "done", "held for Review: already in Sangam as Acme Ltd [funder:9].")
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][1] == 9

    async def test_research_saved_automatically_links_the_new_funder(self, conn, monkeypatch, unmatched):
        async def holder(c, cin):
            raise AssertionError("the funder just saved holds its own CIN")

        monkeypatch.setattr(job, "cin_holder", holder)
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": "L1",
             "auto_save": {"outcome": "saved", "reason": "saved as Acme Ltd."}, "resolved_funder_id": 9}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}]

        assert await job.process(FakePool(conn), _row(), research) == ("done", None)
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][1:3] == (9, "L1")
        assert conn.ran("INSERT INTO ingest_run_items")[-1][3] == "added"

    async def test_research_held_by_the_automatic_save_says_why(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "partial", "cin": None,
             "auto_save": {"outcome": "held", "reason": "23% complete (3 of 13 topics)."}}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}]

        status, error = await job.process(FakePool(conn), _row(), research)
        assert status == "not_saved" and error == "held for Review: 23% complete (3 of 13 topics)."
        assert conn.ran("UPDATE funder_pool SET ingest_status")[0][1] is None

    async def test_research_saved_as_an_organisation_is_not_saved_as_a_funder(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-ltd", "entity_name": "Acme Ltd", "status": "complete", "cin": None,
             "auto_save": {"outcome": "saved", "reason": "saved as Acme Ltd [org:5]."}}]

        async def research(row):
            return [{"slug": "acme-ltd", "saved": True}]

        status, error = await job.process(FakePool(conn), _row(), research)
        assert status == "not_saved" and error == "saved, but not as a funder: saved as Acme Ltd [org:5]."
        assert conn.ran("INSERT INTO ingest_run_items")[-1][3] == "queued"

    async def test_a_parent_saved_automatically_is_never_linked_to_the_row(self, conn, unmatched):
        conn.replies["FROM entity_research r"] = [
            {"slug": "acme-group", "entity_name": "Acme Group", "status": "complete", "cin": "L9",
             "auto_save": {"outcome": "saved"}, "resolved_funder_id": 9},
            {"slug": "acme-fdn", "entity_name": "Acme Foundation", "status": "partial", "cin": None}]

        async def research(row):
            return [{"slug": "acme-group", "saved": True}, {"slug": "acme-fdn", "saved": True}]

        assert (await job.process(FakePool(conn), _row(), research))[0] == "needs_review"
        finished = conn.ran("UPDATE funder_pool SET ingest_status")[0]
        assert finished[1] is None and finished[4] is None

    def test_research_that_did_not_find_the_funder_says_why(self):
        assert job.verdict({"status": "not_found"}) == ("needs_review", "research ended not_found")


class TestUntilDone:
    def _scout(self, states):
        scout = worker.Scout.__new__(worker.Scout)
        calls = []

        async def ainvoke(arg, config=None):
            calls.append(arg)
            return states.pop(0)

        scout.graph = SimpleNamespace(ainvoke=ainvoke)
        scout.calls = calls
        return scout

    @staticmethod
    def _pause(*names):
        return {"__interrupt__": [SimpleNamespace(value={"action_requests": [{"name": n} for n in names]})]}

    async def test_a_run_with_no_pause_returns_its_summaries(self):
        scout = self._scout([{"messages": []}])
        assert await scout._until_done("go", {}) == []

    async def test_the_sources_pause_is_answered_with_public_web_and_library(self):
        scout = self._scout([self._pause("choose_sources"), {"messages": []}])
        await scout._until_done("go", {})
        decision = scout.calls[1].resume["decisions"][0]
        assert decision["edited_action"]["args"] == worker.SOURCES

    async def test_any_other_pause_is_refused(self):
        scout = self._scout([self._pause("save_funder")])
        with pytest.raises(RuntimeError, match="never answers"):
            await scout._until_done("go", {})

    async def test_endless_pauses_give_up(self):
        scout = self._scout([self._pause("choose_sources")] * 4)
        with pytest.raises(RuntimeError, match="kept pausing"):
            await scout._until_done("go", {})

    async def test_research_runs_as_staff_and_returns_the_summaries(self, monkeypatch):
        from langgraph.checkpoint.memory import InMemorySaver

        scout = worker.Scout.__new__(worker.Scout)
        scout.saver = InMemorySaver()

        async def until_done(text, config):
            return [{"slug": "acme"}]

        monkeypatch.setattr(scout, "_until_done", until_done)
        assert await scout.research(_row()) == [{"slug": "acme"}]
        assert worker.chat_scope.get() == job.WORKER and job.WORKER.is_staff


class TestRunOne:
    @pytest.fixture(autouse=True)
    def _quiet_traces(self, monkeypatch):
        monkeypatch.setattr(worker, "flush_traces", lambda: None)

    async def test_a_processed_row_is_logged(self, monkeypatch):
        async def process(pool, row, research):
            return "done", None

        monkeypatch.setattr(worker.job, "process", process)
        await worker.run_one(FakePool(FakeConn()), _row(), None)

    async def test_a_raised_error_fails_the_attempt_not_the_worker(self, monkeypatch):
        async def process(pool, row, research):
            raise ValueError("bad page")

        failed = []

        async def fail(conn, row, error, **kw):
            failed.append(error)
            return "pending"

        monkeypatch.setattr(worker.job, "process", process)
        monkeypatch.setattr(worker.queue, "fail", fail)
        await worker.run_one(FakePool(FakeConn()), _row(), None)
        assert failed == ["ValueError: bad page"]

    async def test_a_cancelled_row_goes_back_to_pending_with_its_attempt(self, monkeypatch):
        async def process(pool, row, research):
            raise asyncio.CancelledError

        calls = []

        async def finish(conn, row, status, **kw):
            calls.append((status, kw))

        monkeypatch.setattr(worker.job, "process", process)
        monkeypatch.setattr(worker.queue, "finish", finish)
        with pytest.raises(asyncio.CancelledError):
            await worker.run_one(FakePool(FakeConn()), _row(), None)
        assert calls[0][0] == "pending" and calls[0][1]["refund"] is True


class TestTick:
    @pytest.fixture(autouse=True)
    def plenty_of_disk(self, monkeypatch, tmp_path):
        monkeypatch.setattr(worker.fetch, "downloads_dir", lambda: tmp_path)
        monkeypatch.setattr(worker.fetch, "free_disk_mb", lambda: 10**6)

    async def test_low_disk_claims_nothing(self, monkeypatch):
        claimed = []

        async def settings(conn, **kw):
            return [{"category": "indian_csr"}]

        async def claim(conn, category, worker_id, limit=None, **kw):
            claimed.append(category)
            return []

        monkeypatch.setattr(worker.fetch, "free_disk_mb", lambda: worker.get_settings().pool_min_free_disk_mb - 1)
        monkeypatch.setattr(worker.queue, "enabled_settings", settings)
        monkeypatch.setattr(worker.queue, "claim", claim)
        await worker.tick(FakePool(FakeConn()), "w1", None, set())
        assert claimed == []

    async def test_a_search_outage_claims_nothing(self, monkeypatch):
        claimed = []

        async def claim(conn, category, worker_id, limit=None, **kw):
            claimed.append(category)
            return []

        async def settings(conn, **kw):
            return [{"category": "indian_csr"}]

        monkeypatch.setattr(worker, "HEALTH", search_health.Health(failed=search_health.FAILS_TO_PAUSE,
                                                                   last_error="Exception: Error 432: limit"))
        monkeypatch.setattr(worker.queue, "enabled_settings", settings)
        monkeypatch.setattr(worker.queue, "claim", claim)
        await worker.tick(FakePool(FakeConn()), "w1", None, set())
        assert claimed == []

    async def test_each_tick_deletes_only_downloads_past_the_age(self, monkeypatch, tmp_path):
        old, new = tmp_path / "old.pdf", tmp_path / "new.pdf"
        old.write_bytes(b"x")
        new.write_bytes(b"x")
        stale = time.time() - (worker.get_settings().downloads_max_age_min + 1) * 60
        os.utime(old, (stale, stale))

        async def settings(conn, **kw):
            return []

        monkeypatch.setattr(worker.queue, "enabled_settings", settings)
        await worker.tick(FakePool(FakeConn()), "w1", None, set())
        assert not old.exists() and new.exists()

    def test_a_download_age_under_a_run_is_refused(self):
        with pytest.raises(ValueError):
            worker.Settings(downloads_max_age_min=5)

    async def test_claimed_rows_start_at_once(self, monkeypatch):
        started = []

        async def run_one(pool, row, research, **kw):
            started.append(row["id"])

        async def settings(conn, **kw):
            return [{"category": "indian_csr"}, {"category": "global"}]

        async def claim(conn, category, worker_id, limit=None, **kw):
            if category == "global":
                raise RuntimeError("db blip")
            return [_row(), _row(id=2)]

        monkeypatch.setattr(worker, "run_one", run_one)
        monkeypatch.setattr(worker.queue, "enabled_settings", settings)
        monkeypatch.setattr(worker.queue, "claim", claim)
        running: set[asyncio.Task] = set()
        await worker.tick(FakePool(FakeConn()), "w1", None, running)
        await asyncio.gather(*running)
        assert started == [1, 2] and not running

    async def test_the_process_never_runs_more_than_max_jobs(self, monkeypatch):
        limits = []
        release = asyncio.Event()

        async def run_one(pool, row, research, **kw):
            await release.wait()  # still running on the next tick

        async def settings(conn, **kw):
            return [{"category": "a"}, {"category": "b"}]

        async def claim(conn, category, worker_id, limit=None, **kw):
            limits.append(limit)
            return [_row(id=len(limits)) for _ in range(limit)]

        monkeypatch.setattr(worker, "MAX_JOBS", 3)
        monkeypatch.setattr(worker, "run_one", run_one)
        monkeypatch.setattr(worker.queue, "enabled_settings", settings)
        monkeypatch.setattr(worker.queue, "claim", claim)
        running: set[asyncio.Task] = set()
        await worker.tick(FakePool(FakeConn()), "w1", None, running)
        assert sum(limits) == 3 and len(running) == 3
        limits.clear()
        await worker.tick(FakePool(FakeConn()), "w1", None, running)
        assert limits == []  # full: nothing is claimed
        release.set()
        await asyncio.gather(*running)

    async def test_nothing_enabled_claims_nothing(self, monkeypatch):
        async def settings(conn, **kw):
            return []

        monkeypatch.setattr(worker.queue, "enabled_settings", settings)
        running: set[asyncio.Task] = set()
        await worker.tick(FakePool(FakeConn()), "w1", None, running)
        assert not running


class TestLoad:
    def _write(self, path: Path, rows: list[dict[str, str]]) -> Path:
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FUNDER.columns)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_read_rows_reads_every_line(self, tmp_path):
        rows = [{c: "" for c in FUNDER.columns} | {"pool_funder_id": pid, "category": "indian_csr", "name": "Acme",
                                                  "rank_in_category": "1", "export_version": "v1"}
                for pid in ("a--indian_csr", "b--indian_csr")]
        path = self._write(tmp_path / "pool.csv", rows)
        assert len(load.read_rows(path)) == 2

    async def test_load_counts_inserted_and_updated(self):
        class Cursor:
            def __init__(self):
                self.sets = [[{"inserted": True}], [{"inserted": False}], [{"inserted": True}]]

            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc):
                return False

            async def executemany(self, sql, rows, returning=False):
                assert returning

            async def fetchone(self):
                return self.sets[0][0]

            def nextset(self):
                self.sets.pop(0)
                return bool(self.sets)

        class Conn(FakeConn):
            def cursor(self):
                return Cursor()

        conn = Conn({"GROUP BY": [{"category": "indian_csr", "ingest_status": "pending", "n": 3}]})
        inserted, updated, counts = await load.load(FakePool(conn), [(), (), ()])
        assert (inserted, updated) == (2, 1) and counts[0]["n"] == 3

    async def test_main_prints_the_counts(self, tmp_path, monkeypatch, capsys):
        closed = []

        class Pool:
            async def open(self):
                pass

            async def close(self):
                closed.append(True)

        async def fake_load(pool, rows, spec):
            return 1, 0, [{"category": "indian_csr", "ingest_status": "pending", "n": 1}]

        monkeypatch.setattr(load, "read_rows", lambda path, spec: [()])
        monkeypatch.setattr(load, "get_settings", lambda: SimpleNamespace(database_url="postgresql://x"))
        monkeypatch.setattr(load, "make_pool", lambda url, max_size=None: Pool())
        monkeypatch.setattr(load, "load", fake_load)
        assert await load.main(tmp_path / "pool.csv") == 0
        assert "1 inserted, 0 updated" in capsys.readouterr().out and closed


async def test_another_pool_must_bring_its_own_process_and_ask():
    other = replace(FUNDER, name="other_pool", table="other_pool")
    with pytest.raises(ValueError, match="own process and ask"):
        await worker.main(spec=other)
    with pytest.raises(ValueError, match="own process and ask"):
        await worker.main(spec=other, process=job.process)
