from types import SimpleNamespace

from app.ingest.catalog.promote import _match_ids, _replaces_claim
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
    assert fields["match_ids"] == {"pan": "AAAAA0000A"}  # still finds or rules out a namesake at resolve time


async def test_a_confirmed_rename_keeps_its_key_when_a_third_party_proposes_it():
    from app.ingest.catalog.writer import Gate, _rename_into

    sql: list[tuple[str, tuple]] = []
    rows = iter([{"name": "Old Programme", "summary": "own words", "source_class": 2}, None])

    class Result:
        def __init__(self, row):
            self.row = row

        async def fetchone(self):
            return self.row

    class Conn:
        async def execute(self, text, params=()):
            sql.append((text, params))
            return Result(next(rows, None))

    status, changes = await _rename_into(
        Conn(), "programs", 7, {"name": "New Programme"}, ("summary", "source_class"),
        {"summary": "news summary", "source_class": 3}, None, Gate(),
    )
    assert status == "updated" and set(changes) == {"name"}
    assert sql[-1][0].startswith("UPDATE programs SET name = %s")


def test_an_official_registry_number_is_tried_before_a_third_partys():
    record = SimpleNamespace(external_ids={"iati_org_id": "GB-1"}, match_ids={"ein": "12-3456789", "iati_org_id": "X"})
    assert list(_match_ids(record)) == ["iati_org_id", "ein"] and _match_ids(record)["iati_org_id"] == "GB-1"
