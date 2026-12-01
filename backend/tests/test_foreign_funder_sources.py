"""#492's registry entries: filed records abroad are readable, the directories whose terms forbid it are not."""

from __future__ import annotations

import pytest

from app.ingest.reading.registry import AccessRule, rule_for_url


@pytest.mark.parametrize("url", [
    "https://www.irs.gov/charities-non-profits/tax-exempt-organization-search",
    "https://register-of-charities.charitycommission.gov.uk/charity-search/-/charity-details/1105851",
    "https://www.oscr.org.uk/about-charities/search-the-register/",
    "https://iatistandard.org/en/iati-tools-and-resources/",
    "https://d-portal.org/ctrack.html?country_code=IN",
    "https://devtracker.fcdo.gov.uk/countries/IN/projects",
])
def test_a_filed_record_or_a_funders_own_data_is_readable(url):
    rule, source = rule_for_url(url)
    assert rule is AccessRule.CRAWL_ALLOWED and source.dispatchable


@pytest.mark.parametrize(("url", "rule"), [
    ("https://candid.org/research-and-verify-nonprofits/", AccessRule.LICENCE_NEEDED),
    ("https://www.guidestar.org/profile/13-1684331", AccessRule.LICENCE_NEEDED),
    ("https://fconline.foundationcenter.org/fdo-search", AccessRule.LICENCE_NEEDED),
    ("https://www.kindora.co/en/funders/ford-foundation", AccessRule.NO_SCRAPING),
])
def test_a_directory_whose_terms_forbid_scraping_is_a_lead_only(url, rule):
    found, source = rule_for_url(url)
    assert found is rule and not source.dispatchable


def test_an_unchecked_host_stays_unregistered_rather_than_blocked():
    assert rule_for_url("https://www.giz.de/en/worldwide/368.html") is None
