"""Quick scan: two web searches and one read of a funder Sangam does not hold, as Scout's findings and a FunderProfile."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from decimal import Decimal
from typing import Any, Literal
from urllib.parse import urlparse

from langchain_tavily import TavilySearch
from pydantic import BaseModel, Field, ValidationError

from app.ingest.catalog.rows import FunderType
from app.ingest.catalog.writer import slugify
from app.ingest.geography import canonical_state, district_key
from app.ingest.reading.registry import AccessRule, Category, rule_for_url
from app.ingest.research.contract import unanswered
from app.ingest.research.finding_types import (
    CsrSpendFinding,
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
SLUG_MAX = 80  # slugify cuts here, so a slug this long may be a prefix of another
REFUSED_IN_NAME = ("://", "www.", "@")
# Two basic searches at once: one for what it funds and where, one for its money.
QUERIES = ("{name} funding focus areas states grants eligibility", "{name} CSR spend annual report grant size budget")
RESULTS = 5
# The read's input size sets its latency: eight pages at this cap read in 3-7 s.
PAGES, PAGE_CHARS = 8, 4_000
# Search and read together; past this the scan reports it did not finish rather than holding Ask up.
SCAN_SECONDS = 15
QUICK_SCAN = "Quick scan from Ask: identity, places, populations, money and how to apply, from two web searches."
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


class Giving(Band):
    fiscal_year: str | None = Field(default=None, description="the year it covers, e.g. FY2024-25, when stated")


class Place(Cited):
    state: str = Field(description="an Indian state or union territory it says it works or funds in")
    district: str | None = Field(default=None, description="only when the page names the district")


class Scan(BaseModel):
    is_this_funder: bool = Field(description="false only when the pages are about a different organisation with a "
                                             "similar name; a company whose CSR funds NGOs IS the funder")
    canonical_name: str | None = Field(default=None, description="its name as its own site writes it")
    website: str | None = None
    funder_type: FunderType | None = None
    india_csr: bool | None = Field(default=None, description="true only when its money is Section 135 CSR spend")
    identity: Cited | None = Field(default=None, description="the sentence that says what the funder is")
    themes: list[str] = Field(default_factory=list, description="at most three theme codes from the list")
    populations: list[str] = Field(default_factory=list, description="population codes from the list")
    themes_quote: Cited | None = Field(default=None, description="the sentence the themes and populations rest on")
    grant_min: Band | None = Field(default=None, description="the smallest grant to one organisation")
    grant_max: Band | None = Field(default=None, description="the largest grant to one organisation")
    annual_giving: Giving | None = Field(default=None, description="its total giving or CSR spend for one year")
    places: list[Place] = Field(default_factory=list)
    eligibility: Cited | None = Field(
        default=None, description="who may apply, or how: an open call, an application route, or 'by invitation only'")


def slug(name: str) -> str:
    """The key Scout files a brief under; a name slugify would drop letters from, or too long to keep, gets a hash."""
    key = slugify(name)
    if key and len(key) < SLUG_MAX and not any(c.isalnum() and not c.isascii() for c in name):
        return key
    return "scan-" + hashlib.sha1(" ".join(name.casefold().split()).encode()).hexdigest()[:16]


def name_problem(name: str, what: str = "funder") -> str | None:
    """Why a name is refused: the name is the one thing a scan sends out."""
    if not name.strip():
        return f"a {what} name is needed"
    if len(name) > MAX_NAME:
        return f"a {what} name is at most {MAX_NAME} characters"
    if any(mark in name.lower() for mark in REFUSED_IN_NAME):
        return f"give the {what}'s name, not a web address or an email"
    return None


async def search(name: str, api_key: str, queries: tuple[str, ...] = QUERIES) -> list[dict[str, Any]]:
    """Both queries at once; the pages, each once, in the order found."""
    tavily = TavilySearch(max_results=RESULTS, tavily_api_key=api_key, include_raw_content=True,
                          search_depth="basic")
    found = await asyncio.gather(*(tavily.ainvoke({"query": q.format(name=name)}) for q in queries))
    seen, results = set(), []
    for reply in found:
        for r in reply.get("results", []) if isinstance(reply, dict) else []:
            url = str(r.get("url", "")) if isinstance(r, dict) else ""
            if url.startswith(("http://", "https://")) and url not in seen and len(results) < PAGES:
                seen.add(url)
                results.append(r)
    return results


def pages(results: list[dict[str, Any]]) -> str:
    return "\n\n".join(f"URL: {r['url']}\nTITLE: {r.get('title') or ''}\n"
                       f"{(r.get('raw_content') or r.get('content') or '')[:PAGE_CHARS]}" for r in results)


SYSTEM = (
    "You read web search results about one funder of Indian non-profits and record only what the pages state. "
    "Every fact carries the sentence that states it and the URL of the page it is on, exactly as given. Leave out "
    "anything a page does not say. themes: at most three codes from this list, the main work first:\n"
    + "\n".join(f"- {code}: {label}" for code, label in VOCABULARY["themes"].items())
    + "\npopulations: codes from this list, only for who the pages say it serves:\n"
    + "\n".join(f"- {code}: {label}" for code, label in VOCABULARY["populations"].items())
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


def lenient(args: dict[str, Any], model: type[BaseModel] = Scan, flag: str = "is_this_funder") -> Any:
    """Each field validated alone, so one bad field drops itself rather than the whole read."""
    kept: dict[str, Any] = {flag: bool(args.get(flag))}
    for key in model.model_fields:
        if key in args and key != flag:
            try:
                model.model_validate({flag: True, key: args[key]})
                kept[key] = args[key]
            except ValidationError:
                if key == "places" and isinstance(args[key], list):
                    kept[key] = [p for p in args[key] if _valid(Place, p)]
    return model.model_validate(kept)


def _valid(model: type[BaseModel], data: Any) -> bool:
    try:
        model.model_validate(data)
        return True
    except ValidationError:
        return False


def trusted_money(url: str, website: str | None) -> bool:
    """An amount from the funder's own site or a page that is not a directory or the press: those misread totals."""
    host = urlparse(url).netloc.removeprefix("www.")
    own = website and urlparse(website if "//" in website else f"//{website}").netloc.removeprefix("www.")
    if own and (host == own or host.endswith("." + own)):
        return True
    rule = rule_for_url(url)
    return not (rule and (rule[0] is AccessRule.MANUAL_AGGREGATOR or Category.MEDIA in rule[1].categories))


def _money(b: Band) -> dict[str, Any]:
    return {"value": b.value, "unit": b.unit, "currency": b.currency.upper(), "text": b.text}


def findings(name: str, scan: Scan, sources: set[str]) -> list[dict[str, Any]]:
    """The scan as Scout's findings, each checked by Scout's own model; a fact from a page not searched is dropped."""
    shown = scan.canonical_name or name
    out: list[tuple[type[BaseModel], dict[str, Any]]] = []
    if scan.identity:
        tagged = {"themes": scan.themes[:3], "populations": scan.populations, "tag_note": scan.themes_quote.quote} \
            if (scan.themes or scan.populations) and scan.themes_quote else {}
        out.append((IdentityFinding, {
            "name": shown, "funder_type": scan.funder_type, "india_csr": scan.india_csr, "website": scan.website,
            "evidence": scan.identity.quote, "source_url": scan.identity.url, "confidence": "medium", **tagged}))
    bands = [(k, b) for k, b in (("grant_size_min", scan.grant_min), ("grant_size_max", scan.grant_max))
             if b and trusted_money(b.url, scan.website)]
    if bands:
        out.append((IdentityFinding, {"name": shown, "evidence": bands[0][1].quote, "source_url": bands[0][1].url,
                                      "confidence": "medium", **{k: _money(b) for k, b in bands}}))
    if (g := scan.annual_giving) and g.fiscal_year and trusted_money(g.url, scan.website):
        # A year's total across every programme, so no one domain or theme.
        out.append((CsrSpendFinding, {"fiscal_year": g.fiscal_year, "amount": _money(g), "domain": "others",
                                      "classified_by": "report", "evidence": g.quote, "source_url": g.url,
                                      "confidence": "medium"}))
    out += [(StatedGeographyFinding, {"state": p.state, "district": p.district, "role": "priority",
                                      "evidence": p.quote, "source_url": p.url, "confidence": "medium"})
            for p in scan.places]
    if scan.eligibility:
        out.append((EligibilityGuidelineFinding, {
            "title": "Who may apply and how, as a web page states it", "own_bar": scan.eligibility.quote,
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
            sources_read=sources, summary=f"A quick scan of {shown} from two web searches, run from Ask.")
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
                           money_origin=first("money_origin"), scanned=True)
    for key in ("grant_size_min", "grant_size_max"):
        amount = to_inr(first(key))
        setattr(funder, key, None if amount is None else Decimal(str(amount)))
    by_slug = {t["slug"]: tid for tid, t in tax.by_id.items()}
    tags = {by_slug[s] for f in identity for code in f.get("themes") or []
            if (s := TAG_SLUGS["themes"].get(code)) in by_slug}
    funder.themes = tax.themes(tags)
    funder.labels = tax.labels()
    funder.sub_theme_count = sum(tax.by_id[t]["kind"] == "sub_theme" for t in tags)
    for code in {c for f in identity for c in f.get("populations") or []}:
        if s := TAG_SLUGS["populations"].get(code):
            funder.population.add(s)
            funder.labels[s] = VOCABULARY["populations"][code]
    funder.spend = [(0, f["fiscal_year"]) for f in found if f.get("concept") == "csr_spend"]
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
    if state.strip().lower() == "india" and not district:
        return next((loc.id for loc in places.by_id.values() if loc.kind == "country" and loc.name == "India"), None)
    canonical = canonical_state(state)
    state_id = next((loc.id for loc in places.by_id.values()
                     if loc.kind == "state" and canonical and loc.name.lower() == canonical.lower()), None)
    if state_id is None or not district:
        return state_id
    key = district_key(district)
    return next((loc.id for loc in places.by_id.values()
                 if loc.kind == "district" and loc.parent_id == state_id and district_key(loc.name) == key), None)


def facts(found: list[dict[str, Any]], unplaced: list[str]) -> list[str]:
    """One line per fact for Ask: the value, the site and the sentence it came from, capped."""
    lines = []
    for f in found:
        site = urlparse(f.get("source_url") or "").netloc
        if f["concept"] == "identity":
            parts = [f"type {f['funder_type']}" if f.get("funder_type") else "",
                     f"CSR {f['india_csr']}" if f.get("india_csr") is not None else "",
                     f"themes {', '.join(f['themes'])}" if f.get("themes") else "",
                     f"serves {', '.join(f['populations'])}" if f.get("populations") else "",
                     " to ".join(m["text"] for m in (f.get("grant_size_min"), f.get("grant_size_max")) if m)]
            value = "; ".join(p for p in parts if p) or "what it is"
        elif f["concept"] == "csr_spend":
            value = f"gave {f['amount']['text']} in {f['fiscal_year']}"
        elif f["concept"] == "eligibility_guideline":
            value = f"who may apply and how: {f.get('own_bar', '')}"
        elif f["concept"] in ("stated_geography", "footprint"):
            value = f"says it works in {', '.join(p for p in (f.get('district'), f.get('state')) if p)}"
        else:
            continue
        evidence = f.get("evidence") or ""
        quote = "" if f["concept"] == "eligibility_guideline" or not evidence else f': "{evidence[:SHOWN_CHARS]}"'
        lines.append(f"- {value[:SHOWN_CHARS]} (source: {site}{quote})")
    if unplaced:
        lines.append(f"- places not in Sangam's location list, left out of geography: {'; '.join(unplaced)}")
    return lines
