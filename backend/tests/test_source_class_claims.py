from types import SimpleNamespace

from app.ingest.catalog.promote import _match_ids, _replaces_claim
from app.ingest.catalog.promote_records import merged_identity
from app.ingest.catalog.writer import RANKED_PROVENANCE, ranked_values
from app.ingest.catalog.writer_funder import by_claims, keep_band, still_claimed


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


def test_a_weaker_money_origin_never_vetoes_a_stronger_one():
    own = {"concept": "identity", "name": "Axis Foundation", "source_url": "https://axis.org/a", "source_class": 2,
           "money_origin": "foreign"}
    news = {**own, "source_url": "https://news.example/a", "source_class": 3, "money_origin": "domestic"}
    fields, _ = merged_identity([news, own], "identity", {"reasons": []})
    assert fields["money_origin"] == "foreign"
    other = {**own, "source_url": "https://other.org/a", "money_origin": "domestic"}
    fields, _ = merged_identity([own, other], "identity", {"reasons": []})
    assert fields["money_origin"] == "unknown"  # two sources of the same strength still disagree


def test_a_grant_band_is_held_whole_when_one_end_alone_would_invert_it():
    existing = {"grant_size_min": 5_000_000, "grant_size_max": None}
    proposed = {"grant_size_min": 1_000_000, "grant_size_max": 2_500_000}
    only_max = {"grant_size_max": {"old": None, "new": 2_500_000}}
    assert keep_band(existing, proposed, only_max, {}) == [{}, {}]
    both = {**only_max, "grant_size_min": {"old": 5_000_000, "new": 1_000_000}}
    assert keep_band(existing, proposed, both) == [both]  # a whole, consistent band is written as it is
    assert keep_band(existing, proposed, {"website": {"old": None, "new": "x"}}) == [{"website": {"old": None, "new": "x"}}]


def test_a_claimed_end_keeps_its_mark_when_the_stronger_value_was_not_written():
    stored = {"grant_size_max": "news.example"}
    existing = {"grant_size_min": 50, "grant_size_max": 60}
    proposed = {"grant_size_min": 10, "grant_size_max": 20, "website": "https://f.org"}
    assert still_claimed(stored, {}, proposed, {}, existing) == stored  # the band was held whole, 60 stays a claim
    assert still_claimed(stored, {}, proposed, {"grant_size_max": {}}, existing) == {}
    assert still_claimed(stored, {}, {"grant_size_max": 60}, {}, existing) == {}  # the stronger source agrees


async def test_a_row_the_mca_load_wrote_still_asks_whatever_its_stored_class():
    from app.ingest.catalog.rows import FunderCsrYearRecord
    from app.ingest.catalog.writer import GATE
    from app.ingest.catalog.writer_funder import CSR_YEAR_UPDATABLE, write_csr_year

    stored = dict.fromkeys(CSR_YEAR_UPDATABLE) | {"notes": "MCA load 2025", "source_class": 3, "prescribed_csr": 1.0}
    calls: list[str] = []

    class Gate:
        plan = False
        same = 0

        def on_stronger(self, *a):
            calls.append("stronger")
            return "update"

        def on_change(self, *a, ask=False):
            calls.append(f"change ask={ask}")
            return "keep"

    class Conn:
        async def execute(self, text, params=()):
            outer = stored

            class Result:
                async def fetchone(self):
                    return outer

            return Result()

    rec = FunderCsrYearRecord(funder_name="Axis Foundation", fiscal_year="FY2023-24", prescribed_csr=9.0,
                              source_class=2, source_url="https://axis.org/ar", source_name="Axis",
                              fetched_at="2026-12-01T00:00:00Z")
    token = GATE.set(Gate())
    try:
        status, _ = await write_csr_year(Conn(), rec, 1, None)
    finally:
        GATE.reset(token)
    assert calls == ["change ask=True"] and status == "kept"


def test_a_third_party_never_fills_a_blank_on_a_row_a_stronger_source_wrote():
    from app.ingest.catalog.writer import by_class

    changes = {"admin_overheads": {"old": None, "new": 0.05}, "source_class": {"old": 1, "new": 3}}
    for stored in (1, 2, None):
        row = {"admin_overheads": None, "source_class": stored, "source_url": "https://mca.gov.in/x"}
        assert by_class(row, {"source_class": 3}, changes) == ({}, False)
    kept, stronger = by_class({"source_class": 3}, {"source_class": 3}, changes)
    assert kept == changes and not stronger


async def test_an_official_cin_moves_off_the_funder_a_third_party_gave_it_to():
    from app.ingest.catalog.matcher import Match
    from app.ingest.catalog.promote import _reconcile_with_stored
    from app.ingest.catalog.rows import FunderRecord

    sql: list[tuple[str, tuple]] = []
    holder = {"id": 4, "name": "Asha Trust", "claimed_fields": {"cin": "finanvo.in"}}

    class Result:
        def __init__(self, row):
            self.row = row

        async def fetchone(self):
            return self.row

    class Conn:
        async def execute(self, text, params=()):
            sql.append((text, params))
            return Result(holder if "WHERE cin" in text else None)

    rec = FunderRecord(name="Asha Industries Limited", cin="L12345MH2001PLC123456", source_url="https://mca.gov.in/x",
                       source_name="MCA", fetched_at="2026-12-01T00:00:00Z")
    report = {"held": [], "conflicts": []}
    out = await _reconcile_with_stored(Conn(), rec, Match("new"), report)
    assert out.cin == rec.cin and not report["held"] and "moves from 'Asha Trust'" in report["conflicts"][0]
    assert any(t.startswith("UPDATE funders SET cin = NULL") and p == (4,) for t, p in sql)

    sql.clear()
    holder["claimed_fields"] = {}
    report = {"held": [], "conflicts": []}
    out = await _reconcile_with_stored(Conn(), rec, Match("new"), report)
    assert out.cin is None and "already recorded on 'Asha Trust'" in report["held"][0]
    assert not any(t.startswith("UPDATE") for t, _ in sql)
