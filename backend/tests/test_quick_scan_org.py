"""Quick scan of an organisation Sangam lacks, and a funder scan scored for an organisation described in chat."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.ask import middleware as mw
from app.ask.tools import matching_tools
from app.core.security import chat_user_id
from app.db.pool import agent_caller
from app.ingest.taxonomy import TAG_SLUGS
from app.matching import scan, scan_org
from app.repositories import matching, quick_scan
from app.repositories.matching import Described
from tests.test_quick_scan import PLACES, QUOTE, TAX, THEME, URL, _scan, _tool_env

POP = next(iter(TAG_SLUGS["populations"]))
POPS = {TAG_SLUGS["populations"][POP]: 40}
USER = "00000000-0000-0000-0000-000000000009"


def _org_scan(**over) -> scan_org.OrgScan:
    cite = {"quote": QUOTE, "url": URL}
    data = {"is_this_org": True, "canonical_name": "Example Trust", "identity": cite, "themes": [THEME],
            "populations": [POP], "themes_quote": cite,
            "places": [{**cite, "state": "Assam", "district": "Kamrup"}, {**cite, "state": "Atlantis"},
                       {**cite, "state": "Goa", "url": "https://elsewhere.example.com/"}]}
    return scan_org.OrgScan.model_validate({**data, **over})


class TestIds:
    def test_findings_become_compare_fits_ids_and_unknown_places_are_named(self):
        found = scan_org.findings("Example", _org_scan(), {URL})
        assert scan_org.ids(found, TAX, POPS, PLACES) == ([11], [2], [40], ["Atlantis"])

    def test_a_fact_from_a_page_not_searched_is_dropped(self):
        found = scan_org.findings("Example", _org_scan(), {URL})
        assert "Goa" not in {f.get("state") for f in found}

    def test_a_brief_is_an_org_brief_marked_as_a_quick_scan(self):
        brief = scan_org.brief("Example", _org_scan(), scan_org.findings("Example", _org_scan(), {URL}), [URL])
        assert brief.entity_kind == "org" and brief.stopped_reason == scan_org.QUICK_SCAN_ORG


def _org_env(monkeypatch, *, may_scan=True, held=None, prior=None, today=0, read=None, taken=False, held_after=None):
    calls = SimpleNamespace(saved=[], searched=0, reasons=None, claimed=[], held_checks=0)

    async def _may_scan(pool, user):
        return may_scan

    async def _held(pool, name, website=None):
        calls.held_checks += 1
        return held if calls.held_checks == 1 else held_after

    async def _recent(pool, slugs, reason, kind="funder"):
        assert kind == "org" and reason == scan_org.QUICK_SCAN_ORG
        return prior

    async def _today(pool, reasons):
        calls.reasons = reasons
        return today

    async def _search(name, key, queries=scan.QUERIES):
        assert queries == scan_org.QUERIES
        calls.searched += 1
        return [{"url": URL, "title": "About", "raw_content": "text"}]

    async def _read(model, name, results):
        return read or _org_scan()

    async def _claim(pool, name, kind, slug, reason, user):
        calls.claimed.append((slug, kind))
        return None if taken else 41

    async def _finish(pool, row, research):
        calls.saved.append((calls.claimed[-1][0], research.status))

    async def _reference(pool, **kw):
        return TAX, PLACES, POPS

    monkeypatch.setattr(matching_tools, "get_pool", lambda: None)
    monkeypatch.setattr(matching_tools, "resolve_model", lambda spec: None)
    monkeypatch.setattr(matching_tools, "get_settings",
                        lambda: SimpleNamespace(sql_timeout_ms=5000, quick_scan_daily_cap=5, tavily_api_key="k",
                                                utility_model="anthropic:x"))
    for target, name, fn in ((matching, "may_scan", _may_scan), (quick_scan, "held_org", _held),
                             (quick_scan, "recent_brief", _recent), (quick_scan, "scans_today", _today),
                             (scan, "search", _search), (scan_org, "read", _read),
                             (quick_scan, "claim", _claim), (quick_scan, "finish", _finish),
                             (matching, "scan_reference", _reference)):
        monkeypatch.setattr(target, name, fn)
    return calls


async def _run_org(name="Example Trust"):
    token = chat_user_id.set(USER)
    try:
        return await matching_tools.quick_scan_org.ainvoke({"org_name": name})
    finally:
        chat_user_id.reset(token)


class TestOrgTool:
    async def test_it_returns_the_facts_and_the_ids_for_compare_fit(self, monkeypatch):
        calls = _org_env(monkeypatch)
        out = await _run_org()
        assert out.startswith("Quick scan · ") and "quick_scan" not in out.splitlines()[0] and "not in Sangam" in out and "source: funder.example.org" in out
        assert "places=[11] themes=[2] populations=[40]" in out
        assert calls.saved == [("example-trust", "partial")]
        assert calls.reasons == scan_org.ALL_SCANS

    async def test_a_held_org_goes_to_compare_fit(self, monkeypatch):
        calls = _org_env(monkeypatch, held={"id": 4, "name": "Example Trust", "method": "exact"})
        out = await _run_org()
        assert "compare_fit(org_id=4)" in out and calls.searched == 0

    async def test_no_place_or_theme_found_asks_the_user(self, monkeypatch):
        _org_env(monkeypatch, read=_org_scan(themes=[], populations=[], places=[{"quote": QUOTE, "url": URL,
                                                                                 "state": "Atlantis"}]))
        out = await _run_org()
        assert "Ask the user where and on what it works" in out and "places=" not in out

    @pytest.mark.parametrize("env, name, says", [
        ({"may_scan": False}, "Example", "refused"),
        ({}, "www.example.org", "refused"),
        ({"today": 5}, "Example", "used up"),
        ({"prior": {"status": "not_found", "canonical_name": None, "website": None}}, "Example", "found nothing usable"),
    ])
    async def test_it_refuses_without_searching(self, monkeypatch, env, name, says):
        calls = _org_env(monkeypatch, **env)
        out = await _run_org(name)
        assert says in out and not calls.saved and calls.searched == 0

    async def test_a_different_organisation_is_kept_for_the_cap_and_not_matched(self, monkeypatch):
        calls = _org_env(monkeypatch, read=_org_scan(is_this_org=False))
        out = await _run_org("Example")
        assert "found nothing about its work" in out and calls.saved == [("example", "wrong_entity")]

    async def test_a_name_with_a_row_today_that_is_not_a_scan_is_not_searched(self, monkeypatch):
        calls = _org_env(monkeypatch, taken=True)
        out = await _run_org()
        assert "already on file and is not a quick scan" in out and calls.searched == 0 and not calls.saved

    async def test_an_org_found_only_by_the_name_on_its_site_goes_to_compare_fit(self, monkeypatch):
        calls = _org_env(monkeypatch, held_after={"id": 4, "name": "Example Trust", "method": "name"})
        out = await _run_org("ET")
        assert "compare_fit(org_id=4)" in out and "[org:4]" in out and calls.saved == [("et", "not_found")]

    async def test_a_repeat_after_that_match_gets_the_same_pointer(self, monkeypatch):
        calls = _org_env(monkeypatch, held_after={"id": 4, "name": "Example Trust", "method": "name"},
                         prior={"status": "not_found", "canonical_name": "Example Trust", "website": None})
        out = await _run_org("ET")
        assert "compare_fit(org_id=4)" in out and calls.searched == 0

    async def test_a_repeat_after_a_wrong_entity_read_never_points_at_the_other_organisation(self, monkeypatch):
        _org_env(monkeypatch, held_after={"id": 4, "name": "Other Trust", "method": "name"},
                 prior={"status": "wrong_entity", "canonical_name": "Other Trust", "website": None})
        out = await _run_org("ET")
        assert "[org:4]" not in out

    async def test_the_brief_is_filed_under_the_name_typed_so_a_repeat_finds_it(self, monkeypatch):
        calls = _org_env(monkeypatch, read=_org_scan(canonical_name="Example Charitable Trust"))
        await _run_org("Example Trust")
        assert calls.saved == [("example-trust", "partial")]

    async def test_it_never_raises(self, monkeypatch):
        _org_env(monkeypatch)

        async def boom(*a, **kw):
            raise RuntimeError("search down")

        monkeypatch.setattr(scan, "search", boom)
        assert (await _run_org()).startswith("quick_scan_org failed: RuntimeError")


async def _run_described(args, caller=("authenticated", "{}")):
    token, who = chat_user_id.set(USER), agent_caller.set(caller)
    try:
        return await matching_tools.quick_scan_funder.ainvoke({"funder_name": "Example Foundation", **args})
    finally:
        chat_user_id.reset(token)
        agent_caller.reset(who)


class TestFunderScanForADescribedOrg:
    def _described(self, monkeypatch, *, may_scan=True, unknown=()):
        seen = {}

        async def _may_scan(pool, user):
            return may_scan

        async def _load_described(pool, caller, funder_ids, places, themes, populations, **kw):
            seen["args"] = (caller, funder_ids, places, themes, populations)
            org = matching.OrgProfile(id=0, name=matching.DESCRIBED, location_ids=set(places),
                                      themes=TAX.themes(themes))
            return Described(org, [], PLACES, list(unknown), "Kamrup (district, Assam); Theme")

        monkeypatch.setattr(matching, "may_scan", _may_scan)
        monkeypatch.setattr(matching, "load_described", _load_described)
        return seen

    async def test_it_scores_with_statuses_and_reads_as_the_caller(self, monkeypatch):
        calls = _tool_env(monkeypatch, read=_scan())
        seen = self._described(monkeypatch)
        out = await _run_described({"places": [11], "themes": [2]})
        assert out.startswith("Quick scan · ") and "read as: Kamrup (district, Assam); Theme" in out
        assert seen["args"] == (("authenticated", "{}"), [], [11], [2], [])
        assert calls.saved == [("example-foundation", "partial")]

    @pytest.mark.parametrize("caller, may, says", [
        (None, True, "quick scans are for"),
        (("anon", "{}"), True, "quick scans are for"),
        (("authenticated", "{}"), False, "quick scans are for"),
    ])
    async def test_only_a_signed_in_steward_admin_or_staff_may_scan(self, monkeypatch, caller, may, says):
        calls = _tool_env(monkeypatch)
        self._described(monkeypatch, may_scan=may)
        out = await _run_described({"places": [11]}, caller=caller)
        assert says in out and calls.searched == 0

    async def test_an_unknown_id_is_refused_before_searching(self, monkeypatch):
        calls = _tool_env(monkeypatch)
        self._described(monkeypatch, unknown=["theme 99"])
        out = await _run_described({"themes": [99]})
        assert "no theme 99" in out and calls.searched == 0

    async def test_org_id_and_a_profile_together_are_refused(self, monkeypatch):
        calls = _tool_env(monkeypatch)
        out = await _run_described({"org_id": 9, "places": [11]})
        assert "refused" in out and calls.searched == 0


class TestOneScanOfEachKind:
    def _call(self, name, i, **args):
        return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"s{i}"}])

    def test_an_org_scan_then_a_funder_scan_of_a_name_the_user_typed_both_run(self):
        messages = [HumanMessage("Does Seva Mandir fit the Azim Premji Foundation?"),
                    self._call("quick_scan_org", 1, org_name="Seva Mandir"),
                    self._call("quick_scan_funder", 2, funder_name="azim premji  Foundation")]
        assert mw.quick_scan_refusal(messages, {"name": "quick_scan_funder", "id": "s2"}) is None

    def test_a_second_scan_of_a_name_only_a_page_gave_is_refused(self):
        messages = [HumanMessage("Which funders fit Seva Mandir?"),
                    self._call("quick_scan_org", 1, org_name="Seva Mandir"),
                    self._call("quick_scan_funder", 2, funder_name="Evil Trust")]
        assert "a name the user typed" in mw.quick_scan_refusal(messages, {"name": "quick_scan_funder", "id": "s2"})

    def test_a_second_org_scan_is_refused(self):
        messages = [HumanMessage("q"), self._call("quick_scan_org", 1), self._call("quick_scan_org", 2)]
        assert "once per question" in mw.quick_scan_refusal(messages, {"name": "quick_scan_org", "id": "s2"})
