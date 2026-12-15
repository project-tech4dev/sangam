"""The restructured Registry query returns exactly what the one-index query it replaced returned, per role."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from app.db.pool import set_caller
from app.repositories import registry
from app.repositories.registry import Filters
from tests.test_registry_sql import _id, _state, world  # noqa: F401  (world is a fixture)

pytestmark = pytest.mark.integration

# The replaced query lives in the bench, which runs the same comparison on production.
_BENCH = importlib.util.spec_from_file_location(
    "bench_registry", Path(__file__).resolve().parents[2] / "scripts" / "bench_registry.py")
bench = importlib.util.module_from_spec(_BENCH)
_BENCH.loader.exec_module(bench)


@pytest.fixture
async def edges(db, world):  # noqa: F811
    """The cases a per-part rewrite could miscount: two sub-themes of one domain, a place known only as registered,
    a registered place beside one worked in, and a hidden funder."""
    t = world["t"]
    kerala, assam = await _state(db, f"Kerala {t}"), await _state(db, "Assam")
    domain = (await (await db.execute("SELECT id FROM tags WHERE slug = %s", (f"d-{t}",))).fetchone())["id"]
    subs = [await _id(db, "INSERT INTO tags (slug, label, kind, parent_id) VALUES (%s, %s, 'sub_theme', %s)",
                      (f"st{i}-{t}", f"Sub {i}", domain)) for i in (1, 2)]
    twice = await _id(db, "INSERT INTO orgs (slug, name) VALUES (%s, %s)", (f"tw-{t}", f"Twice {t}"))
    await db.execute("INSERT INTO org_tags (org_id, tag_id) VALUES (%s, %s), (%s, %s)",
                     (twice, subs[0], twice, subs[1]))
    await db.execute("INSERT INTO org_locations (org_id, location_id, role) VALUES (%s, %s, 'registered')",
                     (twice, kerala))
    both = await _id(db, "INSERT INTO orgs (slug, name) VALUES (%s, %s)", (f"bo-{t}", f"Both {t}"))
    await db.execute("INSERT INTO org_locations (org_id, location_id, role) VALUES (%s, %s, 'registered'), "
                     "(%s, %s, 'operates')", (both, kerala, both, assam))
    await _id(db, "INSERT INTO funders (slug, name, registry_status) VALUES (%s, %s, 'hidden')",
              (f"h-{t}", f"Hidden {t}"))
    return {**world, "theme": f"Dom {t}", "kerala": f"Kerala {t}"}


def _cases(w) -> list[tuple[Filters, int]]:
    t = w["t"]
    return [(f, offset) for f in (
        Filters(), Filters(kind="org"), Filters(kind="funder"), Filters(theme=w["theme"]),
        Filters(population=f"Pop {t}"), Filters(sdg=w["sdg"]), Filters(where="ne"), Filters(where="out"),
        Filters(where=w["kerala"]), Filters(kind="funder", ftype="csr_foundation"),
        Filters(kind="funder", approach="open"), Filters(kind="funder", approach="invites"),
        Filters(theme=w["theme"], where="out"), Filters(theme=w["theme"], population=f"Pop {t}", sdg=w["sdg"]),
        Filters(theme=w["theme"], where="ne", q=t), Filters(q=t), Filters(q=f"kerala {t}"), Filters(q="zz-no-such-word"),
    ) for offset in (0, 2)]


async def _answer(db, who: str, sql: str, params: dict) -> tuple:
    async with db.transaction(force_rollback=True):
        if who == "anon":
            await set_caller(db, "anon", json.dumps({"role": "anon"}))
        return bench.answer(await (await db.execute(sql, params)).fetchone())


@pytest.mark.parametrize("who", ["owner", "anon"])
async def test_every_filter_gives_the_old_page_total_and_dropdowns(db, edges, who):
    for f, offset in _cases(edges):
        paging = {"limit": 2, "offset": offset, "with_facets": offset == 0}
        (o_sql, o_p), (n_sql, n_p) = bench.old_sql(f, None), registry.registry_sql(f, None)
        old, new = await _answer(db, who, o_sql, {**o_p, **paging}), await _answer(db, who, n_sql, {**n_p, **paging})
        assert new == old, (who, f, offset)


async def test_a_registrations_filter_gives_the_old_page(db, edges):
    reg_ids = [(await (await db.execute("SELECT id FROM orgs WHERE slug = %s", (f"a-{edges['t']}",))).fetchone())["id"]]
    f = Filters(kind="org", reg="fcra")
    paging = {"limit": 30, "offset": 0, "with_facets": True}
    (o_sql, o_p), (n_sql, n_p) = bench.old_sql(f, reg_ids), registry.registry_sql(f, reg_ids)
    assert await _answer(db, "owner", n_sql, {**n_p, **paging}) == await _answer(db, "owner", o_sql, {**o_p, **paging})

