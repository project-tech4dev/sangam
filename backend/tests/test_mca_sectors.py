"""MCA filed sectors become clause tags for a funder with no theme, and give way to research's own."""

from __future__ import annotations

import json
import os

import psycopg
import pytest
from psycopg.rows import dict_row

from app.ingest.catalog.writer_funder import write_funder_tag
from app.ingest.funder_data import sectors
from app.ingest.pool import queue

DSN = os.environ.get("TEST_DATABASE_URL", "postgresql://sangam:sangam@localhost:5433/sangam")


def test_every_name_maps_to_a_clause_or_is_excluded():
    assert sectors.clause_of("  Training to promote Sports ") == "csr-sports"
    assert sectors.clause_of("senior citizens welfare") == "csr-gender-equality-and-inequality"
    assert sectors.clause_of("education_livelihood") == "csr-education-and-livelihoods"
    for name in ("nec/not mentioned", "other", "prime minister's national relief fund",
                 "other central government funds", "swachh bharat kosh", "clean ganga fund", "unheard of"):
        assert sectors.clause_of(name) is None


class Rollback(Exception):
    pass


async def _run(check, signals) -> None:
    try:
        conn = await psycopg.AsyncConnection.connect(DSN, connect_timeout=3, row_factory=dict_row, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("no Postgres on :5433")
    async with conn:
        try:
            async with conn.transaction():
                fid = (await (await conn.execute(
                    "INSERT INTO funders (slug, name) VALUES ('zz-sector-funder', 'Zz Sector Funder') RETURNING id"
                )).fetchone())["id"]
                for i, sig in enumerate(signals):
                    await conn.execute(
                        "INSERT INTO funder_pool (pool_funder_id, category, name, rank_in_category, funder_id, signals) "
                        "VALUES (%s, 'zz_test', 'Zz Sector Funder', %s, %s, %s::jsonb)",
                        (f"zz-sector-{i}", i + 1, fid, json.dumps(sig)))
                await check(conn, fid)
                raise Rollback
        except Rollback:
            pass


async def _ours(conn, fid) -> set[str]:
    rows = await (await conn.execute(
        "SELECT t.slug FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id WHERE ft.funder_id = %s AND ft.tagged_by = %s",
        (fid, sectors.TAGGER))).fetchall()
    return {r["slug"] for r in rows}


async def _tag(conn, fid, kind, slug=None) -> None:
    await conn.execute(
        "INSERT INTO funder_tags (funder_id, tag_id, role, is_inferred, tagged_by) "
        "SELECT %s, id, 'primary', true, 'sangam-import' FROM tags WHERE kind = %s AND status <> 'deprecated' "
        "AND (%s::text IS NULL OR slug = %s) ORDER BY id LIMIT 1", (fid, kind, slug, slug))

@pytest.mark.integration
async def test_a_funder_with_no_theme_gets_the_clauses_of_both_pool_rows():
    async def check(conn, fid):
        assert await sectors.sync(conn, fid) == 3
        assert await _ours(conn, fid) == {"csr-education-and-livelihoods", "csr-sports", "csr-hunger-poverty-health"}
        assert await sectors.sync(conn, fid) == 0  # a rerun adds nothing
        assert await _ours(conn, fid) == {"csr-education-and-livelihoods", "csr-sports", "csr-hunger-poverty-health"}

    await _run(check, [{"themes": ["Education", "Training to promote sports", "nec/not mentioned"]},
                       {"themes": ["health care", "education"]}])


@pytest.mark.integration
async def test_a_funder_with_a_theme_gets_none():
    async def check(conn, fid):
        await _tag(conn, fid, "sub_theme")
        assert await sectors.sync(conn, fid) == 0
        assert await _ours(conn, fid) == set()

    await _run(check, [{"themes": ["education"]}])


@pytest.mark.integration
async def test_a_theme_from_research_drops_ours_and_leaves_its_own():
    async def check(conn, fid):
        await sectors.sync(conn, fid)
        assert await _ours(conn, fid)
        await _tag(conn, fid, "csr_sector", "csr-rural-development")  # research's own clause
        assert await sectors.sync(conn, fid) == -1
        assert await _ours(conn, fid) == set()
        left = await (await conn.execute("SELECT count(*) AS n FROM funder_tags WHERE funder_id = %s", (fid,))).fetchone()
        assert left["n"] == 1

    await _run(check, [{"themes": ["sanitation"]}])


@pytest.mark.integration
async def test_a_theme_on_a_line_counts_as_a_theme():
    async def check(conn, fid):
        await conn.execute(
            "INSERT INTO funder_activity (funder_id, kind, fiscal_year, csr_sector_id) "
            "SELECT %s, 'spend', 'FY2023-24', id FROM tags WHERE slug = 'csr-rural-development'", (fid,))
        assert await sectors.sync(conn, fid) == 0

    await _run(check, [{"themes": ["education"]}])


@pytest.mark.integration
@pytest.mark.parametrize(("country", "flow"), [("US", "grant"), ("IN", "loan")])
async def test_a_line_match_does_not_read_is_not_a_theme(country, flow):
    async def check(conn, fid):
        await conn.execute(
            "INSERT INTO funder_activity (funder_id, kind, fiscal_year, csr_sector_id, recipient_country, flow_type) "
            "SELECT %s, 'spend', 'FY2023-24', id, %s, %s FROM tags WHERE slug = 'csr-rural-development'",
            (fid, country, flow))
        assert await sectors.sync(conn, fid) == 1

    await _run(check, [{"themes": ["education"]}])


@pytest.mark.integration
async def test_research_naming_our_clause_takes_it_over():
    async def check(conn, fid):
        await sectors.sync(conn, fid)
        sports = (await (await conn.execute("SELECT id FROM tags WHERE slug = 'csr-sports'")).fetchone())["id"]
        await write_funder_tag(conn, fid, sports, note="research")
        await _tag(conn, fid, "sub_theme")
        await sectors.sync(conn, fid)
        held = await (await conn.execute(
            "SELECT tagged_by FROM funder_tags WHERE funder_id = %s AND tag_id = %s", (fid, sports))).fetchone()
        assert held and held["tagged_by"] != sectors.TAGGER

    await _run(check, [{"themes": ["training to promote sports"]}])


@pytest.mark.integration
async def test_the_worker_linking_a_pool_row_tags_its_funder():
    async def check(conn, fid):
        row = await (await conn.execute(
            "INSERT INTO funder_pool (pool_funder_id, category, name, rank_in_category, ingest_status, locked_by, "
            "attempts, signals) VALUES ('zz-sector-new', 'zz_test', 'Zz Sector Funder', 9, 'running', 'w1', 1, "
            "'{\"themes\": [\"sanitation\"]}'::jsonb) RETURNING *")).fetchone()
        await queue.finish(conn, row, "done", funder_id=fid)
        assert await _ours(conn, fid) == {"csr-hunger-poverty-health"}

    await _run(check, [])


@pytest.mark.integration
async def test_the_list_names_only_the_funder_asked_for():
    async def check(conn, fid):
        await conn.execute("INSERT INTO funders (slug, name) VALUES ('zz-sector-other', 'Zz Sector Other')")
        rows = await (await conn.execute(sectors.WITHOUT, {"f": fid})).fetchall()
        assert [r["id"] for r in rows] == [fid]

    await _run(check, [{"themes": ["nec/not mentioned"]}])


@pytest.mark.integration
@pytest.mark.parametrize("signals", [
    [{"themes": ["nec/not mentioned", "swachh bharat kosh", "other"]}],
    [{}], [{"themes": "education"}], [{"themes": None}], [],
])
async def test_nothing_usable_gives_nothing(signals):
    async def check(conn, fid):
        assert await sectors.sync(conn, fid) == 0
        assert await _ours(conn, fid) == set()

    await _run(check, signals)


@pytest.mark.integration
async def test_a_null_among_the_filed_sectors_is_skipped():
    async def check(conn, fid):
        assert await sectors.sync(conn, fid) == 1
        assert await _ours(conn, fid) == {"csr-education-and-livelihoods"}

    await _run(check, [{"themes": ["education", None]}])


@pytest.mark.integration
async def test_the_catch_all_domain_is_not_a_theme():
    async def check(conn, fid):
        await sectors.sync(conn, fid)
        await _tag(conn, fid, "domain", "domain-others")
        line = await conn.execute(
            "INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, domain_tag_id, classified_by) "
            "SELECT %s, 'spend', 'FY2023-24', 1, id, 'report' FROM tags WHERE slug = 'domain-others'", (fid,))
        assert line.rowcount == 1
        assert await sectors.sync(conn, fid) == 0
        assert await _ours(conn, fid) == {"csr-education-and-livelihoods"}

    await _run(check, [{"themes": ["education"]}])


@pytest.mark.integration
async def test_a_domain_on_a_line_does_not_replace_the_filed_clause():
    async def check(conn, fid):
        await sectors.sync(conn, fid)
        await conn.execute(
            "INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, domain_tag_id, classified_by) "
            "SELECT %s, 'spend', 'FY2023-24', 1, id, 'project_name' FROM tags WHERE slug = 'domain-education'", (fid,))
        assert await sectors.sync(conn, fid) == 0
        assert await _ours(conn, fid) == {"csr-education-and-livelihoods"}

    await _run(check, [{"themes": ["education"]}])


@pytest.mark.integration
async def test_research_naming_a_clause_the_filed_lines_hold_leaves_it_to_spend():
    async def check(conn, fid):
        sports = (await (await conn.execute("SELECT id FROM tags WHERE slug = 'csr-sports'")).fetchone())["id"]
        await conn.execute("INSERT INTO funder_tags (funder_id, tag_id, role, is_inferred, tagged_by) "
                           "VALUES (%s, %s, 'secondary', true, 'activity-classifier')", (fid, sports))
        await write_funder_tag(conn, fid, sports, note="research")
        held = await (await conn.execute(
            "SELECT tagged_by, role FROM funder_tags WHERE funder_id = %s AND tag_id = %s", (fid, sports))).fetchone()
        assert (held["tagged_by"], held["role"]) == ("activity-classifier", "secondary")

    await _run(check, [])


@pytest.mark.integration
async def test_a_domain_tag_from_research_does_not_replace_the_filed_clause():
    async def check(conn, fid):
        await _tag(conn, fid, "domain", "domain-education")
        assert await sectors.sync(conn, fid) == 1
        assert await _ours(conn, fid) == {"csr-education-and-livelihoods"}

    await _run(check, [{"themes": ["education"]}])
