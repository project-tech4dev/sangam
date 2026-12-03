"""Quick scan: one web search and one read of a funder Sangam does not hold, as Scout's findings and a FunderProfile."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Literal
from urllib.parse import urlparse

from langchain_tavily import TavilySearch
from pydantic import BaseModel, Field, ValidationError

from app.ingest.catalog.rows import FunderType
from app.ingest.catalog.writer import slugify
from app.ingest.geography import canonical_state, district_key
from app.ingest.research.contract import unanswered
from app.ingest.research.finding_types import (
    EligibilityGuidelineFinding,
    IdentityFinding,
    StatedGeographyFinding,
    to_inr,
)
from app.ingest.research.findings import EntityResearch, Gap
from app.ingest.taxonomy import TAG_SLUGS, VOCABULARY
from app.matching.rules import FunderProfile, Places

log = logging.getLogger(__name__)

MAX_NAME = 120
REFUSED_IN_NAME = ("://", "www.", "@")
RESULTS = 5
# The read's input size sets its latency: five pages at this cap read in about 3 s.
PAGE_CHARS = 5_000
QUICK_SCAN = "Quick scan from Ask: identity, stated geography and eligibility only, from one web search."
# What reaches Ask from a page is capped; the full sentence stays in the brief.
SHOWN_CHARS = 200
# AG-UI streams every model call in the run; the read stays out of the chat, and Langfuse still traces it.
QUIET = {"emit-messages": False, "emit-tool-calls": False}


class Cited(BaseModel):
    quote: str = Field(description="the sentence from the page that states it, verbatim")
    url: str = Field(description="the page's URL, exactly as given")


class Band(Cited):
    value: float = Field(ge=0, description="the number as printed, e.g. 15 for 'Rs 15 lakh'")
    unit: Literal["inr", "lakh", "crore", "as_printed"] = Field(description="as_printed for a foreign currency")
    currency: str = Field(default="INR", description="ISO code as printed, e.g. INR or USD")
    text: str = Field(description="the amount as printed, e.g. 'Rs 15-20 lakh'")


class Place(Cited):
    state: str = Field(description="an Indian state or union territory it says it prioritises")
    district: str | None = Field(default=None, description="only when the page names the district")


class Scan(BaseModel):
    is_this_funder: bool = Field(description="false when the pages are about a different organisation")
    canonical_name: str | None = Field(default=None, description="its name as its own site writes it")
    website: str | None = None
    funder_type: FunderType | None = None
    india_csr: bool | None = Field(default=None, description="true only when its money is Section 135 CSR spend")
    identity: Cited | None = Field(default=None, description="the sentence that says what the funder is")
    themes: list[str] = Field(default_factory=list, description="at most three theme codes from the list")
    themes_quote: Cited | None = Field(default=None, description="the sentence the themes rest on")
    grant_min: Band | None = None
    grant_max: Band | None = None
    places: list[Place] = Field(default_factory=list)
    eligibility: Cited | None = Field(default=None, description="the sentence stating who may apply")


def slug(name: str) -> str:
    """The key Scout's save_research files a brief under."""
    return slugify(name)


def name_problem(name: str) -> str | None:
    """Why a funder name is refused: the name is the one thing a scan sends out."""
    if not name.strip():
        return "a funder name is needed"
    if len(name) > MAX_NAME:
        return f"a funder name is at most {MAX_NAME} characters"
    if any(mark in name.lower() for mark in REFUSED_IN_NAME):
        return "give the funder's name, not a web address or an email"
    return None


async def search(name: str, api_key: str) -> list[dict[str, Any]]:
    found = await TavilySearch(max_results=RESULTS, tavily_api_key=api_key, include_raw_content=True,
                               search_depth="advanced").ainvoke(
        {"query": f"{name} funding focus areas states grants eligibility"})
    results = found.get("results", []) if isinstance(found, dict) else []
    return [r for r in results if isinstance(r, dict) and str(r.get("url", "")).startswith(("http://", "https://"))]


def pages(results: list[dict[str, Any]]) -> str:
    return "\n\n".join(f"URL: {r['url']}\nTITLE: {r.get('title') or ''}\n"
                       f"{(r.get('raw_content') or r.get('content') or '')[:PAGE_CHARS]}" for r in results)


SYSTEM = (
    "You read web search results about one funder of Indian non-profits and record only what the pages state. "
    "Set is_this_funder false when they are about a different organisation. Every fact carries the sentence that "
    "states it and the URL of the page it is on, exactly as given. Leave out anything a page does not say. "
    "themes: at most three codes from this list, the main work first:\n"
    + "\n".join(f"- {code}: {label}" for code, label in VOCABULARY["themes"].items())
)


async def read(model: Any, name: str, results: list[dict[str, Any]]) -> Scan:
    """One tool-calling read: a strict schema compiles for about 90 s on its first call after a deploy."""
    reader = model.with_structured_output(Scan, method="function_calling", include_raw=True).with_config(
        metadata=QUIET)
    reply = await reader.ainvoke([("system", SYSTEM), ("user", f"Funder: {name}\n\n{pages(results)}")])
    if reply.get("parsed") is not None:
        return reply["parsed"]
    calls = getattr(reply.get("raw"), "tool_calls", None) or []
    return lenient(calls[0]["args"] if calls else {})


def lenient(args: dict[str, Any]) -> Scan:
    """Each field validated alone, so one bad field drops itself rather than the whole read."""
    kept: dict[str, Any] = {"is_this_funder": bool(args.get("is_this_funder"))}
    for key in Scan.model_fields:
        if key in args and key != "is_this_funder":
            try:
                Scan.model_validate({"is_this_funder": True, key: args[key]})
                kept[key] = args[key]
            except ValidationError:
                if key == "places" and isinstance(args[key], list):
                    kept[key] = [p for p in args[key] if _valid(Place, p)]
    return Scan.model_validate(kept)


def _valid(model: type[BaseModel], data: Any) -> bool:
    try:
        model.model_validate(data)
        return True
    except ValidationError:
        return False


def findings(name: str, scan: Scan, sources: set[str]) -> list[dict[str, Any]]:
    """The scan as Scout's findings, each checked by Scout's own model; a fact from a page not searched is dropped."""
    shown = scan.canonical_name or name
    out: list[tuple[type[BaseModel], dict[str, Any]]] = []
    if scan.identity:
        tagged = {"themes": scan.themes[:3], "tag_note": scan.themes_quote.quote} \
            if scan.themes and scan.themes_quote else {}
        out.append((IdentityFinding, {
            "name": shown, "funder_type": scan.funder_type, "india_csr": scan.india_csr, "website": scan.website,
            "evidence": scan.identity.quote, "source_url": scan.identity.url, "confidence": "medium", **tagged}))
    if band := scan.grant_min or scan.grant_max:
        money = {k: {"value": b.value, "unit": b.unit, "currency": b.currency.upper(), "text": b.text}
                 for k, b in (("grant_size_min", scan.grant_min), ("grant_size_max", scan.grant_max)) if b}
        out.append((IdentityFinding, {"name": shown, "evidence": band.quote, "source_url": band.url,
                                      "confidence": "medium", **money}))
    out += [(StatedGeographyFinding, {"state": p.state, "district": p.district, "role": "priority",
                                      "evidence": p.quote, "source_url": p.url, "confidence": "medium"})
            for p in scan.places]
    if scan.eligibility:
        out.append((EligibilityGuidelineFinding, {
            "title": "Eligibility, as a web page states it", "own_bar": scan.eligibility.quote,
            "evidence": scan.eligibility.quote, "source_url": scan.eligibility.url, "confidence": "medium"}))
    kept = []
    for model, data in out:
        if data["source_url"] not in sources:
            continue
        try:
            kept.append(model.model_validate(data).model_dump(mode="json", exclude_none=True))
        except ValidationError as exc:
            log.info("quick scan dropped a %s finding: %s", model.__name__, exc.errors()[0]["msg"])
    return kept


def brief(name: str, scan: Scan | None, found: list[dict[str, Any]], sources: list[str],
          status: str = "partial") -> EntityResearch | None:
    """A partial brief like a researcher's that stopped early; a scan that found nothing is kept too, for the cap."""
    shown = (scan and scan.canonical_name) or name
    try:
        research = EntityResearch(
            entity_name=name, canonical_name=scan and scan.canonical_name, entity_kind="funder",
            website=scan and scan.website, status=status, stopped_reason=QUICK_SCAN, findings=found,
            sources_read=sources, summary=f"A quick scan of {shown} from one web search, run from Ask.")
        if status == "partial":
            research.gaps.extend(Gap.model_validate(g) for h in unanswered(research) for g in h.gaps())
        return research
    except (ValidationError, ValueError) as exc:
        log.info("quick scan brief not kept: %s", exc)
        return None


def profile(name: str, found: list[dict[str, Any]], tax: Any, places: Places) -> tuple[FunderProfile, list[str]]:
    """The findings as the profile _funders would load for a held funder; also the place names not resolved."""
    identity = [f for f in found if f.get("concept") == "identity"]

    def first(key: str) -> Any:
        return next((f[key] for f in identity if f.get(key) is not None), None)

    funder = FunderProfile(id=0, name=name, funder_type=first("funder_type"), india_csr=first("india_csr"),
                           money_origin=first("money_origin"))
    for key in ("grant_size_min", "grant_size_max"):
        amount = to_inr(first(key))
        setattr(funder, key, None if amount is None else Decimal(str(amount)))
    by_slug = {t["slug"]: tid for tid, t in tax.by_id.items()}
    tags = {by_slug[s] for f in identity for code in f.get("themes") or []
            if (s := TAG_SLUGS["themes"].get(code)) in by_slug}
    funder.themes = tax.themes(tags)
    funder.labels = tax.labels()
    funder.sub_theme_count = sum(tax.by_id[t]["kind"] == "sub_theme" for t in tags)
    unplaced = []
    for f in found:
        if f.get("concept") in ("stated_geography", "footprint") and f.get("role") != "registered":
            loc = place_id(places, f.get("state") or "", f.get("district"))
            if loc is None:
                unplaced.append(", ".join(p for p in (f.get("district"), f.get("state")) if p))
            else:
                funder.location_ids.add(loc)
    return funder, unplaced


def place_id(places: Places, state: str, district: str | None) -> int | None:
    """A state, or a district within it, already in the locations table; a scan never adds a place."""
    canonical = canonical_state(state)
    state_id = next((loc.id for loc in places.by_id.values()
                     if loc.kind == "state" and canonical and loc.name.lower() == canonical.lower()), None)
    if state_id is None or not district:
        return state_id
    key = district_key(district)
    return next((loc.id for loc in places.by_id.values()
                 if loc.kind == "district" and loc.parent_id == state_id and district_key(loc.name) == key), None)


def facts(found: list[dict[str, Any]], unplaced: list[str]) -> list[str]:
    """One line per fact for Ask: the value and the site it came from, capped."""
    lines = []
    for f in found:
        site = urlparse(f["source_url"]).netloc
        if f["concept"] == "identity":
            parts = [f"type {f['funder_type']}" if f.get("funder_type") else "",
                     f"CSR {f['india_csr']}" if f.get("india_csr") is not None else "",
                     f"themes {', '.join(f['themes'])}" if f.get("themes") else "",
                     " to ".join(m["text"] for m in (f.get("grant_size_min"), f.get("grant_size_max")) if m)]
            value = "; ".join(p for p in parts if p) or "what it is"
        elif f["concept"] == "eligibility_guideline":
            value = f"eligibility: {f.get('own_bar', '')}"
        else:
            value = f"says it prioritises {', '.join(p for p in (f.get('district'), f['state']) if p)}"
        lines.append(f"- {value[:SHOWN_CHARS]} (source: {site})")
    if unplaced:
        lines.append(f"- places not in Sangam's location list, left out of geography: {'; '.join(unplaced)}")
    return lines
