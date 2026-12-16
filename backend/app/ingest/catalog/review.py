"""What the Import review card shows for one researched organisation, in words staff read."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from app.ask.tools.sql.catalog import CATALOG
from app.ingest.brief_format import foreign_text
from app.ingest.reading import vault
from app.ingest.reading.staff_sources import SOURCE_URL_PREFIX
from app.ingest.research.coverage import CONCEPT_OF_WRITTEN
from app.ingest.research.expectations import CONCEPTS
from app.ingest.research.finding_types import to_inr
from app.ingest.research.source_class import OFFICIAL_SUFFIXES, SourceClass, classify, vouched_sites

# A finding's bookkeeping, as opposed to what it says.
_META = {"concept", "evidence", "source_url", "source_name", "confidence", "basis", "source_type",
         "evidence_tier", "as_of", "aliases", "check_method", "notes", "domain", "theme", "classified_by",
         "classification_note", "designation", "is_ongoing", "fiscal_year", "source_class"}
_ACRONYMS = {"csr": "CSR", "cin": "CIN", "pan": "PAN", "fcra": "FCRA", "url": "URL", "fy": "FY",
             "rfp": "RFP", "ngo": "NGO", "cso": "CSO", "12a": "12A", "80g": "80G", "inr": "", "id": "ID"}
_NOT_MONEY = ("pct", "percent", "share", "ratio", "lat", "lon", "count", "months", "year")
CHOICE_WORDS = {"keep": "Keep what Sangam has", "update": "Use the new one", "new": "Add it separately",
                "skip": "Skip"}


def words(name: str) -> str:
    """A column or field name as a phrase: `csr_obligation_inr` -> `CSR obligation`."""
    parts = [_ACRONYMS.get(p, p) for p in name.split("_")]
    text = " ".join(p for p in parts if p)
    return text[:1].upper() + text[1:]


_CODE = re.compile(r"^[a-z0-9_]{1,30}$")


def code_words(value: Any) -> Any:
    """An enum's code as words (`corporate_csr` -> `Corporate CSR`); anything else unchanged."""
    return words(value) if isinstance(value, str) and _CODE.match(value) else value


def topic(concept: str) -> str:
    spec = CONCEPTS.get(concept)
    return spec.title if spec else words(concept)


def _topic_of_table(table: str, row_kind: str | None = None) -> str:
    # funder_activity backs four topics; its row's kind says which.
    concept = CONCEPT_OF_WRITTEN.get(f"{table} ({row_kind})") if row_kind else None
    if concept:
        return topic(concept)
    return next((spec.title for spec in CONCEPTS.values() if spec.table == table), words(table))


def _money(value: Any) -> Any:
    """A stored amount comes back as a decimal string; the card formats numbers."""
    try:
        return float(value) if isinstance(value, str) else value
    except ValueError:
        return value


def _about(q: dict[str, Any]) -> str:
    """The row's own name, without the kind code or the writer's "row" placeholder."""
    parts = [p for p in (q.get("label") or "").split(" · ") if p and p not in ("row", q.get("row_kind"))]
    return " · ".join(str(code_words(p)) for p in parts)


def _money_columns(table: str) -> set[str]:
    spec = CATALOG.get(table)
    if spec is None:
        return set()
    return {c.name for c in spec.columns if c.type == "numeric" and not any(w in c.name for w in _NOT_MONEY)}


def _fact(key: str, v: Any) -> dict[str, Any] | None:
    """One value as a labelled fact. Amounts are INR numbers, for the frontend's one formatter."""
    if isinstance(v, dict):
        inr = to_inr(v)
        if inr is not None:
            return {"label": words(key), "value": inr, "money": True}
        shown = foreign_text(v)
        return {"label": words(key), "value": shown, "money": False} if shown else None
    if isinstance(v, bool) or v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return {"label": words(key), "value": v, "money": False}
    if isinstance(v, list):
        shown = ", ".join(str(x) for x in v if isinstance(x, (str, int, float)))
        return {"label": None, "value": shown, "money": False} if shown else None
    text = code_words(str(v))
    return {"label": None, "value": text if len(text) <= 120 else text[:119] + "…", "money": False}


def facts(finding: dict[str, Any]) -> list[dict[str, Any]]:
    """What a finding says, field by field, without its bookkeeping."""
    return [f for k, v in finding.items() if k not in _META and (f := _fact(k, v))]


def tag(finding: dict[str, Any], own: tuple[str, ...] = (), entity_kind: str | None = None) -> str:
    """confirmed: a document or registry states it; self_reported: their own word; claimed: only a third party (funders)."""
    tier = finding.get("evidence_tier")
    if tier:
        return "confirmed" if tier == "evidenced" else "self_reported"
    if finding.get("source_type") == "registry":
        return "confirmed"
    url = str(finding.get("source_url") or "")
    staff = url.startswith(SOURCE_URL_PREFIX)
    if entity_kind == "funder":
        # A row saved before classes existed is classed now, against the website its identity names.
        if (finding.get("source_class") or classify(url, own)) == SourceClass.THIRD_PARTY:
            return "claimed"
        return "self_reported" if staff else "confirmed"
    # Classes apply to funders only (#512): any other finding keeps the rule it had.
    parts = urlparse(url)
    documented = staff or (parts.hostname or "").endswith(OFFICIAL_SUFFIXES) or parts.path.lower().endswith(".pdf")
    return "confirmed" if documented else "self_reported"


def _own_sites(found: list[dict[str, Any]], row: dict[str, Any]) -> tuple[str, ...]:
    return tuple(vouched_sites(found, (row.get("canonical_name"), row.get("entity_name"))))


def answers(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Every finding, the organisation's identity first, then one per topic before any second one."""
    found = [f for f in row.get("findings") or [] if isinstance(f, dict) and f.get("concept")]
    seen: dict[str, int] = {}
    ranked = []
    for i, f in enumerate(found):
        c = f["concept"]
        seen[c] = seen.get(c, 0) + 1
        ranked.append((c not in ("identity", "org_identity"), seen[c], i, f))
    own = _own_sites(found, row)
    titles = {int(k): t for v in row.get("vault") or [] for k, t in (v.get("titles") or {}).items()}
    return [
        {"concept": f["concept"], "topic": topic(f["concept"]), "year": f.get("fiscal_year"), "facts": facts(f),
         "tag": tag(f, own, row.get("entity_kind")),
         "quote": f.get("evidence") or "", "source_url": f.get("source_url") or "",
         "source_name": _source_name(f, titles),
         "private": (doc := vault.document_id(f.get("source_url"))) is not None,
         "held": doc is not None and vault.held_reason(f, row.get("entity_kind")) is not None}
        for *_, f in sorted(ranked, key=lambda t: t[:3])
    ]


def _source_name(f: dict[str, Any], titles: dict[int, str]) -> str:
    """A vault file by its title, never its synthetic URL; anything else by its name or host."""
    doc = vault.document_id(f.get("source_url"))
    if doc is not None:
        return titles.get(doc) or f"Document {doc}"
    return f.get("source_name") or urlparse(f.get("source_url") or "").hostname or ""


def missing(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Topics looked for and not got: not mentioned where read, couldn't read where blocked."""
    found = {f.get("concept") for f in row.get("findings") or [] if isinstance(f, dict)}
    out: dict[str, dict[str, Any]] = {}
    for g in row.get("gaps") or []:
        c = g.get("concept")
        if not c or c in found or g.get("field"):
            continue
        blocked = g.get("reason") == "blocked"
        if c in out and not blocked:
            continue
        out[c] = {"concept": c, "topic": topic(c), "tag": "couldnt_read" if blocked else "not_mentioned",
                  "detail": g.get("detail") or ""}
    return list(out.values())


def question(q: dict[str, Any]) -> dict[str, Any]:
    """A promotion question with its table and columns put into words; the id is unchanged."""
    money = _money_columns(q.get("table", ""))
    fields = [
        {"label": words(col), "old": _money(c.get("old")) if col in money else code_words(c.get("old")),
         "new": _money(c.get("new")) if col in money else code_words(c.get("new")), "money": col in money}
        for col, c in (q.get("changes") or {}).items()
    ]
    return {"id": q["id"], "case": q.get("case"), "topic": _topic_of_table(q.get("table", ""), q.get("row_kind")),
            "about": _about(q), "fields": fields, "stored_as_of": q.get("stored_as_of"),
            "new_as_of": q.get("new_as_of"), "stored_name": q.get("stored_name"), "new_name": q.get("new_name"),
            "choices": [{"value": c, "label": CHOICE_WORDS.get(c, words(c))} for c in q.get("choices", [])]}
