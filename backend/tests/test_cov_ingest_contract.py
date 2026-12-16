"""The researcher's contract: every field answered, and every quoted number carried by a field."""

from __future__ import annotations

from app.ingest.research.contract import _numbers, quoted_only, unanswered
from app.ingest.research.expectations import concepts_for
from app.ingest.research.finding_types import YEARLY
from app.ingest.research.findings import EntityResearch

URL = "https://example.org/csr-report.pdf"
SUMMARY = "Example Foundation funds sports and water projects in Assam."


def gap(concept: str, **over) -> dict:
    return {"concept": concept, "reason": "not_stated", "detail": "the annual report does not say", **over}


def research(findings=(), gaps=(), **over) -> EntityResearch:
    return EntityResearch.model_validate({
        "entity_name": "Example Foundation", "entity_kind": "funder", "status": "partial",
        "stopped_reason": "Stopped at the reading limit.", "summary": SUMMARY,
        "findings": list(findings), "gaps": list(gaps), **over,
    })


def spend(year="FY2023-24", evidence="The company spent Rs 6.74 crore on sports in FY2023-24.", **over) -> dict:
    return {"concept": "csr_spend", "fiscal_year": year, "project_name": "Sports scholarships",
            "amount": {"value": 6.74, "unit": "crore", "text": "Rs 6.74 crore"}, "domain": "others",
            "classified_by": "project_name", "confidence": "medium", "source_url": URL,
            "evidence": evidence, **over}


def every_concept_gapped(kind="funder", skip=()) -> list[dict]:
    return [gap(c) for c in concepts_for(kind) if c not in skip]


def lines(r: EntityResearch, **kw) -> list[str]:
    return [str(h) for h in unanswered(r, **kw)]


class TestUnanswered:
    def test_not_found_and_wrong_entity_answer_nothing(self):
        r = EntityResearch(entity_name="Acme", entity_kind="funder", status="not_found", summary=SUMMARY)
        assert lines(r) == []

    def test_an_empty_partial_save_names_every_concept(self):
        missing = lines(research())
        assert {m.split(":")[0] for m in missing} == set(concepts_for("funder"))

    def test_a_concept_wide_gap_answers_every_year(self):
        assert lines(research(gaps=every_concept_gapped())) == []

    def test_a_yearly_finding_must_cover_each_year_asked(self):
        years = ["FY2023-24", "FY2022-23"]
        r = research(findings=[spend()], gaps=every_concept_gapped(skip={"csr_spend"}), years=years)
        assert lines(r) == ["csr_spend FY2022-23: no finding and no gap"]

    def test_a_year_gap_answers_that_year(self):
        years = ["FY2023-24", "FY2022-23"]
        r = research(findings=[spend()], years=years,
                     gaps=[*every_concept_gapped(skip={"csr_spend"}), gap("csr_spend", fiscal_year="FY2022-23")])
        assert lines(r) == []

    def test_an_identity_finding_lists_each_field_without_a_value_or_gap(self):
        identity = {"concept": "identity", "name": "Example Foundation", "confidence": "high",
                    "source_url": URL, "evidence": "Example Foundation is a Section 8 company in Assam."}
        r = research(findings=[identity], gaps=every_concept_gapped(skip={"identity"}))
        missing = lines(r)
        assert "identity.website: no value and no gap" in missing
        assert "identity.themes: no value and no gap" in missing
        assert not any(m.startswith("identity.name") or "as_of" in m or "tag_note" in m for m in missing)
        assert "identity.money_origin: no value and no gap" in missing
        assert "identity.funder_group: no value and no gap" not in missing

    def test_a_field_gap_answers_that_field(self):
        identity = {"concept": "identity", "name": "Example Foundation", "website": "https://example.org",
                    "confidence": "high", "source_url": URL,
                    "evidence": "Example Foundation is a Section 8 company in Assam."}
        r = research(findings=[identity], gaps=every_concept_gapped(skip={"identity"}))
        before = lines(r)
        assert "identity.website: no value and no gap" not in before
        r2 = research(findings=[identity], gaps=[*every_concept_gapped(skip={"identity"}),
                                                 gap("identity", field="cin")])
        assert "identity.cin: no value and no gap" in before
        assert "identity.cin: no value and no gap" not in lines(r2)

    def test_an_ngo_is_not_asked_for_a_lens(self):
        org = {"concept": "org_identity", "name": "Example Trust", "confidence": "high", "source_url": URL,
               "source_type": "org_document", "evidence_tier": "claimed",
               "evidence": "Example Trust is a public charitable trust in Assam."}
        missing = lines(research(findings=[org], gaps=every_concept_gapped("org", skip={"org_identity"}),
                                 entity_kind="org"))
        assert "org_identity.website: no value and no gap" in missing
        assert "org_identity.populations: no value and no gap" in missing
        assert not any("lenses" in m for m in missing)

    def test_a_funder_is_still_asked_for_its_lenses(self):
        identity = {"concept": "identity", "name": "Example Foundation", "confidence": "high",
                    "source_url": URL, "evidence": "Example Foundation is a Section 8 company in Assam."}
        missing = lines(research(findings=[identity], gaps=every_concept_gapped(skip={"identity"})))
        assert "identity.lenses: no value and no gap" in missing

    def test_yearly_set_is_what_the_check_walks(self):
        assert "csr_spend" in YEARLY and "identity" not in YEARLY


class TestQuotedOnly:
    def test_a_number_carried_by_a_field_is_not_flagged(self):
        assert quoted_only(research(findings=[spend()])) == []

    def test_a_number_only_in_the_quote_is_flagged_with_context(self):
        r = research(findings=[spend(evidence="Rs 6.74 crore reached 23,686 villages across Assam in FY2023-24.")])
        [line] = quoted_only(r)
        assert line.startswith("'23,686' in a csr_spend quote:") and "villages" in line

    def test_years_small_numbers_and_fiscal_years_are_ignored(self):
        r = research(findings=[spend(evidence="In 2023 across 5 districts, Rs 6.74 crore was spent (2023-24).")])
        assert quoted_only(r) == []

    def test_a_year_before_a_comma_is_still_a_year(self):
        r = research(findings=[spend(evidence="In 2023, across 5 districts, Rs 6.74 crore was spent.")])
        assert quoted_only(r) == []

    def test_a_number_is_flagged_once(self):
        f1 = spend(evidence="Rs 6.74 crore reached 4,200 children in FY2023-24 alone.")
        f2 = spend(year="FY2022-23", evidence="Again 4,200 children were reached, Rs 6.74 crore.")
        assert len(quoted_only(research(findings=[f1, f2]))) == 1

    def test_unplaced_values_count_as_carried(self):
        r = research(findings=[spend(evidence="Rs 6.74 crore reached 23,686 villages across Assam.")],
                     unplaced=[{"field": "villages", "value": "23,686", "source_url": URL,
                                "evidence": "Rs 6.74 crore reached 23,686 villages across Assam."}])
        assert quoted_only(r) == []

    def test_at_most_fifteen_lines(self):
        quote = "Counts: " + ", ".join(str(100 + i) for i in range(20)) + " in all."
        assert len(quoted_only(research(findings=[spend(evidence=quote)]))) == 15


class TestNumbers:
    def test_walks_nested_values_and_skips_bools(self):
        out: set[float] = set()
        _numbers({"a": [1, "2,500 kids", {"b": 3.14159}], "flag": True, "none": None}, out)
        assert out == {1.0, 2500.0, 3.14}


def programme(name="SBIF LEAP", **over) -> dict:
    return {"concept": "program", "name": name, "description": "SBI Foundation's livelihoods flagship.",
            "confidence": "high", "source_url": URL, "evidence": "SBIF LEAP is SBI Foundation's livelihoods flagship.",
            **over}


class TestADescribedProgrammeCarriesATheme:
    """#241: a programme with a description is tagged, or a gap names it."""

    def test_a_described_programme_with_no_theme_and_no_gap_is_named(self):
        r = research(findings=[programme()], gaps=every_concept_gapped(skip={"program"}))
        assert lines(r) == ["program 'SBIF LEAP': a description and no theme, and no themes gap naming it"]

    def test_a_themes_gap_naming_the_programme_answers_it(self):
        named = gap("program", field="themes", detail="SBIF LEAP: the programme page names no area of work")
        r = research(findings=[programme()], gaps=[*every_concept_gapped(skip={"program"}), named])
        assert lines(r) == []

    def test_a_tagged_programme_or_one_with_no_description_needs_nothing(self):
        tagged = programme(themes=["livelihoods"], tag_note="'livelihoods flagship'")
        bare = programme(name="Gram Seva", description=None)
        r = research(findings=[tagged, bare], gaps=every_concept_gapped(skip={"program"}))
        assert lines(r) == []


class TestAnOpenFieldBecomesANotReachedGap:
    """A save fills each open field with the gaps the hole describes, and those gaps answer it."""

    def test_the_gaps_answer_every_hole(self):
        identity = {"concept": "identity", "name": "Example Foundation", "confidence": "high",
                    "source_url": URL, "evidence": "Example Foundation is a Section 8 company in Assam."}
        years = ["FY2023-24", "FY2022-23"]
        r = research(findings=[identity, programme(), spend()], years=years)
        gaps = [g for h in unanswered(r) for g in h.gaps()]
        assert {g["reason"] for g in gaps} == {"not_reached"}
        assert unanswered(research(findings=[identity, programme(), spend()], years=years, gaps=gaps)) == []

    def test_a_yearly_concept_with_nothing_gets_a_gap_per_year(self):
        years = ["FY2023-24", "FY2022-23"]
        r = research(gaps=every_concept_gapped(skip={"csr_spend"}), years=years)
        [hole] = unanswered(r)
        assert [(g["concept"], g["fiscal_year"]) for g in hole.gaps()] == [("csr_spend", y) for y in years]

    def test_a_programme_gap_names_the_programme(self):
        r = research(findings=[programme()], gaps=every_concept_gapped(skip={"program"}))
        [hole] = unanswered(r)
        assert hole.gaps() == [{"concept": "program", "field": "themes", "fiscal_year": None,
                                "reason": "not_reached", "detail": "'SBIF LEAP': Not recorded by the researcher."}]

    def test_one_programme_from_two_sources_is_one_hole(self):
        twice = [programme(), programme(source_url="https://example.org/about")]
        assert len(unanswered(research(findings=twice, gaps=every_concept_gapped(skip={"program"})))) == 1

    def test_a_programme_from_a_private_source_is_still_a_hole_but_never_named(self):
        staff = programme(name="Staff Only", source_url="https://staff-sources.sangam.invalid/workbook")
        r = research(findings=[staff], gaps=every_concept_gapped(skip={"program"}))
        [hole] = unanswered(r)
        assert "Staff Only" not in str(hole)
        assert hole.gaps() == [{"concept": "program", "field": "themes", "fiscal_year": None,
                                "reason": "not_reached", "detail": "Not recorded by the researcher."}]

    def test_two_private_programmes_are_one_hole(self):
        staff = [programme(name=n, source_url="https://staff-sources.sangam.invalid/workbook") for n in ("A1", "B2")]
        assert len(unanswered(research(findings=staff, gaps=every_concept_gapped(skip={"program"})))) == 1

    def test_a_programme_from_a_private_and_a_public_source_is_one_hole(self):
        staff = programme(source_url="https://staff-sources.sangam.invalid/workbook")
        r = research(findings=[staff, programme()], gaps=every_concept_gapped(skip={"program"}))
        assert len(unanswered(r)) == 1
