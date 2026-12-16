"""Foreign money: converted once, at a sourced yearly rate, and never passed off as rupees."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core import fx
from app.ingest.catalog.promote_records import merged_identity
from app.ingest.catalog.rows import FunderRecord, normalise_external_ids
from app.ingest.research.finding_types import IdentityFinding, Money, PartnerFinding, to_inr

EVIDENCE = "The foundation's grants database lists this grant to the organisation."


def usd(value: float) -> dict:
    return {"value": value, "unit": "as_printed", "currency": "USD", "text": f"USD {value:,.0f}"}


class TestRates:
    def test_usd_in_a_year_the_table_has_converts_at_its_rate(self):
        inr, note = fx.inr_for(200_000, "USD", "FY2024-25")
        assert inr == round(200_000 * 84.5756, 2)
        assert note == "USD at 84.5756, RBI FY2024-25 average"

    def test_yen_is_quoted_per_hundred(self):
        assert fx.rate("JPY", "FY2023-24") == pytest.approx(0.573740)

    def test_a_currency_rbi_does_not_publish_crosses_through_the_euro(self):
        inr, note = fx.inr_for(1_000_000, "SEK", "FY2024-25")
        assert fx.rate("SEK", "FY2024-25") == pytest.approx(90.7604 / 11.421687)
        assert inr == round(1_000_000 * 90.7604 / 11.421687, 2)
        assert note == "SEK at 7.94632, RBI FY2024-25 EUR average / ECB SEK per EUR"

    @pytest.mark.parametrize(("currency", "year"), [("USD", "FY2014-15"), ("XOF", "FY2024-25"),
                                                    ("RUB", "FY2024-25"), ("SEK", "FY2014-15"), ("USD", None)])
    def test_no_rate_is_none_never_a_guess(self, currency, year):
        assert fx.inr_for(100, currency, year) is None

    @pytest.mark.parametrize(("period", "fy"), [("TY2024", "FY2024-25"), ("cy1999", "FY1999-00"),
                                                ("2024", None), ("FY2024-25", None)])
    def test_only_a_marked_calendar_or_tax_year_is_relabelled(self, period, fy):
        assert fx.fiscal_year_for(period) == fy


class TestMoneyKeepsItsCurrency:
    def test_a_dollar_amount_has_no_inr_without_its_year(self):
        m = Money(**usd(200_000))
        assert m.inr is None and to_inr(m.model_dump()) is None
        assert m.inr_for("FY2024-25")[0] == round(200_000 * 84.5756, 2)

    @pytest.mark.parametrize(("currency", "unit"), [("USD", "crore"), ("INR", "as_printed")])
    def test_a_unit_that_does_not_fit_the_currency_is_refused(self, currency, unit):
        with pytest.raises(ValidationError, match="as_printed"):
            Money(value=1, unit=unit, currency=currency, text="x")

    def test_rupees_still_default_and_convert(self):
        m = Money(value=2, unit="crore", text="Rs 2 crore")
        assert m.currency == "INR" and m.inr == 20_000_000 and m.inr_for(None) == (20_000_000, "")

    def test_a_band_in_two_currencies_is_not_compared(self):
        f = IdentityFinding(name="Zz Fund", evidence=EVIDENCE, source_url="https://a.org", confidence="high",
                            grant_size_min=usd(500_000), grant_size_max=Money(value=1, unit="crore", text="Rs 1 cr"))
        assert f.grant_size_min.currency == "USD"


class TestTheSourceYearIsKept:
    def test_a_tax_year_is_filed_as_the_fiscal_year_and_kept(self):
        f = PartnerFinding(fiscal_year="TY2024", partner_name="Zz Partner", amount=usd(10_000),
                           evidence=EVIDENCE, source_url="https://a.org", confidence="high")
        assert (f.fiscal_year, f.source_year) == ("FY2024-25", "TY2024")

    def test_a_bare_year_is_still_refused(self):
        with pytest.raises(ValidationError, match="FY2023-24"):
            PartnerFinding(fiscal_year="2024", partner_name="Zz Partner", evidence=EVIDENCE,
                           source_url="https://a.org", confidence="high")


class TestExternalIds:
    def test_an_ein_has_one_spelling(self):
        assert normalise_external_ids({"ein": "131684331", "uk_charity_no": " 1105851 "}) == {
            "ein": "13-1684331", "uk_charity_no": "1105851"}

    def test_a_malformed_ein_is_refused(self):
        with pytest.raises(ValueError, match="not an EIN"):
            normalise_external_ids({"ein": "13-16843"})

    def test_an_unknown_registry_is_refused(self):
        with pytest.raises(ValidationError):
            FunderRecord(name="Zz", external_ids={"ssn": "1"}, source_url="https://a.org")


class TestAnIndiaArmIsNotMergedIntoItsParent:
    def test_the_child_identity_is_reported_and_the_parent_keeps_its_name_and_ein(self):
        parent = {"concept": "identity", "name": "Michael & Susan Dell Foundation", "external_ids": {"ein": "36-4336415"},
                  "source_url": "https://dell.org/990-pf.pdf"}
        child = {"concept": "identity", "name": "Michael & Susan Dell Foundation India LLP",
                 "parent_name": "Michael & Susan Dell Foundation", "cin": "AAI-0398",
                 "source_url": "https://www.zaubacorp.com/x"}
        report = {"reasons": []}
        fields, _ = merged_identity([child, parent], "identity", report)
        assert fields["name"] == "Michael & Susan Dell Foundation" and "parent_name" not in fields
        assert fields["external_ids"] == {"ein": "36-4336415"} and "cin" not in fields
        assert any("India LLP" in r and "not merged" in r for r in report["reasons"])

    def test_researching_the_arm_keeps_the_arm_and_leaves_the_parent_out(self):
        parent = {"concept": "identity", "name": "Michael & Susan Dell Foundation", "external_ids": {"ein": "36-4336415"},
                  "source_url": "https://dell.org/990-pf.pdf"}
        child = {"concept": "identity", "name": "Michael & Susan Dell Foundation India LLP",
                 "parent_name": "Michael & Susan Dell Foundation", "cin": "AAI-0398",
                 "source_url": "https://www.zaubacorp.com/x"}
        report = {"reasons": []}
        fields, _ = merged_identity([child, parent], "identity", report, ("Michael & Susan Dell Foundation India LLP",))
        assert fields["name"] == "Michael & Susan Dell Foundation India LLP" and fields["cin"] == "AAI-0398"
        assert "external_ids" not in fields
        assert any("parent of the one researched" in r for r in report["reasons"])

    def test_a_researched_name_matching_no_finding_leaves_nothing_out(self):
        parent = {"concept": "identity", "name": "Michael & Susan Dell Foundation", "external_ids": {"ein": "36-4336415"},
                  "source_url": "https://dell.org/990-pf.pdf"}
        child = {"concept": "identity", "name": "Michael & Susan Dell Foundation India LLP",
                 "parent_name": "Michael & Susan Dell Foundation", "cin": "AAI-0398",
                 "source_url": "https://www.zaubacorp.com/x"}
        report = {"reasons": []}
        fields, _ = merged_identity([child, parent], "identity", report, ("Dell Foundation India",))
        assert fields["cin"] == "AAI-0398" and fields["external_ids"] == {"ein": "36-4336415"}
        assert any("matches no identity finding" in r for r in report["reasons"])

    def test_researching_the_parent_keeps_it_when_the_arm_lists_the_typed_name_as_an_alias(self):
        parent = {"concept": "identity", "name": "Michael & Susan Dell Foundation", "external_ids": {"ein": "36-4336415"},
                  "source_url": "https://dell.org/990-pf.pdf"}
        child = {"concept": "identity", "name": "Michael & Susan Dell Foundation India LLP", "aliases": ["MSDF"],
                 "parent_name": "Michael & Susan Dell Foundation", "cin": "AAI-0398",
                 "source_url": "https://www.zaubacorp.com/x"}
        fields, _ = merged_identity([child, parent], "identity", {"reasons": []},
                                    ("Michael & Susan Dell Foundation", "MSDF"))
        assert fields["name"] == "Michael & Susan Dell Foundation" and fields["external_ids"] == {"ein": "36-4336415"}
        assert "cin" not in fields

    def test_the_canonical_name_outranks_the_typed_one(self):
        parent = {"concept": "identity", "name": "Michael & Susan Dell Foundation", "external_ids": {"ein": "36-4336415"},
                  "source_url": "https://dell.org/990-pf.pdf"}
        child = {"concept": "identity", "name": "Michael & Susan Dell Foundation India LLP",
                 "parent_name": "Michael & Susan Dell Foundation", "cin": "AAI-0398",
                 "source_url": "https://www.zaubacorp.com/x"}
        fields, _ = merged_identity([child, parent], "identity", {"reasons": []},
                                    ("Michael & Susan Dell Foundation India LLP", "Michael & Susan Dell Foundation"))
        assert fields["name"] == "Michael & Susan Dell Foundation India LLP" and fields["cin"] == "AAI-0398"
        assert "external_ids" not in fields

    def test_a_second_finding_for_the_arm_does_not_make_the_parent_the_subject(self):
        parent = {"concept": "identity", "name": "Michael & Susan Dell Foundation", "external_ids": {"ein": "36-4336415"},
                  "source_url": "https://dell.org/990-pf.pdf"}
        register = {"concept": "identity", "name": "Michael & Susan Dell Foundation India LLP",
                    "parent_name": "Michael & Susan Dell Foundation", "cin": "AAI-0398",
                    "source_url": "https://www.zaubacorp.com/x"}
        site = {"concept": "identity", "name": "Michael & Susan Dell Foundation India LLP", "website": "https://msdf.org",
                "source_url": "https://msdf.org"}
        fields, _ = merged_identity([parent, register, site], "identity", {"reasons": []},
                                    ("Michael & Susan Dell Foundation India LLP",))
        assert fields["name"] == "Michael & Susan Dell Foundation India LLP" and fields["cin"] == "AAI-0398"
        assert "external_ids" not in fields

    def test_researching_the_middle_of_a_chain_keeps_it_and_leaves_out_its_parent_and_its_arm(self):
        grand = {"concept": "identity", "name": "Dell Global", "external_ids": {"ein": "36-4336415"}, "source_url": "https://a.org"}
        mid = {"concept": "identity", "name": "Dell Asia", "parent_name": "Dell Global", "cin": "AAI-1", "source_url": "https://b.org"}
        arm = {"concept": "identity", "name": "Dell India LLP", "parent_name": "Dell Asia", "cin": "AAI-2", "source_url": "https://c.org"}
        fields, _ = merged_identity([grand, arm, mid], "identity", {"reasons": []}, ("Dell Asia",))
        assert fields["name"] == "Dell Asia" and fields["cin"] == "AAI-1" and "external_ids" not in fields

    def test_a_parent_spelled_with_and_or_by_an_alias_is_still_the_parent(self):
        parent = {"concept": "identity", "name": "Michael & Susan Dell Foundation", "aliases": ["MSDF"],
                  "source_url": "https://dell.org/990-pf.pdf"}
        for spelling in ("Michael and Susan Dell Foundation", "MSDF"):
            child = {"concept": "identity", "name": "Dell Foundation India LLP", "parent_name": spelling,
                     "source_url": "https://www.zaubacorp.com/x"}
            fields, _ = merged_identity([child, parent], "identity", {"reasons": []})
            assert fields["name"] == "Michael & Susan Dell Foundation" and "parent_name" not in fields


class TestForeignFiguresStayVisible:
    """A foreign figure has no INR in the brief or a review card, so it is shown as the source printed it."""

    USD = {"value": 200_000, "unit": "as_printed", "currency": "USD", "text": "$200,000"}

    def test_the_brief_prints_it_with_its_currency(self):
        from app.ingest.brief_format import money as _money

        assert _money(self.USD) == "$200,000 (USD)"

    def test_a_review_card_shows_it_as_text_not_rupees(self):
        from app.ingest.catalog.review import _fact

        assert _fact("amount", self.USD) == {"label": "Amount", "value": "$200,000 (USD)", "money": False}

    def test_a_csr_year_with_a_foreign_figure_is_held_with_its_reason(self):
        from app.ingest.catalog.promote_records import hold_foreign_years

        year = {"concept": "csr_year", "fiscal_year": "FY2023-24", "total_spent": self.USD,
                "source_url": "https://x.example.org"}
        rupees = {**year, "fiscal_year": "FY2022-23", "total_spent": {"value": 1, "unit": "crore", "text": "Rs 1 cr"}}
        report: dict = {"held": []}
        assert hold_foreign_years(report, [year, rupees]) == [rupees]
        assert "csr_year FY2023-24: $200,000 is in USD" in report["held"][0]
