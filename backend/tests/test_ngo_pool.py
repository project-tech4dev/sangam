from __future__ import annotations

import json
from typing import Any

import pytest

from app.ingest.catalog import identity
from app.ingest.catalog.matcher import Match
from app.ingest.ngo_pool import job, load
from app.ingest.ngo_pool.request import request
from app.ingest.ngo_pool.spec import NGO
from app.ingest.pool.load import row_values
from tests.test_funder_pool_flow import FakeConn, FakePool


def _package(**over: str) -> dict[str, str]:
    row = {"priority": "1 research", "name": "Asha Trust", "csr1": "", "state": "Assam", "funders_naming": "",
           "spellings": "", "partner_lines": "3"}
    row.update(over)
    return row


class TestLoad:
    def test_rows_key_on_csr1_else_name_and_rank_by_file_order(self):
        rows, left = load.pool_rows([
            _package(name="Asha Trust", csr1="csr00012345"),
            _package(name="Zz Seva Samiti"),
            _package(priority="2 research", name="Zz Gram Vikas"),
            _package(priority="5 check first", name="Zz Maybe"),
            _package(priority="6 out", name="Zz Out"),
            _package(priority="", name="Zz Blank"),
        ], "v1")
        assert [(r["pool_ngo_id"], r["category"], r["rank_in_category"]) for r in rows] == [
            ("csr1:CSR00012345", "ngo_p1", "1"), (load.pool_id("Zz Seva Samiti", ""), "ngo_p1", "2"),
            (load.pool_id("Zz Gram Vikas", ""), "ngo_p2", "1")]
        assert rows[1]["pool_ngo_id"].startswith("name:")
        assert left == {"5 check first": 1, "6 out": 1, "blank": 1}

    def test_signals_split_funders_and_spellings(self):
        rows, _ = load.pool_rows([_package(funders_naming="Acme; Zz Corp ;", spellings="Asha Trust|Asha Trst",
                                           notes="  ")], "v1")
        signals = json.loads(rows[0]["signals"])
        assert signals == {"partner_lines": "3", "funders": ["Acme", "Zz Corp"], "spellings": ["Asha Trust", "Asha Trst"]}
        assert len(row_values(rows[0], NGO)) == len(NGO.columns)

    def test_a_key_twice_in_the_file_folds_into_its_first_row(self):
        rows, left = load.pool_rows([_package(name="Asha Trust"),
                                     _package(priority="3", name="ASHA  trust", spellings="Asha Trst")], "v1")
        assert [r["category"] for r in rows] == ["ngo_p1"]
        assert json.loads(rows[0]["signals"])["spellings"] == ["ASHA  trust", "Asha Trst"]
        assert left == {"folded into an earlier row": 1}

    def test_a_row_with_no_name_or_csr1_is_left_out_not_folded(self):
        rows, left = load.pool_rows([_package(name="The"), _package(name=" ,. ")], "v1")
        assert rows == [] and left == {"no name or CSR-1": 2}


class TestRequest:
    def test_the_request_carries_the_funders_signals(self):
        text = request({"name": "Asha Trust", "state": "Assam", "csr1": "CSR00012345", "signals": {
            "funders": [f"Zz Funder {i}" for i in range(12)], "partner_lines": "3", "partner_amount_inr_cr": "1.5",
            "first_year": "2019", "spellings": ["Asha Trust", "Asha Trst"]}})
        assert "Research the NGO Asha Trust" in text
        assert "Zz Funder 9, and 2 more" in text and "Zz Funder 10" not in text
        assert "₹1.5 crore" in text and "from 2019 to 2019" in text and "CSR00012345" in text
        assert "Asha Trst" in text and "spell it: Asha Trust" not in text
        assert "do not call read_source_rows" in text

    def test_a_bare_row_still_asks(self):
        text = request({"name": "Asha Trust", "state": "", "csr1": "", "signals": {}})
        assert text.startswith("Research the NGO Asha Trust") and "CSR-1" not in text


def _row(**over: Any) -> dict[str, Any]:
    row = {"id": 1, "pool_ngo_id": "name:asha", "category": "ngo_p1", "name": "Asha Trust", "csr1": "",
           "state": "Assam", "signals": {}, "attempts": 1, "locked_by": "w1", "rank_in_category": 1}
    row.update(over)
    return row


class TestProcess:
    @pytest.fixture
    def conn(self):
        return FakeConn({"INSERT INTO ingest_runs": [{"id": 7}], "RETURNING last_run_id": [{"last_run_id": 7}]})

    @pytest.fixture
    def links(self, monkeypatch):
        done = []

        async def link_lines(conn, org_ids, apply):
            done.append((org_ids, apply))

        async def start(conn, slug, kind, caller):
            return 99

        async def finish(conn, promotion):
            done.append(("finished", promotion))

        async def link_csr1(conn, org_id, csr1):
            done.append(("csr1", org_id, csr1))
            return 2

        monkeypatch.setattr(job, "link_lines", link_lines)
        monkeypatch.setattr(job, "link_csr1", link_csr1)
        monkeypatch.setattr(job.undo, "start", start)
        monkeypatch.setattr(job.undo, "finish", finish)
        return done

    def _partner(self, monkeypatch, org_id, why):
        async def resolve(conn, name, csr1):
            return org_id, why
        monkeypatch.setattr(job, "resolve_partner", resolve)

    async def _no_research(self, row):
        raise AssertionError("researched an NGO that was not to be researched")

    async def test_an_ngo_in_the_registry_is_linked_and_skipped(self, conn, links, monkeypatch):
        self._partner(monkeypatch, 5, "website")
        assert await job.process(FakePool(conn), _row(), self._no_research) == ("skipped", None)
        assert links == [([5], True), ("finished", 99)]
        item = conn.ran("INSERT INTO ingest_run_items")[0]
        assert item[3] == "matched" and "identifier" in item
        assert conn.ran("UPDATE ngo_pool SET ingest_status")[0][0] == "skipped"

    @pytest.fixture
    def other(self, conn, monkeypatch):
        self._partner(monkeypatch, None, "org's csr1 differs")

        async def resolve_org(conn, name):
            return Match("exact", entity_id=5, score=1.0)
        monkeypatch.setattr(job, "resolve_org", resolve_org)
        conn.replies["SELECT id, name FROM orgs"] = [{"id": 5, "name": "Asha Trust"}]

    async def test_another_csr1_waits_for_a_person_on_a_card_naming_that_org(self, conn, other):
        status, error = await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research)
        assert (status, error) == ("needs_review", job.OTHER_CSR1)
        params = conn.ran("INSERT INTO resolution_queue")[0]
        assert json.loads(params[2]) == [{"id": 5, "name": "Asha Trust"}] and "CSR1" in params[3]

    async def test_a_person_s_accept_links_past_another_csr1(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == ("skipped", None)
        assert links[0] == ([5], True) and "alias" in conn.ran("INSERT INTO ingest_run_items")[0]
        assert ("csr1", 5, "CSR1") in links  # its lines carry the CSR-1 the matcher declines on

    async def test_an_accepted_card_on_a_punctuation_only_csr1_links_no_csr1_lines(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5}]
        assert await job.process(FakePool(conn), _row(csr1="-"), self._no_research) == ("skipped", None)
        assert links[0] == ([5], True) and not any(d[0] == "csr1" for d in links if isinstance(d[0], str))

    async def test_an_answer_for_another_csr1_of_the_name_does_not_link_this_row(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "CSR-2", "card": "other_csr1"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.OTHER_CSR1)
        assert links == [] and json.loads(conn.ran("INSERT INTO resolution_queue")[0][1])["csr1"] == "CSR1"

    async def test_that_row_waits_while_the_answered_one_is_still_to_be_processed(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "CSR-2", "card": "close"},
             "reviewed_at": "2026-12-13"}]
        conn.replies["SELECT 1 FROM ngo_pool"] = [{"?column?": 1}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.WAITING)
        assert links == [] and not conn.ran("INSERT INTO resolution_queue")

    async def test_an_answer_for_another_csr1_does_not_merge_this_row_into_an_alias_match(self, conn, links, monkeypatch):
        self._partner(monkeypatch, 5, "alias")  # the accepted org holds no CSR-1, so the matcher merges on the alias

        async def resolve_org(conn, name):
            return Match("alias", entity_id=5, score=1.0)
        monkeypatch.setattr(job, "resolve_org", resolve_org)
        conn.replies["SELECT id, name FROM orgs"] = [{"id": 5, "name": "Asha Trusts"}]
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "CSR-2", "card": "close"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.NO_CSR1)
        assert links == [] and json.loads(conn.ran("INSERT INTO resolution_queue")[0][1])["csr1"] == "CSR1"

    async def test_an_answer_for_another_csr1_still_links_a_row_whose_csr1_an_org_holds(self, conn, links, monkeypatch):
        self._partner(monkeypatch, 6, "identifier")
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "CSR-2", "card": "close"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == ("skipped", None)
        assert links[0] == ([6], True)

    @pytest.fixture
    def alias(self, conn, monkeypatch):
        self._partner(monkeypatch, 5, "alias")  # an org with no CSR-1 matches the name by an alias

        async def resolve_org(conn, name):
            return Match("alias", entity_id=5, score=1.0)
        monkeypatch.setattr(job, "resolve_org", resolve_org)
        conn.replies["SELECT id, name FROM orgs"] = [{"id": 5, "name": "Asha Trusts"}]

    async def test_a_rejected_no_csr1_card_parks_the_row_instead_of_linking_it_by_name(self, conn, alias, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "rejected", "resolved_org_id": None, "context": {"csr1": "CSR1", "card": "other_csr1"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.NOT_THE_NAMESAKE)
        assert links == []

    async def test_an_accepted_no_csr1_card_links_the_row_and_its_csr1_lines(self, conn, alias, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "CSR1", "card": "other_csr1"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == ("skipped", None)
        assert ("csr1", 5, "CSR1") in links

    async def test_an_answer_kept_across_a_reopen_still_stops_a_third_row_linking_by_name(self, conn, alias, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "pending", "resolved_org_id": None, "reviewed_at": None,
             "context": {"csr1": "CSR2", "card": "other_csr1", "answered": ["CSR3"]}}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.NO_CSR1)
        assert links == []

    async def test_an_answer_for_an_ngo_with_no_csr1_still_stops_this_row_linking_by_name(self, conn, alias, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "", "card": "close"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.NO_CSR1)
        assert links == []

    async def test_a_name_match_links_a_row_when_no_person_answered_for_another_csr1(self, conn, alias, links):
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == ("skipped", None)
        assert links[0] == ([5], True)

    async def test_a_row_that_opens_a_card_releases_no_waiting_row(self, conn, other):
        await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research)
        assert not conn.ran("UPDATE ngo_pool SET last_error = NULL")

    async def test_an_accepted_row_sends_the_rows_waiting_behind_it_back(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "CSR1", "card": "close"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == ("skipped", None)
        assert conn.ran("UPDATE ngo_pool SET last_error = NULL") == [("Asha Trust", job.WAITING)]

    async def test_an_answer_for_the_same_csr1_in_other_punctuation_links(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 5, "context": {"csr1": "csr 1"}, "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == ("skipped", None)
        assert ("csr1", 5, "CSR1") in links

    async def test_a_rejected_namesake_is_parked_not_researched_into_that_org(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "rejected", "resolved_org_id": None, "context": {"csr1": "CSR1", "card": "other_csr1"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.NOT_THE_NAMESAKE)
        assert links == [] and conn.ran("UPDATE ngo_pool SET last_error = NULL")

    async def test_a_person_s_reject_of_a_close_name_does_not_park_the_exact_name_org(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "rejected", "resolved_org_id": None, "context": {"csr1": "CSR1", "card": "close"},
             "reviewed_at": "2026-12-13"}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.OTHER_CSR1)

    async def test_a_card_the_name_check_rejected_alone_opens_again_for_a_person(self, conn, other, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "rejected", "resolved_org_id": None, "context": {}, "reviewed_at": None}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == (
            "needs_review", job.OTHER_CSR1)
        assert json.loads(conn.ran("INSERT INTO resolution_queue")[0][1])["csr1"] == "CSR1"

    async def test_a_csr1_held_by_one_org_wins_over_an_accepted_card(self, conn, links, monkeypatch):
        self._partner(monkeypatch, 12, "identifier")
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 7}]
        assert await job.process(FakePool(conn), _row(csr1="CSR1"), self._no_research) == ("skipped", None)
        assert links[0] == ([12], True) and not any(d[0] == "csr1" for d in links if isinstance(d[0], str))

    @pytest.fixture
    def close(self, monkeypatch):
        self._partner(monkeypatch, None, "proposed only")

        async def resolve_org(conn, name):
            return Match("trigram", score=0.8, candidates=[{"id": 3, "name": "Asha Trust Society"},
                                                           {"id": 4, "name": "Asha Trust Assam"}])
        monkeypatch.setattr(job, "resolve_org", resolve_org)

    def _verdict(self, monkeypatch, verdict, confidence, candidate_id=None):
        async def name_only(name, ids, pool=None, table="orgs", known=None):
            assert table == "orgs" and ids == [3, 4] and known["state"] == "Assam"
            return identity.NameVerdict(verdict=verdict, candidate_id=candidate_id, confidence=confidence, reason="why")
        monkeypatch.setattr(job.identity, "name_only", name_only)

    async def test_a_close_name_waits_for_a_person_its_named_candidate_first(self, conn, close, monkeypatch):
        self._verdict(monkeypatch, "same", 0.7, candidate_id=4)
        status, error = await job.process(FakePool(conn), _row(), self._no_research)
        assert (status, error) == ("needs_review", job.CLOSE)
        params = conn.ran("INSERT INTO resolution_queue")[0]
        assert [c["id"] for c in json.loads(params[2])] == [4, 3] and params[4] == "ngo_pool"

    async def test_a_confident_different_is_rejected_and_researched(self, conn, close, monkeypatch):
        self._verdict(monkeypatch, "different", 0.95)
        conn.replies["SELECT r.slug"] = [{"slug": "asha", "entity_name": "Asha Trust", "canonical_name": None,
                                          "status": "complete", "auto_save": {"outcome": "saved"},
                                          "resolved_org_id": 11, "cin": None}]

        async def research(row):
            return [{"slug": "asha", "saved": True}]

        assert await job.process(FakePool(conn), _row(), research) == ("done", None)
        assert "'rejected'" in next(s for s, _ in conn.executed if "INSERT INTO resolution_queue" in s)
        assert conn.ran("UPDATE ngo_pool SET ingest_status = 'pending'") == [("Asha Trust",)]

    async def test_a_person_s_accept_links_the_row(self, conn, close, links):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "accepted", "resolved_org_id": 4}]
        assert await job.process(FakePool(conn), _row(), self._no_research) == ("skipped", None)
        assert links[0] == ([4], True)

    async def test_a_person_s_reject_researches_the_row(self, conn, close):
        conn.replies["SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue"] = [
            {"status": "rejected", "resolved_org_id": None}]
        conn.replies["SELECT r.slug"] = [{"slug": "asha", "entity_name": "Asha Trust", "canonical_name": None,
                                          "status": "complete", "auto_save": {"outcome": "held", "reason": "thin."},
                                          "resolved_org_id": None, "cin": None}]

        async def research(row):
            return [{"slug": "asha", "saved": True}]

        status, error = await job.process(FakePool(conn), _row(), research)
        assert (status, error) == ("not_saved", "held for Review: thin.")
        assert conn.ran("UPDATE ngo_pool SET ingest_status")[-1][0] == "not_saved"

    async def test_a_new_ngo_is_saved_and_done(self, conn, monkeypatch):
        self._partner(monkeypatch, None, "no match")
        conn.replies["SELECT r.slug"] = [{"slug": "asha", "entity_name": "Asha Trust", "canonical_name": None,
                                          "status": "partial", "auto_save": {"outcome": "saved"},
                                          "resolved_org_id": 11, "cin": None}]

        async def research(row):
            return [{"slug": "asha", "saved": True}]

        assert await job.process(FakePool(conn), _row(), research) == ("done", None)
        assert conn.ran("INSERT INTO ingest_run_items")[-1][3] == "added"
        assert 11 in conn.ran("UPDATE ngo_pool SET ingest_status")[-1]

    async def test_research_that_saved_nothing_fails_the_attempt(self, conn, monkeypatch):
        self._partner(monkeypatch, None, "no match")

        async def research(row):
            return [{"slug": "asha", "saved": False}]

        status, error = await job.process(FakePool(conn), _row(), research)
        assert status == "pending" and "RuntimeError: researchers ran but saved nothing" in error
        assert not conn.ran("UPDATE ngo_pool SET last_error = NULL")  # it will run again, so the others still wait
        status, _ = await job.process(FakePool(conn), _row(attempts=3), research)
        assert status == "failed" and conn.ran("UPDATE ngo_pool SET last_error = NULL")  # it will not: they go back

    def test_a_reopened_card_keeps_the_csr1_a_person_answered(self):
        assert "'answered'" in job.QUEUE_ITEM and "resolution_queue.reviewed_at IS NOT NULL" in job.QUEUE_ITEM

    def test_a_reviewed_card_opens_again_when_the_kind_of_card_changes(self):
        assert "context->>'card' IS DISTINCT FROM excluded.context->>'card'" in job.QUEUE_ITEM

    def test_research_is_read_from_org_rows_only(self):
        assert "entity_kind = 'org'" in job.EARLIER
        assert job.LATEST.count("entity_kind = 'org'") == 2  # the latest day too, so a namesake funder's never hides it
