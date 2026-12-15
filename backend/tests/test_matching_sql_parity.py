"""Funder Match's set-based queries return exactly what the per-line queries they replaced returned."""

from __future__ import annotations

import importlib.util
from collections import Counter
from pathlib import Path

import pytest

from app.db.pool import set_caller
from app.repositories import matching
from tests.test_cov_matching_repo import _caller, _state, _tag
from tests.test_cov_promote import funder, tag

pytestmark = pytest.mark.integration

# The replaced queries live in the bench, which runs the same comparison on production.
_BENCH = importlib.util.spec_from_file_location(
    "bench_match_load", Path(__file__).resolve().parents[2] / "scripts" / "bench_match_load.py")
bench = importlib.util.module_from_spec(_BENCH)
_BENCH.loader.exec_module(bench)
LINE = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, theme_tag_id, csr_sector_id, domain_tag_id, "
        "classified_by, source_key, external_ref, project_name, flow_type, recipient_country, is_public, "
        "state_location_id, duplicate_of) VALUES (%s, 'spend', %s, %s, %s, %s, %s, 'report', %s, %s, %s, %s, %s, %s, "
        "%s, %s) RETURNING id")


async def _bag(db, sql: str, ids: list[int] | None) -> Counter:
    return Counter(tuple(r.values()) for r in await (await db.execute(sql, {"ids": ids})).fetchall())


async def _edge_funders(db) -> list[int]:
    """Every case the rewrite could get wrong: loans, a 990, rows outside India, hidden lines."""
    sub = await _tag(db, "sub_theme-vocational-foundational")
    clause = await _tag(db, "csr-rural-development")
    domain = await _tag(db, "domain-health")
    assam = await _state(db, "Assam")
    plain, hidden = await funder(db, f"Zz Parity {tag()}"), await funder(db, f"Zz Parity Hidden {tag()}",
                                                                         registry_status="hidden")

    async def line(fid, year, amount, source, *, theme=None, sector=None, dom=None, flow=None, country=None,
                   public=True, dup=None):
        row = await (await db.execute(LINE, (fid, year, amount, theme, sector, dom, source, f"zz-{tag()}", source,
                                             flow, country, public, assam, dup))).fetchone()
        return row["id"]

    # Each line that counts or not carries a sub-theme no other line has, so a wrong call changes the tags.
    s = [r["id"] for r in await (await db.execute(
        "SELECT id FROM tags WHERE kind = 'sub_theme' AND id <> %s ORDER BY id LIMIT 5", (sub,))).fetchall()]
    if len(s) < 5:
        pytest.skip("taxonomy not seeded (sub-themes)")
    for fid in (plain, hidden):
        await line(fid, "FY2020-21", 7, "iati_d_portal", flow="loan")            # a loan never ranks
        await line(fid, "FY2020-21", 8, "mca_csr", sector=clause)                # so MCA is the best that year
        await line(fid, "FY2020-21", 9, "research", theme=s[0])                  # outranked, and not counted
        await line(fid, "FY2021-22", 10, "irs990pf", sector=clause)
        await line(fid, "FY2021-22", 11, "research", theme=s[1], dom=domain)     # 990 is not complete: counts
        await line(fid, "FY2022-23", 12, "research", theme=s[2], country="US")   # outside India
        first = await line(fid, "FY2022-23", 13, "iati_d_portal", theme=sub)
        await line(fid, "FY2022-23", 13, "mca_csr", sector=clause, dup=first)    # repeats a filed grant
        await line(fid, "FY2023-24", 14, "mca_csr", sector=clause, public=False)  # internal: staff-only
        await line(fid, "FY2023-24", 15, "research", theme=s[3])                 # counts only for a member
        await line(fid, "FY2024-25", None, "mca_csr", sector=clause)            # no amount: complete, never ranks
        await line(fid, "FY2024-25", 16, "research", theme=s[4])
    await db.execute("INSERT INTO funder_tags (funder_id, tag_id, role, tagged_by) VALUES (%s, %s, 'stated', "
                     "'sangam-import')", (plain, domain))
    return [plain, hidden]


@pytest.mark.parametrize("who", ["owner", "member", "staff"])
@pytest.mark.parametrize("query", ["TAGS", "BREADTH", "SPEND"])
async def test_each_rewritten_query_returns_what_the_old_one_did(db, query, who):
    fids = await _edge_funders(db)
    if who != "owner":
        await set_caller(db, *await _caller(db, staff=who == "staff"))
    new = getattr(matching, query)
    for ids in (fids, fids[:1], None):
        old_rows, new_rows = await _bag(db, bench.OLD[query], ids), await _bag(db, new, ids)
        assert new_rows == old_rows, (ids, old_rows - new_rows, new_rows - old_rows)
    assert await _bag(db, new, fids)  # the fixture reached the query, so the comparison was not of two empties
