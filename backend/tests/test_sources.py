"""A source code reaches people as words, from one list."""

import re
from datetime import date
from pathlib import Path

from app.core.sources import SOURCE_WORDS, source_words
from app.matching.rules import Identifier, _credential
from tests.test_matching_rules import org

RULE_5 = next(line for line in (Path(__file__).resolve().parents[1] / "app/ask/instructions.md").read_text().splitlines()
              if line.startswith("5. "))


def test_a_known_code_reads_as_words():
    assert source_words("staff_dataset") == "Sangam vetted sources"


def test_an_unknown_or_empty_code_reads_as_another_source():
    assert source_words("legacy_thing") == "another source"
    assert source_words(None) == "another source"


def test_rule_5_lists_the_words_and_no_code():
    for words in SOURCE_WORDS.values():
        assert words in RULE_5, words
    assert "<source_type>" not in RULE_5
    for code in SOURCE_WORDS:
        if not any(code in w for w in SOURCE_WORDS.values()):
            assert not re.search(rf"\b{code}\b", RULE_5), code


def test_a_claim_from_seed_data_names_it_in_words():
    o = org(identifiers={"12a": [Identifier("registered", "X1", True, None, "claimed", "seed")]})
    _, note = _credential("12a", o, date(2026, 10, 10))
    assert "claimed by Sangam's starter data" in note


def test_a_profile_identifier_serves_its_source_in_words():
    from app.schemas.profiles import ProfileIdentifier

    row = ProfileIdentifier(id_type="12a", status="registered", source_type="staff_dataset").model_dump()
    assert row["source_words"] == "Sangam vetted sources"
    assert ProfileIdentifier(id_type="12a", status="registered").model_dump()["source_words"] is None
