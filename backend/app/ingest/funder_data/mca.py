"""MCA CSR figures (CSRAnalytics workbook in staff storage) into funder_csr_years, for funders Sangam holds."""

from __future__ import annotations

import collections
import io
import re
from typing import Any

import openpyxl

from app.ingest.catalog import undo
from app.integrations import storage

BUCKET = "staff-sources"
KEY = "CSRAnalytics-Report-FY-2014-2025.xlsx"
SOURCE = "MCA CSR data (CSRAnalytics)"
SOURCE_URL = "https://mcacdm.nic.in/csr-data"
CR = 10_000_000
# Workbook column per funder_csr_years field; amounts are in crore.
FIELDS = (("average_net_profit", 8), ("prescribed_csr", 9), ("spent_on_projects", 10), ("local_area_spent", 11))
UNIT = (10, 100, 1e5)
FY = re.compile(r"^FY[0-9]{4}-[0-9]{2}$")
ARM = re.compile(r"\b(FOUNDATION|FOUNDATIONS|TRUST|SOCIETY|CHARITABLE)\b")

FUNDER_NAMES = """
SELECT f.id, array[f.name] || coalesce(f.aliases, '{}') || coalesce(p.names, '{}') AS names
  FROM funders f
  LEFT JOIN (SELECT funder_id, array_agg(DISTINCT name) AS names FROM funder_pool
              WHERE funder_id IS NOT NULL GROUP BY 1) p ON p.funder_id = f.id
"""
HAVE = """SELECT funder_id, fiscal_year, average_net_profit, prescribed_csr, spent_on_projects, total_spent,
                 local_area_spent, source_name FROM funder_csr_years"""
# A NULL means "keep what Sangam has"; an existing row keeps its own source, and notes say what MCA filled.
UPSERT = f"""
INSERT INTO funder_csr_years AS y (funder_id, fiscal_year, average_net_profit, prescribed_csr, spent_on_projects,
       local_area_spent, notes, source_name, source_url, as_of, fetched_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, '{SOURCE}', '{SOURCE_URL}', %s, now())
ON CONFLICT (funder_id, fiscal_year) DO UPDATE SET
  average_net_profit = coalesce(excluded.average_net_profit, y.average_net_profit),
  prescribed_csr     = coalesce(excluded.prescribed_csr, y.prescribed_csr),
  spent_on_projects  = coalesce(excluded.spent_on_projects, y.spent_on_projects),
  local_area_spent   = coalesce(excluded.local_area_spent, y.local_area_spent),
  notes       = concat_ws(E'\\n', y.notes, excluded.notes),
  source_name = coalesce(y.source_name, excluded.source_name), source_url = coalesce(y.source_url, excluded.source_url),
  as_of = coalesce(y.as_of, excluded.as_of), fetched_at = now()
"""


def norm(s: str | None) -> str:
    s = (s or "").upper().replace("&", " AND ")
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    for a, b in ((r"\bLIMITED\b", "LTD"), (r"\bPRIVATE\b", "PVT"), (r"\bTHE\b", " "), (r"\bCOMPANY\b", "CO")):
        s = re.sub(a, b, s)
    return re.sub(r"\s+", " ", s).strip()


def num(x: Any) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read_workbook(rows: Any) -> dict[tuple[str, str], tuple]:
    """(company, FY) -> figures. Figures repeat on every project row; two different sets in a year is ambiguous."""
    csra: dict[tuple[str, str], tuple] = {}
    ambiguous = set()
    for r in rows:
        if not r or not r[0] or not r[1]:
            continue
        k = (norm(r[1]), "FY" + str(r[0]).strip())
        if not FY.match(k[1]):  # the table refuses any other shape
            continue
        v = tuple(num(r[i]) for _, i in FIELDS)
        if k in csra:
            if csra[k][:3] != v[:3]:
                ambiguous.add(k)
            elif (v[3] or 0) > (csra[k][3] or 0):  # filed under two RoCs: keep the larger local spend
                csra[k] = v
        csra.setdefault(k, v)
    for k in ambiguous:
        csra.pop(k)
    return csra


def match_funders(funders: dict[int, list[str]], company_years: dict[str, list[str]]):
    """funder_id -> companies. Own name first, then aliases and pool names whose years don't overlap."""
    picked, skipped = {}, []
    for fid, names in funders.items():
        own = norm(names[0])
        hits = [own] if own in company_years else sorted({norm(n) for n in names[1:]} & company_years.keys())
        years = [fy for h in hits for fy in company_years[h]]
        if len(years) != len(set(years)):
            skipped.append(("matched several companies in the same year", fid, hits))
        elif hits and hits != [own] and ARM.search(own) and not any(ARM.search(h) for h in hits):
            skipped.append(("foundation matched only to its parent company", fid, hits))
        elif hits:
            picked[fid] = hits
    claims = collections.Counter(h for hs in picked.values() for h in hs)
    match = {}
    for fid, hs in picked.items():
        if any(claims[h] > 1 for h in hs):
            skipped.append(("company matched by several funders", fid, hs))
        else:
            match[fid] = hs
    return match, skipped


def decide(s: float | None, c: float | None, field: str) -> tuple[bool, str | None]:
    """(write?, reason) for one figure: the dataset wins unless the two conflict badly."""
    if c is None:
        return False, None
    if s is None:
        return True, "fill"
    if s == 0:
        return (c != 0), ("fill" if c else None)
    if abs(s - c) <= max(1e5, 0.01 * max(abs(s), abs(c))):
        return False, None
    if c == 0:
        return False, "dataset has 0"
    r = s / c
    if 0.5 <= r <= 2:
        return True, "replace"
    if any(abs(r / u - 1) < 0.1 or abs(r * u - 1) < 0.1 for u in UNIT):
        return True, "unit fix"
    if field == "average_net_profit" and abs(r / 0.02 - 1) < 0.15:
        return True, "research stored the 2% obligation"
    return False, "differs more than 2x"


def plan(match, csra, company_years, have, today: str):
    """The rows to upsert, the figures held back for a person, and counts by outcome."""
    rows, held, stats = [], [], collections.Counter()
    for fid, companies in sorted(match.items()):
        for comp, fy in sorted((c, y) for c in companies for y in company_years[c]):
            mca = {f: (None if v is None else v * CR) for (f, _), v in zip(FIELDS, csra[(comp, fy)], strict=True)}
            old = have.get((fid, fy))
            new, changed, filled = {}, [], []
            for f, c in mca.items():
                s = num(old[f]) if old else None  # numeric arrives as Decimal
                ok, why = decide(s, c, f)
                if ok:
                    new[f] = c
                    stats[f"{f}: {why}"] += 1
                    if s is None:
                        filled.append(f)
                    else:
                        changed.append(f"{f} {s / CR:g} cr")
                elif why:
                    stats[f"{f}: held, {why}"] += 1
                    held.append((fid, fy, f, s, c, why))
            # Projects can't exceed a researched total; hold that rather than write an impossible pair.
            t = num(old["total_spent"]) if old else None
            if t and new.get("spent_on_projects", 0) > 1.05 * t:
                stats["spent_on_projects: held, above researched total"] += 1
                held.append((fid, fy, "spent_on_projects", old["spent_on_projects"], new.pop("spent_on_projects"),
                             "above researched total_spent"))
                changed = [x for x in changed if not x.startswith("spent_on_projects")]
                filled = [x for x in filled if x != "spent_on_projects"]
            if not new:
                continue
            stats["rows updated" if old else "rows inserted"] += 1
            note = f"MCA load {today}"
            if old:  # keep the source it replaces and any figure it overwrote
                note += f"; earlier source: {old['source_name'] or 'unknown'}"
                if filled:
                    note += f"; filled {', '.join(filled)}"
                if changed:
                    note += f"; replaced {', '.join(changed)}"
            rows.append((fid, fy, *(new.get(f) for f, _ in FIELDS), note, fy))
    return rows, held, stats


async def run(pool: Any, *, funder: int | None = None, apply: bool, today: str) -> dict[str, Any]:
    data = await storage.read(BUCKET, KEY)
    if data is None:
        raise SystemExit(f"{BUCKET}/{KEY} is not in storage")
    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    csra = read_workbook(r for ws in book.worksheets for i, r in enumerate(ws.iter_rows(values_only=True)) if i)
    company_years: dict[str, list[str]] = collections.defaultdict(list)
    for n, fy in csra:
        company_years[n].append(fy)
    async with pool.connection() as conn:
        funders = {r["id"]: r["names"] for r in await (await conn.execute(FUNDER_NAMES)).fetchall()}
        have = {(r["funder_id"], r["fiscal_year"]): r for r in await (await conn.execute(HAVE)).fetchall()}
    match, skipped = match_funders(funders, company_years)
    if funder is not None:
        match = {k: v for k, v in match.items() if k == funder}
    rows, held, stats = plan(match, csra, company_years, have, today)
    if apply and rows:
        async with pool.connection() as conn, conn.transaction():
            promotion = await undo.start(conn, None, "csr-funder-data mca", None)
            async with conn.cursor() as cur:
                await cur.executemany(UPSERT, rows)
            await undo.finish(conn, promotion)
    return {"funders matched": len(match), "matches skipped": len(skipped), "rows": len(rows),
            "figures held": len(held), **dict(sorted(stats.items())), "held": held, "skipped": skipped}
