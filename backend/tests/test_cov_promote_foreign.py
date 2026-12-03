"""A foreign funder promoted against real Postgres: its dollars land as INR beside the original, its EIN finds it again."""

from __future__ import annotations

import pytest

from app.ingest.catalog.promote import promote
from app.ingest.catalog.writer import Gate
from tests.test_cov_promote import finding, funder, money, one, research, tag

pytestmark = pytest.mark.integration


def usd(value: float) -> dict:
    return {"value": value, "unit": "as_printed", "currency": "USD", "text": f"USD {value:,.0f}"}


def identity(name: str, **fields) -> dict:
    return finding("identity", "https://zz-foreign.example.org/about", name=name,
                   funder_type="private_foundation", **fields)


async def test_a_dollar_grant_lands_as_inr_beside_the_original(db):
    name = f"Zz Foreign Foundation {tag()}"
    report = await promote(db, await research(db, name, [
        identity(name),
        finding("partner", "https://zz-foreign.example.org/grants", fiscal_year="TY2024",
                partner_name="Zz Reading Partner", amount=usd(200_000), project_name="Libraries"),
    ]))
    line = await one(db, "SELECT * FROM funder_activity WHERE funder_id = %s AND kind = 'partner'",
                     report["entity"]["id"])
    assert (line["fiscal_year"], line["as_of"]) == ("FY2024-25", "TY2024")
    assert float(line["amount"]) == round(200_000 * 84.5756, 2)
    assert (float(line["amount_original"]), line["currency"]) == (200_000, "USD")
    assert "USD at 84.5756" in line["notes"]


async def test_a_dollar_amount_with_no_rate_or_line_is_held_not_written_as_rupees(db):
    name = f"Zz Old Grants Trust {tag()}"
    report = await promote(db, await research(db, name, [
        identity(name, grant_size_min=usd(50_000), grant_size_max=usd(200_000)),
        finding("partner", "https://zz-foreign.example.org/grants", fiscal_year="FY2012-13",
                partner_name="Zz Early Partner", amount=usd(10_000)),
        finding("rfp", "https://zz-foreign.example.org/call", title="Open call", status="open",
                amount_max=usd(100_000)),
    ]))
    held = " ".join(report["held"])
    assert "no USD rate for FY2012-13" in held and "only grant, spend and programme lines" in held
    assert "grant_size_min: USD 50,000 is USD" in held
    fid = report["entity"]["id"]
    assert await one(db, "SELECT 1 FROM funder_activity WHERE funder_id = %s", fid) is None
    assert (await one(db, "SELECT grant_size_min FROM funders WHERE id = %s", fid))["grant_size_min"] is None


async def test_a_rupee_line_keeps_no_original(db):
    name = f"Zz Rupee Foundation {tag()}"
    report = await promote(db, await research(db, name, [
        identity(name),
        finding("partner", "https://zz-foreign.example.org/grants", fiscal_year="FY2023-24",
                partner_name="Zz Rupee Partner", amount=money(0.5)),
    ]))
    line = await one(db, "SELECT amount, amount_original, currency FROM funder_activity WHERE funder_id = %s",
                     report["entity"]["id"])
    assert (float(line["amount"]), line["amount_original"], line["currency"]) == (5_000_000, None, None)


async def test_an_ein_finds_the_funder_under_another_spelling(db):
    ein = f"9{tag()[:1].translate(str.maketrans('abcdef', '123456'))}-{abs(hash(tag())) % 10_000_000:07d}"
    name = f"Zz Gates Style Foundation {tag()}"
    first = await promote(db, await research(db, name, [identity(name, external_ids={"ein": ein})]))
    stored = await one(db, "SELECT external_ids FROM funders WHERE id = %s", first["entity"]["id"])
    assert stored["external_ids"] == {"ein": ein}
    again = await promote(db, await research(db, f"The {name}", [identity(f"The {name}", external_ids={"ein": ein})]))
    assert again["entity"]["id"] == first["entity"]["id"]


async def test_an_ein_another_funder_holds_is_not_written(db):
    ein = f"8{tag()[:1].translate(str.maketrans('abcdef', '123456'))}-{abs(hash(tag())) % 10_000_000:07d}"
    other = await funder(db, f"Aardvark Philanthropies {tag()}", external_ids=f'{{"ein": "{ein}"}}')
    name = f"Zz Unrelated Fund {tag()}"
    report = await promote(db, await research(db, name, [identity(name, external_ids={"ein": ein})]))
    assert report["entity"]["id"] != other
    assert any(f"[funder:{other}]" in h for h in report["held"])
    assert (await one(db, "SELECT external_ids FROM funders WHERE id = %s", report["entity"]["id"]))[
        "external_ids"] == {}


async def test_a_foreign_csr_year_is_held_not_written_with_no_amounts(db):
    name = f"Zz Year Foundation {tag()}"
    report = await promote(db, await research(db, name, [
        identity(name),
        finding("csr_year", "https://zz-foreign.example.org/report", fiscal_year="FY2023-24", total_spent=usd(1_000_000)),
    ]))
    assert report["csr_years"] == []
    assert any("csr_year FY2023-24" in h and "USD" in h for h in report["held"])
    assert await one(db, "SELECT 1 FROM funder_csr_years WHERE funder_id = %s", report["entity"]["id"]) is None


async def test_a_rupee_figure_later_ends_the_foreign_pair_with_its_amount(db):
    name = f"Zz Pair Foundation {tag()}"
    line = {"fiscal_year": "FY2024-25", "partner_name": "Zz Pair Partner", "project_name": "Libraries"}
    first = await promote(db, await research(db, name, [
        identity(name), finding("partner", "https://zz-foreign.example.org/grants", amount=usd(200_000), **line)]))
    await promote(db, await research(db, name, [
        identity(name), finding("partner", "https://zz-foreign.example.org/grants", amount=money(0.5), **line)]))
    stored = await one(db, "SELECT amount, amount_original, currency FROM funder_activity WHERE funder_id = %s",
                       first["entity"]["id"])
    assert (float(stored["amount"]), stored["amount_original"], stored["currency"]) == (5_000_000, None, None)


async def test_a_confirmed_close_match_ends_the_foreign_pair_with_its_rupee_amount(db):
    name = f"Zz Rename Foundation {tag()}"
    url = "https://zz-foreign.example.org/grants"
    line = {"fiscal_year": "FY2024-25", "partner_name": "Zz Rename Partner"}
    first = await promote(db, await research(db, name, [
        identity(name), finding("partner", url, amount=usd(200_000), project_name="Rural Libraries", **line)]))
    fid = first["entity"]["id"]
    findings = [identity(name), finding("partner", url, amount=money(0.5), project_name="Rural Library", **line)]
    asked = await promote(db, await research(db, name, findings, slug=f"zz-ask-{tag()}"), gate=Gate())
    question = next(q for q in asked["questions"] if q["table"] == "funder_activity")
    await promote(db, await research(db, name, findings, slug=f"zz-upd-{tag()}"),
                  gate=Gate({question["id"]: "update"}))
    stored = await one(db, "SELECT amount, amount_original, currency FROM funder_activity WHERE funder_id = %s", fid)
    assert (float(stored["amount"]), stored["amount_original"], stored["currency"]) == (5_000_000, None, None)
