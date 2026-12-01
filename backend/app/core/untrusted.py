"""Hosts no agent treats as a source of facts: a lead to the report they cite at most (#512)."""

from __future__ import annotations

from urllib.parse import urlsplit

UNTRUSTED_HOSTS: tuple[str, ...] = (
    "linkedin.com", "facebook.com", "instagram.com", "twitter.com", "x.com", "youtube.com", "wikipedia.org",
    "zaubacorp.com", "tofler.in", "sustainabilityreports.com",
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
