"""Public research: two web searches built from Sangam's own theme and place names, read into checked leads."""

from __future__ import annotations

import logging
import re
from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, ValidationError

from app.ingest.research.finding_types import IdentityFinding, RfpFinding
from app.ingest.research.findings import EntityResearch
from app.matching import scan
from app.matching.rules import Places

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")  # a deadline is an Indian date

Ask = Literal["funders", "open_calls", "government_schemes", "csr_reports"]
# Only labels and place names Sangam holds fill these, so no private row can ride in a query.
QUERIES: dict[str, tuple[str, str]] = {
    "funders": ("{themes} grants funders for NGOs {places}", "{themes} foundation CSR funding NGOs {places} India"),
    "open_calls": ("{themes} call for proposals NGOs {places} {year}",
                   "{themes} grant applications open India NGOs {year}"),
    "government_schemes": ("{themes} government scheme grant-in-aid NGOs {places}",
                           "{themes} ministry scheme voluntary organisations India"),
    "csr_reports": ("{themes} CSR project {places} annual report implementing agency",
                    "CSR spend {themes} {places} India"),
}
MAX_IDS = 3
MAX_LEADS = 8
# Each unheld lead becomes a brief, and every brief counts against the daily cap.
MAX_SAVED = 5
QUOTE_CHARS = 300
PUBLIC_RESEARCH = "Public research from Ask: a funder named on a page found by a theme and place search."


class Lead(BaseModel):
    funder: str = Field(description="the funder's or scheme owner's own name, as the page writes it")
    what: str = Field(description="what it funds or offers, in a few words")
    where: str | None = Field(default=None, description="the places it names, as printed")
    year: str | None = Field(default=None, description="the year or financial year the page is about, as printed")
    deadline: date | None = Field(default=None, description="an application closing date the page prints")
    amount: str | None = Field(default=None, description="a grant size or budget as printed, e.g. 'Rs 25 lakh'")
    url: str = Field(description="the page's URL, exactly as given")
    quote: str = Field(description=f"the sentence that names the funder and what it funds, verbatim, at most "
                                   f"{QUOTE_CHARS} characters")


class Leads(BaseModel):
    leads: list[Lead] = Field(default_factory=list, description=f"at most {MAX_LEADS}, the most specific first")


def terms(tax: Any, places: Places, theme_ids: list[int], place_ids: list[int]) -> tuple[str, str, list[str]]:
    """The labels and place names the queries are built from; also the ids Sangam does not hold."""
    unknown = [f"theme {t}" for t in theme_ids if t not in tax.by_id] + \
              [f"place {p}" for p in place_ids if p not in places.by_id]
    labels = " ".join(tax.by_id[t]["label"] for t in theme_ids if t in tax.by_id)
    names = []
    for p in place_ids:
        if loc := places.by_id.get(p):
            parent = places.by_id.get(loc.parent_id) if loc.kind == "district" else None
            names.append(f"{loc.name} {parent.name}" if parent else loc.name)
    return labels, " ".join(names), unknown


def today() -> date:
    return datetime.now(IST).date()


def queries(ask: str, themes: str, places: str, today: date) -> tuple[str, ...]:
    """Ready to send: scan.search formats each again, so braces are escaped."""
    filled = (re.sub(r"\s+", " ", q.format(themes=themes, places=places, year=today.year)).strip()
              for q in QUERIES[ask])
    return tuple(q.replace("{", "{{").replace("}", "}}") for q in filled)


def system(ask: str) -> str:
    return (
        "You read web search results and list the funders they name for Indian non-profits: foundations, CSR "
        "programmes, government schemes and calls for proposals. Record only what a page states. Each lead carries "
        "the one sentence that names the funder and what it funds, copied character for character, and the URL of "
        f"the page it is on, exactly as given. Leave out directories of many funders unless a sentence names one. "
        f"The user asked for: {ask.replace('_', ' ')}.")


async def read(model: Any, ask: str, about: str, results: list[dict[str, Any]]) -> Leads:
    reader = model.with_structured_output(Leads, method="function_calling", include_raw=True).with_config(
        metadata=scan.QUIET)
    reply = await reader.ainvoke([("system", system(ask)), ("user", f"Search: {about}\n\n{scan.pages(results)}")])
    if reply.get("parsed") is not None:
        return reply["parsed"]
    calls = getattr(reply.get("raw"), "tool_calls", None) or []
    leads = []
    for r in calls[0]["args"].get("leads", []) if calls else []:
        try:
            leads.append(Lead.model_validate(r))
        except ValidationError:
            continue
    return Leads(leads=leads)


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _recent(year: str | None, today: date) -> bool:
    """A call with no closing date counts as open only when it names this year or last."""
    return any(int(y) >= today.year - 1 for y in re.findall(r"\b(20\d\d)\b", year or ""))


def checked(leads: Leads, results: list[dict[str, Any]], ask: str, today: date) -> list[Lead]:
    """Leads whose quote names the funder and is on a searched page; a closed or old call and an untrusted amount go."""
    pages = {r["url"]: _flat(r.get("raw_content") or r.get("content") or "") for r in results}
    kept, seen = [], set()
    for lead in leads.leads[:MAX_LEADS]:
        quote = _flat(lead.quote)
        if lead.url not in pages or len(quote) < 20 or len(lead.quote) > QUOTE_CHARS or quote not in pages[lead.url]:
            continue
        if _flat(lead.funder) not in quote:
            continue
        if lead.deadline and lead.deadline < today:
            continue
        if ask == "open_calls" and not lead.deadline and not _recent(lead.year, today):
            continue
        if lead.amount and not scan.trusted_money(lead.url, None):
            lead = lead.model_copy(update={"amount": None})
        if (key := _flat(lead.funder)) not in seen:
            seen.add(key)
            kept.append(lead)
    return kept


def brief(lead: Lead, sources: list[str]) -> EntityResearch | None:
    """A partial funder brief Scout can finish: who the page names, and an open call when it prints a deadline."""
    found: list[dict[str, Any]] = []
    for model, data in ((IdentityFinding, {"name": lead.funder, "evidence": lead.quote, "source_url": lead.url,
                                           "confidence": "low"}),
                        (RfpFinding, {"title": lead.what, "deadline": lead.deadline, "url": lead.url,
                                      "evidence": lead.quote, "source_url": lead.url, "confidence": "low"})):
        if model is RfpFinding and not lead.deadline:
            continue
        try:
            found.append(model.model_validate(data).model_dump(mode="json", exclude_none=True))
        except ValidationError as exc:
            log.info("public research dropped a %s finding: %s", model.__name__, exc.errors()[0]["msg"])
    if not found:
        return None
    try:
        return EntityResearch(
            entity_name=lead.funder, entity_kind="funder", status="partial", stopped_reason=PUBLIC_RESEARCH,
            findings=found, sources_read=sources,
            summary=f"Named by a public search from Ask: {lead.what}{f'; {lead.where}' if lead.where else ''}.")
    except (ValidationError, ValueError) as exc:
        log.info("public research brief not kept: %s", exc)
        return None


def line(lead: Lead, held: dict[str, Any] | None) -> str:
    """One lead for Ask: who, what, where, when and how much, its site, and the sentence it rests on."""
    likely = "possibly " if held and held.get("method") == "trigram" else ""
    who = f"{likely}{held['name']} [funder:{held['id']}]" if held else f"{lead.funder} (not in Sangam)"
    when = f"closes {lead.deadline:%d %b %Y}" if lead.deadline else (f"year {lead.year}" if lead.year else "")
    parts = [lead.what, lead.where or "", when, lead.amount or ""]
    detail = " · ".join(p[:scan.SHOWN_CHARS] for p in parts if p)
    return (f"- {who} · {detail} (source: {urlparse(lead.url).netloc}: "
            f"\"{lead.quote[:scan.SHOWN_CHARS]}\")")
