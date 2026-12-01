"""How far a finding's source can be trusted, decided from its URL and never by the model (#512, #492)."""

from __future__ import annotations

from collections.abc import Iterable
from enum import IntEnum
from urllib.parse import urlsplit

from app.core.untrusted import news, untrusted
from app.ingest.reading.registry import normal_host, sources_on_host, url_host
from app.ingest.research.source_guards import is_private_source

OFFICIAL_SUFFIXES = (".gov.in", ".nic.in")


class SourceClass(IntEnum):
    OFFICIAL = 1
    OWN = 2
    THIRD_PARTY = 3


def domain(site: str | None) -> str:
    """'https://www.IOCL.com/csr' or 'iocl.com' -> 'iocl.com'."""
    if not site:
        return ""
    try:
        return normal_host(urlsplit(site if "//" in site else f"https://{site}").hostname)
    except ValueError:
        return ""


def classify(url: str, own_domains: Iterable[str] = ()) -> SourceClass:
    """Trust is earned: an unknown host is class 3, since news and blogs cannot be listed in advance."""
    if is_private_source(url):
        return SourceClass.OWN
    if untrusted(url) or news(url):
        return SourceClass.THIRD_PARTY
    host = url_host(url)
    if not host:
        return SourceClass.THIRD_PARTY
    listed = [s.source_class for s in sources_on_host(host) if s.source_class]
    if listed:
        # The weakest wins, so a trusted entry never vouches for an aggregator sharing its host.
        return SourceClass(max(listed))
    if host.endswith(OFFICIAL_SUFFIXES):
        return SourceClass.OFFICIAL
    if any(d and (host == d or host.endswith("." + d)) for d in map(domain, own_domains)):
        return SourceClass.OWN
    return SourceClass.THIRD_PARTY
