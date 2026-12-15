"""compare_fit for an organisation described in chat: statuses without a score, read as the caller."""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage

from app.ask import middleware as mw
from app.ask.tools import matching_tools
from app.db.pool import agent_caller
from app.matching.match import match
from app.matching.rules import PartnerLine, checks, relationship
from app.repositories import matching
from app.repositories.matching import Described
from tests.test_compare_fit import SHORTLIST_BUDGET_CHARS, funders  # noqa: F401 - a fixture
from tests.test_matching_rules import PLACES, SHG, TODAY, funder, org, themes

CALLER = ("authenticated", '{"sub": "00000000-0000-0000-0000-000000000001", "role": "authenticated"}')


def described(**kw):
    return org(id=0, name=matching.DESCRIBED, described=True, **kw)


def test_a_described_org_leaves_relationship_unknown_rather_than_zero():
    assert relationship(org(), funder()).criterion.points == 0
    found = relationship(described(partner_lines=[PartnerLine(1, 7, "completed")]), funder())
    assert found.criterion.points is None and found.criterion.status == "unknown"


def test_a_described_org_is_not_asked_for_credentials_but_the_funders_bar_still_shows():
    found, not_judged = checks(described(), funder(bars=[(5, "Three years of accounts.")], money_origin="foreign"),
                               today=TODAY)
    assert found == []
    assert not_judged == ["The funder's own bar (document 5) [funder:7]: Three years of accounts."]


def test_the_summary_of_a_described_match_names_no_checks():
    assert "Checks on record" not in match(described(), funder(), PLACES, today=TODAY).summary
    assert "Checks on record" in match(org(), funder(), PLACES, today=TODAY).summary


def _reply(**kw):
    m = matching_tools
    d = Described(described(), [funder(), funder(id=8, name="Elsewhere", location_ids={5}, themes=SHG)], PLACES, [],
                  "Udalguri (district, Assam) · Institution building")
    return m.render_described(m.compare(d.org, d.funders, d.places, shortlist=True), d.read_as, shortlist=True, **kw)


def test_profile_mode_gives_statuses_with_no_score_tier_or_org_marker():
    reply = _reply()
    assert reply.splitlines()[1] == "read as: Udalguri (district, Assam) · Institution building"
    assert "HDFC Bank Parivartan [funder:7]" in reply
    assert "Theme alignment met" in reply and "Relationship unknown" in reply
    for leak in ("/100", "[org:0]", "strong", "medium", "weak", "judged on", "to raise the score"):
        assert leak not in reply


def test_named_funders_sharing_nothing_are_not_counted_as_sharing():
    m = matching_tools
    apart = funder(id=8, name="Elsewhere", location_ids={5}, themes=themes({"theme-health"}))
    d = Described(described(), [funder(), apart], PLACES, [], "")
    reply = m.render_described(m.compare(d.org, d.funders, d.places, shortlist=False), d.read_as, shortlist=False)
    assert "share a place or a theme: 1" in reply and "named, sharing no place or theme: 1" in reply


def test_a_described_org_is_never_told_its_income_or_population_is_missing_from_a_record():
    reply = _reply()
    assert "no annual income recorded" not in reply and "no population recorded" not in reply
    assert "not asked: the organisation was described" in reply


async def test_arguments_are_checked_before_anything_is_read(monkeypatch):
    async def never(*a, **k):
        raise AssertionError("read the database")

    monkeypatch.setattr(matching, "load_described", never)
    monkeypatch.setattr(matching, "may_run", never)
    cases = [
        ({"org_id": 9, "places": [3]}, "never both"),
        ({}, "pass org_id, or the places"),
        ({"populations": [4]}, "pass org_id, or the places"),
        ({"places": list(range(21))}, "at most 20 places"),
    ]
    for args, why in cases:
        reply = await matching_tools.compare_fit.ainvoke(args)
        assert reply.startswith("compare_fit failed") and why in reply, (args, reply)


async def test_profile_mode_refuses_an_anonymous_caller(monkeypatch):
    monkeypatch.setattr(matching_tools, "get_pool", lambda: None)
    for caller in (None, ("anon", "")):
        token = agent_caller.set(caller)
        try:
            reply = await matching_tools.compare_fit.ainvoke({"places": [3]})
        finally:
            agent_caller.reset(token)
        assert reply.startswith("compare_fit refused") and "signed-in" in reply


async def test_profile_mode_reads_as_the_caller_and_never_asks_may_run(monkeypatch):
    seen = {}

    async def load(pool, caller, funder_ids, places, themes, populations, **kw):
        seen.update(caller=caller, places=places, themes=themes, populations=populations)
        return Described(described(), [funder()], PLACES, [], "Udalguri (district, Assam)")

    async def may_run(*a):
        raise AssertionError("profile mode has no org to check")

    monkeypatch.setattr(matching_tools, "get_pool", lambda: None)
    monkeypatch.setattr(matching, "load_described", load)
    monkeypatch.setattr(matching, "may_run", may_run)
    token = agent_caller.set(CALLER)
    try:
        reply = await matching_tools.compare_fit.ainvoke({"places": [3], "themes": [11]})
    finally:
        agent_caller.reset(token)
    assert seen == {"caller": CALLER, "places": [3], "themes": [11], "populations": []}
    assert "read as: Udalguri (district, Assam)" in reply
    assert reply.startswith("Funder comparison · an organisation described in chat · ")


async def test_unknown_ids_and_hidden_funders_fail_without_a_reply(monkeypatch):
    async def bad(*a, **k):
        return Described(described(), [], PLACES, ["place 999", "theme 4"], "")

    monkeypatch.setattr(matching_tools, "get_pool", lambda: None)
    monkeypatch.setattr(matching, "load_described", bad)
    token = agent_caller.set(CALLER)
    try:
        assert await matching_tools.compare_fit.ainvoke({"places": [999], "themes": [4]}) == (
            "compare_fit failed: no place 999, theme 4 (look the ids up in locations and tags)")

        async def hidden(*a, **k):
            return Described(described(), [], PLACES, [], "Udalguri (district, Assam)")

        # A funder the caller may not see is missing, the same as one that does not exist.
        monkeypatch.setattr(matching, "load_described", hidden)
        reply = await matching_tools.compare_fit.ainvoke({"places": [3], "funder_ids": [41]})
        assert reply == "compare_fit failed: no funder with id 41"
    finally:
        agent_caller.reset(token)


def test_two_profile_calls_with_different_places_are_not_a_repeat():
    def call(i, **args):
        return AIMessage("", tool_calls=[{"name": "compare_fit", "args": args, "id": f"f{i}"}])

    messages = [HumanMessage("q"), call(1, places=[3], themes=[11]), call(2, places=[4], themes=[11])]
    assert mw.compare_fit_refusal(messages, {"id": "f2"}) is None
    assert "repeat" in mw.compare_fit_refusal([*messages, call(3, themes=[11], places=[3])], {"id": "f3"})


def test_a_description_shared_with_the_whole_catalog_stays_under_the_budget(funders):  # noqa: F811
    catalog = funders({i: 1.0 for i in range(1, 701)})
    result = matching_tools.compare(described(), catalog, PLACES, shortlist=True)
    reply = matching_tools.render_described(result, "Health", shortlist=True)
    assert len(reply) < SHORTLIST_BUDGET_CHARS
    assert reply.endswith(f"and {700 - matching_tools.FULL_DETAIL_MAX - matching_tools.ONE_LINE_MAX} more; "
                          "a place or a narrower theme would rank them")
