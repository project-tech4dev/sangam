from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.ingest.catalog.promote_records import funder_from
from app.ingest.catalog.rows import FunderRecord
from app.ingest.research.finding_types import IdentityFinding

PROV = {"source_url": "https://x.example.org", "source_name": "r", "fetched_at": datetime(2026, 11, 25, tzinfo=UTC),
        "content_hash": "h", "extractor_version": "v"}


@pytest.mark.parametrize("stored, promoted", [
    ("corporate_csr", "csr_company"), ("corporate_foundation", "csr_foundation"),
    ("family_trust", "private_foundation"), ("family_trust_network", "private_foundation"),
    ("international_agency", "international_agency"), ("impact_investor", "other"), ("", None), (None, None),
])
def test_a_brief_saved_before_0064_promotes_to_the_new_types(stored, promoted):
    assert FunderRecord(name="Misereor", funder_type=stored, **PROV).funder_type == promoted


def test_a_new_save_must_use_one_of_the_nine():
    fields = {"name": "Misereor", "source_url": "https://www.misereor.org", "confidence": "high", "evidence": "Misereor is the German "
              "Catholic Bishops' Organisation for Development Cooperation."}
    assert IdentityFinding.model_validate({**fields, "funder_type": "international_agency"}).funder_type
    with pytest.raises(ValidationError):
        IdentityFinding.model_validate({**fields, "funder_type": "corporate_csr"})


def test_an_old_identity_finding_promotes_as_the_new_type():
    row = {"slug": "tata-trusts", "canonical_name": "Tata Trusts", "entity_name": "Tata Trusts", "website": None,
           "researched_at": datetime(2026, 10, 1, tzinfo=UTC)}
    old = {"concept": "identity", "name": "Tata Trusts", "funder_type": "family_trust_network",
           "source_url": "https://www.tatatrusts.org", "source_name": "Tata Trusts", "confidence": "high",
           "evidence": "Tata Trusts is among India's oldest philanthropic organisations."}
    report = {"reasons": [], "held": []}
    assert funder_from(row, [old], report).funder_type == "private_foundation"


def _identity(funder_type, source_type):
    return {"concept": "identity", "name": "Caring Friends", "funder_type": funder_type, "source_type": source_type,
            "source_url": "https://caringfriends.in", "source_name": "Caring Friends", "confidence": "high",
            "evidence": "Caring Friends is a network of individuals who give to grassroots NGOs."}


def test_a_real_type_from_a_weaker_source_beats_other_from_a_stronger_one():
    row = {"slug": "caring-friends", "canonical_name": "Caring Friends", "entity_name": "Caring Friends",
           "website": None, "researched_at": datetime(2026, 10, 1, tzinfo=UTC)}
    findings = [_identity("impact_investor", "funder"), _identity("hni", "aggregator")]
    assert funder_from(row, findings, {"reasons": [], "held": []}).funder_type == "hni"
    assert funder_from(row, findings[:1], {"reasons": [], "held": []}).funder_type == "other"


@pytest.mark.parametrize("funder_type, bound, india_csr", [
    ("corporate_csr", True, True), ("corporate_foundation", False, None), ("csr_company", None, True),
    ("private_foundation", False, False), ("international_agency", None, None),
])
def test_a_brief_saved_before_0070_maps_its_flag_as_0065_did(funder_type, bound, india_csr):
    row = {"slug": "tcs", "canonical_name": "TCS", "entity_name": "TCS", "website": None,
           "researched_at": datetime(2026, 10, 1, tzinfo=UTC)}
    old = {"concept": "identity", "name": "TCS", "funder_type": funder_type, "section_135_bound": bound,
           "source_url": "https://www.tcs.com", "source_name": "TCS", "confidence": "high",
           "evidence": "TCS spends its CSR obligation under Section 135 of the Companies Act."}
    assert funder_from(row, [old], {"reasons": [], "held": []}).india_csr is india_csr


@pytest.mark.parametrize("funder_type, india_csr, money_origin, promoted", [
    ("csr_company", None, None, True), ("csr_foundation", None, "foreign", None),
    ("csr_foundation", False, None, False), ("private_foundation", None, None, None),
])
def test_a_new_corporate_funder_is_india_csr_unless_a_source_says_otherwise(funder_type, india_csr, money_origin,
                                                                            promoted):
    row = {"slug": "bharat-forge", "canonical_name": "Bharat Forge", "entity_name": "Bharat Forge", "website": None,
           "researched_at": datetime(2026, 11, 30, tzinfo=UTC)}
    new = {"concept": "identity", "name": "Bharat Forge", "funder_type": funder_type, "india_csr": india_csr,
           "money_origin": money_origin, "source_url": "https://www.bharatforge.com", "source_name": "Bharat Forge",
           "confidence": "high", "evidence": "Bharat Forge reports its CSR spend in its annual report each year."}
    assert funder_from(row, [new], {"reasons": [], "held": []}).india_csr is promoted


def _money(money_origin, url="https://www.misereor.org/about"):
    return {"concept": "identity", "name": "Misereor", "funder_type": "international_agency",
            "money_origin": money_origin, "source_url": url, "source_name": "Misereor", "confidence": "high",
            "evidence": "Misereor's income is church collections, donations and German federal grants."}


def test_money_origin_is_a_cited_value_never_unknown():
    assert IdentityFinding.model_validate(_money("foreign")).money_origin == "foreign"
    with pytest.raises(ValidationError):
        IdentityFinding.model_validate(_money("unknown"))


def test_money_origin_promotes_with_the_url_that_stated_it():
    row = {"slug": "misereor", "canonical_name": "Misereor", "entity_name": "Misereor", "website": None,
           "researched_at": datetime(2026, 11, 30, tzinfo=UTC)}
    plain = {**_money(None, "https://www.misereor.org"), "money_origin": None}
    rec = funder_from(row, [plain, _money("foreign")], {"reasons": [], "held": []})
    assert (rec.money_origin, rec.money_origin_source) == ("foreign", "https://www.misereor.org/about")
    assert funder_from(row, [plain], {"reasons": [], "held": []}).money_origin is None


def test_the_goal_list_offers_only_the_money_origins_a_finding_may_save():
    from app.ingest.research.expectations import expected_fields

    goal = next(f for f in expected_fields("identity") if f.name == "money_origin")
    assert goal.values == ("domestic", "foreign", "mixed")
    assert "never inferred" in goal.note and "gap" in goal.note
