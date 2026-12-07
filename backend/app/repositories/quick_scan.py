"""What a quick scan reads and keeps: a held funder by name, a recent brief, today's count, and the scan's brief."""

from __future__ import annotations

import json
import logging
from typing import Any

import psycopg
from psycopg_pool import AsyncConnectionPool

from app.ingest.catalog.matcher import resolve_funder, resolve_org
from app.ingest.research.finding_types import SCHEMA_VERSION
from app.ingest.research.findings import EntityResearch
from app.matching.research import PUBLIC_RESEARCH

log = logging.getLogger(__name__)

# A brief this recent stands in for a new search.
REUSE_DAYS = 30


async def held_funder(pool: AsyncConnectionPool, name: str) -> dict[str, Any] | None:
    """The funder Sangam holds under this name, by Scout's matcher; a hidden one is not named to anyone."""
    async with pool.connection() as conn:
        match = await resolve_funder(conn, name)
        if match.method == "none" or match.entity_id is None:
            return None
        row = await (await conn.execute(
            "SELECT id, name FROM funders WHERE id = %s AND registry_status <> 'hidden'", (match.entity_id,))).fetchone()
    return {**row, "method": match.method} if row else None


async def held_org(pool: AsyncConnectionPool, name: str) -> dict[str, Any] | None:
    """The organisation Sangam already holds under this name; a trigram hit is a likely match only."""
    async with pool.connection() as conn:
        match = await resolve_org(conn, name)
        if match.method == "none" or match.entity_id is None:
            return None
        row = await (await conn.execute(
            "SELECT id, name FROM orgs WHERE id = %s AND registry_status <> 'hidden'", (match.entity_id,))).fetchone()
    return {**row, "method": match.method} if row else None


async def recent_brief(pool: AsyncConnectionPool, slugs: list[str], reason: str,
                       kind: str = "funder") -> dict[str, Any] | None:
    """A recent scan of this kind, so a retry does not search again; a researcher's brief is staff-only and never shown."""
    async with pool.connection() as conn:
        return await (await conn.execute(
            """SELECT id, entity_name, canonical_name, findings, researched_on, status
                 FROM entity_research
                WHERE slug = ANY(%s) AND entity_kind = %s AND stopped_reason = %s
                  AND ((status IN ('complete', 'partial') AND researched_on >= current_date - %s)
                       OR researched_on = current_date)
                ORDER BY researched_on DESC, id DESC LIMIT 1""", (slugs, kind, reason, REUSE_DAYS))).fetchone()


async def scans_today(pool: AsyncConnectionPool, reasons: list[str]) -> int:
    """Every search today leaves a row, found or not, so this counts the searches the cap bounds; both scans share it."""
    async with pool.connection() as conn:
        row = await (await conn.execute(
            "SELECT count(*) AS n FROM entity_research WHERE researched_on = current_date AND stopped_reason = ANY(%s)",
            (reasons,))).fetchone()
    return row["n"]


async def save_brief(pool: AsyncConnectionPool, research: EntityResearch, slug: str, user_id: Any) -> int | None:
    """Kept only when the day has no brief for this name, or only a public-research lead: never over a researcher's."""
    stored = [f.model_dump(mode="json") for f in research.findings]
    async with pool.connection() as conn, conn.transaction():
        row = await (await conn.execute(
            """INSERT INTO entity_research (
                   entity_name, canonical_name, entity_kind, slug, website, status, stopped_reason, summary,
                   findings, not_found, sources_read, fact_count, goals, schema_version, gaps, years, researched_by)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s::jsonb, %s, %s::jsonb, %s, %s)
               ON CONFLICT (slug, researched_on) DO UPDATE SET
                   entity_name = EXCLUDED.entity_name, canonical_name = EXCLUDED.canonical_name,
                   entity_kind = EXCLUDED.entity_kind, website = EXCLUDED.website, status = EXCLUDED.status,
                   stopped_reason = EXCLUDED.stopped_reason, summary = EXCLUDED.summary, findings = EXCLUDED.findings,
                   not_found = EXCLUDED.not_found, sources_read = EXCLUDED.sources_read,
                   fact_count = EXCLUDED.fact_count, goals = EXCLUDED.goals, schema_version = EXCLUDED.schema_version,
                   gaps = EXCLUDED.gaps, years = EXCLUDED.years, researched_by = EXCLUDED.researched_by
                 WHERE entity_research.stopped_reason = %s
               RETURNING id""",
            (research.entity_name, research.canonical_name, research.entity_kind, slug, research.website,
             research.status, research.stopped_reason, research.summary, json.dumps(stored), research.not_found,
             research.sources_read, len(stored), json.dumps(research.goals), SCHEMA_VERSION,
             json.dumps([g.model_dump(mode="json") for g in research.gaps]), research.years, user_id, PUBLIC_RESEARCH))).fetchone()
    return row["id"] if row else None


async def keep_brief(pool: AsyncConnectionPool, research: EntityResearch, slug: str, user_id: Any) -> int | None:
    """save_brief, but a failed save is logged and the search's result still reaches Ask."""
    try:
        return await save_brief(pool, research, slug, user_id)
    except psycopg.Error as exc:
        log.warning("brief for %s not kept: %s", slug, type(exc).__name__)
        return None
