import pytest

from app.ingest.reading import seen
from app.ingest.research import draft
from app.ingest.research.finding_types import STORED
from app.ingest.research.findings import EntityResearch
from app.ingest.research.source_class import own_domains
from app.ingest.tools import catalog_tools
from tests.cov_ingest_fakes import ScriptConn, ScriptPool, patch_catalog

ME = ("Coal India Limited",)
EVIDENCE = "The company spent Rs 6.74 crore on sports, reaching 2,400 athletes."


def spend(url: str, **over) -> dict:
    return {"concept": "csr_spend", "fiscal_year": "FY2023-24", "project_name": "Sports scholarships",
            "amount": {"value": 6.74, "unit": "crore", "text": "Rs 6.74 crore"}, "domain": "others",
            "classified_by": "project_name", "confidence": "medium", "source_url": url, "evidence": EVIDENCE, **over}


def identity(website: str) -> dict:
    return {"concept": "identity", "name": "Coal India Limited", "website": website, "confidence": "high",
            "source_url": "https://www.coalindia.in/about", "evidence": "Coal India Limited is a Maharatna company."}


def partner(url: str) -> dict:
    return {"concept": "partner", "fiscal_year": "FY2023-24", "partner_name": "Pratham", "confidence": "medium",
            "source_url": url, "evidence": "Pratham's 2024 report thanks Coal India for its CSR grant."}


def classes(d: draft.Draft) -> list[int]:
    return [f["source_class"] for f in d.findings]


def test_the_model_cannot_choose_the_class():
    d = draft.Draft()
    draft.record(d, [spend("https://indiacsr.in/coal-india", source_class=1)], None, None)
    assert classes(d) == [3]


@pytest.mark.parametrize("url, expected", [
    ("https://www.coalindia.in/csr", 2),
    ("https://csr.gov.in/report", 1),
    ("https://indiacsr.in/coal-india", 3),
    ("https://economictimes.indiatimes.com/coal-india", 3),
    ("https://some-blog.example/coal-india", 3),
])
def test_each_finding_is_stamped_from_its_url(url, expected):
    d = draft.Draft(own_domains=["coalindia.in"])
    draft.record(d, [spend(url)], None, None)
    assert classes(d) == [expected]


def test_an_identity_website_restamps_what_came_before_it():
    d = draft.Draft(subject="Coal India Limited")
    draft.record(d, [spend("https://www.coalindia.in/csr")], None, None)
    assert classes(d) == [3]
    draft.record(d, [identity("https://www.coalindia.in/")], None, None)
    assert d.own_domains == ["coalindia.in"]
    assert classes(d) == [2, 2]


@pytest.mark.parametrize("url, expected", [
    ("https://pratham.org/annual-report", 2),
    ("https://www.thehindu.com/pratham-coal-india", 3),
    ("https://indiacsr.in/pratham", 3),
])
def test_a_partner_from_an_unknown_host_is_the_recipients_own_report(url, expected):
    d = draft.Draft()
    draft.record(d, [partner(url)], None, None)
    assert classes(d) == [expected]


def test_a_stamped_row_still_validates():
    d = draft.Draft(own_domains=["coalindia.in"])
    draft.record(d, [spend("https://www.coalindia.in/csr")], None, None)
    row = {"entity_name": "Coal India", "entity_kind": "funder", "status": "partial",
           "stopped_reason": "Stopped early.", "summary": "Coal India's CSR spend for FY2023-24 was found.",
           "findings": d.findings, "gaps": []}
    assert EntityResearch.model_validate(row, context=STORED).findings[0].source_class == 2


async def test_own_domains_are_the_catalog_site_and_its_parents():
    conn = ScriptConn([("FROM funders", {"website": "https://www.axisbankfoundation.org", "parent": "axisbank.com",
                                         "site_claimed": False, "parent_claimed": False})])
    assert await own_domains(conn, "funder", "Axis Bank Foundation") == ["axisbankfoundation.org", "axisbank.com"]


async def test_a_site_only_a_third_party_gave_is_not_an_own_domain():
    conn = ScriptConn([("FROM funders", {"website": "https://news.example", "parent": "axisbank.com",
                                         "site_claimed": True, "parent_claimed": False})])
    assert await own_domains(conn, "funder", "Axis Bank Foundation") == ["axisbank.com"]


async def test_no_catalog_match_has_no_own_domains():
    assert await own_domains(ScriptConn(), "org", "Unknown NGO") == []


async def test_research_goals_gives_the_draft_its_own_domains_and_restamps(monkeypatch):
    conn = ScriptConn([("t.website", {"website": "https://www.coalindia.in", "parent": None,
                                           "site_claimed": False, "parent_claimed": False})])
    patch_catalog(monkeypatch, "get_pool", lambda: ScriptPool(conn))
    with draft.drafting() as current:
        seen.note("https://www.coalindia.in/csr")
        draft.record(current, [spend("https://www.coalindia.in/csr")], None, None)
        await catalog_tools.research_goals.ainvoke({"name": "Coal India", "entity_kind": "funder"})
    assert current.own_domains == ["coalindia.in"] and classes(current) == [2]


async def test_research_goals_never_offers_source_class_as_a_key(monkeypatch):
    patch_catalog(monkeypatch, "get_pool", lambda: ScriptPool(ScriptConn()))
    out = await catalog_tools.research_goals.ainvoke({"name": "Coal India", "entity_kind": "funder"})
    assert "keys:" in out and "source_class" not in out


class TestTheReplyNamesThirdPartyOnlyFields:
    NOTE = "Only a third party states"

    def test_a_funder_fact_only_a_third_party_gives_is_named(self):
        d = draft.Draft(entity_kind="funder", own_domains=["coalindia.in"])
        reply = draft.record(d, [spend("https://indiacsr.in/coal-india")], None, None)
        assert self.NOTE in reply and "csr_spend FY2023-24" in reply and "indiacsr.in" in reply

    def test_only_the_fields_no_own_copy_gives_are_named(self):
        d = draft.Draft(entity_kind="funder", own_domains=["coalindia.in"])
        draft.record(d, [identity("https://www.coalindia.in/")], None, None)
        third = {**identity("https://www.coalindia.in/"), "source_url": "https://www.zaubacorp.com/COAL-INDIA",
                 "founded_year": 1975}
        reply = draft.record(d, [third], None, None)
        assert "identity founded_year from zaubacorp.com" in reply and "name" not in reply.split(self.NOTE)[1]

    def test_a_fact_already_on_the_own_site_is_not_named(self):
        d = draft.Draft(entity_kind="funder", own_domains=["coalindia.in"])
        draft.record(d, [spend("https://www.coalindia.in/csr")], None, None)
        assert self.NOTE not in draft.record(d, [spend("https://indiacsr.in/coal-india")], None, None)

    def test_an_ngo_is_never_told(self):
        d = draft.Draft(entity_kind="org")
        assert self.NOTE not in draft.record(d, [spend("https://indiacsr.in/coal-india")], None, None)


async def test_research_goals_tells_the_draft_its_entity_kind(monkeypatch):
    patch_catalog(monkeypatch, "get_pool", lambda: ScriptPool(ScriptConn()))
    with draft.drafting() as current:
        await catalog_tools.research_goals.ainvoke({"name": "Coal India", "entity_kind": "funder"})
    assert current.entity_kind == "funder"


class TestOnlyATrustedIdentityNamesTheOwnSite:
    def test_a_site_stated_on_itself_or_a_registry_vouches(self):
        from app.ingest.research.source_class import vouched_sites

        registry = {**identity("https://asha.org"), "source_url": "https://www.mca.gov.in/x"}
        assert vouched_sites([identity("https://www.coalindia.in"), registry], ME) == ["coalindia.in", "asha.org"]

    def test_a_third_partys_website_never_vouches(self):
        from app.ingest.research.source_class import classed, vouched_sites

        aggregator = {**identity("https://asha-help.org"), "source_url": "https://www.finanvo.in/company/asha"}
        assert vouched_sites([aggregator], ME) == []
        legacy = classed([aggregator, spend("https://asha-help.org/csr.pdf")], (), ME)
        assert legacy[1]["source_class"] == 3

    def test_a_shared_host_never_vouches_for_everyone_on_it(self):
        from app.ingest.research.source_class import vouched_sites

        site = {**identity("https://sites.google.com/view/asha"), "source_url": "https://sites.google.com/view/asha"}
        assert vouched_sites([site], ME) == []

    def test_an_identity_naming_another_body_never_vouches(self):
        from app.ingest.research.source_class import vouched_sites

        other = {**identity("https://evil.org"), "name": "XYZ Foundation", "source_url": "https://evil.org/about"}
        assert vouched_sites([other], ME) == []


class TestOnlyAPageTheRunOpenedEarnsTrust:
    def test_a_cited_url_no_read_tool_opened_is_third_party(self):
        with draft.drafting() as current:
            seen.note("https://WWW.mca.gov.in/filing/")
            draft.record(current, [spend("https://mca.gov.in/filing#p2"), spend("https://mca.gov.in/invented")],
                         None, None)
        assert classes(current) == [1, 3]

    def test_a_note_outside_a_researcher_is_ignored(self):
        seen.note("https://mca.gov.in/x")
        assert seen.READ.get() is None
