"""Quick scan of an organisation Sangam does not hold: where it works, on what and for whom, as compare_fit's ids."""

from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.ingest.research.contract import unanswered
from app.ingest.research.finding_types import IdentityFinding, StatedGeographyFinding
from app.ingest.research.findings import EntityResearch, Gap
from app.ingest.taxonomy import TAG_SLUGS, VOCABULARY
from app.matching import research, scan
from app.matching.rules import Places

log = logging.getLogger(__name__)

QUERIES = ("{name} NGO programmes states districts", "{name} annual report beneficiaries women children")
QUICK_SCAN_ORG = "Quick scan from Ask: an organisation's places, themes and who it serves, from two web searches."
# One daily cap covers every scan: each search, and each lead public research saves, costs the same.
ALL_SCANS = [scan.QUICK_SCAN, QUICK_SCAN_ORG, research.PUBLIC_RESEARCH]


class OrgScan(BaseModel):
    is_this_org: bool = Field(description="false only when the pages are about a different organisation with a "
                                          "similar name")
    canonical_name: str | None = Field(default=None, description="its name as its own site writes it")
    website: str | None = None
    identity: scan.Cited | None = Field(default=None, description="the sentence that says what the organisation is")
    themes: list[str] = Field(default_factory=list, description="at most three theme codes from the list")
    populations: list[str] = Field(default_factory=list, description="population codes from the list")
    themes_quote: scan.Cited | None = Field(default=None, description="the sentence the themes and populations rest on")
    places: list[scan.Place] = Field(default_factory=list, description="where its own programmes run")


SYSTEM = (
    "You read web search results about one Indian non-profit organisation and record only what the pages state "
    "about its own work: what it is, where its programmes run, on what and for whom. Every fact carries the "
    "sentence that states it and the URL of the page it is on, exactly as given. Leave out anything a page does "
    "not say, and places it only funds or visits. themes: at most three codes from this list, the main work first:\n"
    + "\n".join(f"- {code}: {label}" for code, label in VOCABULARY["themes"].items())
    + "\npopulations: codes from this list, only for who the pages say it serves:\n"
    + "\n".join(f"- {code}: {label}" for code, label in VOCABULARY["populations"].items())
)


async def read(model: Any, name: str, results: list[dict[str, Any]]) -> OrgScan:
    reader = model.with_structured_output(OrgScan, method="function_calling", include_raw=True).with_config(
        metadata=scan.QUIET)
    reply = await reader.ainvoke([("system", SYSTEM), ("user", f"Organisation: {name}\n\n{scan.pages(results)}")])
    if reply.get("parsed") is not None:
        return reply["parsed"]
    calls = getattr(reply.get("raw"), "tool_calls", None) or []
    return scan.lenient(calls[0]["args"] if calls else {}, OrgScan, "is_this_org")


def findings(name: str, read: OrgScan, sources: set[str]) -> list[dict[str, Any]]:
    """The scan as Scout's findings; a fact from a page not searched is dropped."""
    out: list[tuple[type[BaseModel], dict[str, Any]]] = []
    if read.identity:
        tagged = {"themes": read.themes[:3], "populations": read.populations, "tag_note": read.themes_quote.quote} \
            if (read.themes or read.populations) and read.themes_quote else {}
        out.append((IdentityFinding, {"name": read.canonical_name or name, "website": read.website,
                                      "evidence": read.identity.quote, "source_url": read.identity.url,
                                      "confidence": "medium", **tagged}))
    out += [(StatedGeographyFinding, {"state": p.state, "district": p.district, "role": "operates",
                                      "evidence": p.quote, "source_url": p.url, "confidence": "medium"})
            for p in read.places]
    kept = []
    for model, data in out:
        if data["source_url"] not in sources:
            continue
        try:
            kept.append(model.model_validate(data).model_dump(mode="json", exclude_none=True))
        except ValidationError as exc:
            log.info("org quick scan dropped a %s finding: %s", model.__name__, exc.errors()[0]["msg"])
    return kept


def brief(name: str, read: OrgScan | None, found: list[dict[str, Any]], sources: list[str],
          status: str = "partial") -> EntityResearch | None:
    """A partial NGO brief Scout can finish; one that found nothing is kept too, for the cap."""
    shown = (read and read.canonical_name) or name
    try:
        research = EntityResearch(
            entity_name=name, canonical_name=read and read.canonical_name, entity_kind="org",
            website=read and read.website, status=status, stopped_reason=QUICK_SCAN_ORG, findings=found,
            sources_read=sources, summary=f"A quick scan of {shown} from two web searches, run from Ask.")
        if status == "partial":
            research.gaps.extend(Gap.model_validate(g) for h in unanswered(research) for g in h.gaps())
        return research
    except (ValidationError, ValueError) as exc:
        log.info("org quick scan brief not kept: %s", exc)
        return None


def ids(found: list[dict[str, Any]], tax: Any, populations: dict[str, int],
        places: Places) -> tuple[list[int], list[int], list[int], list[str]]:
    """compare_fit's places, themes and populations for the findings; also the place names not resolved."""
    by_slug = {t["slug"]: tid for tid, t in tax.by_id.items()}
    identity = [f for f in found if f.get("concept") == "identity"]
    themes = {by_slug[s] for f in identity for code in f.get("themes") or []
              if (s := TAG_SLUGS["themes"].get(code)) in by_slug}
    pops = {populations[s] for f in identity for code in f.get("populations") or []
            if (s := TAG_SLUGS["populations"].get(code)) in populations}
    located, unplaced = set(), []
    for f in found:
        if f.get("concept") == "stated_geography":
            loc = scan.place_id(places, f.get("state") or "", f.get("district"))
            if loc is None:
                unplaced.append(", ".join(p for p in (f.get("district"), f.get("state")) if p))
            else:
                located.add(loc)
    return sorted(located), sorted(themes), sorted(pops), unplaced
