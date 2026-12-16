"""A brief's executive summary and data summary, built from its merged findings: facts only, every line cited."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from typing import Any

from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.ingest.brief_format import foreign_text, join, money, place, strength
from app.ingest.catalog.rows import LEGACY_FUNDER_TYPES
from app.ingest.reading.registry import url_host
from app.ingest.research.expectations import CONCEPT_TITLES
from app.ingest.research.finding_types import to_inr
from app.integrations.tracing import score_answer

logger = logging.getLogger(__name__)

SHEET_CHARS = 9000  # about 2.2k tokens, whatever the brief's size
LINE_CHARS = 400
QUOTE_CHARS = 300
PROMPT_VERSION = "2"
SUMMARY_SECONDS = 30
SUMMARY_TOKENS = 800

TOPICS = {
    "funder": ("identity", "looks_for", "call", "csr_year", "theme", "place", "partner", "programme"),
    "org": ("identity", "registration", "place", "money", "funder", "programme"),
}
REGISTRATIONS = {"fcra": "FCRA", "12a": "12A", "80g": "80G", "csr1": "CSR-1", "darpan": "NGO Darpan"}
_ENDED = {"expired", "suspended", "cancelled", "surrendered"}
_UNREAD = {"check_blocked": "registry could not be read", "not_found": "not found on the registry",
           "not_available": "not available"}


@dataclass(frozen=True)
class Line:
    topic: str
    text: str
    source: str


def _clip(text: Any, limit: int) -> str:
    s = " ".join(str(text).split())
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


_ABBREV = {"dr", "mr", "mrs", "ms", "pvt", "ltd", "co", "inc", "st", "no", "rs", "etc", "vs", "e.g", "i.e", "govt"}
_STOP = re.compile(r"(\S*?)([.!?]+)[\"')\]]*\s+(?=[\"'(]?\w)")


def _ends(m: re.Match[str]) -> bool:
    # A stop before the next word ends a sentence, unless it closes an initial or a known abbreviation.
    word = m.group(1).lower().lstrip("\"'(")
    return not (m.group(2) == "." and ((len(word) == 1 and word.isalpha()) or word in _ABBREV))


def _plain(text: Any, limit: int = QUOTE_CHARS) -> str:
    # A quoted passage becomes one clause, so a summary line is one sentence.
    return _STOP.sub(lambda m: m.group(1) + "; " if _ends(m) else m.group(0), _clip(text, limit)).rstrip(" .;")


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _strongest(findings: list[dict[str, Any]]) -> dict[str, Any] | None:
    return max(findings, key=lambda f: strength([f]), default=None)


def _amount(f: dict[str, Any], key: str = "amount") -> float:
    return to_inr(f.get(key)) or 0.0


def _rupees(m: Any) -> str | None:
    """An amount printed once, the way a reader says it: crore, lakh or rupees."""
    if isinstance(m, (int, float)):
        n: float | None = float(m)
    else:
        n = to_inr(m)
        if n is None:
            return foreign_text(m)
    if n >= 10_000_000:
        return f"₹{n / 10_000_000:,.2f} cr"
    if n >= 100_000:
        return f"₹{n / 100_000:,.2f}".rstrip("0").rstrip(".") + " lakh"
    return f"₹{n:,.0f}"


def _band(low: Any, high: Any) -> str | None:
    low, high = _rupees(low), _rupees(high)
    return f"{low} to {high}" if low and high else (f"up to {high}" if high else (f"from {low}" if low else None))


def _third_party(f: dict[str, Any]) -> bool:
    return f.get("source_class") == 3 or f.get("source_type") == "aggregator"


def _of(findings: list[dict[str, Any]], concept: str) -> list[dict[str, Any]]:
    return [f for f in findings if f.get("concept") == concept and f.get("source_url")]


def _newest_years(rows: list[dict[str, Any]], n: int) -> list[dict[str, Any]]:
    by_year: dict[str, dict[str, Any]] = {}
    for f in rows:
        if f.get("fiscal_year"):
            by_year.setdefault(str(f["fiscal_year"]), f)
    return [by_year[y] for y in sorted(by_year, reverse=True)[:n]]


def _grants(rows: list[dict[str, Any]], key: Any, n: int) -> list[tuple[str, float, dict[str, Any], str]]:
    # Each name's grants added up within one source, year and concept (its largest such group), never across two.
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for f in rows:
        if k := key(f):
            groups.setdefault((str(k), f["source_url"], str(f.get("fiscal_year") or ""), f["concept"]), []).append(f)
    best: dict[str, tuple[float, list[dict[str, Any]]]] = {}
    for (name, *_), group in sorted(groups.items()):
        total = sum(map(_amount, group))
        if name not in best or total > best[name][0]:
            best[name] = (total, group)
    out = []
    for name, (total, group) in sorted(best.items(), key=lambda kv: (-kv[1][0], kv[0]))[:n]:
        projects = list(dict.fromkeys(f["project_name"] for f in group if f.get("project_name")))[:3]
        named = " and ".join([", ".join(projects[:-1]), projects[-1]] if len(projects) > 1 else projects)
        out.append((name, total, group[0], named))
    return out


def _in_year(f: dict[str, Any]) -> str:
    return f" in {f['fiscal_year']}" if f.get("fiscal_year") else ""


def _projects(n: int) -> str:
    return f"{n} recorded project" + ("" if n == 1 else "s")


def _aggregate(f: dict[str, Any]) -> bool:
    return bool(f.get("project_count")) and not f.get("project_name")


def _totals(spend: list[dict[str, Any]]) -> list[Line]:
    # Added up from one source's newest year only, so two sources never count the same project twice.
    year = max((str(f["fiscal_year"]) for f in spend if f.get("fiscal_year")), default=None)
    by_source: dict[str, list[dict[str, Any]]] = {}
    for f in spend:
        if str(f.get("fiscal_year")) == year:
            by_source.setdefault(f["source_url"], []).append(f)
    if not by_source:
        return []
    out = []
    # An aggregate is reported as filed: never added to project lines, which it may already include.
    filed: dict[str, dict[str, Any]] = {}
    for f in (f for rows in by_source.values() for f in rows if _aggregate(f)):
        k = str(f.get("theme") or f.get("sector") or f.get("state") or "all")
        if k not in filed or _amount(f) > _amount(filed[k]):
            filed[k] = f
    for k, f in sorted(filed.items(), key=lambda kv: (-_amount(kv[1]), kv[0]))[:3]:
        count = f" across {f['project_count']} projects"
        what = "" if k == "all" else f"{k} "
        out.append(Line("theme", f"In {year} it filed {_rupees(f['amount'])} of {what}spend{count}", f["source_url"]))
    by_source = {u: p for u, rows in by_source.items() if (p := [f for f in rows if not _aggregate(f)])}
    if not by_source:
        return out
    url, rows = max(by_source.items(), key=lambda kv: (sum(map(_amount, kv[1])), kv[0]))
    n = len(rows)
    out.insert(0, Line("theme", f"In {year} its recorded CSR projects add up to {_rupees(sum(map(_amount, rows)))} "
                                f"across {n} project{'' if n == 1 else 's'}", url))
    for topic, key, what in (("theme", lambda f: f.get("theme") or f.get("sector") or f.get("domain"), "its {} spend was"),
                             ("place", lambda f: f.get("state"), "its spend in {} was")):
        groups: dict[str, list[dict[str, Any]]] = {}
        for f in rows:
            if k := key(f):
                groups.setdefault(str(k), []).append(f)
        for k, group in sorted(groups.items(), key=lambda kv: (-sum(map(_amount, kv[1])), kv[0]))[:3]:
            out.append(Line(topic, f"In {year} {what.format(k)} {_rupees(sum(map(_amount, group)))} "
                                   f"across {_projects(len(group))}", url))
    return out


def _programmes(findings: list[dict[str, Any]], n: int) -> list[Line]:
    metrics = _of(findings, "metric")
    spent: dict[Any, dict[str, Any]] = {}
    for f in sorted(_of(findings, "programme_spend"), key=lambda f: str(f.get("fiscal_year") or ""), reverse=True):
        spent.setdefault(f.get("program_name"), f)  # each programme's newest year
    reach = {p.get("name"): [m for m in metrics if m.get("program_name") == p.get("name")]
             for p in _of(findings, "program")}

    def scale(p: dict[str, Any]) -> float:
        return max((float(m["value"]) for m in reach[p.get("name")] if isinstance(m.get("value"), (int, float))),
                   default=-1.0)

    out = []
    for p in sorted(_of(findings, "program"), key=lambda p: -scale(p))[:n]:
        text = f"It runs {p.get('name')}" + (f": {_plain(p['description'])}" if p.get("description") else "")
        if (s := spent.get(p.get("name"))) and _rupees(s.get("amount")):
            text += f"; it spent {_rupees(s['amount'])}{_in_year(s)} on it"
        for m in reach[p.get("name")][:2]:
            text += f"; {join(m.get('name'), m.get('value'), m.get('unit')).replace(' · ', ' ')}"
        out.append(Line("programme", text, p["source_url"]))
    return out


_INTAKE = {"open": "It takes applications openly", "rolling": "It takes applications at any time",
           "invitation_only": "It funds by invitation only", "rfp_only": "It takes applications only through open calls",
           "closed": "It is not taking applications"}
_ORIGIN = {"domestic": "Indian money", "foreign": "money from abroad", "mixed": "Indian and foreign money"}


def _funder_lines(findings: list[dict[str, Any]], today: date) -> list[Line]:
    out: list[Line] = []
    ident = _strongest(_of(findings, "identity"))
    if ident:
        kind = ident.get("legal_form") or LEGACY_FUNDER_TYPES.get(ident.get("funder_type"), ident.get("funder_type"))
        text = f"{ident.get('name') or 'It'} is a {kind}" if kind else f"{ident.get('name') or 'It'} is a funder"
        text += f", founded in {ident['founded_year']}" if ident.get("founded_year") else ""
        text += f", part of {ident['parent_name']}" if ident.get("parent_name") else ""
        out.append(Line("identity", text, ident["source_url"]))
        how = [b for b in ("under India's CSR law" if ident.get("india_csr") else None,
                           f"with {_ORIGIN[ident['money_origin']]}" if ident.get("money_origin") in _ORIGIN else None) if b]
        if how:
            out.append(Line("identity", "It gives " + ", ".join(how), ident["source_url"]))
        if ident.get("intake_mode") in _INTAKE:
            out.append(Line("identity", _INTAKE[ident["intake_mode"]], ident["source_url"]))
        if band := _band(ident.get("grant_size_min"), ident.get("grant_size_max")):
            months = ident.get("typical_duration_months")
            out.append(Line("identity", f"Its grants run {band}" + (f", usually for {months} months" if months else ""),
                            ident["source_url"]))
    own = url_host(ident["website"]) if ident and ident.get("website") else None
    for g in _of(findings, "eligibility_guideline"):
        if g.get("not_stated") or not (g.get("source_class") in (1, 2) or (own and url_host(g["source_url"]) == own)):
            continue
        parts = [f'it looks for "{_plain(g["own_bar"])}"' if g.get("own_bar") else None,
                 f'it will not fund "{_plain(g["disqualifiers"])}"' if g.get("disqualifiers") else None]
        parts = [p for p in parts if p] or (["its stated eligibility restates the statutory minimum"]
                                            if g.get("statutory_restatement") else [])
        if parts:
            where = "In official records, " if g.get("source_class") == 1 else "On its own site, "
            out.append(Line("looks_for", where + "; ".join(parts), g["source_url"]))
    for f in _of(findings, "rfp"):
        due = _day(f.get("deadline"))
        if f.get("status", "open") == "open" and (not f.get("deadline") or (due and due >= today)):
            text = f'It has an open call, "{_plain(f.get("title") or "untitled", 160)}"'
            text += f", for {f['sector']}" if f.get("sector") else ""
            text += f" in {place(f)}" if place(f) else ""
            text += f", of {band}" if (band := _band(f.get("amount_min"), f.get("amount_max"))) else ""
            text += f", closing {f['deadline']}" if f.get("deadline") else ""
            if f.get("eligibility"):
                text += "; it is open to " + "; ".join(_plain(e, 120) for e in f["eligibility"][:3])
            out.append(Line("call", text, f["source_url"]))
            break
    for f in _newest_years(_of(findings, "csr_year"), 3):
        bits = [f"its prescribed CSR was {_rupees(f['prescribed_csr'])}" if _rupees(f.get("prescribed_csr")) else None,
                f"it spent {_rupees(f['total_spent'])}" if _rupees(f.get("total_spent")) else None,
                f"it moved {_rupees(f['unspent_transferred'])} to its unspent CSR account"
                if _amount(f, "unspent_transferred") else None,
                f"{_rupees(f['local_area_spent'])} went to its local area" if _amount(f, "local_area_spent") else None]
        if any(bits):
            out.append(Line("csr_year", f"In {f['fiscal_year']} " + ", ".join(b for b in bits if b), f["source_url"]))
    spend = [f for f in _of(findings, "csr_spend") if _amount(f)]
    out += _totals(spend)
    partners = [f for f in spend + _of(findings, "partner") if f.get("partner_name") and not f.get("funder_name")]
    for name, total, f, projects in _grants(partners, lambda f: f.get("partner_name"), 5):
        text = f"It gave {name} {_rupees(total)}{_in_year(f)}" if total else f"It works with {name}"
        text += f" for {projects}" if projects else ""
        out.append(Line("partner", text, f["source_url"]))
    return out + _programmes(findings, 3)


def _registration(f: dict[str, Any], today: date) -> str | None:
    label = REGISTRATIONS.get(str(f.get("id_type", "")).lower())
    status = f.get("status")
    if not label or status in _UNREAD:
        return None
    reg = join(f"{label} registration", f.get("id_value")).replace(" · ", " ")
    until = str(f.get("valid_until") or "")
    fcra = label == "FCRA"
    if status == "registered" and (_day(until) or today) < today:
        text = f"Its {reg} expired on {until}" + (", so it cannot receive foreign contribution" if fcra else "")
    elif status in ("registered", "provisional"):
        text = f"It holds {'provisional ' if status == 'provisional' else ''}{reg}"
        text += f", valid until {until}" if until else ""
        text += ", so it can receive foreign contribution" if fcra and status == "registered" else ""
    elif status in _ENDED:
        text = f"Its {reg} is {status}" + (", so it cannot receive foreign contribution" if fcra else "")
    elif status == "applied":
        text = f"It has applied for {label} registration"
    else:
        return None
    return text + (" (read on a third-party site only)" if _third_party(f) else "")


def _org_lines(findings: list[dict[str, Any]], today: date) -> list[Line]:
    out: list[Line] = []
    ident = _strongest(_of(findings, "org_identity"))
    if ident:
        text = f"{ident.get('name') or 'It'} is a {ident['legal_form']}" if ident.get("legal_form") else (
            f"{ident.get('name') or 'It'} is an organisation")
        text += f", registered {ident['registration_date']}" if ident.get("registration_date") else ""
        text += f": {_plain(ident['description'])}" if ident.get("description") else ""
        out.append(Line("identity", text, ident["source_url"]))
        if ident.get("staff_count"):
            out.append(Line("identity", f"It has {ident['staff_count']} staff", ident["source_url"]))
    for f in _of(findings, "org_identifier"):
        if text := _registration(f, today):
            out.append(Line("registration", text, f["source_url"]))
    seen: set[str] = set()
    for f in _of(findings, "org_location"):
        where = place(f)
        if where and where not in seen and f.get("role") in ("operates", "funds", None) and len(seen) < 5:
            seen.add(where)
            verb = "funds work in" if f.get("role") == "funds" else "works in"
            out.append(Line("place", f"It {verb} {where}", f["source_url"]))
    for f in _newest_years(_of(findings, "org_financials"), 3):
        bits = [f"{label} {_rupees(f[k])}" for k, label in (("total_income", "income was"),
                                                           ("program_spend", "programme spend was"),
                                                           ("foreign_contribution", "foreign contribution was"))
                if _rupees(f.get(k))]
        if bits:
            audited = {True: " (audited)", False: " (unaudited)"}.get(f.get("is_audited"), "")
            out.append(Line("money", f"In {f['fiscal_year']} its " + ", ".join(bits) + audited, f["source_url"]))
    grants = [f for f in _of(findings, "partner") if f.get("funder_name")]
    for name, total, f, projects in _grants(grants, lambda f: f.get("funder_name"), 5):
        text = f"{name} gave it {_rupees(total)}{_in_year(f)}" if total else f"{name} funds it"
        text += f" for {projects}" if projects else ""
        out.append(Line("funder", text, f["source_url"]))
    return out + _programmes(findings, 5)


_COMMENT = re.compile(r"<!--|--!?>")


def _uncomment(text: str) -> str:
    # Repeat, since one pass leaves "<<!--!--" as "<!--"; "--!>" ends a comment too.
    while _COMMENT.search(text):
        text = _COMMENT.sub("", text)
    return text


def fact_sheet(findings: list[dict[str, Any]], kind: str, today: date | None = None) -> list[Line]:
    """What the executive summary may say: facts only, in topic order, each from one source, capped."""
    today = today or datetime.now(UTC).date()
    lines = (_org_lines if kind == "org" else _funder_lines)(findings, today)
    order = TOPICS["org" if kind == "org" else "funder"]
    # A source's text never carries a comment marker into the brief, where <!-- fact --> reads back as a fact.
    sheet = [Line(x.topic, _uncomment(_clip(x.text, LINE_CHARS)), x.source)
             for x in sorted(lines, key=lambda x: order.index(x.topic))]
    while sheet and sum(len(x.text) for x in sheet) > SHEET_CHARS:
        sheet.pop()
    return sheet


def source_ids(sheet: list[Line], findings: list[dict[str, Any]], read: list[str]) -> dict[str, int]:
    """[sN] for every source: the sheet's first, then the other cited ones, then those read but cited by no fact."""
    ids: dict[str, int] = {}
    for url in [x.source for x in sheet] + [f.get("source_url") for f in findings] + list(read):
        if url and url not in ids:
            ids[url] = len(ids) + 1
    return ids


def code_sentences(sheet: list[Line], ids: dict[str, int]) -> str:
    """The summary with no model: one cited sentence per line, a paragraph per topic."""
    paras: list[list[str]] = []
    last = None
    for x in sheet:
        if x.topic != last:
            paras.append([])
            last = x.topic
        paras[-1].append(f"{x.text} [s{ids[x.source]}].")
    return "\n\n".join(" ".join(p) for p in paras)


_CITES = re.compile(r"((?:\s*\[s\d+\])+)")
_NUMBER = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(crores?\b|cr\b|lakhs?\b|%)?", re.IGNORECASE)
_UNITS = {"crore": "cr", "crores": "cr", "lakhs": "lakh"}


def _numbers(text: str) -> set[tuple[float, str]]:
    # Each number with its unit, so ₹4 lakh on the sheet never passes as ₹4 crore.
    return {(float(n.replace(",", "")), _UNITS.get(u.lower(), u.lower()))
            for n, u in _NUMBER.findall(re.sub(r"\[s\d+\]", "", text)) if n.replace(",", "")}


def check(text: str, sheet: list[Line], ids: dict[str, int]) -> str | None:
    """Why a summary cannot be used, or None: every sentence cited, from the sheet, with only the sheet's numbers."""
    if not text.strip():
        return "empty"
    # Plain paragraphs only: a heading or list would open a section of the brief the page renders as markdown.
    if re.search(r"^\s*(#|[-*+>|]|\d+[.)]\s)", text, re.MULTILINE) or "](" in text or _COMMENT.search(text):
        return "markdown structure"
    parts = _CITES.split(text)
    if parts[-1].strip(" \n."):
        return "uncited sentence at the end"
    for prose in parts[0::2]:
        prose = prose.lstrip(" \n.!?")  # the stop that closes the last citation
        if "\n\n" in prose.strip() or any(_ends(m) for m in _STOP.finditer(prose)):
            return "uncited sentence"
    allowed = {ids[x.source] for x in sheet}
    if bad := {int(n) for n in re.findall(r"\[s(\d+)\]", text)} - allowed:
        return f"unknown source s{min(bad)}"
    held = _numbers(" ".join(x.text for x in sheet))
    values = {v for v, _ in held}
    if extra := sorted(n for n in _numbers(text) - held if n[1] or n[0] not in values):
        return f"number {extra[0][0]:g} {extra[0][1]} is not on the sheet".rstrip()
    return None


def sheet_hash(sheet: list[Line], ids: dict[str, int], spec: str) -> str:
    body = {"prompt": PROMPT_VERSION, "model": spec, "lines": [{**asdict(x), "id": ids[x.source]} for x in sheet]}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


_SUMMARY = re.compile(r"<!-- sangam:summary (.*?) -->")


def summary_block(data: dict[str, Any]) -> str:
    # Escaped like a fact block, so the text can never close the comment.
    body = json.dumps(data, ensure_ascii=False).replace("--", "\\u002d\\u002d").replace(">", "\\u003e")
    return f"<!-- sangam:summary {body} -->"


def held_summary(markdown: str | None) -> dict[str, Any] | None:
    m = _SUMMARY.search(markdown or "")
    try:
        return json.loads(m.group(1)) if m else None
    except ValueError:
        return None


PROMPT = """You write the opening of a research brief about an organisation, from a fact sheet.
Write three to six paragraphs in the sheet's order, in plain words, for a reader deciding whether to work with it.
Keep every line's facts: who it is, what it looks for, any open call, its money by year, where the money went,
who it works with or is funded by, and its programmes and their reach. Join lines into sentences; leave none out.
Every sentence ends with the [sN] marks of the sheet lines it uses, before the full stop.
Use only what the sheet says: no other fact, number, date or judgement, and no advice.
Copy every number exactly as the sheet prints it.

Fact sheet:
{sheet}"""


def _text(reply: Any) -> str:
    content = getattr(reply, "content", reply)
    if isinstance(content, list):
        content = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return str(content or "").strip()


def needs_call(sheet: list[Line], ids: dict[str, int], prior: str | None) -> bool:
    """Whether executive_summary would call the model: a model is set and the prior brief holds no answer for this sheet."""
    spec = get_settings().brief_summary_model
    if not (sheet and spec):
        return False
    held = held_summary(prior) or {}
    return not (held.get("sheet") == sheet_hash(sheet, ids, spec) and held.get("text"))


async def executive_summary(sheet: list[Line], ids: dict[str, int], prior: str | None,
                            model: bool = True) -> tuple[str, str]:
    """The opening text and its hidden block; one model call only when the sheet changed and `model` allows it."""
    if not sheet:
        return "", ""
    fallback = code_sentences(sheet, ids)
    spec = get_settings().brief_summary_model
    if not spec:
        return fallback, ""
    if not needs_call(sheet, ids, prior):
        held = held_summary(prior)
        return held["text"], summary_block(held)
    if not model:  # no block, so the next write that may call asks the model
        return fallback, ""
    digest = sheet_hash(sheet, ids, spec)
    prompt = PROMPT.format(sheet="\n".join(f"- {x.text} [s{ids[x.source]}]" for x in sheet))
    try:
        reply = await asyncio.wait_for(resolve_model(spec).bind(max_tokens=SUMMARY_TOKENS).ainvoke(prompt), SUMMARY_SECONDS)
    except Exception:  # an unanswered call writes the code sentences and asks again next time
        logger.warning("brief summary call failed", exc_info=True)
        return fallback, ""
    text = _text(reply)
    reason = check(text, sheet, ids)
    score_answer("brief_summary", 0.0 if reason else 1.0, comment=reason)
    if reason:
        logger.info("brief summary fell back: %s", reason)
    # A refused answer is kept as its fallback, so the same sheet is not paid for twice.
    data = {"sheet": digest, "text": fallback if reason else text, "model": spec, "checked": not reason}
    return data["text"], summary_block(data)


def _where_read(f: dict[str, Any]) -> str:
    if _third_party(f):
        return "third-party site only"
    return {"registry": "read on the registry", "org_document": "from its own document",
            "funder": "from its own site"}.get(f.get("source_type"), "from its source")


def _cite(f: dict[str, Any], ids: dict[str, int]) -> str:
    return f" [s{ids[f['source_url']]}]" if f.get("source_url") in ids else ""


def data_summary(findings: list[dict[str, Any]], kind: str, ids: dict[str, int]) -> list[str]:
    """The facts laid out in full, in a fixed shape, each line cited; code only."""
    out = ["## Data summary", "", "### Identity and registrations", ""]
    for f in _of(findings, "org_identity" if kind == "org" else "identity"):
        kind_of = f.get("legal_form") or LEGACY_FUNDER_TYPES.get(f.get("funder_type"), f.get("funder_type"))
        out.append(f"- {join(f.get('name'), kind_of, f.get('registration_date') or f.get('founded_year'))}{_cite(f, ids)}")
    for f in _of(findings, "org_identifier") + _of(findings, "identifier"):
        label = REGISTRATIONS.get(str(f.get("id_type", "")).lower(), str(f.get("id_type", "")).upper())
        status = _UNREAD.get(f.get("status"), f.get("status"))
        until = f"valid until {f['valid_until']}" if f.get("valid_until") else None
        out.append(f"- {join(label, f.get('id_value'), status, until, _where_read(f))}{_cite(f, ids)}")
    years = _newest_years(_of(findings, "org_financials" if kind == "org" else "csr_year"), 99)
    if years:
        out += ["", "### Money by year", ""]
        keys = ((("total_income", "income"), ("program_spend", "programme spend"),
                 ("foreign_contribution", "foreign contribution")) if kind == "org"
                else (("prescribed_csr", "prescribed CSR"), ("total_spent", "spent")))
        for f in years:
            audited = {True: "audited", False: "unaudited"}.get(f.get("is_audited"))
            out.append(f"- {join(f['fiscal_year'], *(f'{label} {money(f[k])}' for k, label in keys if money(f.get(k))), audited)}"
                       f"{_cite(f, ids)}")
    counts: dict[str, list[dict[str, Any]]] = {}
    for f in findings:
        counts.setdefault(f.get("concept") or "other", []).append(f)
    out += ["", "### Coverage", ""]
    for concept, group in counts.items():
        fys = sorted({str(f["fiscal_year"]) for f in group if f.get("fiscal_year")})
        out.append(f"- {join(CONCEPT_TITLES.get(concept, concept), f'{len(group)} held', ', '.join(fys) or None)}")
    caveats = [f for f in findings if f.get("source_url") and (_third_party(f) or f.get("basis") in ("derived", "inferred"))]
    if caveats:
        out += ["", "### Caveats", ""]
        for f in caveats:
            why = "read on a third-party site only" if _third_party(f) else f"{f['basis']}, not stated outright"
            what = CONCEPT_TITLES.get(f.get("concept"), f.get("concept"))
            out.append(f"- {join(what, f.get('name') or f.get('id_type') or f.get('fiscal_year'), why)}{_cite(f, ids)}")
    out += ["", "Open gaps and documents to request are listed in their own sections above.", ""]
    return out
