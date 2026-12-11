"""MCA CSR filings (mca_csr_lines) into funder_csr_years and funder_activity spend lines, for funders Sangam holds."""

from __future__ import annotations

import collections
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.ingest.catalog import undo
from app.ingest.catalog.matcher import name_score, name_words, pick, word_weights
from app.ingest.funder_data.mca_load import SOURCE, SOURCE_URL
from app.ingest.funder_data.sectors import CLAUSE_OF
from app.ingest.geography import resolve_location

SOURCE_KEY = "mca_csr"
# funder_csr_years field per mca_csr_lines column; both in rupees.
FIELDS = (("average_net_profit", "average_net_profit"), ("prescribed_csr", "prescribed_csr"),
          ("spent_on_projects", "csr_spent"), ("local_area_spent", "local_area_spent"))
UNIT = (10, 100, 1e5)
ARM = re.compile(r"\b(FOUNDATION|FOUNDATIONS|TRUST|SOCIETY|CHARITABLE)\b")
CROWDED = 500  # a word this many funders share cannot pick one out
NO_STATE = {"pan india", "pan india (other centralized funds)", "nec/ not mentioned"}
NO_DISTRICT = {"nec/ not mentioned", "district not classified elsewhere"}

FIGURES = """
SELECT DISTINCT company, lower(company) AS spelling, fiscal_year, average_net_profit, prescribed_csr, csr_spent,
       local_area_spent
  FROM mca_csr_lines WHERE %(names)s::text[] IS NULL OR lower(company) = ANY(%(names)s)
"""
# Companies whose name is near one of a funder's: all a save-time link needs to read.
NEAR = "SELECT DISTINCT lower(company) AS c FROM mca_csr_lines WHERE company %% %s"
FUNDER_NAMES = """
SELECT f.id, array[f.name] || coalesce(f.aliases, '{}') || coalesce(p.names, '{}') AS names
  FROM funders f
  LEFT JOIN (SELECT funder_id, array_agg(DISTINCT name) AS names FROM funder_pool
              WHERE funder_id IS NOT NULL GROUP BY 1) p ON p.funder_id = f.id
"""
HAVE = """SELECT funder_id, fiscal_year, average_net_profit, prescribed_csr, spent_on_projects, total_spent,
                 local_area_spent, source_name FROM funder_csr_years WHERE funder_id = ANY(%s)"""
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
LINES = """
SELECT line_key, lower(company) AS company, fiscal_year, project, development_sector, state, district, mode,
       outlay, amount_spent
  FROM mca_csr_lines WHERE lower(company) = ANY(%s) AND amount_spent > 0 ORDER BY line_key
"""
CLAUSES = "SELECT id, slug FROM tags WHERE kind = 'csr_sector' AND status <> 'deprecated'"
KEY = ("funder_id", "fiscal_year", "sector_id", "state_id", "district_id", "project_name")
ARRIVING = """unnest(%(funder_id)s::bigint[], %(fiscal_year)s::text[], %(sector_id)s::bigint[], %(state_id)s::bigint[],
       %(district_id)s::bigint[], %(project_name)s::text[], %(external_ref)s::text[])
  AS r(funder_id, fiscal_year, sector_id, state_id, district_id, project_name, ref)"""
# The spend row on an arriving line's key, as funder_activity's unique key reads it.
SAME_KEY = """a.kind = 'spend' AND a.funder_id = r.funder_id AND a.fiscal_year = r.fiscal_year
   AND a.csr_sector_id IS NOT DISTINCT FROM r.sector_id AND a.state_location_id IS NOT DISTINCT FROM r.state_id
   AND a.location_id IS NOT DISTINCT FROM r.district_id AND a.project_name IS NOT DISTINCT FROM r.project_name
   AND a.program_id IS NULL AND a.designation IS NULL AND a.partner_name IS NULL"""
# A revised sheet can renumber a line: the line already holding its key takes the new ref and keeps its id.
REKEY = f"""
UPDATE funder_activity a SET external_ref = r.ref FROM {ARRIVING}
 WHERE a.source_key = '{SOURCE_KEY}' AND {SAME_KEY} AND a.external_ref IS DISTINCT FROM r.ref
   AND NOT EXISTS (SELECT 1 FROM funder_activity x WHERE x.source_key = '{SOURCE_KEY}' AND x.external_ref = r.ref)
"""
# Whatever else holds an arriving line's key, another source's line or a filed one under a swapped ref, would block
# it: the filing replaces it, and Match ranks the filing above research anyway.
DISPLACED = f"""
DELETE FROM funder_activity a USING {ARRIVING}
 WHERE {SAME_KEY} AND (a.source_key IS DISTINCT FROM '{SOURCE_KEY}' OR a.external_ref IS DISTINCT FROM r.ref)
RETURNING a.source_key
"""
# Before the upsert, since a leaving line can hold the key of one arriving under another ref. NULL scope is everyone.
STALE = f"""
DELETE FROM funder_activity WHERE source_key = '{SOURCE_KEY}'
   AND (%(scope)s::bigint[] IS NULL OR funder_id = ANY(%(scope)s)) AND NOT (coalesce(external_ref, '') = ANY(%(refs)s))
"""
SPEND_UPSERT = f"""
INSERT INTO funder_activity (funder_id, kind, fiscal_year, csr_sector_id, state_location_id, location_id,
  project_name, implementation_mode, outlay, amount, notes, as_of, source_key, source_name, source_url, fetched_at,
  external_ref, flow_type, amount_basis, recipient_country, source_type, evidence)
VALUES (%(funder_id)s, 'spend', %(fiscal_year)s, %(sector_id)s, %(state_id)s, %(district_id)s, %(project_name)s,
  %(mode)s, %(outlay)s, %(amount)s, %(notes)s, %(fiscal_year)s, '{SOURCE_KEY}', '{SOURCE}', '{SOURCE_URL}', now(),
  %(external_ref)s, 'grant', 'india_only', 'IN', 'registry', 'evidenced')
ON CONFLICT (source_key, external_ref) WHERE external_ref IS NOT NULL DO UPDATE SET
  funder_id = EXCLUDED.funder_id, fiscal_year = EXCLUDED.fiscal_year, csr_sector_id = EXCLUDED.csr_sector_id,
  state_location_id = EXCLUDED.state_location_id, location_id = EXCLUDED.location_id,
  project_name = EXCLUDED.project_name, implementation_mode = EXCLUDED.implementation_mode,
  outlay = EXCLUDED.outlay, amount = EXCLUDED.amount, notes = EXCLUDED.notes, as_of = EXCLUDED.as_of,
  fetched_at = EXCLUDED.fetched_at
-- An unchanged line is left alone, so a rerun logs no write and an earlier save stays undoable.
WHERE (funder_activity.funder_id, funder_activity.fiscal_year, funder_activity.csr_sector_id,
       funder_activity.state_location_id, funder_activity.location_id, funder_activity.project_name,
       funder_activity.implementation_mode, funder_activity.outlay, funder_activity.amount, funder_activity.notes)
  IS DISTINCT FROM (EXCLUDED.funder_id, EXCLUDED.fiscal_year, EXCLUDED.csr_sector_id, EXCLUDED.state_location_id,
       EXCLUDED.location_id, EXCLUDED.project_name, EXCLUDED.implementation_mode, EXCLUDED.outlay, EXCLUDED.amount,
       EXCLUDED.notes)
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


@dataclass
class Filings:
    """Figures per (company, FY), each company's spellings as filed, and its years."""

    csra: dict[tuple[str, str], tuple] = field(default_factory=dict)
    spellings: dict[str, set[str]] = field(default_factory=lambda: collections.defaultdict(set))
    years: dict[str, list[str]] = field(default_factory=lambda: collections.defaultdict(list))


def read_figures(rows: Any) -> Filings:
    """Figures repeat on every project row; two different sets for one company and year is ambiguous."""
    out = Filings()
    ambiguous = set()
    for r in rows:
        k = (norm(r["company"]), r["fiscal_year"])
        out.spellings[k[0]].add(r["spelling"])
        v = tuple(num(r[col]) for _, col in FIELDS)
        if k in out.csra:
            if out.csra[k][:3] != v[:3]:
                ambiguous.add(k)
            elif (v[3] or 0) > (out.csra[k][3] or 0):  # filed under two RoCs: keep the larger local spend
                out.csra[k] = v
        out.csra.setdefault(k, v)
    for k in ambiguous:
        out.csra.pop(k)
    for comp, fy in out.csra:
        out.years[comp].append(fy)
    return out


def match_funders(funders: dict[int, list[str]], company_years: dict[str, list[str]]):
    """funder_id -> companies by exact spelling: own name first, then aliases and pool names."""
    picked, skipped = {}, []
    for fid, names in funders.items():
        own = norm(names[0])
        hits = [own] if own in company_years else sorted({norm(n) for n in names[1:]} & company_years.keys())
        if not hits:
            continue
        if hits != [own] and ARM.search(own) and not any(ARM.search(h) for h in hits):
            skipped.append(("foundation matched only to its parent company", fid, hits))
        else:
            picked[fid] = hits
    return picked, skipped


def fuzzy(funders: dict[int, list[str]], companies: list[str], weight: Any) -> dict[str, tuple[int, float]]:
    """company -> (funder_id, score) by the shared matcher, for companies no exact spelling joined."""
    index: dict[str, set[int]] = collections.defaultdict(set)
    for fid, names in funders.items():
        for n in names:
            for w in name_words(n):
                index[w].add(fid)
    out = {}
    for comp in companies:
        rare = sorted(set(name_words(comp)), key=weight, reverse=True)[:2]
        cands = set().union(*(index[w] for w in rare if 0 < len(index.get(w, ())) <= CROWDED))
        ranked = sorted(({"id": fid, "score": max(name_score(comp, n, weight) for n in funders[fid])}
                         for fid in cands), key=lambda c: -c["score"])
        m = pick(ranked)
        if m.resolved:
            out[comp] = (m.entity_id, m.score)
    return out


def settle(exact: dict[int, list[str]], near: dict[str, tuple[int, float]], company_years: dict[str, list[str]],
           skipped: list) -> dict[int, list[str]]:
    """A funder's companies may not file the same year, and a company belongs to one funder."""
    picked = {fid: list(cs) for fid, cs in exact.items()}
    for comp, (fid, _) in near.items():
        if fid not in exact:
            picked.setdefault(fid, []).append(comp)
    claims = collections.Counter(c for cs in picked.values() for c in cs)
    match = {}
    for fid, cs in picked.items():
        years = [fy for c in cs for fy in company_years[c]]
        if len(years) != len(set(years)):
            skipped.append(("matched several companies in the same year", fid, cs))
        elif any(claims[c] > 1 for c in cs):
            skipped.append(("company matched by several funders", fid, cs))
        else:
            match[fid] = sorted(cs)
    return match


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
    """The funder_csr_years rows to upsert, the figures held back for a person, and counts by outcome."""
    rows, held, stats = [], [], collections.Counter()
    for fid, companies in sorted(match.items()):
        for comp, fy in sorted((c, y) for c in companies for y in company_years[c]):
            mca = {f: v for (f, _), v in zip(FIELDS, csra[(comp, fy)], strict=True)}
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
                        changed.append(f"{f} {s / 1e7:g} cr")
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


def mode(s: str | None) -> str | None:
    s = re.sub(r"\s+", " ", (s or "").lower()).replace("/ ", "/").strip()
    if not s:
        return None
    if s.startswith("directly"):
        return "direct"
    if "set up by company itself" in s:
        return "own_trust_or_section8"
    if s.startswith("other implementing") or "central or state government" in s:
        return "implementing_agency"
    return "not_stated"


async def place(conn: Any, state: str | None, district: str | None, cache: dict) -> tuple[int | None, int | None]:
    """The state, and the district when it resolves cleanly; never creates a district."""
    key = ((state or "").strip().lower(), (district or "").strip().lower())
    if key not in cache:
        state_id = district_id = None
        if key[0] and key[0] not in NO_STATE:
            state_id, _ = await resolve_location(conn, state)
            if state_id and key[1] and key[1] not in NO_DISTRICT:
                found, note = await resolve_location(conn, state, district)
                district_id = found if found and found != state_id and note is None else None
        cache[key] = (state_id, district_id)
    return cache[key]


def merge(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filed lines sharing funder_activity's key become one: amounts summed, the larger line's mode kept."""
    out: dict[tuple, dict[str, Any]] = {}
    for ln in lines:
        k = tuple(ln[c] for c in KEY)
        if k not in out:
            out[k] = {**ln, "keys": [ln["external_ref"]], "top": ln["amount"]}
            continue
        kept = out[k]
        if ln["amount"] > kept["top"]:
            kept["mode"], kept["top"] = ln["mode"], ln["amount"]
        kept["amount"] += ln["amount"]
        kept["outlay"] = None if kept["outlay"] is None or ln["outlay"] is None else kept["outlay"] + ln["outlay"]
        kept["keys"].append(ln["external_ref"])
    for ln in out.values():
        n = len(ln["keys"])
        ln["external_ref"] = min(ln["keys"])  # the same ref whatever order the sheet lists them in
        ln["notes"] = f"{n} filed lines with the same project and place, summed." if n > 1 else None
        del ln["keys"], ln["top"]
    return list(out.values())


async def spend_lines(conn: Any, match: dict[int, list[str]], f: Filings, why: collections.Counter) -> list[dict]:
    """Each matched funder's filed project lines, as funder_activity spend rows before merging."""
    owner = {s: (fid, comp) for fid, cs in match.items() for comp in cs for s in f.spellings[comp]}
    if not owner:
        return []
    clauses = {r["slug"]: r["id"] for r in await (await conn.execute(CLAUSES)).fetchall()}
    cache: dict = {}
    lines = []
    for r in await (await conn.execute(LINES, (list(owner),))).fetchall():
        fid, comp = owner[r["company"]]
        if (comp, r["fiscal_year"]) not in f.csra:
            why["the company's figures that year are ambiguous"] += 1
            continue
        sector = (r["development_sector"] or "").strip().lower()
        if sector and sector not in CLAUSE_OF:
            why[f"sector not mapped: {sector}"] += 1
        state_id, district_id = await place(conn, r["state"], r["district"], cache)
        lines.append({"funder_id": fid, "fiscal_year": r["fiscal_year"], "sector_id": clauses.get(CLAUSE_OF.get(sector)),
                      "state_id": state_id, "district_id": district_id, "project_name": r["project"],
                      "mode": mode(r["mode"]), "amount": r["amount_spent"],
                      "outlay": r["outlay"] if r["outlay"] is None or r["outlay"] >= 0 else None,
                      "external_ref": f"mca:{r['line_key']}"})
    return lines


async def matched(conn: Any, names: list[str] | None = None) -> tuple[dict[int, list[str]], list, dict, Filings]:
    """Funders to the companies that filed as them: exact spellings first, then the shared matcher."""
    f = read_figures(await (await conn.execute(FIGURES, {"names": names})).fetchall())
    funders = {r["id"]: r["names"] for r in await (await conn.execute(FUNDER_NAMES)).fetchall()}
    exact, skipped = match_funders(funders, f.years)
    taken = {c for cs in exact.values() for c in cs}
    held = {fid for _, fid, _ in skipped}  # a foundation held back from its parent may not reach it by score either
    rest = {fid: ns for fid, ns in funders.items() if fid not in exact and fid not in held}
    near = fuzzy(rest, [c for c in f.years if c not in taken], await word_weights(conn))
    return settle(exact, near, f.years, skipped), skipped, near, f


async def write(conn: Any, match: dict[int, list[str]], f: Filings, scope: list[int] | None, *, apply: bool,
                today: str) -> dict[str, Any]:
    """Figures into funder_csr_years and project lines into funder_activity, inside the caller's transaction.
    `scope` is whose old MCA lines may be deleted: None is every funder."""
    ids = list(match)
    have = {(r["funder_id"], r["fiscal_year"]): r for r in await (await conn.execute(HAVE, (ids,))).fetchall()}
    rows, held, stats = plan(match, f.csra, f.years, have, today)
    why: collections.Counter = collections.Counter()
    # A dry run writes too, and rolls back, so its counts are the apply's.
    async with conn.transaction(force_rollback=not apply), conn.cursor() as cur:
        lines = merge(await spend_lines(conn, match, f, why))
        arriving = {c: [ln[c] for ln in lines] for c in (*KEY, "external_ref")}
        await cur.executemany(UPSERT, rows)
        await cur.execute(REKEY, arriving)
        await cur.execute(DISPLACED, arriving)
        replaced = collections.Counter(r["source_key"] for r in await cur.fetchall())
        await cur.execute(STALE, {"scope": scope, "refs": arriving["external_ref"]})
        stale = cur.rowcount
        await cur.executemany(SPEND_UPSERT, lines)
    other = sum(n for k, n in replaced.items() if k != SOURCE_KEY)
    return {"figure rows": len(rows), "figures held": len(held), **dict(sorted(stats.items())),
            "spend lines": len(lines), "other sources' lines the filing replaced": other,
            "old spend lines deleted": stale,
            **{f"left out: {k}": v for k, v in sorted(why.items()) if v}, "held": held}


async def run(pool: Any, *, funder: int | None = None, apply: bool, today: str) -> dict[str, Any]:
    async with pool.connection() as conn:
        match, skipped, near, f = await matched(conn)
        everyone = len(match)
        if funder is not None:
            match = {k: v for k, v in match.items() if k == funder}
        async with conn.transaction():
            promotion = await undo.start(conn, None, "csr-funder-data mca", None) if apply else None
            report = await write(conn, match, f, None if funder is None else [funder], apply=apply, today=today)
            if promotion:
                await undo.finish(conn, promotion)
    fuzzy_links = sorted((fid, comp, score) for comp, (fid, score) in near.items() if comp in match.get(fid, ()))
    return {"funders matched": everyone, "of them by name score": len({fid for fid, _, _ in fuzzy_links}),
            "matches skipped": len(skipped), **report, "skipped": skipped, "fuzzy": fuzzy_links}


async def nearby(conn: Any, names: list[str]) -> set[str]:
    out: set[str] = set()
    for n in names:
        out.update(r["c"] for r in await (await conn.execute(NEAR, (n,))).fetchall())
    return out


async def link(conn: Any, funder_id: int) -> dict[str, Any] | None:
    """A funder just saved: its MCA filings, if a company filed as it. Runs inside the save's transaction."""
    row = await (await conn.execute(FUNDER_NAMES + " WHERE f.id = %s", (funder_id,))).fetchone()
    found = await nearby(conn, row["names"] if row else [])
    if not found:
        return None
    match, _, _, f = await matched(conn, sorted(found))
    if funder_id not in match:
        return None
    # Every spelling the matched companies filed under, or the checks and STALE would see only part of them.
    mine = set(match[funder_id])
    found |= {c for c in await nearby(conn, sorted(s for c in mine for s in f.spellings[c])) if norm(c) in mine}
    match, _, _, f = await matched(conn, sorted(found))
    if funder_id not in match:
        return None
    today = datetime.now(UTC).date().isoformat()
    return await write(conn, {funder_id: match[funder_id]}, f, [funder_id], apply=True, today=today)
