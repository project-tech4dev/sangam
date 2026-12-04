"""IATI projects and the IRS 990-PF list: what becomes a spend line, at what amount and year, and what is left out."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime

import pytest

from app.core import fx
from app.ingest.bulk import foreign as f

AT = datetime(2026, 11, 25, tzinfo=UTC)


def activity(**over: str) -> dict[str, str]:
    row = {
        "iati-identifier": "XM-DAC-1-1", "title": "Clean water in Bihar", "reporting-org": "Some Ministry",
        "reporting-org-ref": "XM-DAC-1", "reporting-org-type": "Government", "default-currency": "USD",
        "total-Disbursement": "1000000", "total-Expenditure": "", "start-actual": "2018-05-01", "start-planned": "",
        "end-actual": "", "end-planned": "2021-03-31", "activity-status-code": "2", "sector": "Water supply",
        "sector-code": "14030", "recipient-country-code": "IN", "recipient-country-percentage": "",
        "participating-org (Implementing)": "WaterAid India", "default-finance-type-code": "110",
    }
    return row | over


class TestFiscalYear:
    @pytest.mark.parametrize(("day", "fy"), [("2018-05-31", "FY2018-19"), ("2019-03-31", "FY2018-19"),
                                             ("2019-04-01", "FY2019-20"), ("1999-12-01", "FY1999-00")])
    def test_april_to_march(self, day, fy):
        assert f.fiscal_year(day) == fy

    @pytest.mark.parametrize("day", ["", "2018", "31/05/2018", None])
    def test_not_a_date_is_none(self, day):
        assert f.fiscal_year(day) is None


class TestIndiaShare:
    def test_the_share_given_for_india(self):
        assert f.india_share("KE;IN;BD", "50;6;44") == pytest.approx(0.06)

    @pytest.mark.parametrize(("codes", "pcts", "regions", "basis"), [
        ("IN", "", "", ("india_only", None)),
        ("IN", "100", "", ("india_only", None)),
        ("IN", "", "100", ("share_unknown", None)),  # a region beside India: not all of it is India's
        ("KE;IN", "75;25", "", ("india_share", 0.25)),
        ("KE;IN", "", "", ("share_unknown", None)),
        ("KE;IN", "75", "", ("share_unknown", None)),
        ("KE;IN", "75;x", "", ("share_unknown", None)),
    ])
    def test_india_basis(self, codes, pcts, regions, basis):
        assert f.india_basis(codes, pcts, regions) == basis

    @pytest.mark.parametrize(("code", "flow"), [
        ("110", "grant"), ("421", "loan"), ("510", "equity"), ("1100", "guarantee"), ("", "unknown"), ("4", "unknown"),
        ("999", "unknown"),
    ])
    def test_flow_type(self, code, flow):
        assert f.flow_type(code) == flow

    @pytest.mark.parametrize(("codes", "pcts"), [("IN", "100"), ("IN;KE", ""), ("IN;KE", "50"), ("KE;BD", "50;50"),
                                                 ("IN;KE", "x;50"), ("IN;KE", "100;0"), ("IN;KE", "0;100")])
    def test_no_usable_share_is_none(self, codes, pcts):
        assert f.india_share(codes, pcts) is None


class TestLifetimeTotal:
    def test_disbursed_before_spent(self):
        assert f.lifetime_total({"total-Disbursement": "500", "total-Expenditure": "900"}) == (500.0, "disbursed")

    def test_spent_when_nothing_was_disbursed(self):
        assert f.lifetime_total({"total-Disbursement": "0", "total-Expenditure": "900"}) == (900.0, "spent")

    @pytest.mark.parametrize("value", ["", "0", "-5", "!Mixed currency"])
    def test_no_positive_number_is_none(self, value):
        assert f.lifetime_total({"total-Disbursement": value, "total-Expenditure": ""}) is None


class TestPartner:
    def test_short_names_pass_through(self):
        assert f.partner(" WaterAid India ") == ("WaterAid India", None)

    @pytest.mark.parametrize("value", ["", "   ", "1234", ";;"])
    def test_no_letters_is_no_partner(self, value):
        assert f.partner(value) == (None, None)

    def test_a_long_list_is_cut_at_a_name_and_kept_whole_for_notes(self):
        names = ";".join(f"Partner organisation number {i}" for i in range(40))
        short, full = f.partner(names)
        assert len(short) <= f.PARTNER_MAX + len(" and others")
        assert short.endswith(" and others") and ";" in short and not short.startswith(";")
        assert full == names


class TestProjectLine:
    def test_a_single_country_project_converts_at_its_start_year(self):
        ln = f.project_line(activity(), "XM-DAC-1", AT)
        assert ln.fiscal_year == "FY2018-19"
        assert (ln.amount_original, ln.currency) == (1_000_000, "USD")
        assert ln.amount == fx.inr_for(1_000_000, "USD", "FY2018-19")[0]
        assert ln.is_ongoing is True and ln.partner_name == "WaterAid India"
        assert ln.as_of == "2018-05-01 to 2021-03-31"
        assert ln.source_url == "https://d-portal.org/ctrack.html#view=act&aid=XM-DAC-1-1"
        assert "IATI activity XM-DAC-1-1." in ln.notes and "Lifetime total disbursed" in ln.notes
        assert "Finance: grant (IATI type 110)." in ln.notes and "RBI FY2018-19" in ln.notes

    def test_india_share_scales_the_amount_and_says_so(self):
        ln = f.project_line(activity(**{"recipient-country-code": "KE;IN", "recipient-country-percentage": "75;25"}),
                            "p", AT)
        assert ln.amount_original == 250_000
        assert "India share 25% of USD 1,000,000." in ln.notes

    def test_several_countries_with_no_share_keep_no_amount(self):
        ln = f.project_line(activity(**{"recipient-country-code": "KE;IN;BD"}), "p", AT)
        assert (ln.amount, ln.amount_original, ln.currency, ln.amount_basis) == (None, None, None, "share_unknown")
        assert "no amount is counted" in ln.notes and "Whole project: " in ln.notes

    def test_india_alone_is_all_india(self):
        ln = f.project_line(activity(), "p", AT)
        assert (ln.amount_basis, ln.india_share, ln.flow_type) == ("india_only", None, "grant")

    def test_one_that_started_before_the_rates_is_filed_under_its_end_year(self):
        ln = f.project_line(activity(**{"start-actual": "2009-01-01", "end-planned": "2018-05-31"}), "p", AT)
        assert ln.fiscal_year == "FY2018-19"
        assert "Filed under the year it ended: it started 2009-01-01" in ln.notes

    def test_a_loan_says_so(self):
        assert "Finance: loan (IATI type 421)." in f.project_line(
            activity(**{"default-finance-type-code": "421"}), "p", AT).notes

    @pytest.mark.parametrize("code", ["", "4", "999"])
    def test_no_usable_finance_type_says_it_may_be_a_loan(self, code):
        assert "Finance type not given: may be a loan." in f.project_line(
            activity(**{"default-finance-type-code": code}), "p", AT).notes

    def test_a_rupee_project_has_no_original_amount(self):
        ln = f.project_line(activity(**{"default-currency": "INR"}), "p", AT)
        assert (ln.amount, ln.amount_original, ln.currency) == (1_000_000, None, None)

    def test_a_cross_rate_currency_converts(self):
        ln = f.project_line(activity(**{"default-currency": "sek"}), "p", AT)
        assert ln.currency == "SEK" and "ECB SEK per EUR" in ln.notes

    @pytest.mark.parametrize(("over", "why"), [
        ({"total-Disbursement": ""}, "no money disbursed or spent"),
        ({"total-Disbursement": "!Mixed currency"}, "totals in mixed currencies"),
        ({"default-currency": "XOF"}, "currency blank or not converted"),
        ({"default-currency": ""}, "currency blank or not converted"),
        ({"start-actual": "2005-01-01", "end-planned": "2010-01-01"}, "no year with a rate"),
        ({"start-actual": "", "end-planned": ""}, "no year with a rate"),
    ])
    def test_what_is_left_out_says_why(self, over, why):
        assert f.project_line(activity(**over), "p", AT) == why


def test_read_iati_keeps_funder_publishers_and_names_duplicate_titles(tmp_path):
    rows = [activity(), activity(**{"iati-identifier": "XM-DAC-1-2"}),
            activity(**{"iati-identifier": "UNI-1", "reporting-org-type": "Academic, Training and Research",
                        "reporting-org": "A university", "reporting-org-ref": "UNI"})]
    path = tmp_path / "activity_0001.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (tmp_path / "activity_0001.csv.meta.json").write_text(json.dumps({"retrieved_at": AT.isoformat()}))

    publishers, lines, skipped = f.read_iati(tmp_path)
    assert list(publishers) == ["XM-DAC-1"]
    assert publishers["XM-DAC-1"].funder_type == "bilateral_multilateral"
    assert publishers["XM-DAC-1"].iati_org_id == "XM-DAC-1"
    assert sorted(ln.project_name for ln in lines) == ["Clean water in Bihar (XM-DAC-1-1)",
                                                       "Clean water in Bihar (XM-DAC-1-2)"]
    assert skipped == {"publisher is not a funder type": 1}


def test_distinct_leaves_unique_titles_alone():
    a = f.project_line(activity(), "p", AT)
    b = f.project_line(activity(**{"iati-identifier": "X-2", "start-actual": "2019-05-01"}), "p", AT)
    assert [ln.project_name for ln in f.distinct([a, b])] == ["Clean water in Bihar"] * 2


class TestIrs:
    @pytest.mark.parametrize(("raw", "ein"), [("131684331", "13-1684331"), ("1684331", "00-1684331"),
                                              ("13-1684331", "13-1684331"), ("0", None), ("", None),
                                              ("1234567890", None)])
    def test_ein(self, raw, ein):
        assert f.ein(raw) == ein

    def test_one_row_per_ein_from_its_latest_filing(self, tmp_path):
        head = "RETURN_ID,FILING_TYPE,EIN,TAX_PERIOD,SUB_DATE,TAXPAYER_NAME,RETURN_TYPE,DLN,OBJECT_ID,XML_BATCH_ID\n"
        (tmp_path / "index_2023.csv").write_text(
            head + "1,EFILE,131684331,202212,2023,FORD FOUNDATION OLD,990PF,1,202301,\n"
                   "2,EFILE,111111111,202212,2023,A PUBLIC CHARITY,990,2,202302,\n")
        (tmp_path / "index_2024.csv").write_text(
            head + "3,EFILE,131684331,202312,2024,FORD FOUNDATION,990PF,3,202401,2024_TEOS_XML_01A\n"
                   "4,EFILE,131684331,bad,2024,FORD FOUNDATION,990PF,4,202402,\n")

        [ford] = f.read_irs(tmp_path)
        assert (ford.ein, ford.name, ford.latest_tax_period) == ("13-1684331", "FORD FOUNDATION", "202312")
        assert ford.tax_periods == ["202212", "202312"]
        assert (ford.latest_object_id, ford.latest_xml_batch_id) == ("202401", "2024_TEOS_XML_01A")
        assert ford.source_url == f.IRS_INDEX_URL.format(year=2024)
