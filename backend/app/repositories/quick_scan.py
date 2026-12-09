"""What a quick scan reads and keeps: a held funder by name, a recent brief, today's count, and the scan's brief."""

from __future__ import annotations

import json
import logging
from typing import Any

import psycopg
from psycopg_pool import AsyncConnectionPool

from app.ingest.catalog.matcher import domain, resolve_funder, resolve_org
from app.ingest.refresh.discover import shared
from app.ingest.research.finding_types import SCHEMA_VERSION
from app.ingest.research.findings import EntityResearch

log = logging.getLogger(__name__)

# A brief this recent stands in for a new search.
REUSE_DAYS = 30
# The summary of a claimed row no scan has finished; a retry may take it over.
PENDING = "A quick scan from Ask that has not finished."


async def held_funder(pool: AsyncConnectionPool, name: str, website: str | None = None) -> dict[str, Any] | None:
    """The funder Sangam holds under this name or website, by Scout's matcher; a hidden one is not named to anyone."""
    async with pool.connection() as conn:
        match = await resolve_funder(conn, name, website=website)
        if match.method == "none" or match.entity_id is None:
            return None
        row = await (await conn.execute(
            "SELECT id, name FROM funders WHERE id = %s AND registry_status <> 'hidden'", (match.entity_id,))).fetchone()
    return {**row, "method": match.method} if row else None


async def held_org(pool: AsyncConnectionPool, name: str, website: str | None = None) -> dict[str, Any] | None:
    """The organisation Sangam already holds under this name or website; a trigram hit is a likely match only."""
    host = domain(website)
    if host and shared(host):
        website = None  # a Facebook or LinkedIn page is one account among many: it names no organisation
    async with pool.connection() as conn:
        match = await resolve_org(conn, name, website=website)
        if match.method == "none" or match.entity_id is None:
            return None
        row = await (await conn.execute(
            "SELECT id, name FROM orgs WHERE id = %s AND registry_status <> 'hidden'", (match.entity_id,))).fetchone()
    return {**row, "method": match.method} if row else None


async def recent_brief(pool: AsyncConnectionPool, slugs: list[str], reason: str,
                       kind: str = "funder") -> dict[str, Any] | None:
    """A recent scan of this kind, so a retry does not search again; one that never finished is not a result."""
    async with pool.connection() as conn:
        return await (await conn.execute(
            """SELECT id, entity_name, canonical_name, website, findings, researched_on, status
                 FROM entity_research
                WHERE slug = ANY(%s) AND entity_kind = %s AND stopped_reason = %s AND summary <> %s
                  AND ((status IN ('complete', 'partial') AND researched_on >= current_date - %s)
                       OR researched_on = current_date)
                ORDER BY researched_on DESC, id DESC LIMIT 1""", (slugs, kind, reason, PENDING, REUSE_DAYS))).fetchone()


async def scans_today(pool: AsyncConnectionPool, reasons: list[str]) -> int:
    """Every search is claimed as a row before it runs, so this counts the searches the cap bounds; both scans share it."""
    async with pool.connection() as conn:
        row = await (await conn.execute(
            "SELECT count(*) AS n FROM entity_research WHERE researched_on = current_date AND stopped_reason = ANY(%s)",
            (reasons,))).fetchone()
    return row["n"]


async def claim(pool: AsyncConnectionPool, name: str, kind: str, slug: str, reason: str, user_id: Any) -> int | None:
    """Takes the day's row before a search runs, so it counts even if it fails; takes over this scan's own unfinished
    row, and is None when a researcher's row holds the name."""
    async with pool.connection() as conn, conn.transaction():
        row = await (await conn.execute(
            """INSERT INTO entity_research (entity_name, entity_kind, slug, status, stopped_reason, summary, researched_by)
               VALUES (%s, %s, %s, 'not_found', %s, %s, %s)
               ON CONFLICT (slug, researched_on) DO UPDATE SET researched_by = EXCLUDED.researched_by
                WHERE entity_research.stopped_reason = %s AND entity_research.summary = %s
               RETURNING id""", (name, kind, slug, reason, PENDING, user_id, reason, PENDING))).fetchone()
    return row["id"] if row else None


async def finish(pool: AsyncConnectionPool, row_id: int, research: EntityResearch) -> None:
    """Fills the row a scan claimed; a row a researcher has replaced since is left alone."""
    stored = [f.model_dump(mode="json") for f in research.findings]
    async with pool.connection() as conn, conn.transaction():
        await conn.execute(
            """UPDATE entity_research SET
                   entity_name = %s, canonical_name = %s, website = %s, status = %s, summary = %s,
                   findings = %s::jsonb, not_found = %s, sources_read = %s, fact_count = %s, goals = %s::jsonb,
                   schema_version = %s, gaps = %s::jsonb, years = %s, researched_at = now()
             WHERE id = %s AND stopped_reason = %s""",
            (research.entity_name, research.canonical_name, research.website, research.status, research.summary,
             json.dumps(stored), research.not_found, research.sources_read, len(stored),
             json.dumps(research.goals), SCHEMA_VERSION,
             json.dumps([g.model_dump(mode="json") for g in research.gaps]), research.years,
             row_id, research.stopped_reason))


async def keep_brief(pool: AsyncConnectionPool, row_id: int, research: EntityResearch) -> None:
    """finish, but a failed save is logged and the search's result still reaches Ask."""
    try:
        await finish(pool, row_id, research)
    except psycopg.Error as exc:
        log.warning("brief %s not kept: %s", row_id, type(exc).__name__)
