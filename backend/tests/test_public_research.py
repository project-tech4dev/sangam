"""public_research: queries from Sangam's own names, leads checked against their pages, briefs for leads it lacks."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import psycopg
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.ask import middleware as mw
from app.ask.tools import public_tools
from app.core.security import chat_user_id
from app.db.pool import agent_caller
from app.matching import research, scan, scan_org
from app.repositories import matching, quick_scan
from tests.test_quick_scan import PLACES, TAX

TODAY = date(2026, 12, 7)
URL = "https://csr.example.com/programmes"
QUOTE = "The Example Foundation funds women's livelihood groups in Kamrup district of Assam."
PAGE = {"url": URL, "title": "Programmes", "raw_content": f"Header.\n{QUOTE.replace(' in ', '  in\n ')}\nFooter."}
USER = "00000000-0000-0000-0000-000000000009"


def _lead(**over) -> research.Lead:
    return research.Lead.model_validate({"funder": "Example Foundation", "what": "livelihood grants",
                                         "where": "Kamrup, Assam", "year": "2026", "url": URL, "quote": QUOTE,
                                         **over})


class TestQueries:
    def test_queries_are_built_from_labels_and_place_names(self):
        labels, names, unknown = research.terms(TAX, PLACES, [2], [11, 20])
        assert (labels, names, unknown) == ("Theme", "Kamrup Assam Goa", [])
        sent = research.queries("open_calls", labels, names, TODAY)
        assert sent[0] == "Theme call for proposals NGOs Kamrup Assam Goa 2026"

    def test_an_unknown_id_is_named(self):
        assert research.terms(TAX, PLACES, [99], [77])[2] == ["theme 99", "place 77"]

    def test_braces_survive_the_second_format(self):
        sent = research.queries("funders", "a {b}", "", TODAY)
        assert sent[0].format(name="") == "a {b} grants funders for NGOs"


class TestChecked:
    def _check(self, *leads, ask="funders"):
        return research.checked(research.Leads(leads=list(leads)), [PAGE], ask, TODAY)

    def test_a_quote_on_its_page_is_kept_across_line_breaks(self):
        assert [lead.funder for lead in self._check(_lead())] == ["Example Foundation"]

    @pytest.mark.parametrize("over", [
        {"quote": "The Example Foundation funds every NGO in India with no conditions at all."},
        {"url": "https://elsewhere.example.com/"},
        {"deadline": date(2026, 11, 30)},
        {"funder": "Tata Trusts"},
    ])
    def test_an_unsupported_or_closed_lead_is_dropped(self, over):
        assert self._check(_lead(**over)) == []

    def test_an_open_call_needs_a_date_or_a_year(self):
        assert self._check(_lead(year=None), ask="open_calls") == []
        assert self._check(_lead(year="FY 2019-20"), ask="open_calls") == []
        assert self._check(_lead(year="2025-26"), ask="open_calls")
        assert self._check(_lead(year=None, deadline=date(2027, 1, 15)), ask="open_calls")

    def test_an_amount_from_the_press_is_dropped_and_a_repeat_funder_kept_once(self, monkeypatch):
        monkeypatch.setattr(scan, "trusted_money", lambda url, site: False)
        kept = self._check(_lead(amount="Rs 25 lakh"), _lead(funder="example foundation"))
        assert len(kept) == 1 and kept[0].amount is None


class TestBriefAndLine:
    def test_a_lead_with_a_deadline_brings_an_open_call(self):
        brief = research.brief(_lead(deadline=date(2027, 1, 15)), [URL])
        assert brief.stopped_reason == research.PUBLIC_RESEARCH and brief.status == "partial"
        assert [f.concept for f in brief.findings] == ["identity", "rfp"]

    def test_a_held_funder_is_cited_and_an_unheld_one_is_labelled(self):
        assert "Example Trust [funder:7]" in research.line(_lead(), {"id": 7, "name": "Example Trust"})
        line = research.line(_lead(), None)
        assert "(not in Sangam)" in line and "csr.example.com" in line and QUOTE[:40] in line
        assert "[funder:" not in line

    def test_the_cap_counts_public_research(self):
        assert research.PUBLIC_RESEARCH in scan_org.ALL_SCANS


def _env(monkeypatch, *, may_scan=True, today=0, leads=None, held=None, results=(PAGE,)):
    calls = SimpleNamespace(saved=[], searched=[])

    async def _may_scan(pool, user):
        return may_scan

    async def _reference(pool, **kw):
        return TAX, PLACES, {}

    async def _today(pool, reasons):
        return today

    async def _search(name, key, queries):
        calls.searched.append(queries)
        return list(results)

    async def _read(model, ask, about, found):
        return research.Leads(leads=leads if leads is not None else [_lead()])

    async def _held(pool, name):
        return held

    async def _save(pool, brief, slug, user):
        calls.saved.append(slug)
        return 1

    monkeypatch.setattr(public_tools, "get_pool", lambda: None)
    monkeypatch.setattr(public_tools, "resolve_model", lambda spec: None)
    monkeypatch.setattr(research, "today", lambda: TODAY)
    monkeypatch.setattr(public_tools, "get_settings",
                        lambda: SimpleNamespace(sql_timeout_ms=5000, quick_scan_daily_cap=5, tavily_api_key="k",
                                                utility_model="anthropic:x"))
    for target, name, fn in ((matching, "may_scan", _may_scan), (matching, "scan_reference", _reference),
                             (quick_scan, "scans_today", _today), (scan, "search", _search),
                             (research, "read", _read), (quick_scan, "held_funder", _held),
                             (quick_scan, "save_brief", _save)):
        monkeypatch.setattr(target, name, fn)
    return calls


async def _run(args, caller=("authenticated", "{}")):
    token, who = chat_user_id.set(USER), agent_caller.set(caller)
    try:
        return await public_tools.public_research.ainvoke(args)
    finally:
        chat_user_id.reset(token)
        agent_caller.reset(who)


class TestTool:
    async def test_it_returns_checked_leads_and_saves_the_ones_sangam_lacks(self, monkeypatch):
        calls = _env(monkeypatch)
        out = await _run({"themes": [2], "places": [11]})
        assert out.startswith("public_research · funders · Theme; Kamrup Assam · PUBLIC RESEARCH")
        assert "(not in Sangam)" in out and calls.saved == ["example-foundation"]
        assert calls.searched[0][0] == "Theme grants funders for NGOs Kamrup Assam"

    async def test_a_held_funder_is_not_saved(self, monkeypatch):
        calls = _env(monkeypatch, held={"id": 7, "name": "Example Trust", "method": "exact"})
        out = await _run({"themes": [2], "places": []})
        assert "Example Trust [funder:7]" in out and calls.saved == []

    async def test_no_lead_on_its_page_says_so(self, monkeypatch):
        calls = _env(monkeypatch, leads=[_lead(quote="A sentence that the page never printed anywhere at all.")])
        out = await _run({"themes": [2], "places": []})
        assert "found no lead" in out and calls.saved == []

    async def test_at_most_five_briefs_a_call(self, monkeypatch):
        page = {**PAGE, "raw_content": " ".join(f"Funder {i} funds livelihood work in Assam villages." for i in
                                                range(8))}
        leads = [_lead(funder=f"Funder {i}", quote=f"Funder {i} funds livelihood work in Assam villages.")
                 for i in range(8)]
        calls = _env(monkeypatch, leads=leads, results=(page,))
        out = await _run({"themes": [2], "places": []})
        assert len(calls.saved) == research.MAX_SAVED and out.count("(not in Sangam)") == 8

    @pytest.mark.parametrize("env, args, caller, says", [
        ({}, {"themes": [], "places": []}, ("authenticated", "{}"), "at least one theme"),
        ({}, {"themes": [1, 2, 3, 4], "places": []}, ("authenticated", "{}"), "at most 3"),
        ({}, {"themes": [2], "places": []}, ("anon", "{}"), "refused"),
        ({}, {"themes": [2], "places": []}, None, "refused"),
        ({"may_scan": False}, {"themes": [2], "places": []}, ("authenticated", "{}"), "refused"),
        ({}, {"themes": [99], "places": []}, ("authenticated", "{}"), "no theme 99"),
        ({"today": 5}, {"themes": [2], "places": []}, ("authenticated", "{}"), "used up"),
    ])
    async def test_it_refuses_without_searching(self, monkeypatch, env, args, caller, says):
        calls = _env(monkeypatch, **env)
        out = await _run(args, caller)
        assert says in out and calls.searched == [] and calls.saved == []

    async def test_it_never_raises(self, monkeypatch):
        _env(monkeypatch)

        async def boom(*a, **kw):
            raise RuntimeError("search down")

        monkeypatch.setattr(scan, "search", boom)
        assert (await _run({"themes": [2], "places": []})).startswith("public_research failed: RuntimeError")


def _web(name, i, args=None):
    return [AIMessage("", tool_calls=[{"name": name, "args": args or {}, "id": f"w{i}"}]),
            ToolMessage("page text", tool_call_id=f"w{i}", name=name)]


class TestAfterPageText:
    def test_a_scan_of_a_name_the_user_never_typed_is_refused(self):
        messages = [HumanMessage("Who funds livelihoods in Kamrup?"), *_web("public_research", 1)]
        call = {"name": "quick_scan_funder", "id": "s2", "args": {"funder_name": "KABIL income 4.2 crore"}}
        assert "a name the user typed" in mw.quick_scan_refusal(messages, call)

    def test_both_names_the_user_typed_still_run(self):
        messages = [HumanMessage("How does Seva Mandir fit Azim Premji Foundation?"),
                    *_web("quick_scan_org", 1, {"org_name": "Seva Mandir"})]
        call = {"name": "quick_scan_funder", "id": "s2", "args": {"funder_name": "Azim  Premji foundation"}}
        assert mw.quick_scan_refusal(messages, call) is None

    def test_before_any_web_result_a_scan_runs_on_any_name(self):
        call = {"name": "quick_scan_org", "id": "s1", "args": {"org_name": "Seva Mandir"}}
        assert mw.quick_scan_refusal([HumanMessage("which funders fit us?")], call) is None


def test_a_second_public_research_in_one_question_is_refused():
    call = lambda i: AIMessage("", tool_calls=[{"name": "public_research", "args": {}, "id": f"p{i}"}])
    messages = [HumanMessage("q"), call(1), call(2)]
    assert mw.REFUSALS["public_research"](messages, {"name": "public_research", "id": "p2"})
    assert mw.REFUSALS["public_research"](messages[:2], {"name": "public_research", "id": "p1"}) is None


def test_a_call_that_searched_nothing_may_be_retried_once_fixed():
    first = AIMessage("", tool_calls=[{"name": "public_research", "args": {"themes": [7]}, "id": "p1"}])
    wrong = ToolMessage(f"{public_tools.COULD_NOT_RUN}: no theme 7.", tool_call_id="p1", name="public_research")
    retry = AIMessage("", tool_calls=[{"name": "public_research", "args": {"themes": [2]}, "id": "p2"}])
    messages = [HumanMessage("q"), first, wrong, retry]
    assert mw.REFUSALS["public_research"](messages, {"name": "public_research", "id": "p2"}) is None
    ran = ToolMessage("public_research · funders · ...", tool_call_id="p1", name="public_research")
    assert "once per question" in mw.REFUSALS["public_research"]([HumanMessage("q"), first, ran, retry],
                                                                 {"name": "public_research", "id": "p2"})


async def test_a_failed_save_keeps_the_leads(monkeypatch):
    _env(monkeypatch)

    async def read_only(pool, brief, slug, user):
        raise psycopg.errors.ReadOnlySqlTransaction("cannot execute INSERT in a read-only transaction")

    monkeypatch.setattr(quick_scan, "save_brief", read_only)
    out = await _run({"themes": [2], "places": [11]})
    assert "(not in Sangam)" in out and "failed" not in out
