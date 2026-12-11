import io
from decimal import Decimal

import openpyxl
import pytest

from app.ingest.funder_data import mca_load
from tests.test_funder_data_run import Pool

HEAD = ("Year", "Company Name", "Class", "State", "Company Type", "RoC", "Sub Category", "Listing Status",
        "Average Net Profit", "CSR Prescribed Expenditure", "CSR Spent", "Local Area Spent", "S_No", "CSR_Project_s",
        "Development_Sector_s", "State", "District", "Project_Amount_Outlay_INR_Cr", "Amount_Spent_INR_Cr",
        "Mode_of_Implementation")


def row(company="Acme Widgets Ltd", year="2023-24", project="School kits", amount="1.5", s_no="1"):
    return (year, company, "Public", "Kerala", "Company having Share Capital", "RoC-Ernakulam", "Non-govt",
            "Unlisted", "100", "2", "2.5", "0", s_no, project, "Education", "Kerala", "Kochi", "1.6", amount,
            "Directly by Company")


def book(*sheets):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in sheets:
        ws = wb.create_sheet(name)
        for r in (HEAD, *rows):
            ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_lines_convert_crore_to_rupees_and_read_columns_by_position():
    (fy, rows), = mca_load.lines([row()], "h").items()
    r = dict(zip(mca_load.COLUMNS, rows[0], strict=True))
    assert fy == "FY2023-24" and r["company"] == "Acme Widgets Ltd"
    assert r["amount_spent"] == Decimal(15000000) and r["prescribed_csr"] == Decimal(20000000)
    assert r["registered_state"] == "Kerala" and r["state"] == "Kerala" and r["district"] == "Kochi"
    assert r["mode"] == "Directly by Company" and r["content_hash"] == "h"


def test_key_ignores_the_amount_and_counts_identical_lines():
    a = mca_load.lines([row(amount="1.5"), row(amount="9")], "h")["FY2023-24"]
    b = mca_load.lines([row(amount="2.0"), row(amount="9")], "h")["FY2023-24"]
    assert [r[0] for r in a] == [r[0] for r in b]
    assert a[0][0] != a[1][0] and a[0][0].endswith(":1") and a[1][0].endswith(":2")
    assert mca_load.lines([row(project="Other")], "h")["FY2023-24"][0][0] != a[0][0]


def test_blank_amounts_and_bad_years_and_blank_companies():
    out = mca_load.lines([row(amount=""), row(year="bad"), row(company="  ")], "h")
    assert list(out) == ["FY2023-24"] and out["FY2023-24"][0][mca_load.COLUMNS.index("amount_spent")] is None
    assert mca_load.rupees("n/a") is None


async def test_load_skips_an_unchanged_year_and_replaces_a_changed_one(monkeypatch):
    data = book(("2022-23", [row(year="2022-23")]), ("2023-24", [row(), row(project="Clinic")]))
    old = mca_load.year_hash(mca_load.by_year(mca_load.read_sheets(data))["FY2022-23"])

    async def read(bucket, key):
        return data

    monkeypatch.setattr(mca_load.storage, "read", read)
    pool = Pool({mca_load.HASHES: [{"fiscal_year": "FY2022-23", "content_hash": old}]})
    stats = await mca_load.load(pool, apply=True)
    assert stats == {"FY2022-23": "unchanged", "FY2023-24": "2 lines"}
    assert pool.sent(mca_load.DELETE) == [("FY2023-24",)]
    assert len(pool.sent(mca_load.INSERT)) == 2
    assert pool.sent(mca_load.LOGGED)[0][0::2] == ("FY2023-24", 2)


async def test_load_one_year_and_a_dry_run_writes_nothing(monkeypatch, tmp_path):
    f = tmp_path / "book.xlsx"
    f.write_bytes(book(("2022-23", [row(year="2022-23")]), ("2023-24", [row()])))
    pool = Pool({})
    assert await mca_load.load(pool, year="FY2023-24", path=str(f), apply=False) == {"FY2023-24": "1 lines (dry run)"}
    assert not pool.sent(mca_load.DELETE) and not pool.sent(mca_load.INSERT)
    with pytest.raises(SystemExit):
        await mca_load.load(pool, year="FY2019-20", path=str(f), apply=False)


async def test_a_year_split_across_two_sheets_loads_whole_and_once(monkeypatch, tmp_path):
    f = tmp_path / "book.xlsx"
    f.write_bytes(book(("part 1", [row()]), ("part 2", [row(), row(project="Clinic")])))
    pool = Pool({})
    assert await mca_load.load(pool, path=str(f), apply=True) == {"FY2023-24": "3 lines"}
    assert pool.sent(mca_load.DELETE) == [("FY2023-24",)]
    keys = [r[0] for r in pool.sent(mca_load.INSERT)]
    assert len(keys) == len(set(keys)) == 3


def test_a_new_loader_version_reloads_an_unchanged_year(monkeypatch):
    rows = [row()]
    old = mca_load.year_hash(rows)
    monkeypatch.setattr(mca_load, "VERSION", "mca-load-test")
    assert mca_load.year_hash(rows) != old


def test_a_sheet_without_a_header_keeps_its_first_row():
    wb = openpyxl.Workbook()
    wb.active.append(row())
    buf = io.BytesIO()
    wb.save(buf)
    assert len(mca_load.by_year(mca_load.read_sheets(buf.getvalue()))["FY2023-24"]) == 1
