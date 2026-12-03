"""make foreign-load: the match list a person decides, and what the second pass writes."""

import csv
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fakes_pg import Pool

from app.ingest.bulk import foreign as bulk
from app.ingest.bulk import load
from app.ingest.catalog.matcher import Match

AT = datetime(2026, 11, 25, tzinfo=UTC)


def publisher(ref="XM-1", name="Some Ministry"):
    return bulk.Publisher(key=ref or name, name=name, iati_org_id=ref, funder_type="bilateral_multilateral",
                          source_url="u", fetched_at=AT)


def line(pub="XM-1", iati_id="XM-1-1"):
    return bulk.Line(publisher=pub, iati_id=iati_id, project_name="Water", partner_name=None, fiscal_year="FY2019-20",
                     amount=10.0, amount_original=None, currency=None, is_ongoing=None, as_of="2019", notes="n",
                     source_url="u", fetched_at=AT)


def test_a_match_file_round_trips_each_decision(tmp_path):
    pubs = {"XM-1": publisher(), "Bee": publisher(None, "Bee"), "C-1": publisher("C-1", "Cee")}
    rows = [{"iati_org_id": "XM-1", "iati_name": "Some Ministry", "use_funder_id": "7"},
            {"iati_org_id": "", "iati_name": "Bee", "use_funder_id": "NEW"},
            {"iati_org_id": "C-1", "iati_name": "Cee", "use_funder_id": "9"}]
    path = tmp_path / "m.csv"
    load.write_matches(path, [{c: r.get(c, "") for c in load.MATCH_COLUMNS} for r in rows])
    assert load.read_matches(path, pubs) == {"XM-1": 7, "Bee": None, "C-1": 9}


def test_a_blank_unknown_or_missing_row_refuses(tmp_path):
    pubs = {"XM-1": publisher(), "C-1": publisher("C-1", "Cee")}
    path = tmp_path / "m.csv"
    load.write_matches(path, [
        {"iati_org_id": "XM-1", "iati_name": "Some Ministry", "use_funder_id": ""},
        {"iati_org_id": "Z", "iati_name": "Zed", "use_funder_id": "new"}])
    with pytest.raises(SystemExit) as e:
        load.read_matches(path, pubs)
    msg = str(e.value)
    assert "'Zed' is not a publisher" in msg and "give a funder ID or 'new'" in msg and "'Cee' is missing" in msg


async def test_resolve_lists_each_publisher_by_project_count(monkeypatch):
    async def resolve_funder(_conn, name, external_ids=None):
        if name == "Some Ministry":
            return Match(method="external_id", entity_id=7)
        if name == "Close Name":
            return Match(method="trigram", candidates=[{"id": 3, "name": "Close Names", "score": 0.8}])
        return Match(method="none")

    monkeypatch.setattr(load, "resolve_funder", resolve_funder)
    pubs = {"XM-1": publisher(), "Close Name": publisher(None, "Close Name"), "New": publisher(None, "New")}
    pool = Pool({"SELECT name FROM funders": [{"name": "Some Ministry Ltd"}]})
    rows = await load.resolve(pool, pubs, [line(), line(iati_id="2"), line("New", "3"), line("Close Name", "4")])
    assert [(r["iati_name"], r["projects"], r["use_funder_id"]) for r in rows] == [
        ("Some Ministry", 2, 7), ("Close Name", 1, ""), ("New", 1, "new")]
    assert rows[0]["funder_name"] == "Some Ministry Ltd" and rows[1]["candidates"] == "3: Close Names (0.8)"


async def test_a_chosen_funder_gains_its_iati_id():
    pool = Pool({"external_ids->>'iati_org_id' = %s": []})
    assert await load._funder(pool.conn, publisher(), 7) == (7, "matched")
    assert pool.sent("UPDATE funders SET funder_type")[0][-1] == 7


async def test_a_rerun_reuses_the_funder_it_created_and_a_clash_refuses():
    pool = Pool({"external_ids->>'iati_org_id' = %s": [{"id": 4}]})
    assert await load._funder(pool.conn, publisher(), None) == (4, "matched")
    with pytest.raises(SystemExit, match="held by funder 4, not 9"):
        await load._funder(pool.conn, publisher(), 9)


async def test_no_choice_and_no_holder_adds_a_placeholder(monkeypatch):
    async def free_slug(_conn, base):
        return base

    monkeypatch.setattr(load, "free_slug", free_slug)
    pool = Pool({"INSERT INTO funders": [{"id": 12}]})
    assert await load._funder(pool.conn, publisher(None, "Some Ministry"), None) == (12, "added")
    assert pool.sent("INSERT INTO funders")[0][0] == "some-ministry"


async def test_apply_writes_lines_clears_old_ones_and_refills_us_foundations(monkeypatch):
    async def funder(_conn, p, chosen, _refs):
        return (chosen or 50), ("matched" if chosen else "added")

    monkeypatch.setattr(load, "_funder", funder)
    fd = bulk.Foundation(ein="12-3456789", name="F", latest_tax_period="202312", tax_periods=["202312"],
                         latest_object_id="1", latest_xml_batch_id=None, source_url="u", fetched_at=AT)
    pool = Pool(rowcount=4, held=1)
    counts = await load.apply(pool, {"XM-1": publisher(), "Bee": publisher(None, "Bee")},
                              [line(), line(iati_id="2")], {"XM-1": 7, "Bee": None}, [fd])
    assert counts == {"funders added": 1, "funders matched": 1, "lines written": 1,
                      "lines a researched line holds": 1, "old IATI lines deleted": 4, "us_foundations": 1}
    assert len(pool.sent("INSERT INTO funder_activity")) == 2 and pool.sent("TRUNCATE us_foundations")
    assert pool.sent("DELETE FROM funder_activity WHERE source_key = 'iati_d_portal' AND external_ref")[0][:3] == (
        "XM-1-1", 7, "FY2019-20")
    order = [s for s, _ in pool.conn.writes]
    assert order.index(load.REKEYED) < order.index(load.UPSERT)
    assert any(s == "copy row" for s, _ in pool.conn.writes)


def _fakes(monkeypatch, tmp_path, rows):
    lines = [line()]
    monkeypatch.setattr(load, "read_iati", lambda _d: ({"XM-1": publisher()}, lines, Counter({"why": 2})))
    monkeypatch.setattr(load, "read_irs", lambda _d: [])
    monkeypatch.setattr(load, "get_settings", lambda: SimpleNamespace(database_url="x"))
    closed = []

    class P:
        async def open(self):
            pass

        async def close(self):
            closed.append(1)

    async def resolve(_pool, _pubs, _lines):
        return rows

    async def apply(*_a):
        return {"lines written": 1}

    monkeypatch.setattr(load, "make_pool", lambda *_a, **_k: P())
    monkeypatch.setattr(load, "resolve", resolve)
    monkeypatch.setattr(load, "apply", apply)
    return closed


async def test_main_first_pass_writes_the_match_list(monkeypatch, tmp_path, capsys):
    rows = [{c: "" for c in load.MATCH_COLUMNS} | {"use_funder_id": "new"},
            {c: "" for c in load.MATCH_COLUMNS} | {"use_funder_id": 7},
            {c: "" for c in load.MATCH_COLUMNS}]
    closed = _fakes(monkeypatch, tmp_path, rows)
    out = tmp_path / "m.csv"
    assert await load.main(Path("i"), Path("r"), out, write=False) == 0
    assert "1 new, 1 matched, 1 close names" in capsys.readouterr().out and closed
    assert len(list(csv.DictReader(out.open()))) == 3


async def test_main_second_pass_applies_the_decided_list(monkeypatch, tmp_path, capsys):
    _fakes(monkeypatch, tmp_path, [])
    monkeypatch.setattr(load, "read_matches", lambda *_a: {"XM-1": None})
    assert await load.main(Path("i"), Path("r"), tmp_path / "m.csv", write=True) == 0
    assert "lines written" in capsys.readouterr().out


async def test_a_rerun_reuses_the_funder_that_holds_the_publishers_lines():
    pool = Pool({"SELECT DISTINCT f.id FROM funder_activity": [{"id": 31}]})
    assert await load._funder(pool.conn, publisher(None, "Some Ministry"), None, ["P-1"]) == (31, "matched")
    assert not pool.sent("INSERT INTO funders")
    lookup = next(sql for sql, _ in pool.conn.writes if "SELECT DISTINCT f.id" in sql)
    assert "lower(f.name) = lower(%s)" in lookup and "iati_org_id" not in lookup  # researched ones count too
