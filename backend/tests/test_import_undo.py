"""Staff undo an Import save and delete research: every catalog row a save wrote is logged, and undone exactly."""

from __future__ import annotations

import json

import pytest

from app.ingest.catalog import save as catalog_save
from app.ingest.catalog import undo
from app.ingest.tools import catalog_tools
from app.repositories import ingest as repo
from tests.cov_ingest_fakes import patch_catalog
from tests.test_cov_promote import funder, tag
from tests.test_import_roles import running_as
from tests.test_storage import _PoolOf

pytestmark = pytest.mark.integration
SLUG = "zz-undo-test-foundation"


async def _staff(db):
    row = await (await db.execute("SELECT id FROM users WHERE is_staff LIMIT 1")).fetchone()
    if row is None:
        pytest.skip("no staff user seeded")
    from app.core.security import CallerScope

    return CallerScope(row["id"], True)


async def _research(db) -> int:
    finding = {"concept": "identity", "name": "Zz Undo Test Foundation", "funder_type": "csr_foundation",
               "website": "https://zz-undo.example.org", "source_url": "https://zz-undo.example.org/about",
               "evidence": "Zz Undo Test Foundation is the CSR arm of Zz Ltd.", "confidence": "high"}
    row = await (await db.execute(
        "INSERT INTO entity_research (entity_name, entity_kind, slug, status, summary, findings, fact_count, "
        "schema_version) VALUES ('Zz Undo Test Foundation', 'funder', %s, 'complete', 's', %s::jsonb, 1, 2) "
        "RETURNING id",
        (SLUG, json.dumps([finding])),
    )).fetchone()
    return row["id"]


async def _save(db, monkeypatch, staff) -> dict:
    patch_catalog(monkeypatch, "get_pool", lambda: _PoolOf(db))
    with running_as(staff):
        out = await catalog_tools.promote_research.ainvoke({"slug": SLUG})
    assert out.startswith("Promoted"), out
    return await (await db.execute(
        "SELECT * FROM promotions WHERE slug = %s ORDER BY id DESC LIMIT 1", (SLUG,))).fetchone()


async def _funders(db) -> int:
    row = await (await db.execute("SELECT count(*) AS n FROM funders WHERE slug = %s", (SLUG,))).fetchone()
    return row["n"]


async def test_a_save_is_logged_and_undone(db, monkeypatch):
    staff = await _staff(db)
    research_id = await _research(db)
    promo = await _save(db, monkeypatch, staff)
    assert promo["promoted_by"] == staff.user_id and promo["research_id"] == research_id
    writes = await (await db.execute(
        "SELECT table_name, action FROM catalog_writes WHERE promotion_id = %s", (promo["id"],))).fetchall()
    assert {"table_name": "funders", "action": "insert"} in writes
    assert await _funders(db) == 1

    listed = [r for r in await repo.list_research(_PoolOf(db), limit=200) if r["slug"] == SLUG]
    assert listed[0]["promotion_id"] == promo["id"] and listed[0]["saved_by"]

    assert await undo.delete_research(db, SLUG) is None  # a standing save is undone first
    done = await undo.undo(db, promo["id"], staff.user_id)
    assert done["removed"] == len(writes) and await _funders(db) == 0
    research = await (await db.execute(
        "SELECT saved, saved_at, resolved_funder_id FROM entity_research WHERE id = %s", (research_id,))).fetchone()
    assert research == {"saved": None, "saved_at": None, "resolved_funder_id": None}
    with pytest.raises(undo.UndoRefused):
        await undo.undo(db, promo["id"], staff.user_id)
    assert await undo.delete_research(db, SLUG) == 1


async def test_a_pool_row_waiting_on_the_research_is_done_by_the_save_and_waits_again_after_undo(db, monkeypatch):
    staff = await _staff(db)
    await _research(db)
    await db.execute(
        "INSERT INTO funder_pool (pool_funder_id, category, name, ingest_status, research_slug, signals) "
        "VALUES ('zz-undo-test', 'indian_csr', 'Zz Undo Test Foundation', 'not_saved', %s, "
        "'{\"themes\": [\"training to promote sports\"]}')", (SLUG,))
    pool_row = "SELECT ingest_status, funder_id FROM funder_pool WHERE pool_funder_id = 'zz-undo-test'"
    promo = await _save(db, monkeypatch, staff)
    saved = await (await db.execute(pool_row)).fetchone()
    assert saved["ingest_status"] == "done" and saved["funder_id"]
    tagged = await (await db.execute(
        "SELECT t.slug FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id "
        "WHERE ft.funder_id = %s AND ft.tagged_by = 'mca-filed-sector'", (saved["funder_id"],))).fetchall()
    assert [r["slug"] for r in tagged] == ["csr-sports"]  # its filed sector, now that the row names the funder
    await undo.undo(db, promo["id"], staff.user_id)
    assert await (await db.execute(pool_row)).fetchone() == {"ingest_status": "not_saved", "funder_id": None}


async def test_undoing_a_save_that_merged_into_a_funder_puts_its_pool_row_back(db):
    staff = await _staff(db)
    funder = await (await db.execute("SELECT id, website FROM funders ORDER BY id LIMIT 1")).fetchone()
    if funder is None:
        pytest.skip("no funder seeded")
    await db.execute(
        "INSERT INTO funder_pool (pool_funder_id, category, name, ingest_status, funder_id, research_slug) "
        "VALUES ('zz-undo-merge', 'indian_csr', 'Zz Undo Merge Foundation', 'done', %s, 'zz-undo-merge')",
        (funder["id"],))
    promotion = await undo.start(db, None, "zz-undo-merge", staff.user_id)
    await db.execute("UPDATE funders SET website = 'https://merged.example.org' WHERE id = %s", (funder["id"],))
    assert await undo.finish(db, promotion)
    await undo.undo(db, promotion, staff.user_id)
    row = await (await db.execute(
        "SELECT ingest_status, funder_id FROM funder_pool WHERE pool_funder_id = 'zz-undo-merge'")).fetchone()
    assert row == {"ingest_status": "not_saved", "funder_id": None}


async def test_a_row_changed_since_refuses_the_whole_undo(db, monkeypatch):
    staff = await _staff(db)
    await _research(db)
    promo = await _save(db, monkeypatch, staff)
    await db.execute("UPDATE funders SET website = 'https://edited.example.org' WHERE slug = %s", (SLUG,))
    with pytest.raises(undo.UndoRefused, match="changed since"):
        await undo.undo(db, promo["id"], staff.user_id)
    assert await _funders(db) == 1


async def test_an_update_is_restored(db):
    staff = await _staff(db)
    funder = await (await db.execute("SELECT id, website FROM funders ORDER BY id LIMIT 1")).fetchone()
    if funder is None:
        pytest.skip("no funder seeded")
    promotion = await undo.start(db, None, "zz-update", staff.user_id)
    await db.execute("UPDATE funders SET website = 'https://from-research.example.org' WHERE id = %s", (funder["id"],))
    assert await undo.finish(db, promotion)
    done = await undo.undo(db, promotion, staff.user_id)
    after = await (await db.execute("SELECT website FROM funders WHERE id = %s", (funder["id"],))).fetchone()
    assert done["restored"] == 1 and after["website"] == funder["website"]


async def test_an_amount_too_precise_for_a_float_still_undoes(db):
    staff = await _staff(db)
    funder = await (await db.execute("SELECT id, grant_size_max FROM funders ORDER BY id LIMIT 1")).fetchone()
    if funder is None:
        pytest.skip("no funder seeded")
    promotion = await undo.start(db, None, "zz-precise", staff.user_id)
    await db.execute("UPDATE funders SET grant_size_max = 12345678901234567.891 WHERE id = %s", (funder["id"],))
    assert await undo.finish(db, promotion)
    await undo.undo(db, promotion, staff.user_id)
    after = await (await db.execute("SELECT grant_size_max FROM funders WHERE id = %s", (funder["id"],))).fetchone()
    assert after["grant_size_max"] == funder["grant_size_max"]


async def test_writes_outside_a_save_are_not_logged(db):
    before = await (await db.execute("SELECT count(*) AS n FROM catalog_writes")).fetchone()
    await db.execute("UPDATE funders SET website = website WHERE id = (SELECT min(id) FROM funders)")
    await db.execute("UPDATE funders SET website = 'https://x.example.org' WHERE id = (SELECT min(id) FROM funders)")
    after = await (await db.execute("SELECT count(*) AS n FROM catalog_writes")).fetchone()
    assert after["n"] == before["n"]


async def test_a_save_that_wrote_nothing_leaves_no_promotion(db):
    staff = await _staff(db)
    promotion = await undo.start(db, None, "zz-nothing", staff.user_id)
    assert not await undo.finish(db, promotion)
    gone = await (await db.execute("SELECT count(*) AS n FROM promotions WHERE id = %s", (promotion,))).fetchone()
    assert gone["n"] == 0


async def test_a_save_from_the_screen_is_logged_and_undone(db, monkeypatch):
    staff = await _staff(db)
    await _research(db)
    patch_catalog(monkeypatch, "get_pool", lambda: _PoolOf(db))
    reports = await catalog_save.save_to_catalog(SLUG, staff, {})
    promotion = reports[0]["promotion_id"]
    row = await (await db.execute("SELECT promoted_by FROM promotions WHERE id = %s", (promotion,))).fetchone()
    assert row["promoted_by"] == staff.user_id and await _funders(db) == 1
    await undo.undo(db, promotion, staff.user_id)
    assert await _funders(db) == 0


async def _line(db, funder_id: int, source: str) -> dict:
    return await (await db.execute(
        "INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, source_key) "
        "VALUES (%s, 'spend', 'FY2023-24', 'Zz undo project', %s) RETURNING id, source_key", (funder_id, source))).fetchone()


async def test_a_line_a_save_replaced_comes_back_with_its_id_and_a_later_theme_is_undone_first(db):
    staff = await _staff(db)
    funder_id = await funder(db, f"Zz Replaced Ltd {tag()}")
    old = await _line(db, funder_id, "research")
    promotion = await undo.start(db, None, "zz-replaced", staff.user_id)
    await db.execute("DELETE FROM funder_activity WHERE id = %s", (old["id"],))
    new = await _line(db, funder_id, "mca_csr")
    assert await undo.finish(db, promotion)
    # The theme arrives after the save committed, under the same promotion.
    assert await undo.resume(db, promotion)
    await db.execute("UPDATE funder_activity SET classification_note = 'themed' WHERE id = %s", (new["id"],))
    done = await undo.undo(db, promotion, staff.user_id)
    assert done["removed"] == 1 and done["restored"] == 2
    rows = await (await db.execute(
        "SELECT id, source_key FROM funder_activity WHERE funder_id = %s", (funder_id,))).fetchall()
    assert rows == [{"id": old["id"], "source_key": "research"}]
    assert not await undo.resume(db, promotion)  # an undone save takes no more writes


async def test_a_research_tag_the_retag_marked_stated_still_undoes(db):
    staff = await _staff(db)
    funder = await (await db.execute("SELECT id FROM funders ORDER BY id LIMIT 1")).fetchone()
    tag_id = await (await db.execute("SELECT id FROM tags WHERE kind = 'theme' ORDER BY id LIMIT 1")).fetchone()
    if funder is None or tag_id is None:
        pytest.skip("no funder or tag seeded")
    await db.execute("DELETE FROM funder_tags WHERE funder_id = %s AND tag_id = %s", (funder["id"], tag_id["id"]))
    promotion = await undo.start(db, None, "zz-stated", staff.user_id)
    await db.execute("INSERT INTO funder_tags (funder_id, tag_id, role, tagged_by) VALUES (%s, %s, 'primary', "
                     "'sangam-import')", (funder["id"], tag_id["id"]))
    assert await undo.finish(db, promotion)
    await db.execute("UPDATE funder_tags SET role = 'stated', note = 'stated (was primary)' "
                     "WHERE funder_id = %s AND tag_id = %s", (funder["id"], tag_id["id"]))
    done = await undo.undo(db, promotion, staff.user_id)
    left = await (await db.execute("SELECT 1 FROM funder_tags WHERE funder_id = %s AND tag_id = %s",
                                   (funder["id"], tag_id["id"]))).fetchone()
    assert done["removed"] == 1 and left is None
