"""Quick scan's rows on the compose Postgres: a scan never replaces a researcher's brief, and every search counts."""

from __future__ import annotations

import pytest

from app.ingest.research.findings import EntityResearch
from app.matching import scan
from app.repositories import matching, quick_scan
from tests.test_cov_promote import funder, one, org, tag
from tests.test_storage import _PoolOf

pytestmark = pytest.mark.integration


def _brief(name: str, status: str = "partial", reason: str = scan.QUICK_SCAN) -> EntityResearch:
    return EntityResearch(entity_name=name, entity_kind="funder", status=status, stopped_reason=reason,
                          findings=[], summary="A quick scan kept by the test.")


async def test_a_scan_never_replaces_a_researchers_brief_saved_the_same_day(db):
    slug = f"zz-qs-{tag()}"
    await db.execute("INSERT INTO entity_research (entity_name, entity_kind, slug, status, summary, findings) "
                     "VALUES ('Zz', 'funder', %s, 'complete', 'full research', '[]'::jsonb)", (slug,))
    assert await quick_scan.claim(_PoolOf(db), "Zz", "funder", slug, scan.QUICK_SCAN, None) is None
    row = await one(db, "SELECT summary, status FROM entity_research WHERE slug = %s", slug)
    assert row == {"summary": "full research", "status": "complete"}


async def test_every_search_is_claimed_before_it_runs_and_a_failed_one_is_found_only_today(db):
    await db.execute("SELECT 1")  # opens the test's transaction, so the repository's nests in it and rolls back
    pool, reason = _PoolOf(db), f"{scan.QUICK_SCAN} {tag()}"
    found, missed, lost = f"zz-qs-{tag()}", f"zz-qs-{tag()}", f"zz-qs-{tag()}"
    ids = [await quick_scan.claim(pool, "Zz", "funder", slug, reason, None) for slug in (found, missed, lost)]
    assert all(ids)
    await quick_scan.finish(pool, ids[0], _brief("Zz", reason=reason))
    await quick_scan.finish(pool, ids[1], _brief("Zz", "wrong_entity", reason))
    assert await quick_scan.claim(pool, "Zz", "funder", found, reason, None) is None  # a finished scan is not retaken
    assert await quick_scan.scans_today(pool, [reason]) == 3  # the search that never finished counts too
    assert (await quick_scan.recent_brief(pool, [missed], reason))["status"] == "wrong_entity"
    await db.execute("UPDATE entity_research SET researched_on = current_date - 1 WHERE slug = ANY(%s)",
                     ([found, missed],))
    assert (await quick_scan.recent_brief(pool, [found], reason))["status"] == "partial"
    assert await quick_scan.recent_brief(pool, [missed], reason) is None


async def test_a_researchers_save_over_a_claimed_row_is_not_overwritten_by_the_scan_finishing(db):
    await db.execute("SELECT 1")
    pool, slug = _PoolOf(db), f"zz-qs-{tag()}"
    row = await quick_scan.claim(pool, "Zz", "funder", slug, scan.QUICK_SCAN, None)
    await db.execute("UPDATE entity_research SET stopped_reason = 'researched', summary = 'full research' "
                     "WHERE id = %s", (row,))
    await quick_scan.finish(pool, row, _brief("Zz"))
    assert (await one(db, "SELECT summary FROM entity_research WHERE id = %s", row))["summary"] == "full research"


async def test_a_funder_sangam_holds_is_found_by_its_name(db):
    name = f"Zz Quick Scan Funder {tag()}"
    fid = await funder(db, name)
    assert await quick_scan.held_funder(_PoolOf(db), name) == {"id": fid, "name": name, "method": "exact"}
    assert await quick_scan.held_funder(_PoolOf(db), f"Nothing Like It {tag()}") is None


async def test_only_staff_and_any_orgs_stewards_and_admins_may_scan(db):
    x = await org(db, f"Zz Scan Org {tag()}")
    people = {}
    for who, staff, role in (("staff", True, None), ("steward", False, "steward"), ("admin", False, "admin"),
                             ("member", False, "member"), ("stranger", False, None)):
        uid = (await one(db, "INSERT INTO users (email, is_staff) VALUES (%s, %s) RETURNING id",
                         f"zz-{who}-{tag()}@zz.test", staff))["id"]
        if role:
            await db.execute("INSERT INTO org_members (user_id, org_id, role) VALUES (%s, %s, %s)", (uid, x, role))
        people[who] = await matching.may_scan(_PoolOf(db), uid)
    assert people == {"staff": True, "steward": True, "admin": True, "member": False, "stranger": False}
    assert await matching.may_scan(_PoolOf(db), None) is False


async def test_an_org_sangam_holds_is_found_by_its_name_and_reference_ids_load(db):
    name = f"Zz Quick Scan Org {tag()}"
    x = await org(db, name)
    assert (await quick_scan.held_org(_PoolOf(db), name))["id"] == x
    assert await quick_scan.held_org(_PoolOf(db), f"Zz Nobody {tag()}") is None
    tax, places, pops = await matching.scan_reference(_PoolOf(db))
    assert tax.by_id and places.by_id and all(isinstance(i, int) for i in pops.values())


async def test_a_researchers_brief_is_never_reused_by_a_scan(db):
    slug = f"zz-qs-{tag()}"
    await db.execute("INSERT INTO entity_research (entity_name, entity_kind, slug, status, summary, findings) "
                     "VALUES ('Zz', 'funder', %s, 'complete', 'staff-only research', '[]'::jsonb)", (slug,))
    assert await quick_scan.recent_brief(_PoolOf(db), [slug], scan.QUICK_SCAN) is None


async def test_a_hidden_funder_or_org_is_not_named(db):
    name, oname = f"Zz Hidden Trust {tag()}", f"Zz Hidden Org {tag()}"
    await funder(db, name, registry_status="hidden")
    await org(db, oname, registry_status="hidden")
    assert await quick_scan.held_funder(_PoolOf(db), name) is None
    assert await quick_scan.held_org(_PoolOf(db), oname) is None


async def test_an_unfinished_claim_is_no_result_and_a_retry_takes_it_over(db):
    await db.execute("SELECT 1")
    pool, slug, reason = _PoolOf(db), f"zz-qs-{tag()}", f"{scan.QUICK_SCAN} {tag()}"
    row = await quick_scan.claim(pool, "Zz", "funder", slug, reason, None)
    assert await quick_scan.recent_brief(pool, [slug], reason) is None
    assert await quick_scan.claim(pool, "Zz", "funder", slug, reason, None) == row
    assert await quick_scan.scans_today(pool, [reason]) == 1  # the retry reuses the row the cap already counts
    await quick_scan.finish(pool, row, _brief("Zz", "wrong_entity", reason))
    assert await quick_scan.claim(pool, "Zz", "funder", slug, reason, None) is None
    assert (await quick_scan.recent_brief(pool, [slug], reason))["status"] == "wrong_entity"


async def test_a_shared_host_website_names_no_held_organisation(db):
    t = tag()
    x = await org(db, f"Zz Shared Host Org {t}", website="https://www.facebook.com/zz-one")
    y = await org(db, f"Zz Own Site Org {t}", website=f"https://zz-{t}.example.org")
    assert await quick_scan.held_org(_PoolOf(db), f"Zz Other {t}", "https://facebook.com/zz-two") is None
    assert (await quick_scan.held_org(_PoolOf(db), f"Zz Other {t}", f"https://www.zz-{t}.example.org/about"))["id"] == y
    assert x != y
