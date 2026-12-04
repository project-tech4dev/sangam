"""IATI projects and the IRS 990-PF list, read from their bulk files into rows Sangam can write. No database here.

Plan and decisions: docs/features/2026-12-01-iati-and-irs-bulk-load.md. A project becomes one funder_activity
'spend' line: its lifetime total, India's share of it, filed under the fiscal year it started (or ended, when it
started before the rate table), converted by core/fx.py.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from app.core import fx

SOURCE_KEY = "iati_d_portal"
SOURCE_NAME = "IATI via d-portal"
PUBLISHER_SOURCE_NAME = "IATI publisher record (d-portal)"

# IATI's organisation types that give money; the rest (universities, contractors, Indian NGOs) report their own work.
FUNDER_TYPES = {
    "Government": "bilateral_multilateral",
    "Multilateral": "bilateral_multilateral",
    "Foundation": "private_foundation",
    "International NGO": "international_agency",
}
STATUS = {"1": "pipeline", "2": "implementation", "3": "finalisation", "4": "closed", "5": "cancelled",
          "6": "suspended"}
ONGOING = {"2": True, "3": False, "4": False, "5": False}
# IATI's finance-type code by its first digit: 1xx grants, 4xx loans, 5xx equity. A loan is money lent, mostly to
# the Government of India, so notes say which; the code list is iatistandard.org/en/iati-standard/203/codelists/financetype.
FINANCE = {"1": "grant", "4": "loan", "5": "equity"}


def flow_type(code: str) -> str:
    """funder_activity.flow_type for an IATI finance-type code; a guarantee is 1100 in the 2.03 list."""
    code = (code or "").strip()
    if code == "1100":
        return "guarantee"
    return FINANCE.get(code[:1], "unknown") if len(code) in (3, 4) else "unknown"


def india_basis(codes: str, percentages: str, region_percentages: str) -> tuple[str, float | None]:
    """How much of a project is India's: ('india_only', None), ('india_share', fraction) or ('share_unknown', None).

    India alone, with no region beside it, is all India's; otherwise only a stated percentage for India counts.
    """
    cs = [c.strip() for c in codes.split(";")]
    if [c for c in cs if c] == ["IN"] and not region_percentages.strip():
        return "india_only", None
    ps = [p.strip() for p in percentages.split(";")] if percentages.strip() else []
    if "IN" not in cs or len(ps) != len(cs):
        return "share_unknown", None
    try:
        share = float(ps[cs.index("IN")]) / 100
    except ValueError:
        return "share_unknown", None
    if share >= 1 and len([c for c in cs if c]) == 1 and not region_percentages.strip():
        return "india_only", None
    return ("india_share", share) if 0 < share < 1 else ("share_unknown", None)


IRS_INDEX_URL = "https://apps.irs.gov/pub/epostcard/990/xml/{year}/index_{year}.csv"

csv.field_size_limit(sys.maxsize)
_LETTER = re.compile(r"[A-Za-z]")
PARTNER_MAX = 200  # partner_name is in funder_activity's unique key, and one publisher lists 5,000 characters of them


@dataclass(frozen=True, slots=True)
class Publisher:
    key: str          # its IATI organisation ID, or its name when it publishes none
    name: str
    iati_org_id: str | None
    funder_type: str
    source_url: str
    fetched_at: datetime


@dataclass(frozen=True, slots=True)
class Line:
    publisher: str    # Publisher.key
    iati_id: str
    project_name: str
    partner_name: str | None
    fiscal_year: str
    amount: float | None          # None when the project covers other countries and India's share is not given
    amount_original: float | None
    currency: str | None
    is_ongoing: bool | None
    as_of: str
    notes: str
    source_url: str
    fetched_at: datetime
    flow_type: str = "unknown"
    amount_basis: str = "india_only"
    india_share: float | None = None


@dataclass(frozen=True, slots=True)
class Foundation:
    ein: str
    name: str
    latest_tax_period: str
    tax_periods: list[str]
    latest_object_id: str
    latest_xml_batch_id: str | None
    source_url: str
    fetched_at: datetime


def fiscal_year(day: str) -> str | None:
    """'2018-05-31' → 'FY2018-19', April to March; None for anything that is not a date."""
    m = re.match(r"^(\d{4})-(\d{2})-\d{2}", day or "")
    if not m:
        return None
    y = int(m.group(1)) - (int(m.group(2)) < 4)
    return f"FY{y}-{(y + 1) % 100:02d}"


def has_rate(fy: str | None) -> bool:
    """A year core/fx.py can convert in; EUR stands for every currency, since all of them cross through it."""
    return fy is not None and fx.rate("EUR", fy) is not None


def india_share(codes: str, percentages: str) -> float | None:
    """India's fraction of a project, when the record says; None when it is the only country or no share is given."""
    cs = [c.strip() for c in codes.split(";")]
    ps = [p.strip() for p in percentages.split(";")] if percentages.strip() else []
    if "IN" not in cs or len(cs) == 1 or len(ps) != len(cs):
        return None
    try:
        share = float(ps[cs.index("IN")]) / 100
    except ValueError:
        return None
    return share if 0 < share < 1 else None


def lifetime_total(row: dict[str, str]) -> tuple[float, str] | None:
    """Total disbursed, else total spent, in the activity's currency; None when neither is a positive number."""
    for column, word in (("total-Disbursement", "disbursed"), ("total-Expenditure", "spent")):
        try:
            value = float(row.get(column) or 0)
        except ValueError:  # "!Mixed currency": the totals are not one currency, so not a number
            return None
        if value > 0:
            return value, word
    return None


def d_portal(iati_id: str) -> str:
    return f"https://d-portal.org/ctrack.html#view=act&aid={quote(iati_id, safe='')}"


def publisher_url(ref: str | None, name: str) -> str:
    return f"https://d-portal.org/ctrack.html?publisher={quote(ref or name, safe='')}#view=main"


def partner(value: str) -> tuple[str | None, str | None]:
    """The implementer as partner_name, cut to fit the key with "and others"; the full list when it was cut."""
    value = value.strip()
    if not _LETTER.search(value):
        return None, None
    if len(value) <= PARTNER_MAX:
        return value, None
    head = value[:PARTNER_MAX].rsplit(";", 1)[0] if ";" in value[:PARTNER_MAX] else value[:PARTNER_MAX].rsplit(" ", 1)[0]
    return f"{head.rstrip(' ;,')} and others", value


def _money(value: float, currency: str) -> str:
    return f"{currency} {value:,.0f}"


def project_line(row: dict[str, str], publisher: str, fetched_at: datetime) -> Line | str:
    """One activity as a spend line, or the reason it is not one."""
    total = lifetime_total(row)
    if total is None:
        mixed = "Mixed" in (row.get("total-Disbursement") or "") + (row.get("total-Expenditure") or "")
        return "totals in mixed currencies" if mixed else "no money disbursed or spent"
    value, word = total
    currency = (row.get("default-currency") or row.get("currency") or "").strip().upper()
    if currency != "INR" and currency not in fx.CURRENCIES:
        return "currency blank or not converted"
    start = row["start-actual"] or row["start-planned"]
    end = row["end-actual"] or row["end-planned"]
    fy, filed = fiscal_year(start), "started"
    if not has_rate(fy):
        fy, filed = fiscal_year(end), "ended"
        if not has_rate(fy):
            return "no year with a rate"

    iati_id = row["iati-identifier"].strip()
    notes = [f"IATI activity {iati_id}."]
    if status := STATUS.get(row.get("activity-status-code", "")):
        notes.append(f"Status: {status}.")
    if row.get("sector"):
        notes.append(f"Sector: {row['sector']} (DAC {row['sector-code']}).")
    code = (row.get("default-finance-type-code") or "").strip()
    if len(code) == 3 and (finance := FINANCE.get(code[0])):
        notes.append(f"Finance: {finance} (IATI type {code}).")
    else:
        notes.append("Finance type not given: may be a loan.")
    notes.append(f"Lifetime total {word}, as the funder reported it to IATI; not this year's spend.")
    basis, share = india_basis(row["recipient-country-code"], row["recipient-country-percentage"],
                               row.get("recipient-region-percentage", ""))
    if basis == "india_share":
        notes.append(f"India share {share:.0%} of {_money(value, currency)}.")
        value *= share
    elif basis == "share_unknown":
        countries = [c for c in row["recipient-country-code"].split(";") if c.strip()]
        notes.append((f"Covers {len(countries)} countries" if countries else "No recipient country at project level")
                     + f"; India's share is not given, so no amount is counted. Whole project: {_money(value, currency)}.")
    value = round(value, 2)
    partner_name, all_partners = partner(row.get("participating-org (Implementing)", ""))
    if all_partners:
        notes.append(f"Implementing: {all_partners}.")
    if filed == "ended":
        notes.append(f"Filed under the year it ended: it started {start}, before Sangam's rates begin.")

    inr, rate_note = fx.inr_for(value, currency, fy)  # has_rate checked the year, so never None here
    if rate_note and basis != "share_unknown":
        notes.append(f"{rate_note}.")
    counted = basis != "share_unknown"
    return Line(
        publisher=publisher, iati_id=iati_id, project_name=row["title"].strip() or iati_id,
        partner_name=partner_name, fiscal_year=fy, amount=inr if counted else None,
        amount_original=None if currency == "INR" or not counted else value,
        currency=None if currency == "INR" or not counted else currency,
        flow_type=flow_type(code), amount_basis=basis, india_share=round(share, 4) if basis == "india_share" else None,
        is_ongoing=ONGOING.get(row.get("activity-status-code", "")),
        as_of=f"{start} to {end}" if end else start, notes=" ".join(notes), source_url=d_portal(iati_id),
        fetched_at=fetched_at,
    )


def _retrieved(meta: Path) -> datetime:
    return datetime.fromisoformat(json.loads(meta.read_text())["retrieved_at"])


def read_iati(folder: Path) -> tuple[dict[str, Publisher], list[Line], Counter[str]]:
    """Every funder-type publisher with at least one line, its lines, and why the other activities were left out."""
    names: dict[str, Counter[str]] = {}
    seen: dict[str, tuple[str | None, str, datetime]] = {}
    lines: list[Line] = []
    skipped: Counter[str] = Counter()
    for path in sorted(folder.glob("activity_*.csv")):
        fetched_at = _retrieved(path.with_name(path.name + ".meta.json"))
        with path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                funder_type = FUNDER_TYPES.get(row["reporting-org-type"])
                if funder_type is None:
                    skipped["publisher is not a funder type"] += 1
                    continue
                ref = row["reporting-org-ref"].strip() or None
                key = ref or row["reporting-org"].strip()
                got = project_line(row, key, fetched_at)
                if isinstance(got, str):
                    skipped[got] += 1
                    continue
                names.setdefault(key, Counter())[row["reporting-org"].strip()] += 1
                seen.setdefault(key, (ref, funder_type, fetched_at))
                lines.append(got)
    publishers = {
        key: Publisher(key=key, name=names[key].most_common(1)[0][0], iati_org_id=ref, funder_type=t,
                       source_url=publisher_url(ref, names[key].most_common(1)[0][0]), fetched_at=at)
        for key, (ref, t, at) in seen.items()
    }
    return publishers, distinct(lines), skipped


def distinct(lines: list[Line]) -> list[Line]:
    """Two of one funder's projects with the same title, year and partner would be one row: name each by its ID."""
    count = Counter((ln.publisher, ln.fiscal_year, ln.project_name, ln.partner_name) for ln in lines)
    out = []
    for ln in lines:
        if count[(ln.publisher, ln.fiscal_year, ln.project_name, ln.partner_name)] > 1:
            ln = replace(ln, project_name=f"{ln.project_name} ({ln.iati_id})")
        out.append(ln)
    return out


def ein(raw: str) -> str | None:
    digits = re.sub(r"\D", "", raw or "").zfill(9)
    return f"{digits[:2]}-{digits[2:]}" if len(digits) == 9 and digits != "000000000" else None


def read_irs(folder: Path) -> list[Foundation]:
    """One row per EIN that filed a 990-PF in any index year: the latest filing's name and ID, and every period."""
    latest: dict[str, tuple[tuple[str, str], dict[str, str], int, datetime]] = {}
    periods: dict[str, set[str]] = {}
    for path in sorted(folder.glob("index_*.csv")):
        year = int(re.search(r"(\d{4})", path.name).group(1))
        fetched_at = datetime.fromtimestamp(path.stat().st_mtime, UTC)
        with path.open(newline="", encoding="utf-8", errors="replace") as f:
            for row in csv.DictReader(f):
                if row["RETURN_TYPE"] != "990PF" or not (e := ein(row["EIN"])):
                    continue
                if not re.fullmatch(r"\d{6}", row["TAX_PERIOD"]):
                    continue
                periods.setdefault(e, set()).add(row["TAX_PERIOD"])
                order = (row["TAX_PERIOD"], row["OBJECT_ID"])
                if e not in latest or order > latest[e][0]:
                    latest[e] = (order, row, year, fetched_at)
    return [
        Foundation(ein=e, name=row["TAXPAYER_NAME"].strip(), latest_tax_period=row["TAX_PERIOD"],
                   tax_periods=sorted(periods[e]), latest_object_id=row["OBJECT_ID"],
                   latest_xml_batch_id=(row.get("XML_BATCH_ID") or "").strip() or None,
                   source_url=IRS_INDEX_URL.format(year=year), fetched_at=at)
        for e, (_, row, year, at) in sorted(latest.items())
    ]
