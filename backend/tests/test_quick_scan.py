"""Quick scan: a funder Sangam lacks, read from two searches into Scout's findings and scored by match-v3."""

from __future__ import annotations

import asyncio
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.ask import middleware as mw
from app.ask.tools import matching_tools
from app.core.security import chat_user_id
from app.ingest.taxonomy import TAG_SLUGS
from app.matching import rules, scan
from app.matching.rules import FunderProfile, Location, OrgProfile, Places
from app.repositories import matching, quick_scan
from app.repositories.matching import Taxonomy

THEME = next(c for c, s in TAG_SLUGS["themes"].items() if s.startswith("theme-"))
POP = next(iter(TAG_SLUGS["populations"]))
SUB = next(c for c, s in TAG_SLUGS["themes"].items()
           if s.startswith("sub_theme-") and c != THEME)
URL = "https://funder.example.org/about"
QUOTE = "The foundation supports community organisations working with children in Assam."

TAX = Taxonomy([
    {"id": 1, "slug": "domain-x", "label": "X", "kind": "domain", "parent_id": None},
    {"id": 2, "slug": TAG_SLUGS["themes"][THEME], "label": "Theme", "kind": "theme", "parent_id": 1},
    {"id": 3, "slug": TAG_SLUGS["themes"][SUB], "label": "Sub", "kind": "sub_theme", "parent_id": 2},
], [])
PLACES = Places([Location(1, "country", "India", None), Location(10, "state", "Assam", 1),
                 Location(11, "district", "Kamrup", 10), Location(20, "state", "Goa", 1)])


def _scan(**over) -> scan.Scan:
    cite = {"quote": QUOTE, "url": URL}
    data = {
        "is_this_funder": True, "canonical_name": "Example Foundation", "funder_type": "private_foundation",
        "identity": cite, "themes": [THEME, "not-a-code"], "themes_quote": cite,
        "grant_min": {**cite, "value": 15, "unit": "lakh", "text": "Rs 15 lakh"},
        "grant_max": {**cite, "value": 20, "unit": "lakh", "text": "Rs 20 lakh"},
        "places": [{**cite, "state": "Assam", "district": "Kamrup"}, {**cite, "state": "Atlantis"},
                   {**cite, "state": "Goa", "url": "https://elsewhere.example.com/"}],
        "eligibility": {"quote": "Registered Indian NGOs with 12A and 80G may apply for a grant.", "url": URL},
    }
    return scan.Scan.model_validate({**data, **over})


class TestName:
    @pytest.mark.parametrize("name", ["https://evil.example/x", "www.x.org", "a@b.org", "x" * 121, "  "])
    def test_anything_but_a_name_is_refused(self, name):
        assert scan.name_problem(name)

    def test_a_name_passes(self):
        assert scan.name_problem("Azim Premji Foundation") is None


class TestFindings:
    def test_each_fact_becomes_one_of_scouts_findings(self):
        found = scan.findings("Example", _scan(), {URL})
        concepts = [f["concept"] for f in found]
        assert concepts.count("identity") == 2 and "eligibility_guideline" in concepts
        assert [f["state"] for f in found if f["concept"] == "stated_geography"] == ["Assam", "Atlantis"]

    def test_a_fact_from_a_page_the_search_did_not_return_is_dropped(self):
        found = scan.findings("Example", _scan(), {URL})
        assert all(f["source_url"] == URL for f in found)

    def test_a_fact_scout_would_refuse_is_dropped_alone(self):
        found = scan.findings("Example", _scan(eligibility={"quote": "too short", "url": URL}), {URL})
        assert "eligibility_guideline" not in {f["concept"] for f in found}
        assert "identity" in {f["concept"] for f in found}

    def test_a_partial_brief_leaves_every_other_concept_not_reached(self):
        found = scan.findings("Example", _scan(), {URL})
        brief = scan.brief("Example", _scan(), found, [URL])
        assert brief.status == "partial" and brief.stopped_reason == scan.QUICK_SCAN
        reached = {g.concept for g in brief.gaps if g.reason == "not_reached"}
        assert {"csr_spend", "partner", "rfp"} <= reached


class TestProfile:
    def test_the_profile_is_what_a_held_funder_with_these_facts_would_load(self):
        found = scan.findings("Example", _scan(), {URL})
        funder, unplaced = scan.profile("Example Foundation", found, TAX, PLACES)
        assert funder.id == 0 and funder.funder_type == "private_foundation"
        assert funder.grant_size_min == Decimal(1500000) and funder.grant_size_max == Decimal(2000000)
        assert funder.location_ids == {11}
        assert unplaced == ["Atlantis"]
        assert TAG_SLUGS["themes"][THEME] in funder.themes.themes

    def test_what_was_not_found_stays_unknown(self):
        found = scan.findings("Example", _scan(grant_min=None, grant_max=None, funder_type=None), {URL})
        funder, _ = scan.profile("Example", found, TAX, PLACES)
        assert funder.grant_size_min is None and funder.funder_type is None and funder.india_csr is None

    def test_populations_and_a_recent_year_of_giving_reach_the_rules(self):
        found = scan.findings("Example", _scan(populations=[POP], annual_giving={
            "quote": "In FY2024-25 the foundation spent Rs 12 crore on its programmes.", "url": URL, "value": 12,
            "unit": "crore", "text": "Rs 12 crore", "fiscal_year": "FY2024-25"}), {URL})
        funder, _ = scan.profile("Example", found, TAX, PLACES)
        assert funder.population == {TAG_SLUGS["populations"][POP]} and funder.spend == [(0, "FY2024-25")]
        assert any("gave Rs 12 crore in FY2024-25" in line for line in scan.facts(found, []))

    def test_a_scouts_findings_without_a_state_are_skipped_not_fatal(self):
        found = [{"concept": "partner", "name": "Acme", "source_url": URL},
                 {"concept": "stated_geography", "state": "Bihar", "source_url": URL}]
        assert scan.facts(found, []) == ["- says it works in Bihar (source: funder.example.org)"]
        scan.profile("Example", found, TAX, PLACES)

    def test_money_from_a_directory_or_the_press_is_left_out(self):
        elsewhere = "https://csrbox.org/funder"
        found = scan.findings("Example", _scan(
            grant_min={"quote": QUOTE, "url": elsewhere, "value": 100, "unit": "crore", "text": "Rs 100 crore"},
            grant_max=None, annual_giving={"quote": QUOTE, "url": elsewhere, "value": 100, "unit": "crore",
                                           "text": "Rs 100 crore", "fiscal_year": "FY2024-25"}), {URL, elsewhere})
        funder, _ = scan.profile("Example", found, TAX, PLACES)
        assert funder.grant_size_min is None and funder.spend == []

    def test_the_funders_own_site_is_trusted_with_money(self):
        assert scan.trusted_money("https://csr.example.com/report", "https://www.example.com")
        assert not scan.trusted_money("https://csrbox.org/x", "https://www.example.com")

    def test_a_scanned_funder_with_no_place_is_unknown_on_geography_not_zero(self):
        found = scan.findings("Example", _scan(places=[]), {URL})
        funder, _ = scan.profile("Example", found, TAX, PLACES)
        org = OrgProfile(id=9, name="KABIL", location_ids={11})
        assert rules.geography(org, funder, PLACES).criterion.points is None
        held = FunderProfile(id=1, name="Held", funder_type=None, india_csr=None)
        assert rules.geography(org, held, PLACES).criterion.points == 0

    def test_a_scan_never_adds_a_place(self):
        assert scan.place_id(PLACES, "assam", None) == 10
        assert scan.place_id(PLACES, "Assam", "Kamrup District") == 11
        assert scan.place_id(PLACES, "Assam", "Nowhere") is None
        assert scan.place_id(PLACES, "India", None) == 1


class TestRead:
    async def test_the_search_keeps_only_web_pages(self, monkeypatch):
        class Tavily:
            def __init__(self, **kw):
                pass

            async def ainvoke(self, query):
                return {"results": [{"url": URL}, {"url": "javascript:alert(1)"}, "junk"]}

        monkeypatch.setattr(scan, "TavilySearch", Tavily)
        assert await scan.search("Example", "k") == [{"url": URL}]

    async def test_both_searches_run_and_a_page_is_read_once(self, monkeypatch):
        asked = []

        class Tavily:
            def __init__(self, **kw):
                assert kw["search_depth"] == "basic"

            async def ainvoke(self, query):
                asked.append(query["query"])
                return {"results": [{"url": URL}] + [{"url": f"{URL}/{len(asked)}-{i}"} for i in range(5)]}

        monkeypatch.setattr(scan, "TavilySearch", Tavily)
        out = await scan.search("Example", "k")
        assert len(asked) == 2 and all(q.startswith("Example ") for q in asked)
        assert [r["url"] for r in out].count(URL) == 1 and len(out) == scan.PAGES

    async def test_a_reply_that_fails_the_schema_is_kept_field_by_field(self):
        raw = AIMessage("", tool_calls=[{"name": "Scan", "id": "r1", "args": {
            "is_this_funder": True, "funder_type": "not-a-type", "canonical_name": "Example Foundation"}}])

        seen = {}

        class Model:
            def with_structured_output(self, schema, **kw):
                return self

            def with_config(self, **kw):
                seen.update(kw)
                return self

            async def ainvoke(self, messages):
                return {"parsed": None, "raw": raw}

        out = await scan.read(Model(), "Example", [{"url": URL, "raw_content": "text"}])
        assert out.is_this_funder and out.canonical_name == "Example Foundation" and out.funder_type is None
        assert seen == {"metadata": scan.QUIET}


class TestLenient:
    def test_one_bad_place_drops_itself_not_the_read(self):
        out = scan.lenient({"is_this_funder": True, "funder_type": "private_foundation",
                            "places": [{"quote": QUOTE, "url": URL, "state": "Assam"}, {"state": 3}]})
        assert out.funder_type == "private_foundation" and [p.state for p in out.places] == ["Assam"]


def _tool_env(monkeypatch, *, may_run=True, held=None, prior=None, today=0, read=None, taken=False, held_after=None):
    calls = SimpleNamespace(saved=[], searched=0, claimed=[], held_checks=0)

    async def _may_run(pool, user, org_id):
        return may_run

    async def _held(pool, name, website=None):
        calls.held_checks += 1
        return held if calls.held_checks == 1 else held_after

    async def _load(pool, org_id, ids, **kw):
        return OrgProfile(id=9, name="KABIL", location_ids={11}, themes=TAX.themes([2])), [], PLACES

    async def _recent(pool, slugs, reason):
        return prior

    async def _today(pool, reason):
        return today

    async def _search(name, key):
        calls.searched += 1
        return [{"url": URL, "title": "About", "raw_content": "text"}]

    async def _read(model, name, results):
        return read or _scan()

    async def _claim(pool, name, kind, slug, reason, user):
        calls.claimed.append((slug, kind))
        return None if taken else 41

    async def _finish(pool, row, research):
        calls.saved.append((calls.claimed[-1][0], research.status))

    async def _taxonomy(pool, **kw):
        return TAX

    monkeypatch.setattr(matching_tools, "get_pool", lambda: None)
    monkeypatch.setattr(matching_tools, "resolve_model", lambda spec: None)
    monkeypatch.setattr(matching_tools, "get_settings",
                        lambda: SimpleNamespace(sql_timeout_ms=5000, quick_scan_daily_cap=5, tavily_api_key="k",
                                                utility_model="anthropic:x"))
    for target, name, fn in ((matching, "may_run", _may_run), (quick_scan, "held_funder", _held),
                             (matching, "load", _load), (quick_scan, "recent_brief", _recent),
                             (quick_scan, "scans_today", _today), (scan, "search", _search), (scan, "read", _read),
                             (quick_scan, "claim", _claim), (quick_scan, "finish", _finish), (matching, "taxonomy", _taxonomy)):
        monkeypatch.setattr(target, name, fn)
    return calls


async def _run(name="Example Foundation"):
    token = chat_user_id.set("00000000-0000-0000-0000-000000000009")
    try:
        return await matching_tools.quick_scan_funder.ainvoke({"funder_name": name, "org_id": 9})
    finally:
        chat_user_id.reset(token)


class TestTool:
    async def test_it_scores_the_scan_and_keeps_the_brief(self, monkeypatch):
        calls = _tool_env(monkeypatch)
        out = await _run()
        assert out.startswith("Quick scan · ") and "quick_scan" not in out.splitlines()[0] and "not in Sangam" in out and "judged on" in out and "source: funder.example.org" in out
        assert "[funder:0]" not in out
        assert calls.saved == [("example-foundation", "partial")]

    async def test_a_recent_brief_is_reused_with_no_search(self, monkeypatch):
        found = scan.findings("Example", _scan(), {URL})
        calls = _tool_env(monkeypatch, prior={"findings": found, "canonical_name": "Example Foundation",
                                              "entity_name": "Example", "researched_on": date(2026, 12, 1),
                                              "status": "partial"})
        out = await _run()
        assert calls.searched == 0 and not calls.saved and "01 Dec 2026" in out

    async def test_a_held_funder_goes_to_compare_fit(self, monkeypatch):
        calls = _tool_env(monkeypatch, held={"id": 7, "name": "Example Foundation", "method": "exact"})
        out = await _run()
        assert "compare_fit(9, [7])" in out and calls.searched == 0

    @pytest.mark.parametrize("env, name, says", [
        ({"may_run": False}, "Example", "refused"),
        ({}, "https://evil.example", "refused"),
        ({"today": 5}, "Example", "used up"),
        ({"prior": {"status": "wrong_entity", "canonical_name": None, "website": None}}, "Example", "today found no usable facts"),
    ])
    async def test_it_refuses_without_searching(self, monkeypatch, env, name, says):
        calls = _tool_env(monkeypatch, **env)
        out = await _run(name)
        assert says in out and not calls.saved and calls.searched == 0

    @pytest.mark.parametrize("read, status, says", [
        (_scan(is_this_funder=False), "wrong_entity", "different organisation"),
        (_scan(identity=None, grant_min=None, grant_max=None, places=[], eligibility=None), "not_found",
         "found none of the facts"),
    ])
    async def test_a_search_that_finds_nothing_still_counts_toward_the_cap(self, monkeypatch, read, status, says):
        calls = _tool_env(monkeypatch, read=read)
        out = await _run("Example")
        assert says in out and calls.saved == [("example", status)]

    async def test_a_scan_that_runs_long_stops_but_was_claimed_so_it_counts(self, monkeypatch):
        calls = _tool_env(monkeypatch)
        monkeypatch.setattr(scan, "SCAN_SECONDS", 0.01)

        async def slow(name, key):
            await asyncio.sleep(1)

        monkeypatch.setattr(scan, "search", slow)
        out = await _run()
        assert "did not finish" in out and not calls.saved and calls.claimed == [("example-foundation", "funder")]

    async def test_a_name_with_a_row_today_that_is_not_a_scan_is_not_searched(self, monkeypatch):
        calls = _tool_env(monkeypatch, taken=True)
        out = await _run()
        assert "already on file and is not a quick scan" in out and calls.searched == 0 and not calls.saved

    async def test_a_funder_found_only_by_the_name_on_its_site_goes_to_compare_fit(self, monkeypatch):
        calls = _tool_env(monkeypatch, held_after={"id": 7, "name": "Example Foundation", "method": "name"})
        out = await _run("EF")
        assert "compare_fit(9, [7])" in out and "[funder:7]" in out and calls.saved == [("ef", "not_found")]

    async def test_a_repeat_after_that_match_gets_the_same_pointer(self, monkeypatch):
        calls = _tool_env(monkeypatch, held_after={"id": 7, "name": "Example Foundation", "method": "name"},
                          prior={"status": "not_found", "canonical_name": "Example Foundation",
                                 "website": "https://example.org"})
        out = await _run("EF")
        assert "compare_fit(9, [7])" in out and calls.searched == 0

    async def test_a_repeat_after_a_wrong_entity_read_never_points_at_the_other_funder(self, monkeypatch):
        _tool_env(monkeypatch, held_after={"id": 7, "name": "Other Foundation", "method": "name"},
                  prior={"status": "wrong_entity", "canonical_name": "Other Foundation", "website": None})
        out = await _run("EF")
        assert "[funder:7]" not in out and "found no usable facts" in out

    async def test_a_name_in_another_script_is_keyed_by_a_hash_not_an_empty_slug(self, monkeypatch):
        calls = _tool_env(monkeypatch)
        await _run("अज़ीम प्रेमजी फाउंडेशन")
        key = calls.claimed[0][0]
        assert key.startswith("scan-") and key != scan.slug("टाटा ट्रस्ट")

    async def test_the_brief_is_filed_under_the_name_typed_so_a_repeat_finds_it(self, monkeypatch):
        calls = _tool_env(monkeypatch, read=_scan(canonical_name="Azim Premji Foundation"))
        await _run("Premji Foundation")
        assert calls.saved == [("premji-foundation", "partial")]

    async def test_no_placeholder_id_reaches_ask(self, monkeypatch):
        _tool_env(monkeypatch, read=_scan(annual_giving={
            "quote": "In FY2024-25 the foundation spent Rs 12 crore on its programmes.", "url": URL, "value": 12,
            "unit": "crore", "text": "Rs 12 crore", "fiscal_year": "FY2024-25"}))
        out = await _run()
        assert "[funder:0]" not in out and "[activity:0]" not in out

    async def test_it_never_raises(self, monkeypatch):
        _tool_env(monkeypatch)

        async def boom(name, key):
            raise RuntimeError("search down")

        monkeypatch.setattr(scan, "search", boom)
        assert (await _run()).startswith("quick_scan_funder failed: RuntimeError")


class TestOneScanPerQuestion:
    def _call(self, i):
        return AIMessage("", tool_calls=[{"name": "quick_scan_funder", "args": {}, "id": f"s{i}"}])

    def test_the_first_runs_and_a_second_is_refused(self):
        messages = [HumanMessage("q"), self._call(1), self._call(2)]
        assert mw.quick_scan_refusal(messages, {"id": "s1"}) is None
        assert "once per question" in mw.quick_scan_refusal(messages, {"id": "s2"})

    def test_a_new_question_may_scan_again(self):
        messages = [HumanMessage("q"), self._call(1), HumanMessage("q2"), self._call(2)]
        assert mw.quick_scan_refusal(messages, {"id": "s2"}) is None


class TestSlug:
    def test_a_plain_name_keeps_its_slug_and_the_same_name_the_same_hash(self):
        assert scan.slug("Azim Premji Foundation") == "azim-premji-foundation"
        assert scan.slug("टाटा ट्रस्ट") == scan.slug("  टाटा   ट्रस्ट ") != scan.slug("अज़ीम प्रेमजी")

    def test_a_name_mixing_scripts_is_hashed_so_it_does_not_share_a_slug_with_another(self):
        a, b = scan.slug("आशा Trust"), scan.slug("प्रथम Trust")
        assert a.startswith("scan-") and b.startswith("scan-") and a != b

    def test_a_name_too_long_to_keep_whole_is_hashed_not_cut(self):
        a, b = "Foundation " * 9 + "North", "Foundation " * 9 + "South"
        assert scan.slug(a).startswith("scan-") and scan.slug(a) != scan.slug(b)
