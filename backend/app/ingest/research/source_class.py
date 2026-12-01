"""How far a finding's source can be trusted, decided from its URL and never by the model (#512, #492)."""

from __future__ import annotations

from enum import IntEnum

from app.core.untrusted import untrusted
from app.ingest.reading.registry import sources_on_host, url_host

OFFICIAL_SUFFIXES = (".gov.in", ".nic.in")


class SourceClass(IntEnum):
    OFFICIAL = 1
    OWN = 2
    THIRD_PARTY = 3


def classify(url: str) -> SourceClass:
    """An unknown host is its publisher's own word (a funder's site, a grantee's report), so class 3 needs a match."""
    if untrusted(url):
        return SourceClass.THIRD_PARTY
    host = url_host(url)
    listed = [s.source_class for s in sources_on_host(host) if s.source_class] if host else []
    if listed:
        # The weakest wins, so a trusted entry never vouches for an aggregator sharing its host.
        return SourceClass(max(listed))
    if host.endswith(OFFICIAL_SUFFIXES):
        return SourceClass.OFFICIAL
    return SourceClass.OWN
