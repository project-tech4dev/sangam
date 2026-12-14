"""Schedule VII clause tags from the MCA sectors on a funder's pool rows, for a funder with no other theme.
A clause, not a sub-theme: "education" alone spans fourteen sub-themes."""

from __future__ import annotations

import collections
import csv
import logging
from typing import Any

from app.ingest.catalog import undo
from app.ingest.catalog.writer import FILED_SECTOR_TAGGER
from app.matching.rules import CATCH_ALL_DOMAIN
from app.repositories.matching import INDIA_GRANTS

log = logging.getLogger(__name__)

TAGGER = FILED_SECTOR_TAGGER

# Every sector name seen in the pool. None: not a theme ("nec/not mentioned", "other") or a fund, not a cause.
CLAUSE_OF: dict[str, str | None] = {
    **dict.fromkeys(("health care", "poverty, eradicating hunger, malnutrition", "safe drinking water", "sanitation",
                     "hunger_poverty_health"), "csr-hunger-poverty-health"),
    **dict.fromkeys(("education", "livelihood enhancement projects", "vocational skills", "special education",
                     "education_livelihood"), "csr-education-and-livelihoods"),
    **dict.fromkeys(("gender equality", "women empowerment", "senior citizens welfare", "socio-economic equalities", "socio-economic inequalities",
                     "setting up orphanage", "setting up homes and hostels for women", "gender_equality"),
                    "csr-gender-equality-and-inequality"),
    **dict.fromkeys(("environmental sustainability", "animal welfare", "conservation of natural resources",
                     "agro forestry", "environment"), "csr-environment-and-animal-welfare"),
    **dict.fromkeys(("art and culture", "heritage_culture"), "csr-national-heritage-art-culture"),
    "armed forces, veterans, war widows/ dependants": "csr-armed-forces-veterans",
    "training to promote sports": "csr-sports",
    **dict.fromkeys(("technology incubators", "research_innovation"), "csr-technology-incubators-and-rnd"),
    **dict.fromkeys(("rural development projects", "rural_development"), "csr-rural-development"),
    **dict.fromkeys(("slum area development", "slum_development"), "csr-slum-area-development"),
    "disaster_management": "csr-disaster-management",
    **dict.fromkeys(("nec/not mentioned", "nec/ not mentioned", "other", "prime minister's national relief fund",
                     "other central government funds", "swachh bharat kosh", "clean ganga fund"), None),
}

# The activity lines Funder Match reads a theme from (repositories/matching.py).
MATCHED_LINE = "(a.recipient_country IS NULL OR a.recipient_country = 'IN') AND (a.flow_type IS NULL OR a.flow_type = 'grant')"
# The catch-all domain is no theme to Match, so it is none here.
THEME_LINE = f"""EXISTS (SELECT 1 FROM tags lt WHERE lt.id IN (a.domain_tag_id, a.theme_tag_id, a.csr_sector_id)
                    AND lt.slug <> '{CATCH_ALL_DOMAIN}') AND {MATCHED_LINE}"""
THEME_TAG = f"t.kind IN ('domain', 'theme', 'sub_theme', 'csr_sector') AND t.slug <> '{CATCH_ALL_DOMAIN}'"
# A theme, sub-theme or clause other than our own replaces the filed clauses; a domain is coarser, so it does not.
THEMED = f"""
SELECT EXISTS (SELECT 1 FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id
                WHERE ft.funder_id = %(f)s AND t.kind IN ('theme', 'sub_theme', 'csr_sector')
                  AND ft.tagged_by IS DISTINCT FROM '{TAGGER}')
    OR EXISTS (SELECT 1 FROM funder_activity a WHERE a.funder_id = %(f)s
                AND coalesce(a.theme_tag_id, a.csr_sector_id) IS NOT NULL AND {MATCHED_LINE}) AS themed
"""
FILED = """
SELECT DISTINCT lower(btrim(s)) AS sector
  FROM funder_pool p, jsonb_array_elements_text(
       CASE WHEN jsonb_typeof(p.signals->'themes') = 'array' THEN p.signals->'themes' ELSE '[]'::jsonb END) s
 WHERE p.funder_id = %(f)s AND s IS NOT NULL
"""
DROP = f"DELETE FROM funder_tags WHERE funder_id = %(f)s AND tagged_by = '{TAGGER}'"
ADD = f"""
INSERT INTO funder_tags (funder_id, tag_id, role, is_inferred, tagged_by, note)
SELECT %(f)s, id, 'primary', true, '{TAGGER}', %(note)s FROM tags
 WHERE slug = %(slug)s AND kind = 'csr_sector' AND status <> 'deprecated'
ON CONFLICT (funder_id, tag_id) DO NOTHING
"""
CANDIDATES = "SELECT DISTINCT funder_id FROM funder_pool WHERE funder_id IS NOT NULL ORDER BY 1"
# Funders Match still cannot place anywhere: no theme and no place it reads.
WITHOUT = f"""
SELECT f.id, f.name, (SELECT string_agg(DISTINCT s, '; ') FROM funder_pool p, jsonb_array_elements_text(
         CASE WHEN jsonb_typeof(p.signals->'themes') = 'array' THEN p.signals->'themes' ELSE '[]'::jsonb END) s
        WHERE p.funder_id = f.id) AS filed_sectors
  FROM funders f
 WHERE NOT EXISTS (SELECT 1 FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id
                    WHERE ft.funder_id = f.id AND {THEME_TAG})
   AND NOT EXISTS (SELECT 1 FROM funder_activity a WHERE a.funder_id = f.id AND {THEME_LINE})
   AND NOT EXISTS (SELECT 1 FROM funder_locations l WHERE l.funder_id = f.id AND l.role IS DISTINCT FROM 'registered')
   AND NOT EXISTS (SELECT 1 FROM funder_activity a WHERE a.funder_id = f.id AND a.kind = 'footprint'
                    AND coalesce(a.location_id, a.state_location_id) IS NOT NULL)
   AND NOT EXISTS (SELECT 1 FROM funder_activity a WHERE a.funder_id = f.id AND a.kind = 'spend' AND a.amount > 0
                    AND coalesce(a.location_id, a.state_location_id) IS NOT NULL AND {INDIA_GRANTS})
   AND (%(f)s::bigint IS NULL OR f.id = %(f)s)
 ORDER BY f.id
"""


def clause_of(sector: str) -> str | None:
    return CLAUSE_OF.get(sector.strip().lower())


async def sync(conn: Any, funder_id: int) -> int:
    """Adds the filed sectors' clauses to a funder with no theme, or drops them once it has one. Rows added, or minus dropped."""
    p = {"f": funder_id}
    if (await (await conn.execute(THEMED, p)).fetchone())["themed"]:
        return -(await conn.execute(DROP, p)).rowcount
    by_clause: dict[str, list[str]] = collections.defaultdict(list)
    for row in await (await conn.execute(FILED, p)).fetchall():
        if slug := clause_of(row["sector"]):
            by_clause[slug].append(row["sector"])
    added = 0
    for slug, names in sorted(by_clause.items()):
        note = "MCA filed sector: " + "; ".join(sorted(names))
        added += (await conn.execute(ADD, {**p, "slug": slug, "note": note})).rowcount
    return added


BACKFILL = "csr-funder-data sectors"


# Funders a save wrote to or created, which still exist; the backfill's own promotion yields none.
TOUCHED = """
SELECT id FROM funders WHERE id IN (
  SELECT CASE WHEN table_name = 'funders' THEN (new_row->>'id')::bigint ELSE (new_row->>'funder_id')::bigint END
    FROM catalog_writes WHERE promotion_id = %s
     AND NOT EXISTS (SELECT 1 FROM promotions WHERE id = %s AND slug = %s))
"""


async def resync(conn: Any, promotion_id: int) -> None:
    """After an undo: a save's filed-sector delete is not logged, so each funder it touched gets its clauses back."""
    for row in await (await conn.execute(TOUCHED, (promotion_id, promotion_id, BACKFILL))).fetchall():
        await sync(conn, row["id"])


def _write_csv(path: str, rows: list[dict]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(("funder_id", "name", "filed_sectors"))
        w.writerows((r["id"], r["name"], r["filed_sectors"] or "") for r in rows)


class _DryRun(Exception):
    pass


async def run(pool: Any, *, funder: int | None, apply: bool, out: str | None = None) -> dict[str, Any]:
    """The backfill: every funder with a pool row, in one transaction that a dry run rolls back."""
    stats: collections.Counter = collections.Counter()
    try:
        async with pool.connection() as conn, conn.transaction():
            promotion = await undo.start(conn, None, BACKFILL, None)
            ids = [funder] if funder else [r["funder_id"] for r in await (await conn.execute(CANDIDATES)).fetchall()]
            for fid in ids:
                n = await sync(conn, fid)
                stats["funders tagged" if n > 0 else "funders dropped" if n < 0 else "funders unchanged"] += 1
                if n:
                    stats["tags added" if n > 0 else "tags dropped"] += abs(n)
            without = await (await conn.execute(WITHOUT, {"f": funder})).fetchall()
            stats["funders still without a theme or place"] = len(without)
            if out:
                _write_csv(f"{out}/funders_without_theme_or_place.csv", without)
            await undo.finish(conn, promotion)
            if not apply:
                raise _DryRun
    except _DryRun:
        pass
    return dict(stats)
