"""The NGO pool's hooks in a save, an undo and a person's answer, against a migrated Postgres."""

from __future__ import annotations

import json

import pytest

from app.ingest.catalog import undo
from app.ingest.catalog.link import link_csr1
from app.ingest.ngo_pool import job
from app.ingest.tools import catalog_tools
from app.repositories import ingest as repo
from tests.cov_ingest_fakes import patch_catalog
from tests.test_cov_promote import finding
from tests.test_funder_pool_integration import _OnePool
from tests.test_import_roles import running_as
from tests.test_import_undo import _staff
from tests.test_storage import _PoolOf

pytestmark = pytest.mark.integration
SLUG = "zz-ngo-pool-test-trust"
POOL_ROW = "SELECT ingest_status, org_id, last_error FROM ngo_pool WHERE pool_ngo_id = 'name:zz-ngo-pool-test'"


async def _pool_row(db, status: str, **cols) -> None:
    await db.execute(
        "INSERT INTO ngo_pool (pool_ngo_id, category, name, ingest_status, research_slug, org_id, last_error) "
        "VALUES ('name:zz-ngo-pool-test', 'ngo_p1', 'Zz Ngo Pool Test Trust', %s, %s, %s, %s)",
        (status, cols.get("research_slug"), cols.get("org_id"), cols.get("last_error")))


async def test_a_save_finishes_the_pool_row_and_its_undo_puts_it_back(db, monkeypatch):
    staff = await _staff(db)
    found = finding("org_identity", "https://zz-ngo.example.org/about", name="Zz Ngo Pool Test Trust",
                    source_type="org_document", evidence_tier="evidenced")
    await db.execute(
        "INSERT INTO entity_research (entity_name, entity_kind, slug, status, summary, findings, fact_count, "
        "schema_version) VALUES ('Zz Ngo Pool Test Trust', 'org', %s, 'complete', 's', %s::jsonb, 1, 2)",
        (SLUG, json.dumps([found])))
    await _pool_row(db, "not_saved", research_slug=SLUG)
    patch_catalog(monkeypatch, "get_pool", lambda: _PoolOf(db))
    with running_as(staff):
        out = await catalog_tools.promote_research.ainvoke({"slug": SLUG})
    assert out.startswith("Promoted"), out
    saved = await (await db.execute(POOL_ROW)).fetchone()
    assert saved["ingest_status"] == "done" and saved["org_id"]
    await db.execute("INSERT INTO ngo_pool (pool_ngo_id, category, name, ingest_status, org_id) "
                     "VALUES ('name:zz-ngo-pool-linked', 'ngo_p1', 'Zz Ngo Pool Linked', 'skipped', %s)",
                     (saved["org_id"],))
    promo = await (await db.execute("SELECT id FROM promotions WHERE slug = %s", (SLUG,))).fetchone()
    await undo.undo(db, promo["id"], staff.user_id)
    assert await (await db.execute(POOL_ROW)).fetchone() == {
        "ingest_status": "not_saved", "org_id": None, "last_error": "the save that made its org was undone"}
    linked = await (await db.execute(
        "SELECT ingest_status, org_id FROM ngo_pool WHERE pool_ngo_id = 'name:zz-ngo-pool-linked'")).fetchone()
    assert linked == {"ingest_status": "pending", "org_id": None}


async def test_an_accepted_card_links_the_lines_of_its_csr1(db):
    org = await (await db.execute("SELECT id FROM orgs ORDER BY id LIMIT 1")).fetchone()
    funder = await (await db.execute("SELECT id FROM funders ORDER BY id LIMIT 1")).fetchone()
    if org is None or funder is None:
        pytest.skip("no org or funder seeded")
    line = await (await db.execute(
        "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_csr1) "
        "VALUES (%s, 'partner', 'FY2024-25', 'Zz Ngo Pool Test Trust', 'csr09999777') RETURNING id", (funder["id"],))).fetchone()
    assert await link_csr1(db, org["id"], "CSR09999777") == 1
    got = await (await db.execute("SELECT partner_org_id FROM funder_activity WHERE id = %s", (line["id"],))).fetchone()
    assert got["partner_org_id"] == org["id"]


async def test_a_csr1_of_only_punctuation_links_no_lines(db):
    org = await (await db.execute("SELECT id FROM orgs ORDER BY id LIMIT 1")).fetchone()
    funder = await (await db.execute("SELECT id FROM funders ORDER BY id LIMIT 1")).fetchone()
    if org is None or funder is None:
        pytest.skip("no org or funder seeded")
    line = await (await db.execute(
        "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_csr1) "
        "VALUES (%s, 'partner', 'FY2024-25', 'Zz Ngo Pool Dash Trust', '-') RETURNING id", (funder["id"],))).fetchone()
    assert await link_csr1(db, org["id"], "-") == 0
    got = await (await db.execute("SELECT partner_org_id FROM funder_activity WHERE id = %s", (line["id"],))).fetchone()
    assert got["partner_org_id"] is None


async def test_latest_reads_an_ngo_s_research_past_a_newer_namesake_funder_s(db):
    for kind, day in (("org", "2026-01-01"), ("funder", "2026-01-02")):
        await db.execute(
            "INSERT INTO entity_research (entity_name, entity_kind, slug, status, summary, findings, fact_count, "
            "schema_version, researched_on) VALUES ('Zz Ngo Pool Test Trust', %s, %s, 'complete', 's', '[]', 0, 2, %s)",
            (kind, SLUG, day))
    rows = await (await db.execute(job.LATEST, ([SLUG],))).fetchall()
    assert [r["slug"] for r in rows] == [SLUG]


async def test_undoing_a_save_that_merged_into_an_org_puts_its_pool_row_back(db):
    staff = await _staff(db)
    org = await (await db.execute("SELECT id FROM orgs ORDER BY id LIMIT 1")).fetchone()
    if org is None:
        pytest.skip("no org seeded")
    await _pool_row(db, "done", research_slug="zz-ngo-merge", org_id=org["id"])
    promotion = await undo.start(db, None, "zz-ngo-merge", staff.user_id)
    await db.execute("UPDATE orgs SET website = 'https://merged.example.org' WHERE id = %s", (org["id"],))
    assert await undo.finish(db, promotion)
    await undo.undo(db, promotion, staff.user_id)
    assert (await (await db.execute(POOL_ROW)).fetchone())["ingest_status"] == "not_saved"


@pytest.mark.parametrize("same", [False, True])
@pytest.mark.parametrize("waiting", [job.CLOSE, job.OTHER_CSR1])
async def test_answering_an_ngo_card_requeues_its_row(db, same, waiting):
    org = await (await db.execute("SELECT id FROM orgs ORDER BY id LIMIT 1")).fetchone()
    if org is None:
        pytest.skip("no org seeded")
    await _pool_row(db, "needs_review", last_error=waiting)
    item = await (await db.execute(
        "INSERT INTO resolution_queue (raw_name, entity_kind, candidates, source) "
        "VALUES ('Zz Ngo Pool Test Trust', 'org', %s::jsonb, 'ngo_pool') RETURNING id",
        (json.dumps([{"id": org["id"]}]),))).fetchone()
    await repo.answer_queue(_OnePool(db), item["id"], same=same, candidate_id=org["id"] if same else None,
                            user_id=None)
    assert (await (await db.execute(POOL_ROW)).fetchone())["ingest_status"] == "pending"
