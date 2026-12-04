import pytest
from pydantic import ValidationError

from app.ingest.catalog.rows import note_in_name
from app.ingest.research.finding_types import STORED, IdentityFinding, OrgIdentityFinding

NOTES = [
    "Example Foundation (CSR arm; separate public charitable trust)",
    "Example Towers Limited merger with Sample Towers — effective date and renaming",
    "Example Pharma (India operations: Pune)",
    "Example Global Foundation (global, separate from the Indian operating company)",
    "Example Tech (Impact CSR wing)",
    "Example Foundation (India office, New Delhi)",
    "Royal Society for Example Care (trading as Example Care)",
    "Example Steel Limited (formerly Example Steel & Power Limited)",
    "Example Rings Limited (now Sample Auto Limited)",
    "Example Foundation (related, distinct entity)",
    "A. Example (HNI giving; no foundation entity found)",
    "Example Trust (IRS name: Larson Example Trust)",
    "Example Foundation (philanthropic arm of the Example Group)",
    "Example Foundation (India, Nepal and Sri Lanka office, New Delhi)",
    "Example Foundation (CSR Arm of Example Ltd)",
    "Example Rings Limited (Now Sample Auto Limited)",
    "Example Global Foundation (Separate from the Indian company)",
    "Example Foundation (Unit Of Example Ltd)",
]


def test_an_unclosed_bracket_is_quick():
    assert not note_in_name("(x " * 50_000)
NAMES = [
    "Example Pharma (India) Private Limited",
    "Example Energy (Barmer) Limited",
    "Example Kinder Aid (EKA)",
    "Example R&D Institute India - Pune Private Limited",
    "Example Frauenbund (efb) – Aktion Fasttag",
    "Example Armaments Limited",
    "Example Unity Foundation",
    "Example Red Cross Society (Delhi State Branch)",
    "Example Food Foundation (Hubli Unit)",
    "Example Welfare Board (Ex-Servicemen Welfare Wing)",
    "Example Limited (Agri Business Division)",
    "Centre for Example Research (CSR)",
    "Association for Example Management (ARM)",
    "National Example for Women (NOW)",
    "Example: Every Child in School",
    "Example Trusts — Sir Example Trust",
    "Example (Giving Tree)",
    "Example School (Parent Teacher Association)",
    "Example (Effective Altruism India)",
    "Example Club (Related Charities)",
    "Example Ltd (Global Operations)",
    "Example Media (NOW Network)",
]


@pytest.mark.parametrize("name", NOTES)
def test_a_note_is_caught(name):
    assert note_in_name(name)


@pytest.mark.parametrize("name", NAMES)
def test_a_name_with_brackets_or_a_dash_is_not(name):
    assert not note_in_name(name)


FUNDER = {"concept": "identity"}
ORG = {"concept": "org_identity", "source_type": "org_document", "evidence_tier": "claimed"}


@pytest.mark.parametrize("model, extra", [(IdentityFinding, FUNDER), (OrgIdentityFinding, ORG)])
def test_a_new_identity_finding_with_a_note_is_refused_and_a_stored_one_is_kept(model, extra):
    fields = {**extra, "name": NOTES[0], "source_url": "https://example.org", "source_name": "Example",
              "confidence": "high", "evidence": "Example Foundation is the CSR arm of Example Limited."}
    with pytest.raises(ValidationError, match="a note in it"):
        model.model_validate(fields)
    assert model.model_validate(fields, context=STORED).name == NOTES[0]
    assert model.model_validate({**fields, "name": "Example Foundation"}).name == "Example Foundation"
