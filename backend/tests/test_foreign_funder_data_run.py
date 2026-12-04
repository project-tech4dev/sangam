"""make foreign-funder-data against a scripted pool: reading the IRS files, placing grants, and what each step writes."""

import csv
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fakes_pg import Pool

from app.ingest.bulk import foreign as bulk
from app.ingest.funder_data import foreign as f

AT = datetime(2026, 11, 25, tzinfo=UTC)
RETURNS = ["object_id", "ein", "tax_period_end", "tax_year", "grants_paid", "assets_fmv", "retrieved_at"]
GRANTS = ["object_id", "grant_no", "recipient", "city", "province", "country", "status", "purpose", "amount"]


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def returns_row(oid, ein="123456789", period="2024-03-31", paid="1000"):
    return [oid, ein, period, "2023", paid, "5000", AT.isoformat()]


def grants_row(oid, no, recipient, country, amount, city="", province="", purpose="Health"):
    return [oid, no, recipient, city, province, country, "", purpose, amount]


@pytest.fixture(autouse=True)
def undo_log(monkeypatch):
    async def start(*_):
        return 1

    async def finish(*_):
        return True

    monkeypatch.setattr(f.undo, "start", start)
    monkeypatch.setattr(f.undo, "finish", finish)


def test_filing_url_drops_the_dash():
    assert f.filing_url("12-3456789", "77").endswith("/123456789/77/full")


@pytest.mark.parametrize(("city", "province", "state"), [
    ("", "Kerala", "Kerala"), ("", "KL", "Kerala"), ("", "MUMBAI", "Maharashtra"), ("Pune", "", "Maharashtra"),
    ("Delhi", "", "Delhi"), ("", "", None),
])
def test_state_of(city, province, state):
    assert f.state_of(city, province) == state


def test_same_year_is_at_most_a_year_apart():
    assert f.same_year("FY2023-24", "FY2024-25") and not f.same_year("FY2023-24", "FY2025-26")


def test_read_returns_keeps_the_latest_return_of_a_period_and_only_wanted_eins(tmp_path):
    write_csv(tmp_path / "r.csv", RETURNS, [returns_row("1"), returns_row("2"), returns_row("3", ein="999999999"),
                                            returns_row("4", period="")])
    got = f.read_returns(tmp_path / "r.csv", {"12-3456789"})
    assert list(got) == ["2"] and got["2"].grants_paid == 1000.0


def test_read_grants_keeps_the_grants_of_kept_returns(tmp_path):
    write_csv(tmp_path / "g.csv", GRANTS, [grants_row("1", "1", "A", "IN", "5"), grants_row("2", "1", "B", "IN", "6")])
    kept = {"1": object()}
    assert [g["recipient"] for g in f.read_grants(tmp_path / "g.csv", kept)["1"]] == ["A"]


def test_plan_irs_leaves_out_a_return_without_a_period_and_grants_without_an_amount():
    bad = f.Return("1", "12-3456789", "", "2023", None, None, AT)
    filings, lines, why = f.plan_irs({"12-3456789": 7}, {"1": bad}, {})
    assert filings == [] and lines == [] and why["return without a usable period"] == 1
    r = f.Return("2", "12-3456789", "2024-03-31", "2023", 10.0, None, AT)
    _, lines, why = f.plan_irs({"12-3456789": 7}, {"2": r}, {"2": [
        {"object_id": "2", "grant_no": "1", "recipient": "X", "city": "", "province": "", "country": "KE",
         "status": "", "purpose": "", "amount": "0"}]})
    assert lines == [] and why["no amount"] == 1


class _Located:
    def __init__(self, monkeypatch, ids):
        self.asked = []
        monkeypatch.setattr(f, "resolve_location", self.resolve)
        self.ids = ids

    async def resolve(self, _conn, state, district=None):
        self.asked.append((state, district))
        return self.ids.get((state, district)), None


def _grant(country="IN", city="", province="", name="Seva Trust", usd=100.0, ref="1:1"):
    return f.Grant(funder_id=7, country=country, fiscal_year="FY2023-24", partner_name=name, project_name="Health",
                   usd=usd, external_ref=ref, recipient_address=None, period_end="2024-03-31", source_url="u",
                   fetched_at=AT, status="Public charity", city=city, province=province)


async def test_place_finds_a_state_and_a_district_and_skips_other_countries(monkeypatch):
    located = _Located(monkeypatch, {("Kerala", None): 10, ("Kerala", "Kochi"): 11, ("Assam", None): 12})
    lines = [_grant(city="Kochi", province="Kerala"), _grant(city="Kochi", province="Kerala", ref="1:2"),
             _grant(province="Assam", ref="1:3"), _grant(province="Nowhere", ref="1:4"), _grant("KE", ref="1:5")]
    placed = await f.place(object(), lines)
    assert [(ln.state_id, ln.district_id) for ln in lines] == [(10, 11), (10, 11), (12, None), (None, None),
                                                              (None, None)]
    assert placed == {"district": 2, "state only": 1, "no place": 1}
    assert located.asked.count(("Kerala", None)) == 1  # the second Kochi line reads the cache


def test_a_merged_line_keeps_the_same_external_ref_whichever_grant_a_file_lists_first():
    a, b = _grant(ref="1:2"), _grant(ref="1:1")
    assert f.merge([a, b])[0].external_ref == "1:1" and f.merge([b, _grant(ref="1:2")])[0].external_ref == "1:1"


def test_a_grant_row_has_rupees_a_basis_and_notes():
    ln = _grant(ref="1:1")
    ln.grants, ln.refs = 2, ["1:1", "1:2"]
    row = f._grant_row(ln)
    assert row["basis"] == "india_only" and row["amount"] > 0 and row["usd"] == 100.0
    assert "2 grants" in row["notes"] and "Public charity" in row["notes"]
    assert f._grant_row(_grant("KE"))["basis"] is None
    old = _grant()
    old.fiscal_year = "FY1990-91"
    assert f._grant_row(old) is None


def _irs_files(tmp_path):
    write_csv(tmp_path / "irs990_returns.csv", RETURNS, [returns_row("1")])
    write_csv(tmp_path / "irs990_grants.csv", GRANTS, [
        grants_row("1", "1", "Seva Trust", "IN", "100", province="Kerala"),
        grants_row("1", "2", "Taken Trust", "IN", "50", province="Kerala", purpose="Taken"),
        grants_row("1", "3", "Old Trust", "IN", "20", purpose="Old"),
        grants_row("1", "4", "Kenya Trust", "KE", "30"),
        grants_row("1", "5", "Home Trust", "US", "30"),
    ])


def _irs_pool(**kw):
    taken = {"funder_id": 7, "fiscal_year": "FY2023-24", "state_location_id": 10, "location_id": None,
             "project_name": "Taken", "partner": "taken trust"}
    return Pool({"external_ids ? 'ein'": [{"id": 7, "ein": "12-3456789"}],
                 "source_key IS DISTINCT FROM %(src)s": [taken]}, **kw)


async def test_run_irs_dry_run_reports_and_writes_nothing(tmp_path, monkeypatch):
    _irs_files(tmp_path)
    _Located(monkeypatch, {("Kerala", None): 10})
    pool = _irs_pool()
    report = await f.run_irs(pool, tmp_path, [7], apply=False)
    assert report["India grants"] == 3 and report["grant lines to write"] == 3
    assert report["left out: a research line has the same recipient, purpose and year"] == 1
    assert report["left out: a grant in the US: counted in the filing, not listed"] == 1
    assert pool.sent("INSERT INTO") == []


async def test_run_irs_apply_writes_grants_filings_and_marks_worldwide_spend(tmp_path, monkeypatch):
    _irs_files(tmp_path)
    _Located(monkeypatch, {("Kerala", None): 10})
    pool = _irs_pool(rowcount=2, held=0)
    pool.conn.reads["SET amount_basis = 'worldwide'"] = [{"id": 5}]
    report = await f.run_irs(pool, tmp_path, None, apply=True)
    assert len(pool.sent("INSERT INTO funder_activity")) == 3
    assert len(pool.sent("INSERT INTO funder_filings")) == 1
    order = [s for s, _ in pool.conn.writes]
    at = {k: next(i for i, s in enumerate(order) if k in s) for k in
          ("UPDATE funder_activity a SET external_ref", "DELETE FROM funder_activity", "INSERT INTO funder_activity")}
    assert list(at.values()) == sorted(at.values())  # an amended grant is rekeyed, not deleted and re-inserted
    [rekey] = pool.sent("UPDATE funder_activity a SET external_ref")
    assert len(rekey["refs"]) == 3 and rekey["partners"] == [p.lower() for p in rekey["partners"]]
    [stale] = pool.sent("DELETE FROM funder_activity")
    assert stale["funders"] == [7] and stale["years"] == ["FY2023-24"] and len(stale["refs"]) == 3
    assert report["old grant lines deleted"] == 2 and report["research spend lines marked worldwide"] == 1


async def test_run_dedupe_dry_and_apply():
    official = [{"id": 1, "funder_id": 7, "fiscal_year": "FY2023-24", "amount": 1.0, "amount_original": 5000.0,
                 "partner_name": "Seva Trust"}]
    other = [{"id": 9, "funder_id": 7, "fiscal_year": "FY2023-24", "amount": 1.0, "amount_original": 5000.0,
              "currency": "USD", "partner_name": "Seva Trust India"}]
    reads = {"SELECT DISTINCT funder_id": [{"funder_id": 7}], "source_key = 'irs990pf' AND funder_id": official,
             "IS DISTINCT FROM 'irs990pf'": other}
    dry = Pool(reads)
    assert await f.run_dedupe(dry, None, apply=False) == {"filed grants": 1, "other grant lines": 1,
                                                          "repeat a filed grant": 1}
    pool = Pool(reads, rowcount=3)
    report = await f.run_dedupe(pool, [7], apply=True)
    assert report["cleared"] == 3 and pool.sent("SET duplicate_of = %s") == [(1, 9, 1)]


def _iati_file(tmp_path):
    header = ["iati-identifier", "title", "reporting-org", "reporting-org-ref", "reporting-org-type",
              "default-currency", "total-Disbursement", "total-Expenditure", "start-actual", "start-planned",
              "end-actual", "end-planned", "activity-status-code", "sector", "sector-code",
              "recipient-country-code", "recipient-country-percentage", "participating-org (Implementing)",
              "default-finance-type-code"]
    row = ["XM-1-1", "Water", "Min", "XM-1", "Government", "USD", "1000", "", "2019-05-01", "", "", "2021-03-31",
           "2", "Water", "14030", "IN", "", "WaterAid", "110"]
    write_csv(tmp_path / "iati_activity.csv", header, [row, row, ["x"] * 19])


async def test_run_iati_counts_projects_and_updates_their_lines(tmp_path):
    _iati_file(tmp_path)
    assert await f.run_iati(Pool(), tmp_path, None, apply=False) == {
        "projects read": 1, "projects: india_only, grant": 1}
    pool = Pool(rowcount=1)
    report = await f.run_iati(pool, tmp_path, [7], apply=True)
    [params] = pool.sent("UPDATE funder_activity SET amount")
    assert report["lines updated"] == 1 and params["iati_id"] == "XM-1-1" and params["ids"] == [7]
    assert bulk.SOURCE_KEY in f.IATI_UPDATE


def test_report_prints_scalars_and_skips_lists(capsys):
    f._report("irs", {"a": 1, "b": [1, 2]})
    out = capsys.readouterr().out
    assert "== irs" in out and "a: 1" in out and "b:" not in out


class _MainPool:
    opened = closed = False

    async def open(self):
        self.opened = True

    async def close(self):
        self.closed = True


@pytest.fixture
def steps(monkeypatch):
    ran = []
    pool = _MainPool()

    def make(name):
        async def step(*a, **k):
            ran.append(name)
            return {"n": 1}
        return step

    async def themes_run(_pool, funder, apply, today):
        ran.append(f"themes {funder}")
        return {}

    async def match_main(_arg):
        ran.append("match")

    monkeypatch.setattr(f, "make_pool", lambda *_a, **_k: pool)
    monkeypatch.setattr(f, "get_settings", lambda: SimpleNamespace(database_url="x"))
    monkeypatch.setattr(f, "run_irs", make("irs"))
    monkeypatch.setattr(f, "run_iati", make("iati"))
    monkeypatch.setattr(f, "run_dedupe", make("dedupe"))
    monkeypatch.setattr(f.themes, "run", themes_run)
    monkeypatch.setattr(f.match, "main", match_main)
    return ran, pool


async def test_main_runs_every_step_then_match_when_applied(steps, tmp_path):
    ran, pool = steps
    await f.main(tmp_path, list(f.STEPS), None, apply=True)
    assert ran == ["irs", "iati", "dedupe", "themes None", "match"] and pool.opened and pool.closed


async def test_main_skips_match_in_a_dry_run_and_with_a_funder(steps, tmp_path, capsys):
    ran, _ = steps
    await f.main(tmp_path, ["themes", "match"], [3], apply=False)
    assert ran == ["themes 3"] and "skipped in a dry run" in capsys.readouterr().out
    await f.main(tmp_path, ["match"], [3], apply=True)
    assert ran == ["themes 3"] and "skipped with --funder" in capsys.readouterr().out
