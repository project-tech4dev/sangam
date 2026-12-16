"""An NGO has no parent: research saved with one still loads, and nothing reads it."""

from __future__ import annotations

from app.ingest.catalog.promote_records import merged_identity
from app.ingest.research.expectations import expected_fields
from app.ingest.research.finding_types import STORED, OrgIdentityFinding

URL = "https://example.org/about"


def org(name: str, **over) -> dict:
    return {"concept": "org_identity", "name": name, "confidence": "high", "source_url": URL,
            "source_type": "org_document", "evidence_tier": "claimed",
            "evidence": f"{name} is a public charitable trust registered in Assam.", **over}


def test_research_saved_with_a_parent_still_loads_without_it():
    for context in (STORED, None):
        finding = OrgIdentityFinding.model_validate(org("Example Trust", parent_name="Example Network"),
                                                    context=context)
        assert "parent_name" not in finding.model_dump()


def test_an_ngo_is_not_asked_for_a_parent_and_a_funder_still_is():
    assert "parent_name" not in [e.name for e in expected_fields("org_identity")]
    assert "parent_name" in [e.name for e in expected_fields("identity")]


def test_research_saved_with_a_parent_never_merges_that_body_in():
    unit = org("Example Trust Chapter", parent_name="Example Trust")
    network = org("Example Trust", website="https://network.example.org")
    report = {"reasons": []}
    fields, _ = merged_identity([network, unit], "org_identity", report, ("Example Trust Chapter",))
    assert fields["name"] == "Example Trust Chapter" and "Example Trust" not in (fields.get("aliases") or [])
    assert not fields.get("website") and any("not merged into it" in r for r in report["reasons"])
