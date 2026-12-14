"""link.resolve_partner: which Registry organisation a funder's partner line names, through the entity matcher."""

from __future__ import annotations

import pytest

from app.ingest.catalog.link import partner_org, recheck, resolve_partner
from tests.test_cov_promote import funder, org, tag

pytestmark = pytest.mark.integration


async def with_csr1(db, name: str, csr1: str) -> int:
    oid = await org(db, name)
    await db.execute("INSERT INTO org_identifiers (org_id, id_type, id_value, status) VALUES (%s, 'csr1', %s, "
                     "'registered')", (oid, csr1))
    return oid


def number() -> str:
    return f"CSR00Z{tag()[:6].upper()}"


async def test_a_csr1_held_by_one_org_links_whatever_the_name(db):
    csr1 = number()
    oid = await with_csr1(db, f"Zz River Trust {tag()}", csr1)
    assert await resolve_partner(db, f"Zz Spelt Otherwise {tag()}", csr1.lower()) == (oid, "identifier")


async def test_a_csr1_that_differs_from_the_orgs_rules_that_org_out(db):
    name = f"Zz River Trust {tag()}"
    await with_csr1(db, name, number())
    assert await resolve_partner(db, name, number()) == (None, "org's csr1 differs")


async def test_a_csr1_no_org_holds_still_links_by_name_to_an_org_without_one(db):
    name = f"Zz Hill Society {tag()}"
    oid = await org(db, name)
    assert await resolve_partner(db, name, number()) == (oid, "exact")
    assert await partner_org(db, name, None) == (oid, name)


async def test_an_alias_and_a_lines_bracketed_name_link(db):
    t = tag()
    oid = await org(db, f"Zz Better Livelihoods {t}", aliases=[f"ZBL{t}"])
    assert await resolve_partner(db, f"ZBL{t}", None) == (oid, "alias")
    assert (await resolve_partner(db, f"Zz Better Livelihoods {t} (ZBL{t})", None))[0] == oid


async def test_a_chapter_line_links_to_that_chapter_not_the_parent(db):
    t = tag()
    parent = await org(db, f"Zz Example Trust {t}")
    north = await org(db, f"Zz Example Trust {t} (North)")
    assert (await resolve_partner(db, f"Zz Example Trust {t} (North)", None))[0] == north
    assert (await resolve_partner(db, f"Zz Example Trust {t}", None))[0] == parent


async def test_a_name_two_orgs_hold_only_proposes(db):
    name = f"Zz Twin Trust {tag()}"
    await org(db, name)
    await org(db, name)
    assert await resolve_partner(db, name, None) == (None, "proposed only")


async def test_a_spelling_the_scorer_settles_links(db):
    t = tag()
    oid = await org(db, f"Zz Acmeq Engineering Corporation Limited {t}")
    assert (await resolve_partner(db, f"M/s Zz Acmeq Engg Corpn Ltd {t}", None))[0] == oid


async def test_no_name_and_no_csr1_link_nothing(db):
    assert await resolve_partner(db, None, None) == (None, "no match")
    assert await resolve_partner(db, "  ", number()) == (None, "no match")
    assert await partner_org(db, f"Zz Nobody Holds This {tag()}", None) is None


async def test_recheck_tries_the_canonical_name_as_linking_does(db):
    t = tag()
    oid = await org(db, f"Zz Canon Trust {t}")
    fid = await funder(db, f"Zz Canon Giver {t}")
    line = (await (await db.execute(
        "INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_canonical, partner_org_id) "
        "VALUES (%s, 'partner', 'FY2023-24', %s, %s, %s) RETURNING id", (fid, f"Zz Spelt Unknown {t}", f"Zz Canon Trust {t}", oid)))
        .fetchone())["id"]
    assert line not in [r["id"] for r, _, _ in await recheck(db, [oid])]
