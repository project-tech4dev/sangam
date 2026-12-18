"""The two sides of a funder match, read in fixed queries. rules.py judges them; nothing here decides."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from psycopg_pool import AsyncConnectionPool

from app.db.pool import set_caller
from app.matching.rules import (
    FunderProfile,
    Identifier,
    Location,
    OrgProfile,
    PartnerLine,
    Places,
    Program,
    Themes,
)

# Darpan's `sector` tags are left in place but never compared: the theme taxonomy replaced them.
THEME_KINDS = ("domain", "theme", "sub_theme", "csr_sector")
# The eligibility document's sections a person must review; the statutory ones are the credential checks.
BAR_SECTIONS = ("## Its own bar", "## Disqualifiers")


async def _rows(conn: Any, sql: str, params: Any = None) -> list[dict]:
    return await (await conn.execute(sql, params)).fetchall()


async def _read_only(conn: Any, timeout_ms: int) -> None:
    # Same guards as the SQL tools: the pool is shared with the checkpointer, which writes.
    await conn.execute("SET TRANSACTION READ ONLY")
    await conn.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")


class Taxonomy:
    """The theme tree and each tag's Schedule VII clauses, so a tag brings its ancestors."""

    def __init__(self, tags: list[dict], clause_links: list[dict]):
        self.by_id = {t["id"]: t for t in tags}
        self.clauses: dict[int, set[str]] = defaultdict(set)
        for link in clause_links:
            self.clauses[link["tag_id"]].add(link["clause"])
        # Only sub-themes are linked; a theme reaches every clause its sub-themes do.
        for t in tags:
            if t["kind"] == "sub_theme" and t["parent_id"] is not None:
                self.clauses[t["parent_id"]] |= self.clauses[t["id"]]

    def themes(self, tag_ids: Any) -> Themes:
        themes, sub_themes, clauses, domains = set(), set(), set(), set()
        for tid in tag_ids:
            # Clauses from the tag itself only: a sub-theme must not inherit its siblings' through the theme.
            clauses |= self.clauses[tid]
            seen: set[int] = set()
            while (t := self.by_id.get(tid)) is not None and tid not in seen:
                seen.add(tid)
                {"sub_theme": sub_themes, "theme": themes, "csr_sector": clauses, "domain": domains}[t["kind"]].add(t["slug"])
                tid = t["parent_id"]
        return Themes(frozenset(themes), frozenset(clauses), frozenset(domains), frozenset(sub_themes))

    def labels(self) -> dict[str, str]:
        return {t["slug"]: t["label"] for t in self.by_id.values()}


async def _taxonomy(conn: Any) -> Taxonomy:
    tags = await _rows(conn, "SELECT id, slug, label, kind, parent_id FROM tags WHERE kind = ANY(%s)",
                       (list(THEME_KINDS),))
    links = await _rows(conn, """
        SELECT l.tag_id, c.slug AS clause FROM tag_links l
        JOIN tags c ON c.id = l.linked_tag_id AND c.kind = 'csr_sector'""")
    return Taxonomy(tags, links)


def _split(rows: list[dict], tax: Taxonomy) -> tuple[Themes, set[str], dict[str, str]]:
    """A side's tag rows as its themes, its population slugs and the population labels."""
    population = {r["slug"]: r["label"] for r in rows if r["kind"] == "population"}
    return tax.themes(r["tag_id"] for r in rows if r["kind"] in THEME_KINDS), set(population), population


async def load(
    pool: AsyncConnectionPool, org_id: int, funder_ids: list[int] | None, *, timeout_ms: int = 5_000,
    caller: tuple[str, str] | None = None,
) -> tuple[OrgProfile | None, list[FunderProfile], Places]:
    """The organisation, the funders (all when funder_ids is None) and the locations table.
    With caller, read under RLS as them: hidden funders and internal lines stay out, so scores can differ."""
    async with pool.connection() as conn, conn.transaction():
        await _read_only(conn, timeout_ms)
        if caller is not None:
            await set_caller(conn, *caller)
        tax = await _taxonomy(conn)
        org = await _org(conn, org_id, tax)
        if org is not None and caller is not None:
            who = (await _rows(conn, "SELECT app.is_staff() AS staff, %s IN (SELECT app.my_org_ids()) AS member",
                               (org_id,)))[0]
            org.restricted = not (who["staff"] or who["member"])
        funders = await _funders(conn, funder_ids, tax)
        places = Places([Location(**r) for r in await _rows(conn, "SELECT id, kind, name, parent_id FROM locations")])
    return org, funders, places


@dataclass
class SavedRun:
    run_at: Any
    org_name: str
    rows: list[dict]  # one per funder: funder_id, funder_name, funder_type, score, card, detail
    totals: dict | None = None  # the whole run's tier counts, since it keeps only the fits; None before it did


async def saved_run(pool: AsyncConnectionPool, caller: tuple[str, str], org_id: int, rubric_version: str,
                    funder_ids: list[int] | None, *, timeout_ms: int = 5_000) -> SavedRun | None:
    """The org's latest run under this rubric, read as the caller so RLS decides; None when there is none to read
    or it was saved before rows noted `recorded`."""
    async with pool.connection() as conn, conn.transaction():
        await _read_only(conn, timeout_ms)
        await set_caller(conn, *caller)
        # One detail row tells whether the run predates `recorded`: a run's rows are written together.
        run = await (await conn.execute(
            """SELECT m.run_id, m.run_at, o.name, d.detail ? 'recorded' AS recorded, m.card->'run' AS totals
               FROM funder_matches m JOIN orgs o ON o.id = m.org_id JOIN funder_match_details d ON d.match_id = m.id
               WHERE m.org_id = %s AND m.rubric_version = %s ORDER BY m.run_at DESC LIMIT 1""",
            (org_id, rubric_version))).fetchone()
        if run is None or not run["recorded"]:
            return None
        # Joined to funders as the caller, so a funder hidden since the run drops out for anyone but staff.
        # An unscored row is listed by name only, so only its `recorded` flag is sent: most of a run's bytes.
        rows = await _rows(conn, f"""
            SELECT m.funder_id, f.name AS funder_name, f.funder_type, m.score,
                   CASE WHEN m.score IS NOT NULL THEN m.card END AS card,
                   CASE WHEN m.score IS NOT NULL THEN d.detail
                        ELSE jsonb_strip_nulls(jsonb_build_object('recorded', d.detail->'recorded')) END AS detail
            FROM funder_matches m JOIN funders f ON f.id = m.funder_id
            JOIN funder_match_details d ON d.match_id = m.id
            WHERE m.run_id = %(run)s AND {WHERE.format(col='m.funder_id')}""",
                           {"run": run["run_id"], "ids": funder_ids})
    return SavedRun(run["run_at"], run["name"], rows, run["totals"])


DESCRIBED = "the organisation as described"


@dataclass
class Described:
    org: OrgProfile
    funders: list[FunderProfile]
    places: Places
    unknown: list[str]  # ids that do not exist or are the wrong kind; the tool refuses on any
    read_as: str  # what the ids were read as, so a wrong lookup shows in the reply


def _place_words(places: Places, loc_id: int) -> str:
    loc = places.by_id[loc_id]
    parent = places.by_id.get(loc.parent_id) if loc.parent_id else None
    return f"{loc.name} ({loc.kind}, {parent.name})" if parent else f"{loc.name} ({loc.kind})"


async def load_described(
    pool: AsyncConnectionPool, caller: tuple[str, str], funder_ids: list[int] | None, place_ids: list[int],
    theme_ids: list[int], population_ids: list[int], *, timeout_ms: int = 5_000,
) -> Described:
    """An organisation from places and tags given in chat, and the funders the caller may see."""
    async with pool.connection() as conn, conn.transaction():
        await _read_only(conn, timeout_ms)
        # No org to check a steward against, so funders are read as the caller under RLS, never as the owner.
        await set_caller(conn, *caller)
        tax = await _taxonomy(conn)
        places = Places([Location(**r) for r in await _rows(conn, "SELECT id, kind, name, parent_id FROM locations")])
        tags = {r["id"]: r for r in await _rows(conn, "SELECT id, slug, label, kind FROM tags WHERE id = ANY(%s)",
                                                 (theme_ids + population_ids,))}
        unknown = [f"place {i}" for i in place_ids if i not in places.by_id]
        unknown += [f"theme {i}" for i in theme_ids if tags.get(i, {}).get("kind") not in THEME_KINDS]
        unknown += [f"population {i}" for i in population_ids if tags.get(i, {}).get("kind") != "population"]
        funders = [] if unknown else await _funders(conn, funder_ids, tax)
    themes = tax.themes(theme_ids)
    population = {tags[i]["slug"]: tags[i]["label"] for i in population_ids if i in tags}
    org = OrgProfile(id=0, name=DESCRIBED, location_ids=set(place_ids), themes=themes, population=set(population),
                     labels=tax.labels() | population, programs=[Program(0, "its work as described", themes)],
                     described=True)
    read_as = " · ".join(part for part in (
        ", ".join(_place_words(places, i) for i in place_ids if i in places.by_id),
        ", ".join(tags[i]["label"] for i in theme_ids if i in tags),
        ", ".join(f"serves {label}" for label in population.values()),
    ) if part)
    return Described(org, funders, places, unknown, read_as)


async def taxonomy(pool: AsyncConnectionPool, *, timeout_ms: int = 5_000) -> Taxonomy:
    async with pool.connection() as conn, conn.transaction():
        await _read_only(conn, timeout_ms)
        return await _taxonomy(conn)


async def scan_reference(pool: AsyncConnectionPool, *,
                         timeout_ms: int = 5_000) -> tuple[Taxonomy, Places, dict[str, int]]:
    """What an organisation's quick scan resolves its findings against: themes, places and population tags."""
    async with pool.connection() as conn, conn.transaction():
        await _read_only(conn, timeout_ms)
        tax = await _taxonomy(conn)
        places = Places([Location(**r) for r in await _rows(conn, "SELECT id, kind, name, parent_id FROM locations")])
        pops = {r["slug"]: r["id"] for r in await _rows(conn, "SELECT id, slug FROM tags WHERE kind = 'population'")}
    return tax, places, pops


async def _org(conn: Any, org_id: int, tax: Taxonomy) -> OrgProfile | None:
    head = await _rows(conn, "SELECT id, name FROM orgs WHERE id = %s", (org_id,))
    if not head:
        return None
    org = OrgProfile(id=head[0]["id"], name=head[0]["name"])
    org.location_ids = {
        r["location_id"] for r in await _rows(conn, "SELECT location_id FROM org_locations WHERE org_id = %s", (org_id,))
    }
    org.themes, org.population, pop_labels = _split(await _rows(conn, """
        SELECT t.id AS tag_id, t.slug, t.label, t.kind
        FROM org_tags ot JOIN tags t ON t.id = ot.tag_id WHERE ot.org_id = %s""", (org_id,)), tax)

    programs: dict[int, dict] = {}
    tags: dict[int, list[dict]] = defaultdict(list)
    for r in await _rows(conn, """
        SELECT p.id, p.name, t.id AS tag_id, t.slug, t.label, t.kind
        FROM programs p
        LEFT JOIN program_tags pt ON pt.program_id = p.id
        LEFT JOIN tags t ON t.id = pt.tag_id
        WHERE p.org_id = %s
        ORDER BY p.id""", (org_id,)):
        programs.setdefault(r["id"], r)
        if r["slug"]:
            tags[r["id"]].append(r)
    for pid, r in programs.items():
        themes, population, labels = _split(tags[pid], tax)
        org.programs.append(Program(pid, r["name"], themes))
        org.themes |= themes
        org.population |= population
        pop_labels |= labels
    org.labels = tax.labels() | pop_labels

    for r in await _rows(conn, """
        SELECT id_type, status, id_value, is_current, valid_until, evidence, source_type
        FROM org_identifiers WHERE org_id = %s ORDER BY id""", (org_id,)):
        org.identifiers.setdefault(r.pop("id_type"), []).append(Identifier(**r))
    org.financials = [
        (r["fiscal_year"], r["is_audited"]) for r in await _rows(conn, """
            SELECT fiscal_year, is_audited FROM org_financials
            WHERE org_id = %s ORDER BY fiscal_year DESC""", (org_id,))
    ]
    org.total_income = next((r["total_income"] for r in await _rows(conn, """
        SELECT total_income FROM org_financials
        WHERE org_id = %s AND total_income IS NOT NULL ORDER BY fiscal_year DESC LIMIT 1""", (org_id,))), None)
    org.doc_types = [
        r["doc_type"] for r in await _rows(conn, "SELECT doc_type FROM documents WHERE org_id = %s", (org_id,))
        if r["doc_type"]
    ]
    # A grant to the organisation is a funder's partner line.
    org.partner_lines = [
        PartnerLine(**r) for r in await _rows(conn, """
            SELECT id, funder_id, relationship_status FROM funder_activity
            WHERE partner_org_id = %s AND (recipient_country IS NULL OR recipient_country = 'IN') ORDER BY id""", (org_id,))
    ]
    return org


# Money given in India: a grant (a type not given may be a loan), not a worldwide total, not a line that repeats a
# filed grant (0073; NULL on older lines, which are India's). Written IS NULL OR: Postgres misestimates coalesce().
INDIA_GRANTS = """(flow_type IS NULL OR flow_type = 'grant')
          AND (amount_basis IS NULL OR amount_basis IN ('india_only', 'india_share'))
          AND (recipient_country IS NULL OR recipient_country = 'IN') AND duplicate_of IS NULL"""
# Filed sources in rank order; MCA alone is complete, so research lines in a year it filed are not counted.
FILED_SOURCES = ("iati_d_portal", "mca_csr", "irs990pf")
COMPLETE_SOURCES = ("mca_csr",)
_FILED = ", ".join(f"'{s}'" for s in FILED_SOURCES)
_COMPLETE = ", ".join(f"'{s}'" for s in COMPLETE_SOURCES)


def counted_line(a: str) -> str:
    """A line counts toward tags when it was filed, or its funder filed no complete record that year."""
    return f"""({a}.source_key IN ({_FILED}) OR NOT EXISTS (
          SELECT 1 FROM funder_activity c WHERE c.funder_id = {a}.funder_id AND c.fiscal_year = {a}.fiscal_year
             AND c.kind = 'spend' AND c.source_key IN ({_COMPLETE})))"""


# One source per funder and year, the best present: a filing in FILED_SOURCES order, else what research found.
RANK = ("CASE {}source_key " + " ".join(f"WHEN '{s}' THEN {i}" for i, s in enumerate(FILED_SOURCES))
        + f" ELSE {len(FILED_SOURCES)} END")
# A research tag the filings contradict: kept for the profile, never read by Match.
NOT_STATED = """NOT EXISTS (SELECT 1 FROM funder_tags s WHERE s.funder_id = a.funder_id AND s.tag_id = {tag}
             AND s.role = 'stated')"""


# Every funder when ids is NULL: one plan for both, so a shortlist costs the same queries as one pair.
WHERE = "(%(ids)s::bigint[] IS NULL OR {col} = ANY(%(ids)s))"
# The years a funder filed a complete record, found once rather than once a line as counted_line does: that timed
# out on production. Joined as `m` onto lines `a`.
_COMPLETE_YEARS = f"""complete AS (
          SELECT DISTINCT funder_id, fiscal_year FROM funder_activity
          WHERE kind = 'spend' AND source_key IN ({_COMPLETE}) AND {WHERE.format(col='funder_id')})"""
_JOIN_COMPLETE = "LEFT JOIN complete m ON m.funder_id = a.funder_id AND m.fiscal_year = a.fiscal_year"
_COUNTED = f"(a.source_key IN ({_FILED}) OR m.funder_id IS NULL)"
_IN_INDIA = ("(a.recipient_country IS NULL OR a.recipient_country = 'IN') "
             "AND (a.flow_type IS NULL OR a.flow_type = 'grant')")

# Its own tags, and what each activity line was classified under: a line says what it funds.
TAGS = f"""
        WITH {_COMPLETE_YEARS},
        line_tags AS (
            SELECT DISTINCT a.funder_id, c.tag_id FROM funder_activity a {_JOIN_COMPLETE}
            CROSS JOIN LATERAL (VALUES (a.domain_tag_id), (a.theme_tag_id), (a.csr_sector_id)) AS c(tag_id)
            WHERE c.tag_id IS NOT NULL AND {_IN_INDIA} AND {_COUNTED} AND {WHERE.format(col='a.funder_id')})
        SELECT ft.funder_id, t.id AS tag_id, t.slug, t.label, t.kind
        FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id
        WHERE ft.role <> 'stated' AND {WHERE.format(col='ft.funder_id')}
        UNION
        SELECT a.funder_id, t.id, t.slug, t.label, t.kind
        FROM line_tags a JOIN tags t ON t.id = a.tag_id
        WHERE {NOT_STATED.format(tag='a.tag_id')}"""

# Breadth counts the sub-themes Match reads: the funder's tags and every line's theme.
BREADTH = f"""
        WITH {_COMPLETE_YEARS}
        SELECT funder_id, count(DISTINCT tag_id) AS n FROM (
            SELECT ft.funder_id, ft.tag_id FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id
            WHERE t.kind = 'sub_theme' AND ft.role <> 'stated' AND {WHERE.format(col='ft.funder_id')}
            UNION
            SELECT a.funder_id, a.theme_tag_id FROM funder_activity a {_JOIN_COMPLETE}
            JOIN tags t ON t.id = a.theme_tag_id
            WHERE t.kind = 'sub_theme' AND {_IN_INDIA} AND {_COUNTED}
              AND {NOT_STATED.format(tag='t.id')} AND {WHERE.format(col='a.funder_id')}
        ) x GROUP BY funder_id"""

# Each India grant from the best source of its funder and year, ranked once per year rather than once a line.
# Only India grants rank, so a year of IATI loans leaves the next source standing.
SPEND = f"""
        WITH best AS (
            SELECT funder_id, fiscal_year, min({RANK.format('')}) AS r FROM funder_activity
            WHERE kind = 'spend' AND amount IS NOT NULL AND {INDIA_GRANTS}
              AND {WHERE.format(col='funder_id')}
            GROUP BY funder_id, fiscal_year)
        SELECT a.funder_id, a.amount, a.theme_tag_id, a.csr_sector_id, a.location_id, a.state_location_id
        FROM funder_activity a JOIN best b ON b.funder_id = a.funder_id AND b.fiscal_year = a.fiscal_year
        WHERE a.kind = 'spend' AND a.amount > 0 AND {INDIA_GRANTS} AND {RANK.format('a.')} <= b.r
          AND {WHERE.format(col='a.funder_id')}"""


async def _funders(conn: Any, funder_ids: list[int] | None, tax: Taxonomy) -> list[FunderProfile]:
    params = {"ids": funder_ids}
    funders = {
        r["id"]: FunderProfile(**r)
        for r in await _rows(conn, f"""
            SELECT id, name, funder_type, india_csr, grant_size_min, grant_size_max,
                   money_origin FROM funders
            WHERE {WHERE.format(col='id')} ORDER BY id""", params)
    }
    for r in await _rows(conn, f"""
        SELECT funder_id, location_id, role FROM funder_locations WHERE {WHERE.format(col='funder_id')}
        UNION ALL
        SELECT funder_id, place, 'footprint'
        FROM funder_activity, LATERAL (VALUES (location_id), (state_location_id)) AS p(place)
        WHERE kind = 'footprint' AND place IS NOT NULL AND {WHERE.format(col='funder_id')}""", params):
        f = funders.get(r["funder_id"])
        if f is None:
            continue
        # Where it is registered is not where it gives.
        (f.registered_ids if r["role"] == "registered" else f.location_ids).add(r["location_id"])
        if r["role"] == "priority":
            f.priority_ids.add(r["location_id"])

    tag_rows: dict[int, list[dict]] = defaultdict(list)
    for r in await _rows(conn, TAGS, params):
        tag_rows[r["funder_id"]].append(r)
    labels = tax.labels()
    for fid, rows in tag_rows.items():
        if fid in funders:
            f = funders[fid]
            f.themes, f.population, pop_labels = _split(rows, tax)
            f.labels = labels | pop_labels

    for r in await _rows(conn, BREADTH, params):
        if r["funder_id"] in funders:
            funders[r["funder_id"]].sub_theme_count = r["n"]

    # Where each spend line went, and what it funds: a theme tag, else a clause; a domain-only line is not tagged.
    for r in await _rows(conn, SPEND, params):
        f = funders.get(r["funder_id"])
        if f is None:
            continue
        if r["location_id"] is not None or r["state_location_id"] is not None:
            f.spend_places.append((r["amount"], r["location_id"], r["state_location_id"]))
        theme_id = r["theme_tag_id"] if tax.by_id.get(r["theme_tag_id"], {}).get("kind") in ("theme", "sub_theme") else None
        clause_id = r["csr_sector_id"] if r["csr_sector_id"] in tax.by_id else None
        if theme_id is None and clause_id is None:
            continue
        # A themed line still counts at the clause it was filed under.
        f.spend_lines.append((r["amount"], tax.themes([t for t in (theme_id, clause_id) if t is not None])))
        f.tagged_spend += r["amount"]

    for r in await _rows(conn, f"""
        SELECT DISTINCT funder_id FROM funder_activity
        WHERE kind = 'spend' AND amount > 0 AND source_key IN ('mca_csr', 'iati_d_portal') AND {INDIA_GRANTS}
          AND {WHERE.format(col='funder_id')}""", params):
        if r["funder_id"] in funders:
            funders[r["funder_id"]].filed = True

    for r in await _rows(conn, f"""
        SELECT id, funder_id, fiscal_year FROM funder_activity
        WHERE kind IN ('spend', 'programme') AND amount IS NOT NULL AND fiscal_year IS NOT NULL
          AND {INDIA_GRANTS} AND {WHERE.format(col='funder_id')} ORDER BY id""", params):
        if r["funder_id"] in funders:
            funders[r["funder_id"]].spend.append((r["id"], r["fiscal_year"]))

    for r in await _rows(conn, f"""
        SELECT id, funder_id, content_md FROM documents
        WHERE doc_type = 'funder_eligibility' AND {WHERE.format(col='funder_id')} ORDER BY id""", params):
        if r["funder_id"] in funders:
            funders[r["funder_id"]].bars += [(r["id"], text) for text in _bars(r["content_md"] or "")]
    return list(funders.values())


def _bars(content_md: str) -> list[str]:
    """The criteria under the bar headings, one per paragraph, as EligibilityGuidelineRecord writes them."""
    bars, keep = [], False
    for para in (p.strip() for p in content_md.split("\n\n")):
        if para.startswith("## "):
            keep = para in BAR_SECTIONS
        elif para and keep:
            bars.append(para)
    return bars


async def may_scan(pool: AsyncConnectionPool, user_id: Any) -> bool:
    """Staff, or an admin or steward of any organisation: a scan with no org is held to the same people."""
    if user_id is None:
        return False
    async with pool.connection() as conn:
        row = await (await conn.execute(
            """SELECT EXISTS (SELECT 1 FROM users WHERE id = %(u)s AND is_staff)
                   OR EXISTS (SELECT 1 FROM org_members WHERE user_id = %(u)s
                              AND role IN ('admin', 'steward')) AS ok""",
            {"u": user_id},
        )).fetchone()
    return bool(row["ok"])


async def may_run(pool: AsyncConnectionPool, user_id: Any, org_id: int) -> bool:
    """Staff, or an admin or steward of the org: the same people 0042 lets save a run."""
    if user_id is None:
        return False
    async with pool.connection() as conn:
        row = await (await conn.execute(
            """SELECT EXISTS (SELECT 1 FROM users WHERE id = %(u)s AND is_staff)
                   OR EXISTS (SELECT 1 FROM org_members WHERE user_id = %(u)s AND org_id = %(o)s
                              AND role IN ('admin', 'steward')) AS ok""",
            {"u": user_id, "o": org_id},
        )).fetchone()
    return bool(row["ok"])
