import dataclasses

import pytest

from app.core.untrusted import news, untrusted
from app.ingest.reading import registry
from app.ingest.research.source_class import SourceClass, classify, domain

OWN = ("https://www.coalindia.in/", "cil.example")


@pytest.mark.parametrize("url, expected", [
    ("https://www.mca.gov.in/content/mca/global/en/home.html", 1),
    ("https://csr.gov.in/content/csr/global/master/home/home.html", 1),
    ("https://fcraonline.nic.in/fc8_statewise.aspx", 1),
    ("https://WWW.MCA.GOV.IN/", 1),
    ("https://www.ongcindia.gov.in/csr", 1),
    ("https://www.nseindia.com/companies-listing/brsr", 1),
    ("https://www.coalindia.in/csr", 2),
    ("https://cdn.coalindia.in/report.pdf", 2),
    ("https://WWW.COALINDIA.IN/", 2),
    ("https://cil.example/annual-report-2024.pdf", 2),
    ("https://staff-sources.sangam.invalid/12/Funders/r4", 2),
    ("https://vault.sangam.invalid/doc/2318", 2),
    ("https://some-ngo.org/annual-report-2024.pdf", 3),
    ("https://notcoalindia.in/csr", 3),
    ("https://economictimes.indiatimes.com/news/coal-india-csr", 3),
    ("https://indiacsr.in/coal-india-csr", 3),
    ("https://www.give.do/discover/x", 3),
    ("https://en.wikipedia.org/wiki/Coal_India", 3),
    ("https://www.linkedin.com/company/coal-india", 3),
    ("https://www.zaubacorp.com/company/COAL-INDIA-LIMITED/L23109WB1973GOI028844", 3),
    ("not a url", 3),
])
def test_classify(url, expected):
    assert classify(url, OWN) == expected


def test_without_own_domains_the_funders_site_is_third_party():
    assert classify("https://www.coalindia.in/csr") == SourceClass.THIRD_PARTY


def test_an_own_domain_never_lifts_a_listed_aggregator_or_news():
    assert classify("https://indiacsr.in/x", ["indiacsr.in"]) == SourceClass.THIRD_PARTY
    assert classify("https://www.livemint.com/x", ["livemint.com"]) == SourceClass.THIRD_PARTY


@pytest.mark.parametrize("site, expected", [
    ("https://www.IOCL.com/csr", "iocl.com"), ("iocl.com", "iocl.com"), (None, ""), ("", ""),
])
def test_domain(site, expected):
    assert domain(site) == expected


def test_the_weakest_registry_class_on_a_host_wins(monkeypatch):
    gov = dataclasses.replace(registry.SOURCES["mca21"], source_class=1)
    agg = dataclasses.replace(registry.SOURCES["mca21"], key="agg", source_class=3)
    monkeypatch.setattr("app.ingest.research.source_class.sources_on_host", lambda host: [gov, agg])
    assert classify("https://mca.gov.in/x") == SourceClass.THIRD_PARTY


@pytest.mark.parametrize("url, expected", [
    ("https://en.wikipedia.org/wiki/A", True),
    ("https://wikipedia.org/", True),
    ("https://m.facebook.com/x", True),
    ("https://notwikipedia.org/", False),
    ("https://wikipedia.org.evil.example/", False),
    ("https://coalindia.in/", False),
])
def test_untrusted(url, expected):
    assert untrusted(url) is expected


def test_news_matches_subdomains_only():
    assert news("https://economictimes.indiatimes.com/x")
    assert not news("https://notindiatimes.com/x")


def test_every_registry_entry_with_a_host_has_a_class():
    assert all(s.source_class in (1, 2, 3) for s in registry.SOURCES.values() if s.host)


def test_known_entries_carry_the_expected_class():
    s = registry.SOURCES
    assert (s["india_csr"].source_class, s["mca21"].source_class, s["give_do"].source_class,
            s["nse_brsr"].source_class, s["funder_websites"].source_class) == (3, 1, 3, 1, None)


@pytest.mark.parametrize("value, why", [(None, "has no source_class"), (4, "source_class must be 1, 2 or 3")])
def test_the_self_check_refuses_a_hosted_entry_without_a_valid_class(monkeypatch, value, why):
    entry = dataclasses.replace(registry.SOURCES["india_csr"], source_class=value)
    monkeypatch.setattr(registry, "_SOURCES", (entry,))
    with pytest.raises(ValueError, match=why):
        registry._self_check()
