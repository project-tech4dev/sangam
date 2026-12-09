"""MCA filed sectors become clause tags for a funder with no theme, and give way to research's own."""

from __future__ import annotations

import json
import os

import psycopg
import pytest
from psycopg.rows import dict_row

from app.ingest.funder_data import sectors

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
@pytest.mark.parametrize("signals", [
    [{"themes": ["nec/not mentioned", "swachh bharat kosh", "other"]}],
    [{}], [{"themes": "education"}], [{"themes": None}], [],
])
async def test_nothing_usable_gives_nothing(signals):
    async def check(conn, fid):
        assert await sectors.sync(conn, fid) == 0
        assert await _ours(conn, fid) == set()

    await _run(check, signals)
