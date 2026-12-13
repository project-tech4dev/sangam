"""promote() branches that need storage faked or a private source: archived files shelved, staff rows held."""

from __future__ import annotations

import pytest

from app.ingest.catalog import promote_documents
from app.ingest.catalog.link import link_lines
from app.ingest.catalog.promote import promote
from app.ingest.reading import staff_sources
from tests.test_cov_promote import finding, funder, money, one, org, research, rows, tag

pytestmark = pytest.mark.integration
DIGEST = "a" * 64
DOC = {"source_type": "org_document", "evidence_tier": "evidenced"}


@pytest.fixture
def archive(monkeypatch):
    """A fake archive: every URL ending .pdf was archived; `taken` and `moves` steer _shelve."""
    state = {"taken": False, "move_ok": True, "moves": []}

    async def archived_key(bucket, url):
        return f"{DIGEST[:8]}/{DIGEST}-report.pdf" if url.endswith(".pdf") else None

    async def stat(bucket, key):
        return {"size": 1} if state["taken"] else None

    async def move(bucket, src, dst):
        state["moves"].append((src, dst))
        return state["move_ok"]

    monkeypatch.setattr(promote_documents.storage, "archived_key", archived_key)
    monkeypatch.setattr(promote_documents.storage, "stat", stat)
    monkeypatch.setattr(promote_documents.storage, "move", move)
    return state


async def test_an_archived_report_is_shelved_under_the_funders_slug(db, archive):
    name = f"Zz Shelf Ltd {tag()}"
    url = f"https://zz-shelf-{tag()}.example.org/annual.pdf"
    report = await promote(db, await research(db, name, [
        finding("identity", url, name=name),
        finding("document", url, title="Annual report", doc_type="annual_report", as_of="FY2023-24")]))
    slug = (await one(db, "SELECT slug FROM funders WHERE id = %s", report["entity"]["id"]))["slug"]
    doc = await one(db, "SELECT storage_path, content_hash FROM documents WHERE source_url = %s", url)
    assert doc["content_hash"] == DIGEST
    assert doc["storage_path"].startswith(f"source-archive/funders/{slug}/") and archive["moves"]


async def test_the_version_the_run_read_is_promoted_not_a_newer_one(db, archive):
    name = f"Zz Read Ltd {tag()}"
    url = f"https://zz-read-{tag()}.example.org/annual.pdf"
    read_then = f"{'b' * 8}/{'b' * 64}-report.pdf"
    snap = await one(db, "INSERT INTO source_snapshots (url, kind, text_hash, archive_key) "
                         "VALUES (%s, 'document', %s, %s) RETURNING id", url, "c" * 64, read_then)
    row = await research(db, name, [finding("identity", url, name=name)])
    await db.execute("UPDATE entity_research SET snapshot_ids = %s WHERE id = %s", ([snap["id"]], row["id"]))
    await promote(db, {**row, "snapshot_ids": [snap["id"]]})
    (src, _dst), = archive["moves"]
    assert src == read_then  # the fake archive's newest copy is the a-hash one; the run read the b-hash one


async def test_a_report_an_earlier_save_already_shelved_is_not_moved_again(db, archive):
    name = f"Zz Shelved Ltd {tag()}"
    url = f"https://zz-shelved-{tag()}.example.org/annual.pdf"
    shelved = "funders/zz-shelved-ltd/2023-24-annual-report.pdf"
    snap = await one(db, "INSERT INTO source_snapshots (url, kind, text_hash, archive_key) "
                         "VALUES (%s, 'document', %s, %s) RETURNING id", url, "e" * 64, shelved)
    row = await research(db, name, [finding("identity", url, name=name)])
    await promote(db, {**row, "snapshot_ids": [snap["id"]]})
    doc = await one(db, "SELECT storage_path FROM documents WHERE source_url = %s", url)
    assert archive["moves"] == [] and doc["storage_path"] == f"source-archive/{shelved}"


async def test_a_name_already_taken_gets_a_suffix_and_a_failed_move_keeps_the_old_key(db, archive):
    archive.update(taken=True, move_ok=False)
    name = f"Zz Shelf Two Ltd {tag()}"
    url = f"https://zz-shelf2-{tag()}.example.org/annual.pdf"
    await promote(db, await research(db, name, [finding("identity", url, name=name)]))
    (src, dst), = archive["moves"]
    assert dst.endswith(f"report-{DIGEST[:8]}.pdf")
    doc = await one(db, "SELECT storage_path, doc_type FROM documents WHERE source_url = %s", url)
    assert doc["storage_path"] == f"source-archive/{src}" and doc["doc_type"] == "other"


async def test_a_staff_figure_without_its_cell_marker_is_held(db, monkeypatch):
    async def none(bucket, url):
        return None
    monkeypatch.setattr(promote_documents.storage, "archived_key", none)
    url = staff_sources.source_url(f"book-{tag()}.xlsx")
    dataset = await one(db, "INSERT INTO documents (doc_type, source_url, title, is_public) "
                            "VALUES ('source_dataset', %s, 'Staff dataset', false) RETURNING id", url)
    name = f"Zz Staff Ltd {tag()}"
    report = await promote(db, await research(db, name, [
        finding("identity", "https://x.example.org", name=name),
        finding("csr_year", url, fiscal_year="FY2023-24", total_spent=money(1)),
        finding("document", url, title="Team workbook", doc_type="other"),
    ]))
    assert report["entity"]["status"] == "added"
    assert not await one(db, "SELECT 1 FROM funder_csr_years WHERE funder_id = %s", report["entity"]["id"])
    assert any("held" == v["state"] for v in report["facts"].values())
    assert dataset["id"] not in [r["id"] for r in await rows(
        db, "SELECT id FROM documents WHERE funder_id = %s", report["entity"]["id"])]


async def test_an_ngo_metric_from_a_stronger_source_takes_the_row(db, monkeypatch):
    async def none(bucket, url):
        return None
    monkeypatch.setattr(promote_documents.storage, "archived_key", none)
    name = f"Zz Metric Org {tag()}"
    oid = await org(db, name)
    await db.execute("INSERT INTO metrics (org_id, name, value, source_type, evidence, source_url) "
                     "VALUES (%s, 'Girls enrolled', 100, 'aggregator', 'claimed', 'https://agg.example.org')", (oid,))
    url = "https://zz-metric.example.org/report"
    await promote(db, await research(db, name, [
        finding("org_identity", url, name=name, **DOC),
        finding("metric", url, name="Girls enrolled", value=150, **DOC)], kind="org"))
    row = await one(db, "SELECT value, source_type, source_url FROM metrics WHERE org_id = %s", oid)
    assert (float(row["value"]), row["source_type"], row["source_url"]) == (150, "org_document", url)


async def test_link_lines_matches_a_variant_and_ignores_a_missing_org(db):
    name = f"Zz Variant Trust {tag()}"
    oid = await org(db, name)
    fid = await funder(db, f"Zz Variant Giver {tag()}")
    line = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name) "
                         "VALUES (%s, 'partner', 'FY2022-23', %s) RETURNING id", fid, f"{name} (ZVT)")
    abroad = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, "
                           "recipient_country) VALUES (%s, 'partner', 'FY2022-23', %s, 'KE') RETURNING id", fid, name)
    assert await link(db, oid) == 1
    assert (await one(db, "SELECT partner_org_id FROM funder_activity WHERE id = %s", line["id"]))[
        "partner_org_id"] == oid
    assert (await one(db, "SELECT partner_org_id FROM funder_activity WHERE id = %s", abroad["id"]))[
        "partner_org_id"] is None
    assert await link(db, -1) == 0


async def test_link_lines_also_links_a_named_spend_line(db):
    name = f"Zz Spend Trust {tag()}"
    oid = await org(db, name)
    fid = await funder(db, f"Zz Spend Giver {tag()}")
    state = (await one(db, "SELECT id FROM locations WHERE kind = 'state' LIMIT 1"))["id"]
    insert = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, state_location_id) "
              "VALUES (%s, %s, 'FY2022-23', %s, %s) RETURNING id")
    spend = await one(db, insert, fid, "spend", name, None)
    footprint = await one(db, insert, fid, "footprint", name, state)
    assert await link(db, oid) == 1
    linked = {r["id"]: r["partner_org_id"] for r in await rows(
        db, "SELECT id, partner_org_id FROM funder_activity WHERE id = ANY(%s)", [spend["id"], footprint["id"]])}
    assert linked == {spend["id"]: oid, footprint["id"]: None}


async def test_link_lines_leaves_a_loan_and_an_unnamed_spend_line(db):
    name = f"Zz Loan Trust {tag()}"
    oid = await org(db, name)
    fid = await funder(db, f"Zz Loan Giver {tag()}")
    insert = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, flow_type) "
              "VALUES (%s, 'spend', %s, %s, %s) RETURNING id")
    grant = await one(db, insert, fid, "FY2021-22", name, "grant")
    loan = await one(db, insert, fid, "FY2022-23", name, "loan")
    unnamed = await one(db, insert, fid, "FY2023-24", None, None)
    assert await link(db, oid) == 1
    linked = {r["id"]: r["partner_org_id"] for r in await rows(
        db, "SELECT id, partner_org_id FROM funder_activity WHERE id = ANY(%s)",
        [grant["id"], loan["id"], unnamed["id"]])}
    assert linked == {grant["id"]: oid, loan["id"]: None, unnamed["id"]: None}


async def link(db, org_id: int) -> int:
    return (await link_lines(db, [org_id], apply=True)).total()


async def csr1_org(db, name: str, csr1: str) -> int:
    oid = await org(db, name)
    await db.execute("INSERT INTO org_identifiers (org_id, id_type, id_value, status) VALUES (%s, 'csr1', %s, "
                     "'registered')", (oid, csr1))
    return oid


async def test_link_lines_matches_the_csr1_not_the_name(db):
    csr1 = f"CSR000Z{tag()[:5].upper()}"
    oid = await csr1_org(db, f"Zz Csr Trust {tag()}", csr1)
    fid = await funder(db, f"Zz Csr Giver {tag()}")
    insert = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_csr1) "
              "VALUES (%s, 'partner', 'FY2022-23', %s, %s) RETURNING id")
    same = await one(db, insert, fid, f"Zz Other Spelling {tag()}", f" {csr1.lower()} ")
    other = await one(db, insert, fid, f"Zz Another Spelling {tag()}", f"{csr1}9")
    assert await link(db, oid) == 1
    linked = {r["id"]: r["partner_org_id"] for r in await rows(
        db, "SELECT id, partner_org_id FROM funder_activity WHERE id = ANY(%s)", [same["id"], other["id"]])}
    assert linked == {same["id"]: oid, other["id"]: None}


async def test_a_partner_line_links_by_its_csr1_at_write_time(db):
    csr1 = f"CSR000Z{tag()[:5].upper()}"
    oid = await csr1_org(db, f"Zz Csr Society {tag()}", csr1)
    name, url = f"Zz Csr Company {tag()}", f"https://zz-csr-{tag()}.example.org/report.pdf"
    report = await promote(db, await research(db, name, [
        finding("identity", url, name=name),
        finding("partner", url, fiscal_year="FY2023-24", partner_name=f"Zz Spelt Otherwise {tag()}",
                partner_csr1=csr1, amount=money(0.5))]))
    line = await one(db, "SELECT partner_org_id FROM funder_activity WHERE funder_id = %s AND kind = 'partner'",
                     report["entity"]["id"])
    assert line["partner_org_id"] == oid


async def test_a_csr1_row_with_no_number_links_no_line(db):
    oid = await org(db, f"Zz Pending Trust {tag()}")
    await db.execute("INSERT INTO org_identifiers (org_id, id_type, id_value, status) VALUES (%s, 'csr1', NULL, "
                     "'applied')", (oid,))
    fid = await funder(db, f"Zz Pending Giver {tag()}")
    line = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name) "
                         "VALUES (%s, 'partner', 'FY2022-23', %s) RETURNING id", fid, f"Zz Unrelated {tag()}")
    await link(db, oid)
    assert (await one(db, "SELECT partner_org_id FROM funder_activity WHERE id = %s", line["id"]))[
        "partner_org_id"] is None


async def test_a_line_whose_csr1_is_another_orgs_does_not_link_by_name(db):
    name = f"Zz Same Name Trust {tag()}"
    oid = await csr1_org(db, name, f"CSR000Z{tag()[:5].upper()}")
    fid = await funder(db, f"Zz Name Giver {tag()}")
    line = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_csr1) "
                         "VALUES (%s, 'partner', 'FY2022-23', %s, 'CSR000ZOTHER') RETURNING id", fid, name)
    assert await link(db, oid) == 0
    report = await promote(db, await research(db, f"Zz Name Company {tag()}", [
        finding("identity", "https://zz-name.example.org/r.pdf", name=f"Zz Name Company {tag()}"),
        finding("partner", "https://zz-name.example.org/r.pdf", fiscal_year="FY2023-24", partner_name=name,
                partner_csr1="CSR000ZOTHER", amount=money(0.5))]))
    written_line = await one(db, "SELECT partner_org_id FROM funder_activity WHERE funder_id = %s AND kind = "
                                 "'partner'", report["entity"]["id"])
    assert written_line["partner_org_id"] is None
    assert line["id"]


async def test_re_research_after_a_csr1_link_writes_no_second_line(db):
    csr1 = f"CSR000Z{tag()[:5].upper()}"
    name, url = f"Zz Again Company {tag()}", f"https://zz-again-{tag()}.example.org/report.pdf"
    findings = [finding("identity", url, name=name),
                finding("partner", url, fiscal_year="FY2023-24", partner_name=f"Zz Spelt Otherwise {tag()}",
                        partner_csr1=csr1, amount=money(0.5))]
    fid = (await promote(db, await research(db, name, findings)))["entity"]["id"]
    oid = await csr1_org(db, f"Zz Again Society {tag()}", csr1)
    assert await link(db, oid) == 1
    await promote(db, await research(db, name, findings))
    lines = await rows(db, "SELECT partner_org_id FROM funder_activity WHERE funder_id = %s AND kind = 'partner'", fid)
    assert [r["partner_org_id"] for r in lines] == [oid]


async def test_csr1_spacing_and_punctuation_do_not_matter(db):
    oid = await csr1_org(db, f"Zz Format Society {tag()}", "CSR00012345")
    fid = await funder(db, f"Zz Format Giver {tag()}")
    line = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_csr1) "
                         "VALUES (%s, 'partner', 'FY2022-23', %s, 'CSR-0001 2345') RETURNING id", fid, f"Zz Spelt {tag()}")
    assert await link(db, oid) == 1
    assert (await one(db, "SELECT partner_org_id FROM funder_activity WHERE id = %s", line["id"]))[
        "partner_org_id"] == oid
    name, url = f"Zz Format Company {tag()}", f"https://zz-format-{tag()}.example.org/report.pdf"
    report = await promote(db, await research(db, name, [
        finding("identity", url, name=name),
        finding("partner", url, fiscal_year="FY2023-24", partner_name=f"Zz Spelt Again {tag()}",
                partner_csr1="csr 00012345", amount=money(0.5))]))
    written = await one(db, "SELECT partner_org_id FROM funder_activity WHERE funder_id = %s AND kind = 'partner'",
                        report["entity"]["id"])
    assert written["partner_org_id"] == oid


async def test_re_research_links_an_unlinked_line_instead_of_writing_a_twin(db):
    csr1 = f"CSR000Z{tag()[:5].upper()}"
    name, url = f"Zz Twin Company {tag()}", f"https://zz-twin-{tag()}.example.org/report.pdf"
    spelt = f"Zz Twin Spelling {tag()}"
    findings = [finding("identity", url, name=name),
                finding("partner", url, fiscal_year="FY2023-24", partner_name=spelt,
                        partner_csr1=csr1, amount=money(0.5))]
    fid = (await promote(db, await research(db, name, findings)))["entity"]["id"]
    oid = await csr1_org(db, f"Zz Twin Society {tag()}", csr1)
    await promote(db, await research(db, name, findings))
    lines = await rows(db, "SELECT partner_name, partner_org_id FROM funder_activity "
                           "WHERE funder_id = %s AND kind = 'partner'", fid)
    assert [(r["partner_name"], r["partner_org_id"]) for r in lines] == [(spelt, oid)]


async def test_promoting_a_new_org_links_a_partner_line_by_the_csr1_it_files(db):
    csr1 = f"CSR000Z{tag()[:5].upper()}"
    fid = await funder(db, f"Zz First Save Giver {tag()}")
    line = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_csr1) "
                         "VALUES (%s, 'partner', 'FY2022-23', %s, %s) RETURNING id", fid, f"Zz Spelt {tag()}", csr1)
    name, url = f"Zz First Save Society {tag()}", f"https://zz-first-{tag()}.example.org/r.pdf"
    report = await promote(db, await research(db, name, [
        finding("org_identity", url, name=name, **DOC),
        finding("org_identifier", url, id_type="csr1", id_value=csr1, status="registered", **DOC)], kind="org"))
    got = await one(db, "SELECT partner_org_id FROM funder_activity WHERE id = %s", line["id"])
    assert got["partner_org_id"] == report["entity"]["id"]


async def test_a_new_ngo_naming_a_grant_its_funder_holds_unlinked_writes_no_twin(db):
    t = tag()
    name, url, gives = f"Zz Grant Society {t}", f"https://zz-grant-{t}.example.org/r.pdf", f"Zz Grant Giver {t}"
    fid = await funder(db, gives)
    early = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name) "
                          "VALUES (%s, 'partner', 'FY2023-24', %s) RETURNING id", fid, name)
    report = await promote(db, await research(db, name, [
        finding("org_identity", url, name=name, **DOC),
        finding("partner", url, fiscal_year="FY2023-24", funder_name=gives, partner_name=name, **DOC)], kind="org"))
    lines = await rows(db, "SELECT id, partner_org_id FROM funder_activity WHERE funder_id = %s AND kind = 'partner'",
                       fid)
    assert [(r["id"], r["partner_org_id"]) for r in lines] == [(early["id"], report["entity"]["id"])]


async def test_a_new_ngo_adopts_a_same_name_line_the_matcher_cannot_link_rather_than_write_a_twin(db):
    t = tag()
    name, url, gives = f"Zz Tied Society {t}", f"https://zz-tied-{t}.example.org/r.pdf", f"Zz Tied Giver {t}"
    await org(db, name)
    ours = await org(db, name)
    fid = await funder(db, gives)
    early = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name) "
                          "VALUES (%s, 'partner', 'FY2023-24', %s) RETURNING id", fid, name)
    row = await research(db, name, [
        finding("org_identity", url, name=name, **DOC),
        finding("partner", url, fiscal_year="FY2023-24", funder_name=gives, partner_name=name,
                project_name="Zz Tied Project", **DOC)], kind="org")
    await db.execute("UPDATE entity_research SET resolved_org_id = %s WHERE id = %s", (ours, row["id"]))
    report = await promote(db, row)
    assert report["entity"]["id"] == ours
    lines = await rows(db, "SELECT id, partner_org_id FROM funder_activity WHERE funder_id = %s AND kind = 'partner'",
                       fid)
    assert [(r["id"], r["partner_org_id"]) for r in lines] == [(early["id"], ours)]


async def test_a_new_ngo_never_adopts_an_abroad_line_nor_one_whose_csr1_another_org_holds(db):
    t = tag()
    name, url, gives = f"Zz Tied Trust {t}", f"https://zz-tied-{t}.example.org/r.pdf", f"Zz Tied Funder {t}"
    theirs = await org(db, name)
    await db.execute("INSERT INTO org_identifiers (org_id, id_type, id_value, status) VALUES (%s, 'csr1', %s, "
                     "'registered')", (theirs, f"CSR00Z{t[:6].upper()}"))
    ours = await org(db, name)
    fid = await funder(db, gives)
    insert = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, recipient_country, partner_csr1, "
              "designation) VALUES (%s, 'partner', 'FY2023-24', %s, %s, %s, %s) RETURNING id")
    early = await one(db, insert, fid, name, None, None, None)
    abroad = await one(db, insert, fid, name, "KE", None, "abroad")
    other = await one(db, insert, fid, name, None, f"csr00z{t[:6]}", "other")
    row = await research(db, name, [
        finding("org_identity", url, name=name, **DOC),
        finding("partner", url, fiscal_year="FY2023-24", funder_name=gives, partner_name=name,
                project_name="Zz Tied Project", **DOC)], kind="org")
    await db.execute("UPDATE entity_research SET resolved_org_id = %s WHERE id = %s", (ours, row["id"]))
    await promote(db, row)
    lines = await rows(db, "SELECT id, partner_org_id FROM funder_activity WHERE funder_id = %s AND kind = 'partner' "
                           "ORDER BY id", fid)
    assert [(r["id"], r["partner_org_id"]) for r in lines] == [(early["id"], ours), (abroad["id"], None),
                                                               (other["id"], None)]


async def test_a_name_two_orgs_hold_links_neither_and_a_dry_run_writes_nothing(db):
    t = tag()
    first, second = await org(db, f"Zz Twin Name {t}"), await org(db, f"Zz Twin Name {t}")
    solo = await org(db, f"Zz Solo Name {t}")
    fid = await funder(db, f"Zz Twin Giver {t}")
    insert = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name) "
              "VALUES (%s, 'partner', 'FY2022-23', %s) RETURNING id")
    twin, single = await one(db, insert, fid, f"Zz Twin Name {t}"), await one(db, insert, fid, f"Zz Solo Name {t}")
    assert await link(db, first) == 0 and await link(db, second) == 0
    counts = await link_lines(db)
    assert counts["linked: exact"] >= 1 and counts["unlinked: proposed only"] >= 1
    assert (await one(db, "SELECT partner_org_id FROM funder_activity WHERE id = %s", single["id"]))[
        "partner_org_id"] is None
    await link_lines(db, apply=True)
    linked = {r["id"]: r["partner_org_id"] for r in await rows(
        db, "SELECT id, partner_org_id FROM funder_activity WHERE id = ANY(%s)", [twin["id"], single["id"]])}
    assert linked == {twin["id"]: None, single["id"]: solo}


async def test_a_fuzzy_funder_link_adds_no_alias(db):
    t = tag()
    held = await funder(db, f"Zz Acmeq Engineering Corporation Limited {t}")
    name = f"M/s Zz Acmeq Engg Corpn Ltd {t}"
    report = await promote(db, await research(db, name, [finding("identity", "https://x.example.org", name=name)]))
    assert report["entity"]["id"] == held
    assert name not in ((await one(db, "SELECT aliases FROM funders WHERE id = %s", held))["aliases"] or [])
