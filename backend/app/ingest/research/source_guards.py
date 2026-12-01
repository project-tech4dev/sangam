"""Where a fact came from decides what it may claim: aggregator and prior-research values are claimed (C8, C14).
Pure: no pool, no settings. Refused at save so the model relabels; re-checked and held at promote."""

from __future__ import annotations

from typing import Any, Literal
from urllib.parse import unquote, urlsplit

from app.core.untrusted import is_wikipedia
from app.ingest.reading.registry import (
    SOURCES,
    AccessRule,
    normal_path,
    rule_for_url,
    sources_on_host,
    url_host,
)
from app.ingest.research.finding_types import FINDING_MODELS, FindingBase

TIER_FIELDS: frozenset[str] = frozenset({"source_type", "evidence_tier"})
MONEY_CONCEPTS: frozenset[str] = frozenset(
    {"csr_year", "csr_spend", "programme_spend", "partner", "eligibility_guideline"}
)
# Where primary sources are thin; anything else an identity finding sets needs its own source.
WIKIPEDIA_IDENTITY: frozenset[str] = frozenset({"name", "founded_year", "parent_name", "aliases"})
_BOOKKEEPING: frozenset[str] = frozenset(FindingBase.model_fields) | {"concept"}


def claimed(finding: dict[str, Any], entity_kind: str | None) -> bool:
    """A funder's finding only a third party states: kept, but it answers no field (M1 is funders only, #512)."""
    return entity_kind == "funder" and finding.get("source_class") == 3


def _wikipedia(concept: str, finding: dict[str, Any]) -> list[str]:
    if not is_wikipedia(str(finding.get("source_url") or "")):
        return []
    if concept in MONEY_CONCEPTS:
        return [(f"{concept} from Wikipedia: Wikipedia never supports a money field; cite the report or filing "
                 f"it draws on.")]
    if concept == "identity":
        extra = sorted(k for k in FINDING_MODELS["identity"].model_fields
                       if k not in WIKIPEDIA_IDENTITY | _BOOKKEEPING and finding.get(k) not in (None, "", [], {}))
        if extra:
            return [(f"identity from Wikipedia: it may give only the name, founded year, parent and aliases; "
                     f"drop {', '.join(extra)} or cite their own source.")]
    return []
# The org concepts whose tables carry source_type and evidence (0033); anything else cannot be marked claimed.
TIERED_ORG_CONCEPTS: frozenset[str] = frozenset(
    {"org_identity", "org_identifier", "org_financials", "org_location", "program", "metric", "contact"}
)


# Private sources cite a synthetic URL on this reserved domain (RFC 2606): staff datasets, the Doc Vault.
PRIVATE_SOURCE_DOMAIN = "sangam.invalid"
# The same test in SQL, for a query that cannot call is_private_source per finding.
PRIVATE_URL_LIKE = f"https://%.{PRIVATE_SOURCE_DOMAIN}/%"


def is_private_source(url: str | None) -> bool:
    """A finding from a private source: its words must not reach anything every user can open."""
    host = url_host(url or "")
    return host == PRIVATE_SOURCE_DOMAIN or host.endswith("." + PRIVATE_SOURCE_DOMAIN)


# The research repository read anywhere but its pinned path (a mirror, another ref) is still the team's research.
_RESEARCH_REPO = "project-tech4dev/org-grant-intelligence"
_RESEARCH_HOSTS = ("github.com", "githubusercontent.com", "jsdelivr.net")
# Closed to reading, but a value copied from it is still the aggregator's account.
_CLOSED_AGGREGATORS = ("guidestar_india_site",)


def labelled_by(url: str) -> tuple[str, str] | None:
    """(the source_type a finding citing this URL must carry, the source's name), or None."""
    host = url_host(url)
    found = rule_for_url(url)
    if found and found[0] is AccessRule.INTERNAL_RESEARCH:
        path, why = normal_path(urlsplit(url).path)
        if why is None and found[1].claims_path(path):
            return "prior_research", found[1].name
    if any(host == h or host.endswith("." + h) for h in _RESEARCH_HOSTS) and _RESEARCH_REPO in _decoded(url):
        return "prior_research", SOURCES["org_grant_intelligence"].name
    # Any page on an aggregator's host is the aggregator's account, whichever entry governs the path.
    for source in sources_on_host(host):
        if source.access_rule is AccessRule.MANUAL_AGGREGATOR or source.key in _CLOSED_AGGREGATORS:
            return "aggregator", source.name
    return None


def _decoded(url: str) -> str:
    path = urlsplit(url).path
    for _ in range(3):
        path = unquote(path)
    return path.lower()


def problems(
    concept: str, finding: dict[str, Any], fields: frozenset[str], entity_kind: str | None,
    *, at: Literal["save", "promote"],
) -> list[str]:
    """Why this finding may not be saved (at='save') or promoted (at='promote'); empty when it may."""
    if wiki := _wikipedia(concept, finding):
        return wiki
    if at == "promote" and claimed(finding, entity_kind):
        host = url_host(str(finding.get("source_url") or ""))
        return [(f"{concept} from {host}: a third-party source, so it stays research until a filing or the "
                 f"funder's own report states it.")]
    label = labelled_by(str(finding.get("source_url") or ""))
    if label is None:
        if finding.get("source_type") == "prior_research":
            return [(f"{concept}: prior_research cites the research repository (any copy). A value re-read at "
                     f"its own source takes that source's type; one only the repository states cites the repository.")]
        return []
    source_type, name = label
    if TIER_FIELDS <= fields and (finding.get("source_type") != source_type
                                  or finding.get("evidence_tier") != "claimed"):
        return [(f"{concept} from {name}: set source_type='{source_type}' and evidence_tier='claimed'. A value "
                 f"from {name} is claimed until its own source is re-read and saved as its own finding.")]
    if at == "promote" and not (entity_kind == "org" and concept in TIERED_ORG_CONCEPTS):
        return [(f"{concept} from {name}: its table cannot mark a value claimed, so it stays research until "
                 f"a primary source states it.")]
    return []


def check_research(findings: list[Any], entity_kind: str | None) -> list[str]:
    """Every problem in a payload being saved; findings are the pydantic models."""
    out: list[str] = []
    for f in findings:
        out += problems(f.concept, f.model_dump(), frozenset(type(f).model_fields), entity_kind, at="save")
    return out


def hold_at_promote(
    findings: list[dict[str, Any]], entity_kind: str | None
) -> tuple[list[dict[str, Any]], list[str]]:
    """(findings that may be promoted, a held reason for each that may not)."""
    kept: list[dict[str, Any]] = []
    held: list[str] = []
    for f in findings:
        model = FINDING_MODELS.get(str(f.get("concept")))
        fields = frozenset(model.model_fields) if model else frozenset()
        why = problems(str(f.get("concept")), f, fields, entity_kind, at="promote")
        held.extend(why)
        if not why:
            kept.append(f)
    return kept, held
