"""Quick scan's rows on the compose Postgres: a scan never replaces a researcher's brief, and every search counts."""

from __future__ import annotations

import pytest

from app.ingest.research.findings import EntityResearch
from app.matching import scan
from app.repositories import quick_scan
from tests.test_cov_promote import funder, one, tag
from tests.test_storage import _PoolOf

pytestmark = pytest.mark.integration


def _brief(name: str, status: str = "partial", reason: str = scan.QUICK_SCAN) -> EntityResearch:
    return EntityResearch(entity_name=name, entity_kind="funder", status=status, stopped_reason=reason,
                          findings=[], summary="A quick scan kept by the test.")


async def test_a_scan_never_replaces_a_researchers_brief_saved_the_same_day(db):
    slug = f"zz-qs-{tag()}"
    await db.execute("INSERT INTO entity_research (entity_name, entity_kind, slug, status, summary, findings) "
                     "VALUES ('Zz', 'funder', %s, 'complete', 'full research', '[]'::jsonb)", (slug,))
    assert await quick_scan.save_brief(_PoolOf(db), _brief("Zz"), slug, None) is None
    row = await one(db, "SELECT summary, status FROM entity_research WHERE slug = %s", slug)
    assert row == {"summary": "full research", "status": "complete"}


async def test_a_missed_scan_is_found_only_today(db):
    await db.execute("SELECT 1")  # opens the test's transaction, so save_brief's nests in it and rolls back
    pool, reason = _PoolOf(db), f"{scan.QUICK_SCAN} {tag()}"
    found, missed = f"zz-qs-{tag()}", f"zz-qs-{tag()}"
    assert await quick_scan.save_brief(pool, _brief("Zz", reason=reason), found, None)
    assert await quick_scan.save_brief(pool, _brief("Zz", "wrong_entity", reason), missed, None)
    assert (await quick_scan.recent_brief(pool, [missed], reason))["status"] == "wrong_entity"
    await db.execute("UPDATE entity_research SET researched_on = current_date - 1 WHERE slug = ANY(%s)",
                     ([found, missed],))
    assert (await quick_scan.recent_brief(pool, [found], reason))["status"] == "partial"
    assert await quick_scan.recent_brief(pool, [missed], reason) is None


async def test_a_funder_sangam_holds_is_found_by_its_name(db):
    name = f"Zz Quick Scan Funder {tag()}"
    fid = await funder(db, name)
    assert await quick_scan.held_funder(_PoolOf(db), name) == {"id": fid, "name": name, "method": "exact"}
    assert await quick_scan.held_funder(_PoolOf(db), f"Nothing Like It {tag()}") is None


async def test_every_search_is_counted_and_no_research_save_replaces_the_count(db):
    await db.execute("SELECT 1")
    pool, slug = _PoolOf(db), f"zz-qs-{tag()}"
    before = await quick_scan.scans_today(pool)
    for outcome in ("failed", "failed", "found"):
        await quick_scan.record_attempt(pool, slug, outcome)
    await db.execute("INSERT INTO entity_research (entity_name, entity_kind, slug, status, summary, findings) "
                     "VALUES ('Zz', 'funder', %s, 'complete', 'full research', '[]'::jsonb)", (slug,))
    assert await quick_scan.scans_today(pool) == before + 3
