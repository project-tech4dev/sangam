"""make foreign-funder-data: what foreign funders give in India, from bulk files, for funders Sangam already holds.

Steps, each a dry run unless --apply:
- irs: a US foundation's 990-PF grants outside the US become partner lines (source irs990pf) with their ISO country,
  its yearly totals rows in funder_filings, with each country's grants in figures.by_country. Joined on
  funders.external_ids->>'ein'; an amended return replaces the one it amends. A research spend line that equals a
  filing's worldwide total is marked amount_basis='worldwide', so Match stops counting it. Ends with dedupe.
- dedupe: a research line that repeats a filed grant (same funder, amount, a year either way, and a like name, or
  the only grant that fits) gets duplicate_of that grant: still shown, never counted. Recomputed each run.
- iati: each iati_d_portal line gets its project's flow type and India basis; a project that covers other countries
  without India's share keeps no amount (bulk/foreign.india_basis).
- themes: activity themes for lines that have none (themes.py).
- match: Funder Match again, whole catalog; skipped with --funder.

The folder holds irs990_returns.csv, irs990_grants.csv and iati_activity.csv, as the extract scripts write them.
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import csv
import json
import logging
import re
import sys
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core import fx
from app.core.config import get_settings
from app.db.checkpointer import make_pool
from app.ingest.bulk import foreign as bulk
from app.ingest.catalog import undo
from app.ingest.funder_data import themes
from app.ingest.funder_data.countries import UNKNOWN, iso_country
from app.ingest.geography import canonical_state, resolve_location
from app.matching import run as match

log = logging.getLogger(__name__)
csv.field_size_limit(sys.maxsize)

STEPS = ("irs", "iati", "dedupe", "themes", "match")
SOURCE_KEY = "irs990pf"
SOURCE_NAME = "IRS Form 990-PF, grants paid (Part XV)"
FILING_NAME = "IRS Form 990-PF"
NAME_MAX = 200     # partner_name is in funder_activity's unique key
PURPOSE_MAX = 300
# A research spend line within this of a filing's total grants is that total, not money given in India.
SAME_TOTAL = 0.02
# A research line in rupees repeats a filed grant within this, the two converted at rates a year apart at most.
SAME_INR = 0.05
# Words every grantee name shares, which say nothing about which grantee it is.
NAME_NOISE = frozenset([
    "the", "of", "for", "and", "in", "a", "an", "to", "foundation", "trust", "society", "india", "indian", "inc", "ltd",
    "limited", "pvt", "private", "charitable", "association", "org", "organisation", "organization", "fund"])
# Two-letter codes and cities the IRS province field holds instead of a state's name.
STATE_CODES = {
    "AN": "Andaman and Nicobar Islands", "AP": "Andhra Pradesh", "AR": "Arunachal Pradesh", "AS": "Assam",
    "BR": "Bihar", "CG": "Chhattisgarh", "CT": "Chhattisgarh", "CH": "Chandigarh", "DL": "Delhi", "GA": "Goa",
    "GJ": "Gujarat", "HR": "Haryana", "HP": "Himachal Pradesh", "JH": "Jharkhand", "JK": "Jammu and Kashmir",
    "KA": "Karnataka", "KL": "Kerala", "LA": "Ladakh", "MP": "Madhya Pradesh", "MH": "Maharashtra", "MN": "Manipur",
    "ML": "Meghalaya", "MZ": "Mizoram", "NL": "Nagaland", "OD": "Odisha", "OR": "Odisha", "PB": "Punjab",
    "PY": "Puducherry", "RJ": "Rajasthan", "SK": "Sikkim", "TN": "Tamil Nadu", "TG": "Telangana", "TS": "Telangana",
    "TR": "Tripura", "UP": "Uttar Pradesh", "UK": "Uttarakhand", "UT": "Uttarakhand", "WB": "West Bengal",
}
CITY_STATE = {
    "MUMBAI": "Maharashtra", "BOMBAY": "Maharashtra", "PUNE": "Maharashtra", "NAGPUR": "Maharashtra",
    "BANGALORE": "Karnataka", "BENGALURU": "Karnataka", "MYSORE": "Karnataka", "MYSURU": "Karnataka",
    "CHENNAI": "Tamil Nadu", "MADRAS": "Tamil Nadu", "VELLORE": "Tamil Nadu", "COIMBATORE": "Tamil Nadu",
    "MADURAI": "Tamil Nadu", "KOLKATA": "West Bengal", "CALCUTTA": "West Bengal", "HYDERABAD": "Telangana",
    "SECUNDERABAD": "Telangana", "AHMEDABAD": "Gujarat", "VADODARA": "Gujarat", "SURAT": "Gujarat",
    "GURGAON": "Haryana", "GURUGRAM": "Haryana", "FARIDABAD": "Haryana", "NOIDA": "Uttar Pradesh",
    "LUCKNOW": "Uttar Pradesh", "VARANASI": "Uttar Pradesh", "BHUBANESWAR": "Odisha", "BHOPAL": "Madhya Pradesh",
    "INDORE": "Madhya Pradesh", "PATNA": "Bihar", "JAIPUR": "Rajasthan", "UDAIPUR": "Rajasthan", "RANCHI": "Jharkhand",
    "DEHRADUN": "Uttarakhand", "GUWAHATI": "Assam", "SHILLONG": "Meghalaya", "THIRUVANANTHAPURAM": "Kerala",
    "TRIVANDRUM": "Kerala", "KOCHI": "Kerala", "COCHIN": "Kerala", "VISAKHAPATNAM": "Andhra Pradesh",
    "VIJAYAWADA": "Andhra Pradesh", "RAIPUR": "Chhattisgarh", "SRINAGAR": "Jammu and Kashmir",
}


@dataclass(frozen=True, slots=True)
class Return:
    object_id: str
    ein: str
    period_end: str
    tax_year: str
    grants_paid: float | None
    assets: float | None
    retrieved_at: datetime


@dataclass(slots=True)
class Grant:
    """One grant line to write; several grants that share the line's key are summed into it."""

    funder_id: int
    country: str
    fiscal_year: str
    partner_name: str
    project_name: str | None
    usd: float
    external_ref: str
    recipient_address: str | None
    period_end: str
    source_url: str
    fetched_at: datetime
    status: str | None
    city: str = ""
    province: str = ""
    grants: int = 1
    state_id: int | None = None
    district_id: int | None = None
    refs: list[str] = field(default_factory=list)


def _num(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def filing_url(ein: str, object_id: str) -> str:
    """The filing as ProPublica renders the IRS's XML; the IRS publishes only the zipped XML itself."""
    return f"https://projects.propublica.org/nonprofits/organizations/{ein.replace('-', '')}/{object_id}/full"


def state_of(city: str, province: str) -> str | None:
    """India's state for an IRS address: the province as a state, a code or a city, else the city."""
    p, c = province.strip(), city.strip()
    code = STATE_CODES.get(p.upper())
    return (canonical_state(p) if p else None) or code or CITY_STATE.get(p.upper()) or CITY_STATE.get(c.upper()) \
        or (canonical_state(c) if c else None)


def same_year(a: str, b: str) -> bool:
    """Fiscal years at most one apart: a 990-PF's tax year and a report's year often straddle April."""
    return abs(int(a[2:6]) - int(b[2:6])) <= 1


def read_returns(path: Path, eins: set[str]) -> dict[str, Return]:
    """Each wanted EIN's latest return per tax period, by object ID: an amended return replaces the first."""
    latest: dict[tuple[str, str], Return] = {}
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            ein = bulk.ein(row["ein"])
            if ein not in eins or not row["tax_period_end"]:
                continue
            r = Return(object_id=row["object_id"], ein=ein, period_end=row["tax_period_end"], tax_year=row["tax_year"],
                       grants_paid=_num(row["grants_paid"]), assets=_num(row["assets_fmv"]),
                       retrieved_at=datetime.fromisoformat(row["retrieved_at"]))
            key = (ein, r.period_end)
            if key not in latest or r.object_id > latest[key].object_id:
                latest[key] = r
    return {r.object_id: r for r in latest.values()}


def read_grants(path: Path, returns: dict[str, Return]) -> dict[str, list[dict[str, str]]]:
    """The grant rows of the kept returns, by object ID."""
    out: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            if row["object_id"] in returns:
                out[row["object_id"]].append(row)
    return out


def plan_irs(funders: dict[str, int], returns: dict[str, Return], grants: dict[str, list[dict[str, str]]],
             ) -> tuple[list[dict[str, Any]], list[Grant], collections.Counter]:
    """Filing rows and grant lines for every country outside the US, and why the grants left out were left out.

    The extract lists a filer's grants abroad, and only some at home, so a US grant is counted in the filing's
    figures and not written as a line. No database."""
    filings, lines, why = [], [], collections.Counter()
    for oid, r in sorted(returns.items()):
        fy = bulk.fiscal_year(r.period_end)
        if fy is None:
            why["return without a usable period"] += 1
            continue
        funder_id = funders[r.ein]
        by_country: dict[str, list[float]] = collections.defaultdict(lambda: [0, 0.0])
        for g in grants.get(oid, []):
            country = iso_country(g["country"], g["city"])
            by_country[country][0] += 1
            by_country[country][1] += _num(g["amount"]) or 0.0
        india = by_country.get("IN", [0, 0.0])
        abroad = {c: v for c, v in by_country.items() if c not in ("IN", "US")}
        filings.append({
            "funder_id": funder_id, "fiscal_year": fy, "regime": "irs_990pf", "period_end": r.period_end,
            "currency": "USD", "total_grants": r.grants_paid, "grants_to_india": round(india[1], 2),
            "grants_to_india_count": int(india[0]), "grants_other_countries": round(sum(v[1] for v in abroad.values()), 2),
            "countries_count": len([c for c in abroad if c != UNKNOWN]), "assets": r.assets,
            "figures": json.dumps({
                "tax_year": r.tax_year, "object_id": oid,
                # [grants, USD] per ISO country, largest first; XX is a grant whose country the filing does not name
                "by_country": {c: [int(n), round(usd, 2)] for c, (n, usd) in
                               sorted(by_country.items(), key=lambda kv: -kv[1][1])},
            }),
            "notes": f"Tax period ending {r.period_end}; filed as object {oid}.",
            "source_url": filing_url(r.ein, oid), "source_name": FILING_NAME, "fetched_at": r.retrieved_at,
            "as_of": r.period_end,
        })
        for g in grants.get(oid, []):
            country = iso_country(g["country"], g["city"])
            if country == "US":
                why["a grant in the US: counted in the filing, not listed"] += 1
                continue
            usd = _num(g["amount"])
            if not usd or usd <= 0:
                why["no amount"] += 1
                continue
            recipient = " ".join(g["recipient"].split())
            if not recipient or "INDIVIDUAL" in recipient.upper():
                why["no recipient named, or an individual"] += 1
                continue
            address = ", ".join(x for x in (g["city"].strip(), g["province"].strip()) if x) or None
            purpose = " ".join(g["purpose"].split())[:PURPOSE_MAX] or None
            lines.append(Grant(
                funder_id=funder_id, country=country, fiscal_year=fy, partner_name=recipient[:NAME_MAX],
                project_name=purpose, usd=usd, external_ref=f"{oid}:{g['grant_no']}", recipient_address=address,
                period_end=r.period_end, source_url=filing_url(r.ein, oid), fetched_at=r.retrieved_at,
                status=g["status"].strip() or None, city=g["city"].strip(), province=g["province"].strip(),
            ))
    return filings, lines, why


async def place(conn: Any, lines: list[Grant]) -> collections.Counter:
    """State, and district where the city is one, from an Indian grantee's address; never creates a district."""
    placed: collections.Counter = collections.Counter()
    cache: dict[tuple[str, str], tuple[int | None, int | None]] = {}
    for ln in lines:
        if ln.country != "IN":
            continue
        city, province = ln.city, ln.province
        key = (city.upper(), province.upper())
        if key not in cache:
            state = state_of(city, province)
            state_id = district_id = None
            if state:
                state_id, _ = await resolve_location(conn, state)
                if city and canonical_state(city) is None:
                    found, note = await resolve_location(conn, state, city)
                    district_id = found if found and found != state_id and note is None else None
            cache[key] = (state_id, district_id)
        ln.state_id, ln.district_id = cache[key]
        placed["district" if ln.district_id else "state only" if ln.state_id else "no place"] += 1
    return placed


def merge(lines: list[Grant]) -> list[Grant]:
    """Grants that share funder_activity's key (same funder, year, place, recipient and purpose) become one line.
    The key has no country, so one recipient filed under two countries takes the larger grant's."""
    out: dict[tuple, Grant] = {}
    for ln in lines:
        k = (ln.funder_id, ln.fiscal_year, ln.state_id, ln.district_id, ln.project_name, ln.partner_name.lower())
        if k in out:
            kept = out[k]
            if ln.country != kept.country and ln.usd > kept.usd:
                kept.country = ln.country
            kept.usd += ln.usd
            kept.grants += 1
            kept.refs.append(ln.external_ref)
        else:
            out[k] = replace(ln, refs=[ln.external_ref])
    for ln in out.values():
        ln.external_ref = min(ln.refs)  # the same line whichever grant a file lists first
    return list(out.values())


GRANT_UPSERT = f"""
INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, project_name, amount, amount_original,
  currency, state_location_id, location_id, notes, as_of, source_key, source_name, source_url, fetched_at,
  external_ref, flow_type, amount_basis, recipient_country, recipient_address)
VALUES (%(funder_id)s, 'partner', %(fiscal_year)s, %(partner_name)s, %(project_name)s, %(amount)s, %(usd)s, 'USD',
  %(state_id)s, %(district_id)s, %(notes)s, %(period_end)s, '{SOURCE_KEY}', '{SOURCE_NAME}', %(source_url)s,
  %(fetched_at)s, %(external_ref)s, 'grant', %(basis)s, %(country)s, %(recipient_address)s)
ON CONFLICT (source_key, external_ref) WHERE external_ref IS NOT NULL DO UPDATE SET
  fiscal_year = EXCLUDED.fiscal_year, partner_name = EXCLUDED.partner_name, project_name = EXCLUDED.project_name,
  amount = EXCLUDED.amount, amount_original = EXCLUDED.amount_original, state_location_id = EXCLUDED.state_location_id,
  location_id = EXCLUDED.location_id, notes = EXCLUDED.notes, as_of = EXCLUDED.as_of,
  source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at, recipient_address = EXCLUDED.recipient_address,
  amount_basis = EXCLUDED.amount_basis, recipient_country = EXCLUDED.recipient_country
"""
FILING_UPSERT = """
INSERT INTO funder_filings (funder_id, fiscal_year, regime, period_end, currency, total_grants, grants_to_india,
  grants_to_india_count, grants_other_countries, countries_count, assets, figures, notes, source_url, source_name,
  fetched_at, as_of)
VALUES (%(funder_id)s, %(fiscal_year)s, %(regime)s, %(period_end)s, %(currency)s, %(total_grants)s,
  %(grants_to_india)s, %(grants_to_india_count)s, %(grants_other_countries)s, %(countries_count)s, %(assets)s,
  %(figures)s::jsonb, %(notes)s, %(source_url)s, %(source_name)s, %(fetched_at)s, %(as_of)s)
ON CONFLICT (funder_id, fiscal_year, regime) DO UPDATE SET
  period_end = EXCLUDED.period_end, total_grants = EXCLUDED.total_grants, grants_to_india = EXCLUDED.grants_to_india,
  grants_to_india_count = EXCLUDED.grants_to_india_count, grants_other_countries = EXCLUDED.grants_other_countries,
  countries_count = EXCLUDED.countries_count, assets = EXCLUDED.assets, figures = EXCLUDED.figures,
  notes = EXCLUDED.notes, source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at, as_of = EXCLUDED.as_of
"""
# An amended return renumbers every grant: the line already holding a key takes the new ref and keeps its id and links.
REKEY_GRANTS = f"""
UPDATE funder_activity a SET external_ref = r.ref
  FROM unnest(%(funders)s::bigint[], %(years)s::text[], %(states)s::bigint[], %(districts)s::bigint[],
              %(projects)s::text[], %(partners)s::text[], %(refs)s::text[])
       AS r(funder_id, fiscal_year, state_id, district_id, project_name, partner, ref)
 WHERE a.source_key = '{SOURCE_KEY}' AND a.kind = 'partner' AND a.funder_id = r.funder_id
   AND a.fiscal_year = r.fiscal_year AND a.state_location_id IS NOT DISTINCT FROM r.state_id
   AND a.location_id IS NOT DISTINCT FROM r.district_id AND a.project_name IS NOT DISTINCT FROM r.project_name
   AND lower(a.partner_name) = r.partner AND a.external_ref IS DISTINCT FROM r.ref
   AND NOT EXISTS (SELECT 1 FROM funder_activity x WHERE x.source_key = '{SOURCE_KEY}' AND x.external_ref = r.ref)
"""
# The filed years this run read, and the lines of them it no longer writes. Years and funders it did not read stay.
STALE_GRANTS = f"""
DELETE FROM funder_activity a USING unnest(%(funders)s::bigint[], %(years)s::text[]) AS r(funder_id, fiscal_year)
 WHERE a.source_key = '{SOURCE_KEY}' AND a.funder_id = r.funder_id AND a.fiscal_year = r.fiscal_year
   AND NOT (coalesce(a.external_ref, '') = ANY(%(refs)s))
"""
# Other lines' keys, which a grant line must not collide with: the line already there stands for it.
TAKEN_KEYS = """
SELECT funder_id, fiscal_year, state_location_id, location_id, project_name, lower(partner_name) AS partner
  FROM funder_activity
 WHERE kind = 'partner' AND source_key IS DISTINCT FROM %(src)s AND funder_id = ANY(%(ids)s)
"""
WORLDWIDE = """
UPDATE funder_activity a SET amount_basis = 'worldwide',
       notes = concat_ws(' ', a.notes, 'Equals the year''s total grants in its 990-PF, every country: not India''s.')
  FROM funder_filings f
 WHERE a.kind = 'spend' AND a.amount_basis IS NULL AND a.currency = 'USD' AND f.regime = 'irs_990pf'
   AND a.source_key IS DISTINCT FROM 'iati_d_portal'
   AND f.funder_id = a.funder_id AND f.total_grants > 0
   AND abs(substr(f.fiscal_year, 3, 4)::int - substr(a.fiscal_year, 3, 4)::int) <= 1
   AND abs(a.amount_original - f.total_grants) <= %(tol)s * f.total_grants
   AND a.funder_id = ANY(%(ids)s)
RETURNING a.id
"""


def _grant_row(ln: Grant) -> dict[str, Any] | None:
    converted = fx.inr_for(ln.usd, "USD", ln.fiscal_year)
    if converted is None:
        return None
    inr, rate_note = converted
    notes = [f"{FILING_NAME}, tax period ending {ln.period_end}, grant {ln.external_ref}."]
    if ln.grants > 1:
        notes.append(f"{ln.grants} grants with the same recipient and purpose that year, summed: "
                     f"{', '.join(ln.refs)}.")
    if ln.status:
        notes.append(f"Recipient status as filed: {ln.status}.")
    notes.append(f"{rate_note}.")
    return {"funder_id": ln.funder_id, "fiscal_year": ln.fiscal_year, "partner_name": ln.partner_name,
            "project_name": ln.project_name, "amount": inr, "usd": round(ln.usd, 2), "state_id": ln.state_id,
            "district_id": ln.district_id, "notes": " ".join(notes), "period_end": ln.period_end,
            "country": ln.country, "basis": "india_only" if ln.country == "IN" else None,
            "source_url": ln.source_url, "fetched_at": ln.fetched_at, "external_ref": ln.external_ref,
            "recipient_address": ln.recipient_address}


async def run_irs(pool: Any, data: Path, funder_ids: list[int] | None, apply: bool) -> dict[str, Any]:
    async with pool.connection() as conn:
        rows = await (await conn.execute(
            "SELECT id, external_ids->>'ein' AS ein FROM funders WHERE external_ids ? 'ein' "
            "AND (%(ids)s::bigint[] IS NULL OR id = ANY(%(ids)s))", {"ids": funder_ids})).fetchall()
    funders = {r["ein"]: r["id"] for r in rows}
    ids = list(funders.values())
    returns = read_returns(data / "irs990_returns.csv", set(funders))
    grants = read_grants(data / "irs990_grants.csv", returns)
    async with pool.connection() as conn:
        filings, lines, why = plan_irs(funders, returns, grants)
        placed = await place(conn, lines)
        taken = {tuple(r.values()) for r in await (await conn.execute(
            TAKEN_KEYS, {"src": SOURCE_KEY, "ids": ids})).fetchall()}
    merged = merge(lines)
    to_write = []
    for ln in merged:
        if (ln.funder_id, ln.fiscal_year, ln.state_id, ln.district_id, ln.project_name, ln.partner_name.lower()) in taken:
            why["a research line has the same recipient, purpose and year"] += 1
            continue
        if (row := _grant_row(ln)) is None:
            why["no RBI rate for the year"] += 1
            continue
        to_write.append(row)
    report = {"funders with an EIN": len(funders), "returns kept": len(returns),
              "funders with a return": len({r.ein for r in returns.values()}), "filing rows": len(filings),
              "grants read": len(lines) + sum(why.values()),
              "India grants": sum(ln.country == "IN" for ln in lines), "grant lines to write": len(to_write),
              "grants summed into another line": len(lines) - len(merged),
              **{f"left out: {k}": v for k, v in why.items()}, **{f"placed: {k}": v for k, v in placed.items()}}
    if not apply:
        return report
    async with pool.connection() as conn, conn.transaction():
        promotion = await undo.start(conn, None, "foreign-funder-data irs", None)
        async with conn.cursor() as cur:
            await cur.execute(REKEY_GRANTS, {
                "funders": [w["funder_id"] for w in to_write], "years": [w["fiscal_year"] for w in to_write],
                "states": [w["state_id"] for w in to_write], "districts": [w["district_id"] for w in to_write],
                "projects": [w["project_name"] for w in to_write],
                "partners": [w["partner_name"].lower() for w in to_write],
                "refs": [w["external_ref"] for w in to_write]})
            # Before the upsert: a leaving line can hold the key of one arriving under another external_ref.
            gone = await cur.execute(STALE_GRANTS, {"funders": [f["funder_id"] for f in filings],
                                                    "years": [f["fiscal_year"] for f in filings],
                                                    "refs": [r["external_ref"] for r in to_write]})
            report["old grant lines deleted"] = gone.rowcount
            await cur.executemany(GRANT_UPSERT, to_write)
            await cur.executemany(FILING_UPSERT, filings)
            marked = await (await conn.execute(WORLDWIDE, {"tol": SAME_TOTAL, "ids": ids})).fetchall()
            report["research spend lines marked worldwide"] = len(marked)
        await undo.finish(conn, promotion)
    return report


OFFICIAL_GRANTS = f"""
SELECT id, funder_id, fiscal_year, amount, amount_original, partner_name FROM funder_activity
 WHERE kind = 'partner' AND source_key = '{SOURCE_KEY}' AND funder_id = ANY(%(ids)s) ORDER BY id
"""
OTHER_GRANTS = f"""
SELECT id, funder_id, fiscal_year, amount, amount_original, currency, partner_name FROM funder_activity
 WHERE kind = 'partner' AND source_key IS DISTINCT FROM '{SOURCE_KEY}' AND source_key IS DISTINCT FROM '{bulk.SOURCE_KEY}'
   AND coalesce(amount, amount_original) IS NOT NULL AND funder_id = ANY(%(ids)s) ORDER BY id
"""


def name_tokens(name: str | None) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (name or "").lower()) if len(w) > 1 and w not in NAME_NOISE}


def like_names(a: str | None, b: str | None) -> bool:
    """Half the shorter name's telling words in the other: "SANKARA EYE FOUNDATION INDIA" and "Sankara Eye Hospital"."""
    ta, tb = name_tokens(a), name_tokens(b)
    return bool(ta and tb) and len(ta & tb) >= 0.5 * min(len(ta), len(tb))


def same_amount(line: dict[str, Any], grant: dict[str, Any]) -> bool:
    """In dollars to the dollar when the line has dollars; else in rupees within SAME_INR."""
    if line["currency"] == "USD" and line["amount_original"] is not None:
        return grant["amount_original"] is not None and abs(float(line["amount_original"]) - float(grant["amount_original"])) < 1
    return bool(line["amount"] is not None and grant["amount"]
                and abs(float(line["amount"]) - float(grant["amount"])) <= SAME_INR * float(grant["amount"]))


def pair_duplicates(official: list[dict[str, Any]], others: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """(line, the filed grant it repeats). Same funder, years at most one apart, and the same amount: in dollars to
    the dollar, or in rupees within SAME_INR. A like name settles it; without one, only a dollar amount that a single
    filed grant fits. Each filed grant is repeated by one line at most."""
    by_funder: dict[int, list[dict[str, Any]]] = collections.defaultdict(list)
    for o in official:
        by_funder[o["funder_id"]].append(o)
    claimed: set[int] = set()
    pairs = []
    for ln in others:
        usd = ln["amount_original"] if ln["currency"] == "USD" else None
        fits = [o for o in by_funder.get(ln["funder_id"], []) if o["id"] not in claimed
                and same_year(o["fiscal_year"], ln["fiscal_year"]) and same_amount(ln, o)]
        named = [o for o in fits if like_names(ln["partner_name"], o["partner_name"])]
        pick = named[0] if named else fits[0] if usd is not None and len(fits) == 1 else None
        if pick:
            claimed.add(pick["id"])
            pairs.append((ln["id"], pick["id"]))
    return pairs


async def run_dedupe(pool: Any, funder_ids: list[int] | None, apply: bool) -> dict[str, Any]:
    """Marks, afresh, the research lines that repeat a filed grant, so a total counts the grant once."""
    async with pool.connection() as conn:
        ids = funder_ids or [r["funder_id"] for r in await (await conn.execute(
            f"SELECT DISTINCT funder_id FROM funder_activity WHERE source_key = '{SOURCE_KEY}'")).fetchall()]
        official = await (await conn.execute(OFFICIAL_GRANTS, {"ids": ids})).fetchall()
        others = await (await conn.execute(OTHER_GRANTS, {"ids": ids})).fetchall()
    pairs = pair_duplicates(official, others)
    report: dict[str, Any] = {"filed grants": len(official), "other grant lines": len(others),
                              "repeat a filed grant": len(pairs)}
    if not apply:
        return report
    async with pool.connection() as conn, conn.transaction():
        promotion = await undo.start(conn, None, "foreign-funder-data dedupe", None)
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE funder_activity SET duplicate_of = NULL WHERE duplicate_of IS NOT NULL AND funder_id = ANY(%s) "
                "AND NOT (id = ANY(%s))", (ids, [ln for ln, _ in pairs]))
            report["cleared"] = cur.rowcount
            await cur.executemany(
                "UPDATE funder_activity SET duplicate_of = %s WHERE id = %s AND duplicate_of IS DISTINCT FROM %s",
                [(o, ln, o) for ln, o in pairs])
        await undo.finish(conn, promotion)
    return report


IATI_UPDATE = f"""
UPDATE funder_activity SET amount = %(amount)s, amount_original = %(amount_original)s, currency = %(currency)s,
       notes = %(notes)s, external_ref = %(iati_id)s, flow_type = %(flow_type)s, amount_basis = %(amount_basis)s,
       india_share = %(india_share)s, recipient_country = 'IN'
 WHERE source_key = '{bulk.SOURCE_KEY}' AND source_url = %(source_url)s
   AND (%(ids)s::bigint[] IS NULL OR funder_id = ANY(%(ids)s))
"""


async def run_iati(pool: Any, data: Path, funder_ids: list[int] | None, apply: bool) -> dict[str, Any]:
    """Re-reads each project and sets what its line counts as; the line itself was written by make foreign-load."""
    seen: dict[str, bulk.Line] = {}
    fetched = datetime.fromtimestamp((data / "iati_activity.csv").stat().st_mtime, UTC)
    with (data / "iati_activity.csv").open(newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            got = bulk.project_line(row, "", fetched)
            if not isinstance(got, str):
                seen.setdefault(got.iati_id, got)
    counts = collections.Counter(f"{ln.amount_basis}, {ln.flow_type}" for ln in seen.values())
    report: dict[str, Any] = {"projects read": len(seen), **{f"projects: {k}": v for k, v in sorted(counts.items())}}
    if not apply:
        return report
    async with pool.connection() as conn, conn.transaction():
        promotion = await undo.start(conn, None, "foreign-funder-data iati", None)
        updated = 0
        async with conn.cursor() as cur:
            for ln in seen.values():
                await cur.execute(IATI_UPDATE, {
                    "amount": ln.amount, "amount_original": ln.amount_original, "currency": ln.currency,
                    "notes": ln.notes, "iati_id": ln.iati_id, "flow_type": ln.flow_type,
                    "amount_basis": ln.amount_basis, "india_share": ln.india_share, "source_url": ln.source_url,
                    "ids": funder_ids})
                updated += cur.rowcount
        await undo.finish(conn, promotion)
    report["lines updated"] = updated
    return report


def _report(name: str, result: dict[str, Any]) -> None:
    print(f"\n== {name}")
    for k, v in result.items():
        if not isinstance(v, list):
            print(f"  {k}: {v}")


async def main(data: Path, steps: list[str], funder_ids: list[int] | None, apply: bool) -> None:
    today = datetime.now(UTC).date().isoformat()
    pool = make_pool(get_settings().database_url, max_size=themes.PARALLEL + 1)
    await pool.open()
    try:
        if "irs" in steps:
            _report("irs", await run_irs(pool, data, funder_ids, apply))
        if "iati" in steps:
            _report("iati", await run_iati(pool, data, funder_ids, apply))
        if "dedupe" in steps:
            _report("dedupe", await run_dedupe(pool, funder_ids, apply))
        if "themes" in steps:
            for fid in funder_ids or [None]:
                _report(f"themes{f' funder {fid}' if fid else ''}",
                        await themes.run(pool, funder=fid, apply=apply, today=today))
    finally:
        await pool.close()
    if "match" in steps:
        if not apply:
            print("\n== match: skipped in a dry run")
        elif funder_ids:
            print("\n== match: skipped with --funder; run make match for the whole catalog")
        else:
            await match.main(None)
    if not apply:
        print("\nDry run: nothing was written. Add APPLY=1 to write.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--data", type=Path, required=True, help="folder with the irs990_* and iati_activity CSVs")
    p.add_argument("--steps", default=",".join(STEPS), help="comma-separated, from: " + ", ".join(STEPS))
    p.add_argument("--funder", help="comma-separated funder IDs; every funder when left out")
    p.add_argument("--apply", action="store_true", help="write; without it nothing is saved")
    a = p.parse_args()
    chosen = [s.strip() for s in a.steps.split(",") if s.strip()]
    if bad := [s for s in chosen if s not in STEPS]:
        raise SystemExit(f"unknown step(s): {', '.join(bad)}")
    ids = [int(x) for x in a.funder.split(",")] if a.funder else None
    asyncio.run(main(a.data, chosen, ids, a.apply))
