"""Hosts no agent treats as a source of facts: a lead to the report they cite at most (#512)."""

from __future__ import annotations

from urllib.parse import urlsplit

UNTRUSTED_HOSTS: tuple[str, ...] = (
    "linkedin.com", "facebook.com", "instagram.com", "twitter.com", "x.com", "youtube.com", "wikipedia.org",
    "zaubacorp.com", "tofler.in", "sustainabilityreports.com",
)

NEWS_HOSTS: tuple[str, ...] = (
    "indiatimes.com", "business-standard.com", "livemint.com", "thehindu.com", "thehindubusinessline.com",
    "hindustantimes.com", "financialexpress.com", "moneycontrol.com", "ndtv.com", "indianexpress.com",
    "news18.com", "deccanherald.com", "yourstory.com",
)


def _host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").rstrip(".")
    except ValueError:
        return ""


def _on(host: str, root: str) -> bool:
    return host == root or host.endswith("." + root)


def untrusted(url: str) -> bool:
    host = _host(url)
    return any(_on(host, h) for h in UNTRUSTED_HOSTS)


def news(url: str) -> bool:
    host = _host(url)
    return any(_on(host, h) for h in NEWS_HOSTS)


def is_wikipedia(url: str) -> bool:
    return _on(_host(url), "wikipedia.org")
