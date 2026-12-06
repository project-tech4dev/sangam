from types import SimpleNamespace

from app.ingest.catalog.promote import _replaces_claim
from app.ingest.catalog.promote_records import merged_identity
from app.ingest.catalog.writer import RANKED_PROVENANCE, ranked_values
from app.ingest.catalog.writer_funder import by_claims


def test_a_third_party_that_writes_no_value_does_not_repoint_the_source():
    changes = {"source_url": {"old": "https://own.org", "new": "https://news.example"}}
    normal, forced = by_claims({"website": "https://own.org"}, changes, {"website": "news.example"}, {})
    assert normal == {} and forced == {}


def test_a_third_party_that_fills_a_blank_moves_the_source_with_it():
    changes = {"website": {"old": None, "new": "https://x.org"}, "source_url": {"old": "a", "new": "b"}}
    normal, _ = by_claims({"website": None}, changes, {"website": "news.example"}, {})
    assert set(normal) == {"website", "source_url"}


def test_source_class_moves_with_the_tier_not_as_a_ranked_fact():
    assert "source_class" in RANKED_PROVENANCE
    assert ranked_values(("value", "source_class")) == ("value",)


def test_a_stronger_cin_replaces_a_claimed_one_instead_of_being_held():
    stored = {"claimed_fields": {"cin": "news.example"}}
    assert _replaces_claim(stored, SimpleNamespace(claimed_fields={}), "cin")
    assert not _replaces_claim(stored, SimpleNamespace(claimed_fields={"cin": "other.example"}), "cin")
    assert not _replaces_claim({"claimed_fields": {}}, SimpleNamespace(claimed_fields={}), "cin")


def test_a_third_partys_tags_and_registry_numbers_stay_unwritten():
    third = {"concept": "identity", "name": "Axis Foundation", "source_url": "https://news.example/a",
             "source_class": 3, "themes": ["education"], "external_ids": {"pan": "AAAAA0000A"}, "aliases": ["Axis"]}
    fields, _ = merged_identity([third], "identity", {"reasons": []})
    assert fields["themes"] == [] and not fields.get("external_ids") and fields["aliases"] == ["Axis"]
