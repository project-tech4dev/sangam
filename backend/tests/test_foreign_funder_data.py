import json
from datetime import UTC, datetime

import pytest

from app.ingest.funder_data import foreign as f
from app.ingest.funder_data.countries import iso_country

AT = datetime(2026, 11, 25, tzinfo=UTC)


@pytest.mark.parametrize(("code", "city", "iso"), [
    ("IN", "", "IN"), ("IS", "", "IL"), ("SF", "", "ZA"), ("UK", "", "GB"), ("GM", "", "DE"), ("SZ", "", "CH"),
    ("GB", "LONDON", "GB"), ("GB", "Libreville", "GA"), ("OC", "", "XX"), ("", "", "XX"), (" ke ", "", "KE"),
])
def test_an_irs_country_code_reads_as_iso(code, city, iso):
    assert iso_country(code, city) == iso


def _return(oid="1", period="2024-12-31"):
    return f.Return(object_id=oid, ein="12-3456789", period_end=period, tax_year="2024", grants_paid=1000.0,
                    assets=None, retrieved_at=AT)


def _grant(country, amount, recipient="SEVA TRUST", no="1", city="", purpose="Health"):
    return {"object_id": "1", "grant_no": no, "recipient": recipient, "city": city, "province": "",
            "country": country, "status": "", "purpose": purpose, "amount": str(amount)}


class TestPlanIrs:
    def plan(self, grants):
        return f.plan_irs({"12-3456789": 7}, {"1": _return()}, {"1": grants})

    def test_every_country_outside_the_us_is_a_line_with_its_iso_code(self):
        _, lines, why = self.plan([_grant("IN", 100), _grant("IS", 50, no="2"), _grant("US", 30, no="3")])
        assert [(ln.country, ln.usd) for ln in lines] == [("IN", 100.0), ("IL", 50.0)]
        assert why["a grant in the US: counted in the filing, not listed"] == 1

    def test_the_filing_keeps_each_countrys_grants(self):
        filings, _, _ = self.plan([_grant("IN", 100), _grant("IN", 20, no="2"), _grant("KE", 50, no="3"),
                                   _grant("OC", 5, no="4"), _grant("US", 30, no="5")])
        row = filings[0]
        assert json.loads(row["figures"])["by_country"] == {"IN": [2, 120.0], "KE": [1, 50.0], "US": [1, 30.0],
                                                            "XX": [1, 5.0]}
        assert (row["grants_to_india"], row["grants_to_india_count"]) == (120.0, 2)
        # Abroad is outside India and the US; a grant with no country is money abroad but not a country
        assert (row["grants_other_countries"], row["countries_count"]) == (55.0, 1)

    def test_an_individual_or_an_unnamed_recipient_is_left_out(self):
        _, lines, why = self.plan([_grant("KE", 10, recipient="INDIVIDUAL GRANTEES"), _grant("KE", 10, recipient="")])
        assert lines == [] and why["no recipient named, or an individual"] == 2


def test_one_recipient_filed_under_two_countries_is_one_line_in_the_larger_ones():
    _, lines, _ = f.plan_irs({"12-3456789": 7}, {"1": _return()},
                             {"1": [_grant("FR", 10, recipient="UNESCO"), _grant("XX", 90, recipient="UNESCO", no="2")]})
    merged = f.merge(lines)
    assert [(ln.country, ln.usd, ln.grants) for ln in merged] == [("XX", 100.0, 2)]


def _line(id_, fy, usd=None, inr=None, name="Seva Trust", funder=7):
    return {"id": id_, "funder_id": funder, "fiscal_year": fy, "amount": inr, "amount_original": usd,
            "currency": "USD" if usd is not None else None, "partner_name": name}


class TestPairDuplicates:
    def test_same_dollars_a_year_apart_and_a_like_name(self):
        official = [_line(1, "FY2023-24", usd=5000, inr=4_15_000, name="SEVA TRUST INDIA")]
        assert f.pair_duplicates(official, [_line(9, "FY2024-25", usd=5000.4)]) == [(9, 1)]

    def test_the_only_grant_of_that_amount_needs_no_name(self):
        official = [_line(1, "FY2023-24", usd=5000, inr=4_15_000, name="SOMETHING ELSE")]
        assert f.pair_duplicates(official, [_line(9, "FY2023-24", usd=5000)]) == [(9, 1)]

    def test_two_grants_of_that_amount_need_the_name(self):
        official = [_line(1, "FY2023-24", usd=5000, inr=1, name="ALPHA"), _line(2, "FY2023-24", usd=5000, inr=1,
                                                                              name="BETA")]
        assert f.pair_duplicates(official, [_line(9, "FY2023-24", usd=5000, name="Zeta")]) == []
        assert f.pair_duplicates(official, [_line(9, "FY2023-24", usd=5000, name="Beta Society")]) == [(9, 2)]

    def test_rupees_alone_need_a_like_name(self):
        official = [_line(1, "FY2023-24", usd=5000, inr=4_15_000, name="SEVA TRUST")]
        assert f.pair_duplicates(official, [_line(9, "FY2023-24", inr=4_20_000, name="Other")]) == []
        assert f.pair_duplicates(official, [_line(9, "FY2023-24", inr=4_20_000)]) == [(9, 1)]

    def test_each_filed_grant_is_repeated_once_another_funder_or_year_never(self):
        official = [_line(1, "FY2023-24", usd=5000, inr=1)]
        others = [_line(8, "FY2023-24", usd=5000), _line(9, "FY2023-24", usd=5000),
                  _line(10, "FY2026-27", usd=5000), _line(11, "FY2023-24", usd=5000, funder=8)]
        assert f.pair_duplicates(official, others) == [(8, 1)]

    def test_words_every_grantee_shares_say_nothing(self):
        assert not f.like_names("Seva Foundation India", "Asha Foundation India")
        assert f.like_names("SANKARA EYE FOUNDATION INDIA", "Sankara Eye Hospital")


def test_only_a_grant_counts_as_money_in_india_and_a_year_of_iati_loans_leaves_research_standing():
    from app.repositories import matching, profile_facts
    assert "'unknown'" not in matching.INDIA_GRANTS and "= 'grant'" in matching.INDIA_GRANTS
    assert matching.INDIA_GRANTS in matching.ONE_SOURCE
    for sql in (profile_facts._INDIA_MONEY, profile_facts._PROJECT_COUNTS, profile_facts._PROJECTS):
        assert "IN ('grant', 'unknown')" not in sql
    assert "fiscal_year is the year the source was read" in profile_facts._INDIA_MONEY


def test_a_funders_inferred_themes_come_from_its_grants_not_its_loans():
    from app.ingest.funder_data import themes
    from app.repositories.matching import INDIA_GRANTS
    assert INDIA_GRANTS in themes.LINE_THEMES


def test_no_india_filter_is_written_with_coalesce():
    # Postgres guessed coalesce() at 2 rows of 72k, and Match's read passed its timeout.
    import inspect
    import re

    from app.ingest.funder_data import themes
    from app.repositories import matching, profile_facts
    for sql in (inspect.getsource(matching), profile_facts._INDIA_MONEY, profile_facts._GRANTEE_PLACES,
                themes.LINES, themes.LINE_THEMES):
        assert not re.search(r"coalesce\((a\.)?(recipient_country|flow_type|amount_basis)", sql)
