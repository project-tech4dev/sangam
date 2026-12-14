"""How far a finding's source can be trusted, decided from its URL and never by the model (#512, #492)."""

from __future__ import annotations

from collections.abc import Iterable
from enum import IntEnum
from typing import Any
from urllib.parse import urlsplit

from app.core.untrusted import news, untrusted
from app.ingest.catalog.matcher import same_name
from app.ingest.reading import seen
from app.ingest.reading.registry import normal_host, sources_on_host, url_host
from app.ingest.research.source_guards import is_private_source

OFFICIAL_SUFFIXES = (".gov.in", ".nic.in")
# Hosts where anyone can publish a site, so one site never vouches for the whole host.
SHARED_HOSTS = ("sites.google.com", "blogspot.com", "wordpress.com", "wixsite.com", "medium.com", "github.io")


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


def classify(url: str, own_domains: Iterable[str] = (),
             unknown: SourceClass = SourceClass.THIRD_PARTY) -> SourceClass:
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
    return unknown


def _class_of(f: dict[str, Any], own: list[str]) -> int:
    # A partner's unknown host is the recipient's own report; so is a legacy grant's, which promotion folds into one.
    unknown = SourceClass.OWN if f.get("concept") in ("partner", "grant") else SourceClass.THIRD_PARTY
    return int(classify(str(f.get("source_url") or ""), own, unknown))


def stamp(findings: list[dict[str, Any]], own_domains: Iterable[str], read: set[str] | None = None) -> None:
    """Sets every finding's class, over whatever the model sent; with `read`, a URL the run never opened is class 3."""
    own = list(own_domains)
    for f in findings:
        f["source_class"] = _class_of(f, own)
        if read is not None and seen.key(str(f.get("source_url") or "")) not in read:
            f["source_class"] = int(SourceClass.THIRD_PARTY)


def _names(f: dict[str, Any]) -> list[str]:
    return [str(n) for n in [f.get("name"), *(f.get("aliases") or [])] if n]


def vouched_sites(findings: Iterable[dict[str, Any]], subject: Iterable[str | None] = ()) -> list[str]:
    """The researched organisation's websites, cited from the site itself or a trusted source: a page that names some
    other body as its owner, or a third party, never makes a site the funder's own."""
    names = [n for n in subject if n]
    out: list[str] = []
    for f in findings:
        mine = any(same_name(a, b) for a in _names(f) for b in names)
        site = domain(f.get("website")) if f.get("concept") in ("identity", "org_identity") and mine else ""
        if not site or site in out or any(site == h or site.endswith("." + h) for h in SHARED_HOSTS):
            continue
        if _class_of(f, [site]) != SourceClass.THIRD_PARTY:
            out.append(site)
    return out


def classed(findings: list[dict[str, Any]], sites: Iterable[str] = (),
            subject: Iterable[str | None] = ()) -> list[dict[str, Any]]:
    """A finding saved before classes existed gets one, as a copy, against its identity's website and the catalog's."""
    own = vouched_sites(findings, subject) + list(sites)
    return [f if f.get("source_class") else {**f, "source_class": _class_of(f, own)} for f in findings]


_TABLES = {"funder": "funders", "org": "orgs"}
OWN_SQL = """
    SELECT t.website, p.website AS parent, {own} FROM {table} t LEFT JOIN {table} p ON p.id = t.parent_id
     WHERE t.name ILIKE %s OR similarity(t.name, %s) >= 0.4
     ORDER BY similarity(t.name, %s) DESC LIMIT 1
"""


async def own_domains(conn: Any, entity_kind: str | None, name: str) -> list[str]:
    """The catalog's site for this organisation and its parent's, matched by name as research_goals matches it."""
    table = _TABLES.get(entity_kind or "")
    if not table:
        return []
    # A site only a third party gave never vouches for itself; only funders carry that mark.
    own = ("(t.claimed_fields ? 'website') AS site_claimed, (p.claimed_fields ? 'website') AS parent_claimed"
           if table == "funders" else "false AS site_claimed, false AS parent_claimed")
    row = await (await conn.execute(OWN_SQL.format(table=table, own=own), (f"%{name}%", name, name))).fetchone()
    if not row:
        return []
    sites = (None if row["site_claimed"] else row["website"], None if row["parent_claimed"] else row["parent"])
    return list(dict.fromkeys(d for d in map(domain, sites) if d))
