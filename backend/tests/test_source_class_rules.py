from app.ingest import brief
from app.ingest.research import coverage, draft, source_guards
from app.ingest.research.contract import unanswered, written_by_save
from app.ingest.research.expectations import concepts_for
from app.ingest.research.finding_types import FINDING_MODELS, STORED
from app.ingest.research.findings import EntityResearch
from app.ingest.research.source_class import classed
from tests.test_cov_ingest_tools_research import research, spend

FY = "FY2023-24"
AGGREGATOR = "https://indiacsr.in/coal-india-csr"
OWN = "https://www.coalindia.in/csr"
WIKI = "https://en.wikipedia.org/wiki/Coal_India"


def claimed_spend(**over):
    return spend(source_url=AGGREGATOR, source_class=3, **over)


def own_spend(**over):
    return spend(source_url=OWN, source_class=2, **over)


def funder_row(findings, gaps=()):
    others = [{"concept": c, "reason": "not_stated", "detail": "the annual report does not say"}
              for c in concepts_for("funder") if c != "csr_spend"]
    return EntityResearch.model_validate(research(findings=findings, gaps=[*others, *gaps], years=[FY]),
                                         context=STORED)


def problems(concept, finding, kind="funder", at="save"):
    return source_guards.problems(concept, finding, frozenset(FINDING_MODELS[concept].model_fields), kind, at=at)


def identity(**over):
    return {"concept": "identity", "name": "Coal India Limited", "confidence": "medium", "source_url": WIKI,
            "evidence": "Coal India Limited was founded in 1975 as a state-owned coal company.", **over}


class TestClaimedNeverAnswersAFundersField:
    def test_a_claimed_only_year_is_left_open_with_a_gap_naming_the_source(self):
        holes = unanswered(funder_row([claimed_spend()]))
        assert [str(h) for h in holes] == ["csr_spend: no finding and no gap"]
        gap = holes[0].gaps()[0]
        assert gap["fiscal_year"] == FY and "indiacsr.in" in gap["detail"] and not written_by_save(gap)

    def test_an_official_copy_answers_it(self):
        assert unanswered(funder_row([claimed_spend(), own_spend()])) == []

    def test_a_gap_the_researcher_recorded_answers_it_and_both_stay(self):
        gap = {"concept": "csr_spend", "fiscal_year": FY, "reason": "not_stated",
               "detail": "the annual report and csr.gov.in were read; neither states it"}
        row = funder_row([claimed_spend()], [gap])
        assert unanswered(row) == [] and len(row.findings) == 1

    def test_a_field_with_nothing_at_all_still_says_unrecorded(self):
        gap = unanswered(funder_row([]))[0].gaps()[0]
        assert written_by_save(gap)

    def test_an_ngos_findings_keep_their_own_path(self):
        assert source_guards.claimed({"source_class": 3}, "funder")
        assert not source_guards.claimed({"source_class": 3}, "org")
        assert not source_guards.claimed({"source_class": 2}, "funder")


class TestAClaimedFindingNeverClosesAGap:
    GAP = {"concept": "csr_spend", "fiscal_year": FY}

    def test_for_a_funder(self):
        assert not draft.answered(self.GAP, [claimed_spend()], "funder")
        assert draft.answered(self.GAP, [own_spend()], "funder")

    def test_an_ngo_is_unchanged(self):
        assert draft.answered(self.GAP, [claimed_spend()], "org")


class TestOfficialBeatsClaimed:
    def test_in_either_order(self):
        for first, second in ((claimed_spend(), own_spend()), (own_spend(), claimed_spend())):
            merged = brief.merge_findings([{"findings": [first]}, {"findings": [second]}])
            assert [f["source_url"] for f in merged] == [OWN]


def test_coverage_shows_a_claimed_only_year_as_claimed():
    row = {"entity_kind": "funder", "findings": [claimed_spend()], "gaps": [], "years": [FY]}
    line = next(x for x in coverage.compute(row).lines if x.concept == "csr_spend")
    assert [c.status for c in line.cells] == ["claimed"]


class TestWrittenMarkedAtPromotion:
    def test_a_claimed_funder_finding_is_promoted_with_its_class(self):
        kept, held = source_guards.hold_at_promote([claimed_spend(), own_spend()], "funder")
        assert [(f["source_url"], f["source_class"]) for f in kept] == [(AGGREGATOR, 3), (OWN, 2)] and held == []

    def test_a_finding_saved_before_classes_existed_is_classed_from_its_url_and_promoted(self):
        kept, held = source_guards.hold_at_promote(classed([spend(source_url=AGGREGATOR)]), "funder")
        assert [f["source_class"] for f in kept] == [3] and held == []

    def test_an_old_finding_on_the_funders_own_site_is_kept(self):
        identity = {"concept": "identity", "name": "Coal India Limited", "website": "https://www.coalindia.in",
                    "source_url": "https://www.coalindia.in/about"}
        kept, held = source_guards.hold_at_promote(classed([identity, spend(source_url=OWN)], (), ("Coal India Limited",)), "funder")
        assert [f["concept"] for f in kept] == ["identity", "csr_spend"] and held == []

    def test_wikipedia_money_is_still_held(self):
        kept, held = source_guards.hold_at_promote(classed([spend(source_url=WIKI)]), "funder")
        assert kept == [] and "Wikipedia" in held[0]


class TestClassedBeforePromotion:
    def test_a_missing_class_follows_the_save_rule(self):
        old = [spend(source_url=AGGREGATOR), {"concept": "partner", "source_url": "https://ngo.example/report"}]
        assert [f["source_class"] for f in classed(old)] == [3, 2]

    def test_a_legacy_grant_is_classed_as_the_partner_line_it_becomes(self):
        grant = {"concept": "grant", "source_url": "https://ngo.example/report"}
        assert classed([grant])[0]["source_class"] == 2

    def test_a_catalog_site_makes_an_old_finding_the_funders_own(self):
        old = spend(source_url="https://www.parent-group.com/csr")
        assert classed([old], ["parent-group.com"])[0]["source_class"] == 2
        assert classed([old])[0]["source_class"] == 3

    def test_a_stored_class_is_kept_and_the_row_is_not_changed(self):
        stored, old = spend(source_url=AGGREGATOR, source_class=2), spend(source_url=AGGREGATOR)
        out = classed([stored, old])
        assert out[0] is stored and out[0]["source_class"] == 2
        assert out[1] is not old and "source_class" not in old


class TestWikipedia:
    def test_never_a_money_field(self):
        assert "Wikipedia" in problems("csr_spend", spend(source_url=WIKI))[0]
        assert "Wikipedia" in problems("partner", {"concept": "partner", "partner_name": "Pratham",
                                                   "source_url": WIKI})[0]

    def test_only_name_founded_year_parent_and_aliases(self):
        assert problems("identity", identity(founded_year=1975, aliases=["CIL"], parent_name="GoI")) == []
        why = problems("identity", identity(founded_year=1975, cin="L23109WB1973GOI028844"))
        assert "cin" in why[0]

    def test_held_at_promotion_too_so_old_rows_are_caught(self):
        _, held = source_guards.hold_at_promote([spend(source_url=WIKI)], "funder")
        assert "Wikipedia" in held[0]


def test_the_subject_identity_is_the_one_the_researched_name_matches():
    from app.ingest.catalog.promote_records import subject_identity
    foundation = {"concept": "identity", "name": "X Foundation", "aliases": ["X CSR"]}
    parent = {"concept": "identity", "name": "X Ltd"}
    other = {"concept": "metric", "name": "X Foundation"}
    assert subject_identity([parent, foundation, other], (None, "X CSR")) == [foundation]
    assert subject_identity([parent], ("X Foundation",)) == []
    assert subject_identity([foundation], (None, None)) == []


def test_only_identities_linked_by_parent_name_follow_a_held_subject():
    from app.ingest.catalog.promote_records import linked_identities
    held = {"concept": "identity", "name": "X Foundation", "parent_name": "X Ltd"}
    parent = {"concept": "identity", "name": "X Ltd", "parent_name": "X Holdings"}
    grand = {"concept": "identity", "name": "X Holdings"}
    arm = {"concept": "identity", "name": "X Foundation India", "parent_name": "X Foundation"}
    unrelated = {"concept": "identity", "name": "X Foundation Trust"}
    found = linked_identities([parent, grand, arm, unrelated], [held])
    assert {f["name"] for f in found} == {"X Ltd", "X Holdings", "X Foundation India"}
    sibling = {"concept": "identity", "name": "X CSR Foundation", "parent_name": "X Ltd"}
    assert linked_identities([parent, sibling], [held]) == [parent]
