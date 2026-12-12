"""Funder queries. Legacy-compat computed fields: focus_sectors from funder_tags,
geographies from funder_locations, latest_scores per rubric version."""

from __future__ import annotations

from psycopg_pool import AsyncConnectionPool

from app.repositories.paging import fetch_page

LATEST_SCORES_SQL = """
COALESCE(
  (SELECT jsonb_object_agg(sub.version, sub.total_score)
   FROM (
     SELECT DISTINCT ON (r.version) r.version, fs.total_score
     FROM fit_scores fs JOIN rubrics r ON r.id = fs.rubric_id
     WHERE fs.funder_id = f.id
     ORDER BY r.version, fs.scored_at DESC
   ) sub),
  '{}'::jsonb
) AS latest_scores
"""

LIST_SQL = f"""
SELECT f.id, f.slug, f.name, f.funder_type, f.website, f.profile,
       f.source_name, f.source_url, f.fetched_at,
       COALESCE(t.focus_sectors, '{{}}') AS focus_sectors,
       COALESCE(l.geographies, '{{}}') AS geographies,
       {LATEST_SCORES_SQL},
       COUNT(*) OVER () AS total
FROM funders f
LEFT JOIN LATERAL (
  SELECT array_agg(tg.label ORDER BY ft.role, tg.label) AS focus_sectors
  FROM funder_tags ft JOIN tags tg ON tg.id = ft.tag_id WHERE ft.funder_id = f.id AND ft.role <> 'stated'
) t ON true
LEFT JOIN LATERAL (
  SELECT array_agg(lo.name ORDER BY lo.kind, lo.name) AS geographies
  FROM funder_locations fl JOIN locations lo ON lo.id = fl.location_id
  WHERE fl.funder_id = f.id
) l ON true
WHERE (%(tag)s::text IS NULL OR EXISTS (
        SELECT 1 FROM funder_tags ft2 JOIN tags tg2 ON tg2.id = ft2.tag_id
        WHERE ft2.funder_id = f.id AND (tg2.slug = %(tag)s OR tg2.label ILIKE %(tag)s)))
  AND (%(india_csr)s::boolean IS NULL OR f.india_csr IS NOT DISTINCT FROM %(india_csr)s)
  AND (%(ids)s::bigint[] IS NULL OR f.id = ANY(%(ids)s))
ORDER BY f.name, f.id
"""


async def list_funders(pool: AsyncConnectionPool, *, limit: int, offset: int,
                       tag: str | None = None, india_csr: bool | None = None,
                       ids: list[int] | None = None) -> tuple[list[dict], int]:
    params = {"tag": tag, "india_csr": india_csr, "ids": ids}
    return await fetch_page(pool, LIST_SQL, params, limit=limit, offset=offset)


async def get_funder(pool: AsyncConnectionPool, slug_or_id: str) -> dict | None:
    async with pool.connection() as conn:
        row = await (
            await conn.execute(
                f"""
                SELECT f.*, COALESCE(t.focus_sectors, '{{}}') AS focus_sectors,
                       COALESCE(l.geographies, '{{}}') AS geographies,
                       {LATEST_SCORES_SQL}
                FROM funders f
                LEFT JOIN LATERAL (
                  SELECT array_agg(tg.label ORDER BY ft.role, tg.label) AS focus_sectors
                  FROM funder_tags ft JOIN tags tg ON tg.id = ft.tag_id WHERE ft.funder_id = f.id AND ft.role <> 'stated'
                ) t ON true
                LEFT JOIN LATERAL (
                  SELECT array_agg(lo.name ORDER BY lo.kind, lo.name) AS geographies
                  FROM funder_locations fl JOIN locations lo ON lo.id = fl.location_id
                  WHERE fl.funder_id = f.id
                ) l ON true
                WHERE f.slug = %(v)s OR f.id::text = %(v)s
                """,
                {"v": slug_or_id},
            )
        ).fetchone()
        if row is None:
            return None
        funder_id = row["id"]
        row["tags"] = await (
            await conn.execute(
                "SELECT tg.slug, tg.label, ft.role FROM funder_tags ft "
                "JOIN tags tg ON tg.id = ft.tag_id WHERE ft.funder_id = %s ORDER BY ft.role, tg.label",
                (funder_id,),
            )
        ).fetchall()
        row["locations"] = await (
            await conn.execute(
                "SELECT l.id, l.kind, l.name, fl.role FROM funder_locations fl "
                "JOIN locations l ON l.id = fl.location_id WHERE fl.funder_id = %s",
                (funder_id,),
            )
        ).fetchall()
        row["contacts"] = await (
            await conn.execute(
                "SELECT * FROM contacts WHERE funder_id = %s ORDER BY kind, name", (funder_id,)
            )
        ).fetchall()
    return row


async def funder_scores(pool: AsyncConnectionPool, funder_id: int) -> list[dict]:
    async with pool.connection() as conn:
        return await (
            await conn.execute(
                """
                SELECT fs.id, o.name AS org_name, r.version AS rubric_version,
                       fs.total_score, fs.max_score, fs.scored_by, fs.scored_at, fs.notes
                FROM fit_scores fs
                JOIN orgs o ON o.id = fs.org_id
                JOIN rubrics r ON r.id = fs.rubric_id
                WHERE fs.funder_id = %s
                ORDER BY r.version, fs.scored_at DESC
                """,
                (funder_id,),
            )
        ).fetchall()


def _folded(column: str) -> str:
    """SQL folding a name as staff_sources.search_terms does: words only, no Ltd/Pvt tail, no leading The."""
    words = f"btrim(regexp_replace(lower({column}), '[^[:alnum:]]+', ' ', 'g'))"
    return (f"regexp_replace(regexp_replace({words}, '( (ltd|limited|pvt|private))+$', ''), "
            "'^the ', '')")


async def name_variants(pool: AsyncConnectionPool, *, match: str, limit: int = 5) -> list[dict]:
    """Funders whose whole folded name or alias equals `match` (already folded), with every name they go by."""
    sql = f"""
    SELECT name, aliases FROM funders
    WHERE {_folded("name")} = %(m)s OR EXISTS (SELECT 1 FROM unnest(aliases) a WHERE {_folded("a")} = %(m)s)
    ORDER BY id
    LIMIT %(limit)s
    """
    async with pool.connection() as conn:
        return await (await conn.execute(sql, {"m": match, "limit": limit})).fetchall()
