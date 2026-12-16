"""The researcher's contract, checked in code: every field answered, and what was quoted extracted."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any

from app.ingest.reading.registry import url_host
from app.ingest.research.expectations import concepts_for, expected_fields, filled, recent_fiscal_years
from app.ingest.research.finding_types import YEARLY
from app.ingest.research.findings import EntityResearch
from app.ingest.research.source_guards import claimed, is_private_source

# Identity fields every complete save answers; a note or a timestamp is not a field of its own.
_IDENTITY = {"identity", "org_identity"}
# An Indian funder has no foreign registry number, so its absence is not a hole.
_NOT_ASKED = {"as_of", "tag_note", "staff_count_note", "external_ids"}
# Most NGOs state no lens and matching reads none, so its absence is not a hole; an NGO has no parent.
_NOT_ASKED_OF = {"org": {"lenses", "parent_name"}}
# A comma counts only between digits, so "In 2023, across" reads the year alone.
_NUMBER = re.compile(r"(?<![\w.])\d(?:\d|,(?=\d))*(?:\.\d+)?")
_FISCAL = re.compile(r"\d{4}\s*[-–]\s*\d{2,4}")
_SHOWN = 15


def stored(items: Any) -> list[SimpleNamespace]:
    """Saved findings or gaps (dicts) read the way the contract reads this run's models."""
    return [SimpleNamespace(**{**dict.fromkeys(("concept", "fiscal_year", "field")), **_current_names(i)})
            for i in items or []]


def _current_names(item: dict[str, Any]) -> dict[str, Any]:
    """A brief saved before 0070 answers india_csr under its old name, as a value or as a gap's field."""
    if "section_135_bound" in item:
        item = {k: v for k, v in item.items() if k != "section_135_bound"} | {
            "india_csr": item.get("india_csr", item["section_135_bound"])}
    return item | {"field": "india_csr"} if item.get("field") == "section_135_bound" else item


def spread(gaps: list[dict[str, Any]], years: list[str]) -> list[dict[str, Any]]:
    """An every-year gap of a yearly concept as one gap per year its run asked, so a later year is asked again."""
    out: list[dict[str, Any]] = []
    for g in gaps:
        every = g.get("concept") in YEARLY and not g.get("fiscal_year") and not g.get("field")
        out += [{**g, "fiscal_year": y} for y in years] if every and years else [g]
    return out


# What a save writes for a field the researcher left with neither a finding nor a gap: it was not looked for.
UNRECORDED = "Not recorded by the researcher."
# The detail of a yearly csr_spend gap a pool run leaves for the figures `make csr-funder-data` loads from MCA data.
MCA_LOADED = "loaded from MCA data separately"


@dataclass(frozen=True)
class Hole:
    """A field with neither a finding nor a gap: the line the researcher reads, and the gap a save fills it with."""

    line: str
    concept: str
    field: str | None = None
    fiscal_year: str | None = None
    program: str | None = None
    # A yearly concept with nothing at all: one gap per year, since a gap for every year is never closed by one.
    years: tuple[str, ...] = ()
    # (fiscal year, host) where only a third party states it: the researcher looked, so it is not UNRECORDED.
    claimed: tuple[tuple[str | None, str], ...] = ()

    def __str__(self) -> str:
        return self.line

    def gaps(self) -> list[dict[str, Any]]:
        # A programme's themes gap names it, which is how unanswered() matches it to the programme.
        unlooked = f"{self.program!r}: {UNRECORDED}" if self.program else UNRECORDED
        hosts = dict(self.claimed)
        return [{"concept": self.concept, "field": self.field, "fiscal_year": year, "reason": "not_reached",
                 "detail": f"Only a third-party source states it: {hosts[year]}." if year in hosts else unlooked}
                for year in (self.years or (self.fiscal_year,))]


def no_longer_asked(entity_kind: str, gap: dict[str, Any]) -> bool:
    """A saved gap for a field the contract stopped asking this kind for, so a top-up does not chase it."""
    return gap.get("concept") in _IDENTITY and gap.get("field") in _NOT_ASKED_OF.get(entity_kind, set())


# A page that had no text to read, or that the run's OCR cap left: OCR can read it now. One OCR read and failed stays.
SCANNED = re.compile(r"scann|(no|without|lacks?( a)?) text layer|image pages?|ocr (limit|cap)|headings only|title only",
                     re.IGNORECASE)
# "were not transcribed" is a read that stopped before OCR, so it reopens; "could not be transcribed" OCR tried.
TRANSCRIBED = re.compile(r"(?<!were not )(?<!not been )transcri|illegible|\bocr\b(?!\W+(limit|cap)\b)", re.IGNORECASE)


def rescannable(gap: dict[str, Any]) -> bool:
    """A blocked gap a re-run can fill now that scanned pages are transcribed."""
    detail = str(gap.get("detail") or "")
    return gap.get("reason") == "blocked" and bool(SCANNED.search(detail)) and not TRANSCRIBED.search(detail)


def written_by_save(gap: dict[str, Any]) -> bool:
    """A gap the save wrote for a field the researcher never looked at, not one a researcher recorded."""
    return gap.get("reason") == "not_reached" and str(gap.get("detail") or "").endswith(UNRECORDED)


# Sangam's own failures, not the source's: a full disk, or a staff file nobody chose for the run.
FULL_DISK = re.compile(r"disk space|no space left|enospc", re.IGNORECASE)
OURS = re.compile(FULL_DISK.pattern + r"|no staff (file|workbook|sheet)"
                  r"|(\b(no|not|none|without)\b[^.;]*\bstaff\b|\bstaff\b[^.;]*\b(not|none)\b)[^.;]*\b(selected|chosen)\b",
                  re.IGNORECASE)


def ours(gap: dict[str, Any]) -> bool:
    """A gap that records our failure, so it is retried and never carried as settled."""
    return bool(OURS.search(str(gap.get("detail") or "")))


def full_disk(gap: dict[str, Any]) -> bool:
    """Our failure that is gone on the next run, unlike a staff-file gap, which a pool run recreates."""
    return bool(FULL_DISK.search(str(gap.get("detail") or "")))


def loaded_from_mca(gap: dict[str, Any]) -> bool:
    """A gap a researcher left on purpose because MCA data fills it, so no researcher is sent back for it."""
    return MCA_LOADED.lower() in str(gap.get("detail") or "").lower()


def holes(entity_kind: str, years: list[str], findings: list[Any], gaps: list[Any]) -> list[Hole]:
    """Each field with neither a finding nor a gap, for any objects with the finding and gap attributes."""
    missing: list[Hole] = []
    for concept in concepts_for(entity_kind):
        found = [f for f in findings if f.concept == concept]
        gapped = [g for g in gaps if g.concept == concept]
        if not found and not gapped:
            missing.append(Hole(f"{concept}: no finding and no gap", concept,
                                years=tuple(years) if concept in YEARLY else ()))
            continue
        if concept in YEARLY and not any(g.fiscal_year is None and g.field is None for g in gapped):
            for year in years:
                if not any(f.fiscal_year == year for f in found) and not any(g.fiscal_year == year for g in gapped):
                    missing.append(Hole(f"{concept} {year}: no finding and no gap", concept, fiscal_year=year))
        if concept in _IDENTITY and found:
            skip = _NOT_ASKED | _NOT_ASKED_OF.get(entity_kind, set())
            fields = [e.name for e in expected_fields(concept) if e.name not in skip] + ["themes"]
            for name in fields:
                if not any(filled(getattr(f, name, None)) for f in found) and not any(g.field == name for g in gapped):
                    missing.append(Hole(f"{concept}.{name}: no value and no gap", concept, field=name))
    return missing


def _naming_third_parties(hole: Hole, third: list[Any]) -> Hole:
    pairs = []
    for year in hole.years or (hole.fiscal_year,):
        source = next((f.source_url for f in third if f.concept == hole.concept
                       and (year is None or getattr(f, "fiscal_year", None) == year)
                       and (hole.field is None or filled(getattr(f, hole.field, None)))), None)
        if source:
            pairs.append((year, url_host(source)))
    return replace(hole, claimed=tuple(pairs)) if pairs else hole


def unanswered(research: EntityResearch, held: list[dict[str, Any]] | None = None) -> list[Hole]:
    """What a save reporting findings leaves with neither a finding nor a gap; not_found and wrong_entity have none.
    `held` is what earlier days' research found, which answers a field as well as this run's finding."""
    if research.status not in ("complete", "partial") or research.entity_kind == "unknown":
        return []
    findings, gaps, kind = research.findings, research.gaps, research.entity_kind
    years = research.years or list(recent_fiscal_years())
    third = [f for f in findings if claimed(f.model_dump(), kind)]
    answers = [f for f in findings if not claimed(f.model_dump(), kind)]
    earlier = stored([h for h in held or [] if not claimed(h, kind)])
    missing = [_naming_third_parties(h, third) for h in holes(kind, years, [*answers, *earlier], gaps)]
    themes_gaps = [g.detail.lower() for g in gaps if g.concept == "program" and g.field == "themes"]
    untagged: set[str] = set()  # the same programme from two sources is one hole
    private = False
    for f in findings:
        if f.concept != "program" or not f.description or f.themes or f.name.lower() in untagged \
                or any(f.name.lower() in d for d in themes_gaps):
            continue
        untagged.add(f.name.lower())
        if is_private_source(f.source_url):
            private = True  # never named: a gap prints in a brief every signed-in user can open
            continue
        missing.append(Hole(f"program {f.name!r}: a description and no theme, and no themes gap naming it",
                            "program", field="themes", program=f.name))
    if private:
        missing.append(Hole("program from a private source: a description and no theme", "program", field="themes"))
    return missing


def _numbers(value: Any, out: set[float]) -> None:
    """Every number a structured field carries, including those inside names and notes."""
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        out.add(round(float(value), 2))
    elif isinstance(value, str):
        out.update(_parse(m) for m in _NUMBER.findall(value))
    elif isinstance(value, dict):
        for v in value.values():
            _numbers(v, out)
    elif isinstance(value, list):
        for v in value:
            _numbers(v, out)


def _parse(text: str) -> float:
    return round(float(text.replace(",", "")), 2)


def quoted_only(research: EntityResearch) -> list[str]:
    """Numbers a finding's quote states that no field of the save carries, e.g. '23,686 villages'."""
    carried: set[float] = set()
    for f in research.findings:
        _numbers({k: v for k, v in f.model_dump().items()
                  if k not in ("evidence", "source_url", "page", "source_class")}, carried)
    for u in research.unplaced:
        _numbers(u.value, carried)
    out: list[str] = []
    seen: set[float] = set()
    for f in research.findings:
        text = _FISCAL.sub(" ", f.evidence)
        for m in _NUMBER.finditer(text):
            n = _parse(m.group())
            is_year = n.is_integer() and 1900 <= n <= 2100 and "," not in m.group()
            if n < 10 or is_year or n in carried or n in seen:
                continue
            seen.add(n)
            words = text[max(0, m.start() - 30): m.end() + 30].split()
            out.append(f"'{m.group()}' in a {f.concept} quote: …{' '.join(words)}…")
    return out[:_SHOWN]
