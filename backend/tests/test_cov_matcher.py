"""resolve_funder / resolve_org on rows built here: which step resolves a name, and when a person must decide."""

from __future__ import annotations

import pytest
from psycopg.types.json import Json

from app.ingest.catalog.matcher import resolve_funder, resolve_org
from tests.test_cov_promote import funder, org, tag

pytestmark = pytest.mark.integration
CIN = "L65920MH1994PLC080618"


async def test_a_cin_resolves_the_company_but_not_its_foundation(db):
    t = tag()
    company = await funder(db, f"Zz Cinco Bank Limited {t}", cin=CIN)
    assert (await resolve_funder(db, f"Zz Cinco Bank {t}", cin=CIN.lower())).entity_id == company
    found = await resolve_funder(db, f"Qq Cinco Welfare Foundation {tag()}", cin=CIN)
    assert found.method != "identifier" and found.entity_id != company


async def test_funder_alias_variant_website_and_boilerplate_steps(db):
    t = tag()
    aliased = await funder(db, f"Zz Long Formal Name {t}", aliases=[f"ZLF {t}"])
    assert (await resolve_funder(db, f"zlf {t}")).method == "alias"
    assert (await resolve_funder(db, f"Something Else Entirely {t} (ZLF {t})")).entity_id == aliased

    site = await funder(db, f"Zz Website Corp {t}", website=f"https://www.zz-site-{t}.example.org/home")
    hit = await resolve_funder(db, f"Zz Website Corporation {t}", website=f"http://zz-site-{t}.example.org")
    assert (hit.method, hit.entity_id) in (("website", site), ("boilerplate", site))

    plain = await funder(db, f"Zz Boiler Plate {t}")
    found = await resolve_funder(db, f"Zz Boiler Plate {t} Limited")
    assert (found.method, found.entity_id) == ("boilerplate", plain)


async def test_a_spelling_two_funders_share_resolves_neither(db):
    t = tag()
    await funder(db, f"Zz Twin One {t}", aliases=[f"Shared Zz {t}"])
    await funder(db, f"Zz Twin Two {t}", aliases=[f"Shared Zz {t}"])
    assert (await resolve_funder(db, f"Shared Zz {t}")).entity_id is None


async def test_a_company_and_its_foundation_sharing_a_site_do_not_merge(db):
    t = tag()
    await funder(db, f"Qq Sitey Industries {t}", website=f"https://qq-sitey-{t}.example.org")
    found = await resolve_funder(db, f"Zz Unrelated Welfare Trust {tag()}", website=f"https://qq-sitey-{t}.example.org")
    assert found.method != "website"


async def test_a_name_never_joins_two_funders_with_different_eins(db):
    t = tag()
    held = await funder(db, f"Zz Gupta Family Foundation {t}", external_ids=Json({"ein": "54-2048512"}))
    other = await resolve_funder(db, f"The Zz Gupta Family Foundation {t}", external_ids={"ein": "36-4139351"})
    # Never joined on its own, nor silently made a second funder: a person decides.
    assert other.entity_id is None and other.candidates[0]["id"] == held
    same = await resolve_funder(db, f"Zz Gupta Family Foundation {t}", external_ids={"ein": "54-2048512"})
    assert (same.method, same.entity_id) == ("identifier", held)
    # A funder that holds no EIN still matches by name, as an IATI placeholder does.
    bare = await funder(db, f"Zz Hewlett Placeholder {t}", external_ids=Json({"iati_org_id": "US-EIN-941655673"}))
    found = await resolve_funder(db, f"Zz Hewlett Placeholder {t}", external_ids={"ein": "94-1655673"})
    assert (found.method, found.entity_id) == ("exact", bare)


async def test_a_second_iati_org_id_does_not_split_a_funder(db):
    t = tag()
    held = await funder(db, f"Zz Legacy Ministry {t}", external_ids=Json({"iati_org_id": "XM-OLD-1"}))
    found = await resolve_funder(db, f"Zz Legacy Ministry {t}", external_ids={"iati_org_id": "XM-NEW-1"})
    assert (found.method, found.entity_id) == ("exact", held)


async def test_a_name_two_funders_share_is_proposed_never_picked(db):
    t = tag()
    first = await funder(db, f"Zz Hewlett Family Foundation {t}", external_ids=Json({"ein": "11-1111111"}))
    second = await funder(db, f"Zz Hewlett Family Foundation {t}", external_ids=Json({"ein": "22-2222222"}))
    found = await resolve_funder(db, f"Zz Hewlett Family Foundation {t}")
    assert found.entity_id is None and {c["id"] for c in found.candidates} == {first, second}
    only = await resolve_funder(db, f"Zz Hewlett Family Foundation {t}", external_ids={"ein": "11-1111111"})
    assert (only.method, only.entity_id) == ("identifier", first)


async def test_a_resembling_funder_is_proposed_not_resolved(db):
    t = tag()
    stored = await funder(db, f"Zqvortex Harmony Holdings {t}")
    found = await resolve_funder(db, f"Zqvortex Harmonia Holdings {t}")
    assert found.method == "trigram" and found.entity_id is None and found.candidates[0]["id"] == stored
    assert (await resolve_funder(db, f"Qqxyzzy Plover Wombat {tag()}")).method == "none"


async def test_org_identifier_name_alias_variant_and_website_steps(db):
    t = tag()
    by_id = await org(db, f"Zz Numbered Org {t}")
    await db.execute("INSERT INTO org_identifiers (org_id, id_type, id_value, status) VALUES (%s, 'pan', %s, "
                     "'registered')", (by_id, f"PAN{t}"))
    await db.execute("INSERT INTO org_identifiers (org_id, id_type, id_value, status) VALUES (%s, 'reg_no', %s, "
                     "'registered')", (by_id, f"REG{t}"))
    assert (await resolve_org(db, "anything", {"pan": f"pan{t}"})).entity_id == by_id
    assert (await resolve_org(db, f"Qq Other {tag()}", {"reg_no": f"REG{t}"})).method != "identifier"

    named = await org(db, f"Zz Named Org {t}", aliases=[f"ZNO {t}"])
    assert (await resolve_org(db, f"zz named org {t}")).method == "exact"
    assert (await resolve_org(db, f"ZNO {t}")).entity_id == named
    assert (await resolve_org(db, f"Something Long {t} (ZNO {t})")).entity_id == named

    site = await org(db, f"Zz Site Org {t}", website=f"https://zz-orgsite-{t}.example.org")
    assert (await resolve_org(db, f"Qq Different {tag()}", website=f"zz-orgsite-{t}.example.org")).entity_id == site


async def test_org_normalised_name_boilerplate_shared_and_trigram(db):
    t = tag()
    dotted = await org(db, f"Zz Seva-Kendra {t}")
    assert (await resolve_org(db, f"Zz Seva Kendra {t}")).entity_id == dotted

    plain = await org(db, f"Zz Gramin Vikas {t}")
    # an org and its society are proposed, never linked by name
    society = await resolve_org(db, f"Zz Gramin Vikas {t} Society")
    assert society.entity_id is None and society.candidates[0]["id"] == plain
    spelt = await resolve_org(db, f"Zz Grameen Vikaas {t}")  # Grameen/Gramin is under 88% alike: proposed
    assert spelt.entity_id is None and spelt.candidates[0]["id"] == plain

    await org(db, f"Zz Pair A {t}", aliases=[f"Zz Same Spelling {t}"])
    await org(db, f"Zz Pair B {t}", aliases=[f"Zz Same Spelling {t}"])
    assert (await resolve_org(db, f"Zz Same Spelling {t}")).entity_id is None

    near = await org(db, f"Zqvortex Harmony Sanstha {t}")
    found = await resolve_org(db, f"Zqvortex Harmonia Sanstha {t}")
    assert found.method == "trigram" and found.candidates[0]["id"] == near
    assert (await resolve_org(db, f"Qqxyzzy Plover Wombat {tag()}")).method == "none"


async def test_an_abbreviated_spelling_links_but_a_group_sibling_is_only_proposed(db):
    t = tag()
    held = await funder(db, f"Zz Acmeq Engineering Corporation Limited {t}")
    found = await resolve_funder(db, f"M/s Zz Acmeq Engg Corpn Ltd {t}")
    assert (found.method, found.entity_id) == ("boilerplate", held)
    await funder(db, f"Zzbrandq Steel Works {t}")
    assert (await resolve_funder(db, f"Zzbrandq Power Grid {t}")).entity_id is None


async def test_a_different_company_cin_blocks_a_name_link_and_a_moved_one_does_not(db):
    t = tag()
    held = await funder(db, f"Zz Cinq Motors Limited {t}", cin="L34102MH1985PLC099999")
    other = await resolve_funder(db, f"Zz Cinq Motors Ltd {t}", cin="U74999DL2010PTC201234")
    assert other.entity_id is None and other.candidates[0]["id"] == held
    moved = await resolve_funder(db, f"Zz Cinq Motors Ltd {t}", cin="L34102GJ1985PLC099999")
    assert (moved.method, moved.entity_id) == ("boilerplate", held)
    sibling = await resolve_funder(db, f"Zz Cinq Motors Ltd {t}", cin="L34102MH1985PLC012345")
    assert sibling.entity_id is None and sibling.candidates[0]["id"] == held


async def test_an_org_name_two_orgs_share_resolves_neither(db):
    t = tag()
    await org(db, f"Zz Twin Sanstha {t}")
    await org(db, f"Zz Twin Sanstha {t}")
    assert (await resolve_org(db, f"Zz Twin Sanstha {t}")).entity_id is None


async def test_a_name_two_orgs_hold_is_proposed_even_when_a_third_has_it_as_an_alias(db):
    t = tag()
    await org(db, f"Zz Seva Twin {t}")
    await org(db, f"Zz Seva Twin {t}")
    await org(db, f"Zz Other Body {tag()}", aliases=[f"Zz Seva Twin {t}"])
    found = await resolve_org(db, f"Zz Seva Twin {t}")
    assert found.entity_id is None and found.method == "trigram"


async def test_a_foundation_carrying_its_parents_cin_still_links_by_name(db):
    t = tag()
    held = await funder(db, f"Zz Vellorath Foundation {t}", cin="U85300MH2012NPL000001")
    found = await resolve_funder(db, f"Zz Velloraath Foundation {t}", cin="L99999MH1999PLC000002")
    assert found.entity_id == held


async def test_a_name_in_another_script_is_proposed_never_linked(db):
    held = await org(db, f"ज़ेडज़ेड कुमुदवन समिति {tag()}")
    found = await resolve_org(db, "ज़ेडज़ेड कुमुदवन समिति ट्रस्ट")
    assert found.entity_id is None and held in [c["id"] for c in found.candidates]
    t = tag()
    mixed = await org(db, f"Zzq Kumudvan {t}")
    found = await resolve_org(db, f"Zzq Kumudvan {t} सेवा")
    assert found.entity_id is None and mixed in [c["id"] for c in found.candidates]
    held = await org(db, f"Zzq Ambuvan {t} सेवा")
    found = await resolve_org(db, f"Zzq Ambuvan {t}")
    assert found.entity_id is None and held in [c["id"] for c in found.candidates]
