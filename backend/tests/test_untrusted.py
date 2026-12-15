import pytest

from app.core.untrusted import is_wikipedia, news, untrusted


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


@pytest.mark.parametrize("url, expected", [
    ("https://hi.m.wikipedia.org/wiki/X", True),
    ("https://wikipedia.org/wiki/X", True),
    ("https://in.linkedin.com/x", False),
    ("https://notwikipedia.org/x", False),
    ("https://example.org/wikipedia.org", False),
])
def test_is_wikipedia(url, expected):
    assert is_wikipedia(url) is expected
