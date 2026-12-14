from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.ingest.catalog import identity
from app.ingest.pool import job, load, worker
from app.ingest.pool.spec import FUNDER


def _csv_row(**over: str) -> dict[str, str]:
    row = {c: "" for c in FUNDER.columns}
    row.update(pool_funder_id="acme--indian_csr", category="indian_csr", name="Acme Ltd", rank_in_category="4",
               csr_spend_3y_avg_cr="12.5", ingest_status="pending", export_version="2026-11-27",
               signals='{"aliases": ["Acme"]}')
    row.update(over)
    return row


class TestLoaderRows:
    def test_blank_cells_are_null(self):
        values = dict(zip(FUNDER.columns, load.row_values(_csv_row(cin="", score_total=" ")), strict=True))
        assert values["cin"] is None and values["score_total"] is None
        assert values["rank_in_category"] == 4

    def test_signals_stay_json_and_blank_is_empty(self):
        values = dict(zip(FUNDER.columns, load.row_values(_csv_row()), strict=True))
        assert json.loads(values["signals"]) == {"aliases": ["Acme"]}
        blank = dict(zip(FUNDER.columns, load.row_values(_csv_row(signals="")), strict=True))
        assert blank["signals"] == "{}"

    def test_a_missing_column_is_refused(self):
        row = _csv_row()
        del row["signals"]
        with pytest.raises(ValueError, match="signals"):
            load.row_values(row)

    def test_the_update_never_touches_worker_state(self):
        updated = load.upsert().split("DO UPDATE SET", 1)[1]
        for column in ("ingest_status", "funder_id", "cin", "attempts", "locked_at", "last_run_id"):
            assert column not in updated


class TestScoutRequest:
    def test_names_the_funder_and_leaves_the_save_to_scout(self):
        text = worker.request({"name": "Acme Ltd", "category": "indian_csr", "cin": None,
                               "signals": {"aliases": ["Acme"], "parent_name": "Acme Group"}})
        assert "Acme Ltd" in text and "Acme Group" in text and "indian csr" in text
        assert "save" not in text.lower()

    def test_names_the_iati_id_when_the_row_has_one(self):
        text = worker.request({"name": "Sweden", "category": "bilateral_multilateral", "cin": None,
                               "signals": {"iati_org_id": "SE-0"}})
        assert "It publishes to IATI as SE-0." in text

    def test_names_the_ein_and_india_grants_for_a_us_foundation(self):
        text = worker.request({"name": "MacArthur", "category": "western_funders", "cin": None,
                               "signals": {"ein": "23-7093598", "irs_india_grants": 89, "irs_india_usd": 28700000}})
        assert "EIN 23-7093598." in text
        assert "89 grants to India totalling USD 28,700,000." in text

    def test_aliases_read_as_a_list_not_python(self):
        text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None,
                               "signals": {"aliases": ["Acme", "Acme Corp"]}})
        assert "known as: Acme, Acme Corp." in text

    MCA = {"sources": ["mca_csr"], "themes": ["education", "health care"], "last_india_year": "FY2024-25"}

    def test_an_mca_filer_gets_its_spend_themes_and_where_the_years_come_from(self):
        text = worker.request({"name": "Acme Ltd", "category": "indian_csr", "cin": "U00000MH2000PLC000000",
                               "csr_spend_3y_avg_cr": Decimal("2.597"), "signals": self.MCA})
        assert "average ₹2.60 crore a year over three years, the latest for FY2024-25." in text
        assert "MCA lists its CSR work under: education, health care." in text
        assert "do not look for them on mca.gov.in or csr.gov.in" in text
        assert text.endswith("Research this one organisation only and report back.")

    def test_no_spend_sentence_without_a_positive_average(self):
        for avg in (None, 0, "0", "n/a"):
            text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None,
                                   "csr_spend_3y_avg_cr": avg, "signals": self.MCA})
            assert "₹" not in text and "loaded from MCA data separately" in text

    def test_the_spend_sentence_drops_a_missing_year(self):
        text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None, "csr_spend_3y_avg_cr": "1.5",
                               "signals": {"sources": ["mca_csr"]}})
        assert "average ₹1.50 crore a year over three years." in text

    def test_themes_that_are_not_a_list_are_left_out(self):
        for themes in (None, [], "education"):
            text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None,
                                   "csr_spend_3y_avg_cr": "1.5", "signals": {**self.MCA, "themes": themes}})
            assert "lists its CSR work" not in text

    def test_a_row_not_from_mca_gets_no_mca_lines(self):
        text = worker.request({"name": "Sweden", "category": "bilateral_multilateral", "cin": None,
                               "csr_spend_3y_avg_cr": None, "signals": {"sources": ["oecd_philanthropy"]}})
        assert "MCA" not in text and "mca.gov.in" not in text

    def test_every_request_says_no_staff_files(self):
        text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None, "signals": {}})
        assert "No staff files are chosen for this run" in text

    def test_summaries_are_read_from_task_results_only(self):
        from langchain_core.messages import AIMessage, ToolMessage

        state = {"messages": [
            AIMessage("hi"),
            ToolMessage(json.dumps({"slug": "acme-ltd", "fact_count": 3}), tool_call_id="1", name="task"),
            ToolMessage("not json", tool_call_id="2", name="task"),
            ToolMessage(json.dumps({"slug": "x"}), tool_call_id="3", name="read_file"),
        ]}
        assert [s["slug"] for s in worker.summaries(state)] == ["acme-ltd"]


class TestScoutMemory:
    async def test_a_row_s_thread_is_dropped_when_it_ends(self, monkeypatch):
        from langgraph.checkpoint.memory import InMemorySaver

        scout = worker.Scout.__new__(worker.Scout)
        scout.saver = InMemorySaver()
        dropped = []
        monkeypatch.setattr(scout.saver, "delete_thread", dropped.append)

        async def boom(text, config):
            raise RuntimeError("cut off")

        monkeypatch.setattr(scout, "_until_done", boom)
        with pytest.raises(RuntimeError):
            await scout.research({"pool_funder_id": "acme--indian_csr", "attempts": 2, "name": "Acme",
                                  "category": "indian_csr", "cin": None, "signals": {}})
        assert dropped == ["funder-pool-acme--indian_csr-2"]


class TestVerdict:
    @pytest.mark.parametrize(("status", "expected"), [
        ("complete", "done"), ("partial", "done"), ("not_found", "needs_review"), ("wrong_entity", "needs_review")])
    def test_only_research_that_found_the_funder_is_done(self, status, expected):
        assert job.verdict({"status": status})[0] == expected

    def test_a_website_match_is_recorded_as_an_identifier(self):
        assert job.method("website") == "identifier"
        assert job.method("exact") == "exact"


class TestPick:
    def _r(self, slug, name, status="partial", cin=None):
        return {"slug": slug, "entity_name": name, "status": status, "cin": cin}

    def test_the_row_s_own_funder_beats_a_parent_with_a_cin(self):
        saved = [self._r("acme-ltd", "Acme Ltd", cin="L1"), self._r("acme-foundation", "Acme Foundation")]
        assert job.pick(saved, "acme foundation")["slug"] == "acme-foundation"

    def test_wrong_entity_is_passed_over_and_a_cin_preferred_otherwise(self):
        saved = [self._r("a", "Acme", "wrong_entity", "L9"), self._r("b", "Acme"), self._r("c", "Acme", cin="L2")]
        assert job.pick(saved, "Acme")["slug"] == "c"

    def test_the_canonical_name_counts_as_a_match(self):
        saved = [{"slug": "g", "entity_name": "Acme Group", "canonical_name": "Other", "status": "complete", "cin": "L9"},
                 {"slug": "l", "entity_name": "Acme Limited", "canonical_name": "Acme Ltd", "status": "partial",
                  "cin": None}]
        assert job.pick(saved, "Acme Ltd")["slug"] == "l"

    def test_several_researched_and_none_named_picks_no_cin(self):
        saved = [self._r("g", "Acme Group", cin="L9"), self._r("f", "Acme Foundation")]
        picked = job.pick(saved, "Acme Ltd")
        assert picked["cin"] is None and job.verdict(picked)[0] == "needs_review"

    @pytest.mark.parametrize("spelling", [
        "Acme Limited", "ACME LTD.", "M/s Acme Pvt. Ltd.", "The Acme Co. Ltd", "Acme Ltd (Mumbai)"])
    def test_the_row_s_own_research_is_named_under_another_spelling(self, spelling):
        saved = [self._r("g", "Acme Group", cin="L9"), self._r("own", spelling, cin="L1")]
        assert job.pick(saved, "Acme Ltd")["slug"] == "own"

    @pytest.mark.parametrize("other", ["Acme Group", "Acme Foundation", "Acme Holdings Ltd", "Acme India Ltd"])
    def test_a_parent_or_sibling_is_never_named(self, other):
        assert job.named([self._r("p", other, cin="L9")], "Acme Ltd") == []

    def test_a_bracketed_name_is_named_by_its_outer_name(self):
        assert job.named([self._r("k", "Knowledge Trust")], "Knowledge Trust (KT)")

    @pytest.mark.parametrize(("research", "row"), [
        ("Acme Foundation (Acme Ltd)", "Acme Ltd"), ("Acme Ltd", "Acme Foundation (Acme Ltd)")])
    def test_a_parent_named_in_brackets_is_never_the_row_s(self, research, row):
        assert job.named([self._r("p", research)], row) == []

    @pytest.mark.parametrize("other", ["Acme Inc", "Acme Corporation", "Acme PLC", "Acme Ltd (Pune)"])
    def test_a_foreign_form_or_another_bracket_is_another_company(self, other):
        assert job.named([self._r("p", other)], "Acme Ltd (Mumbai)" if "(" in other else "Acme Ltd") == []

    def test_an_indian_corporation_matches_its_own_abbreviation(self):
        assert job.named([self._r("h", "Acme Petroleum Corpn. Limited")], "Acme Petroleum Corporation Ltd")

    def test_a_non_latin_name_with_a_generic_english_word_matches_only_itself(self):
        assert job.named([self._r("b", "बीटा Foundation")], "अक्मे Foundation") == []
        assert job.named([self._r("a", "अक्मे Foundation")], "अक्मे foundation")

    def test_a_name_with_no_latin_words_still_matches_itself(self):
        assert job.named([self._r("h", "अक्मे")], "अक्मे") and not job.named([self._r("h", "अक्मे")], "बीटा")

    def test_one_research_under_another_spelling_is_still_the_row_s(self):
        assert job.pick([self._r("l", "Acme Limited", cin="L1")], "Acme Ltd")["cin"] == "L1"

    def test_one_research_with_several_identity_findings_is_still_the_row_s(self):
        saved = [self._r("l", "Acme Limited"), self._r("l", "Acme Limited", cin="L1")]
        assert job.pick(saved, "Acme Ltd")["cin"] == "L1"


class TestSeparateFilers:
    @pytest.fixture(autouse=True)
    def _names_off(self, monkeypatch):
        async def name_only(name, ids, pool=None):
            return None
        monkeypatch.setattr(job.identity, "name_only", name_only)

    class _Pool:
        def __init__(self, filers):
            self.filers, self.asked = filers, 0

        def connection(self):
            pool = self

            class _Conn:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                async def execute(self, sql, params):
                    pool.asked += 1

                    class _Cur:
                        async def fetchall(self):
                            return [{"funder_id": i} for i in params[0] if i in pool.filers]
                    return _Cur()
            return _Conn()

    def _row(self, sources=("mca_csr",), spend=3.0):
        return {"name": "Sapat International", "cin": None, "csr_spend_3y_avg_cr": spend,
                "signals": {"sources": list(sources)}}

    def _match(self, *ids):
        return job.Match(method="trigram", score=0.82,
                         candidates=[{"id": i, "name": f"funder {i}"} for i in ids])

    async def test_two_recent_mca_filers_are_different_funders(self):
        verdict, same = await job.same_or_not(self._Pool({7}), self._row(), self._match(7))
        assert verdict.decision == "DIFFERENT" and same is None

    async def test_query_also_asks_which_candidates_the_pool_created_from_mca_filers(self):
        assert "FROM funder_pool" in job.RECENT_FILERS and job.RECENT_FILERS.count("ANY(%s)") == 2
        assert "ingest_status = 'done'" in job.RECENT_FILERS

    async def test_a_candidate_without_recent_returns_may_be_a_rename_and_waits(self):
        verdict, _ = await job.same_or_not(self._Pool({7}), self._row(), self._match(7, 8))
        assert verdict.decision == "UNSURE"

    @pytest.mark.parametrize("row", [{"sources": ()}, {"spend": 0}, {"spend": None}])
    async def test_a_pooled_row_not_filing_recently_waits_without_a_query(self, row):
        pool = self._Pool({7})
        verdict, _ = await job.same_or_not(pool, self._row(**row), self._match(7))
        assert verdict.decision == "UNSURE" and pool.asked == 0


class TestNameOnly:
    class _Pool:
        def __init__(self, rows):
            self.rows, self.params = rows, None

        def connection(self):
            pool = self

            class _Conn:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                async def execute(self, sql, params):
                    pool.params = params

                    class _Cur:
                        async def fetchall(self):
                            return pool.rows
                    return _Cur()
            return _Conn()

    @pytest.fixture
    def model(self, monkeypatch):
        seen = SimpleNamespace(messages=None, reply=None, scores=[], spec="anthropic:claude-sonnet-5-5")

        class Model:
            def with_structured_output(self, schema, method):
                return self

            async def ainvoke(self, messages):
                seen.messages = messages
                if isinstance(seen.reply, Exception):
                    raise seen.reply
                return seen.reply
        monkeypatch.setattr(identity, "get_settings", lambda: SimpleNamespace(identity_model=seen.spec))
        monkeypatch.setattr(identity, "resolve_model", lambda spec: Model())
        monkeypatch.setattr(identity, "score_answer", lambda name, value, comment=None: seen.scores.append(
            (name, value)))
        return seen

    HELD = [{"id": 3, "name": "Acme Steel Ltd", "aliases": [], "cin": "L1", "website": None, "type": "csr_company"}]

    async def test_every_candidate_in_one_call_and_a_score(self, model):
        model.reply = identity.NameVerdict(verdict="related", candidate_id=3, confidence=0.8, reason="its trust.")
        pool = self._Pool(self.HELD)
        out = await identity.name_only("Acme Charitable Trust", [3], pool)
        assert out.verdict == "related" and pool.params == ([3],)
        assert model.scores == [("identity_verdict", 0.75)]
        user = model.messages[1][1]
        assert "id=3; name=Acme Steel Ltd; cin=L1; type=csr_company" in user and "aliases" not in user

    async def test_off_a_failed_or_unread_call_and_no_candidate_left_are_none(self, model):
        model.spec = ""
        assert await identity.name_only("Acme", [3], self._Pool(self.HELD)) is None
        model.spec, model.reply = "anthropic:claude-sonnet-5-5", RuntimeError("overloaded")
        assert await identity.name_only("Acme", [3], self._Pool(self.HELD)) is None
        model.reply = None  # an answer the parser could not read
        assert await identity.name_only("Acme", [3], self._Pool(self.HELD)) is None
        model.reply = identity.NameVerdict(verdict="different", confidence=1.0)
        assert await identity.name_only("Acme", [3], self._Pool([])) is None
        assert model.scores == []


    ORGS = [{"id": 7, "name": "Asha Trust", "aliases": [], "website": None, "state": "Assam",
             "registered_address": "Guwahati", "identifiers": {"csr1": "CSR0001"}}]

    async def test_orgs_get_the_ngo_prompt_their_identifiers_and_what_the_list_knows(self, model):
        model.reply = identity.NameVerdict(verdict="different", candidate_id=None, confidence=0.95, reason="states.")
        pool = self._Pool(self.ORGS)
        out = await identity.name_only("Asha Trust", [7], pool, table="orgs",
                                       known={"state": "Kerala", "csr1": None})
        system, user = model.messages[0][1], model.messages[1][1]
        assert out.verdict == "different" and system == identity.NAME_PROMPTS["orgs"]
        assert "CSR-1" in system and "state" in system
        assert "state=Assam" in user and "csr1" in user and "Known about it: state=Kerala" in user
        assert "is_public" in identity.CANDIDATES["orgs"]

    async def test_a_funder_message_is_unchanged(self, model):
        model.reply = identity.NameVerdict(verdict="unsure")
        await identity.name_only("Acme", [3], self._Pool(self.HELD))
        assert model.messages[0][1] == identity.NAME_PROMPT
        assert model.messages[1][1] == ("Name from the list: Acme\n\nCandidates:\n"
                                        "- id=3; name=Acme Steel Ltd; cin=L1; type=csr_company")


class TestResearchPromptScope:
    def test_no_staff_file_is_a_gap_when_none_were_chosen(self):
        from importlib.resources import files

        prompt = (files("app.ingest") / "prompts" / "entity_researcher.md").read_text(encoding="utf-8")
        assert "never a gap's source and never a reason for `partial`" in prompt
        assert "was not selected" not in prompt
        skill = (files("app.ingest") / "skills" / "research" / "funder-intake-research" / "SKILL.md").read_text(
            encoding="utf-8")
        assert "When your task gives the CIN, open no company-data site" in skill
        assert "Sangam loads the MCA figures separately, skip this step" in skill
