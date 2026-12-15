"""The Funder Match reader on rows built here: what each side's profile carries, and who may save a run."""

from __future__ import annotations

import json
import uuid

import pytest

from app.core.security import CurrentUser, _db_identity
from app.matching.rules import Themes
from app.repositories import matching
from tests.test_cov_promote import funder, one, org, tag
from tests.test_storage import _PoolOf

pytestmark = pytest.mark.integration
POLICY = ("## Statutory\n\nRegistered under 12A.\n\n## Its own bar\n\nThree years of accounts.\n\n"
          "Works in two states.\n\n## Disqualifiers\n\nPolitical bodies.")


async def _tag(db, slug: str) -> int:
    row = await one(db, "SELECT id FROM tags WHERE slug = %s", slug)
    if row is None:
        pytest.skip(f"taxonomy not seeded ({slug})")
    return row["id"]


async def _state(db, name: str) -> int:
    return (await one(db, "SELECT id FROM locations WHERE kind = 'state' AND name = %s", name))["id"]


async def _profiles(db):
    sub = await _tag(db, "sub_theme-vocational-foundational")
    women = await _tag(db, "population-women")
    domain = await _tag(db, "domain-health")
    assam, bihar = await _state(db, "Assam"), await _state(db, "Bihar")

    oid = await org(db, f"Zz Match Org {tag()}")
    await db.execute("INSERT INTO org_locations (org_id, location_id) VALUES (%s, %s)", (oid, assam))
    await db.execute("INSERT INTO org_tags (org_id, tag_id) VALUES (%s, %s)", (oid, women))
    pid = (await one(db, "INSERT INTO programs (org_id, name) VALUES (%s, 'Skills') RETURNING id", oid))["id"]
    await db.execute("INSERT INTO program_tags (program_id, tag_id) VALUES (%s, %s)", (pid, sub))
    await db.execute("INSERT INTO programs (org_id, name) VALUES (%s, 'Untagged')", (oid,))
    await db.execute("INSERT INTO org_identifiers (org_id, id_type, id_value, status) VALUES (%s, '12a', %s, "
                     "'registered')", (oid, f"12A{tag()}"))
    for year, income in (("FY2022-23", 100), ("FY2023-24", None)):
        await db.execute("INSERT INTO org_financials (org_id, fiscal_year, total_income, is_audited) "
                         "VALUES (%s, %s, %s, true)", (oid, year, income))
    await db.execute("INSERT INTO documents (org_id, doc_type, source_url) VALUES (%s, 'audit_report', %s)",
                     (oid, f"https://zz-{tag()}.example.org/a.pdf"))

    fid = await funder(db, f"Zz Match Funder {tag()}", funder_type="csr_foundation", grant_size_min=1e5,
                       grant_size_max=1e6)
    await db.execute("INSERT INTO funder_locations (funder_id, location_id, role) VALUES (%s, %s, 'registered'), "
                     "(%s, %s, 'funds')", (fid, bihar, fid, assam))
    await db.execute("INSERT INTO funder_tags (funder_id, tag_id) VALUES (%s, %s)", (fid, sub))
    await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, state_location_id) "
                     "VALUES (%s, 'footprint', 'FY2023-24', %s)", (fid, assam))
    spend = await one(db, "INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, domain_tag_id, "
                          "classified_by, partner_org_id, partner_name, project_name) VALUES (%s, 'spend', "
                          "'FY2023-24', 500, %s, 'report', %s, 'Zz', 'Skills') RETURNING id", fid, domain, oid)
    await db.execute("INSERT INTO documents (funder_id, doc_type, source_url, content_md) VALUES (%s, "
                     "'funder_eligibility', %s, %s)",
                     (fid, f"https://zz-{tag()}.example.org/policy", POLICY))
    other = await funder(db, f"Zz Other Funder {tag()}")
    return oid, fid, other, spend["id"], {"sub": sub, "assam": assam, "bihar": bihar}


async def test_both_sides_of_a_match_are_read_with_their_themes_places_and_bars(db):
    oid, fid, other, spend, ids = await _profiles(db)
    tax = await matching._taxonomy(db)
    await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_org_id, "
                     "recipient_country) VALUES (%s, 'partner', 'FY2023-24', 'Zz Abroad', %s, 'KE')", (other, oid))

    org = await matching._org(db, oid, tax)
    assert org.location_ids == {ids["assam"]} and "population-women" in org.population
    assert "theme-skilling" in org.themes.themes and "domain-livelihoods" in org.themes.domains
    assert "csr-education-and-livelihoods" in org.themes.clauses
    assert [p.name for p in org.programs] == ["Skills", "Untagged"]
    assert org.identifiers["12a"][0].status == "registered"
    assert org.financials[0] == ("FY2023-24", True) and float(org.total_income) == 100
    assert org.doc_types == ["audit_report"] and [p.funder_id for p in org.partner_lines] == [fid]
    assert org.labels["population-women"]
    assert await matching._org(db, -1, tax) is None

    funders = {f.id: f for f in await matching._funders(db, [fid, other], tax)}
    f = funders[fid]
    assert f.registered_ids == {ids["bihar"]} and f.location_ids == {ids["assam"]}
    assert "theme-skilling" in f.themes.themes and "domain-health" in f.themes.domains
    assert f.spend == [(spend, "FY2023-24")]
    assert [text for _, text in f.bars] == ["Three years of accounts.", "Works in two states.", "Political bodies."]
    assert funders[other].spend == [] and funders[other].bars == []


async def test_load_reads_everything_in_one_read_only_transaction(db):
    oid, fid, _, _, _ = await _profiles(db)
    org, funders, places = await matching.load(_PoolOf(db), oid, [fid])
    assert org.id == oid and [f.id for f in funders] == [fid]
    assert places is not None


async def test_only_staff_and_the_orgs_stewards_and_admins_may_run(db):
    oid = await org(db, f"Zz Run Org {tag()}")
    people = {}
    for role in ("staff", "steward", "admin", "member", "stranger"):
        uid = uuid.uuid4()
        await db.execute("INSERT INTO users (id, email, is_staff) VALUES (%s, %s, %s)",
                         (uid, f"{role}-{uid.hex[:8]}@zz.test", role == "staff"))
        if role in ("steward", "admin", "member"):
            await db.execute("INSERT INTO org_members (user_id, org_id, role) VALUES (%s, %s, %s)", (uid, oid, role))
        people[role] = uid
    pool = _PoolOf(db)
    allowed = {role: await matching.may_run(pool, uid, oid) for role, uid in people.items()}
    assert allowed == {"staff": True, "steward": True, "admin": True, "member": False, "stranger": False}
    assert not await matching.may_run(pool, None, oid)


async def test_spend_is_read_by_theme_and_clause_with_the_money_origin(db):
    _, fid, _, _, ids = await _profiles(db)
    clause = await _tag(db, "csr-rural-development")
    await db.execute("UPDATE funders SET money_origin = 'foreign' WHERE id = %s", (fid,))
    for year, amount, theme, csr in (
            ("FY2020-21", 60, ids["sub"], None), ("FY2021-22", 40, None, clause), ("FY2022-23", 10, None, None)):
        await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, theme_tag_id, "
                         "csr_sector_id, classified_by) VALUES (%s, 'spend', %s, %s, %s, %s, 'report')",
                         (fid, year, amount, theme, csr))
    tax = await matching._taxonomy(db)
    f = (await matching._funders(db, [fid], tax))[0]
    # _profiles' own 500 line has only a domain tag, so it is not tagged by theme or clause.
    assert [(a, t.sub_themes, t.themes) for a, t in f.spend_lines[:1]] == [
        (60, {"sub_theme-vocational-foundational"}, {"theme-skilling"})]
    assert f.spend_lines[1] == (40, Themes(clauses=frozenset({"csr-rural-development"}))) and f.tagged_spend == 100
    assert f.money_origin == "foreign" and f.sub_theme_count == 1


async def test_a_themed_line_still_counts_at_the_clause_it_was_filed_under(db):
    _, fid, _, _, ids = await _profiles(db)
    clause = await _tag(db, "csr-rural-development")
    await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, theme_tag_id, "
                     "csr_sector_id, classified_by) VALUES (%s, 'spend', 'FY2020-21', 60, %s, %s, 'report')",
                     (fid, ids["sub"], clause))
    f = (await matching._funders(db, [fid], await matching._taxonomy(db)))[0]
    (amount, themes), = f.spend_lines
    assert amount == 60 and "csr-rural-development" in themes.clauses and "theme-skilling" in themes.themes


async def test_a_spend_line_on_a_plain_theme_counts_once(db):
    _, fid, _, _, _ = await _profiles(db)
    theme = await _tag(db, "theme-skilling")
    await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, theme_tag_id, "
                     "classified_by) VALUES (%s, 'spend', 'FY2020-21', 60, %s, 'report')", (fid, theme))
    f = (await matching._funders(db, [fid], await matching._taxonomy(db)))[0]
    assert [(a, t.themes) for a, t in f.spend_lines] == [(60, {"theme-skilling"})] and f.tagged_spend == 60


async def test_a_loan_or_a_worldwide_total_is_not_money_given_in_india(db):
    _, fid, _, _, _ = await _profiles(db)
    theme = await _tag(db, "theme-skilling")
    for amount, flow, basis in [(60, "grant", "india_share"), (500, "loan", "india_only"), (900, "grant", "worldwide")]:
        await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, theme_tag_id, classified_by, "
                         "flow_type, amount_basis, project_name) VALUES (%s, 'spend', 'FY2020-21', %s, %s, 'report', %s, %s, %s)",
                         (fid, amount, theme, flow, basis, f"{flow} {basis}"))
    f = (await matching._funders(db, [fid], await matching._taxonomy(db)))[0]
    assert f.tagged_spend == 60 and [y for _, y in f.spend].count("FY2020-21") == 1


async def test_spend_places_take_every_placed_india_grant_tagged_or_not(db):
    _, fid, _, _, ids = await _profiles(db)
    odisha = await _state(db, "Odisha")
    await db.execute("INSERT INTO funder_locations (funder_id, location_id, role) VALUES (%s, %s, 'priority')",
                     (fid, odisha))
    for amount, state, flow, basis in [(70, ids["assam"], "grant", "india_only"), (30, None, "grant", "india_only"),
                                       (900, ids["bihar"], "loan", "india_only"), (800, ids["bihar"], "grant", "worldwide")]:
        await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, state_location_id, "
                         "classified_by, flow_type, amount_basis, project_name) VALUES (%s, 'spend', 'FY2019-20', %s, "
                         "%s, 'report', %s, %s, %s)", (fid, amount, state, flow, basis, f"{amount}"))
    f = (await matching._funders(db, [fid], await matching._taxonomy(db)))[0]
    assert f.spend_places == [(70, None, ids["assam"])] and f.placed_spend == 70
    assert f.priority_ids == {odisha} and odisha in f.location_ids


async def test_filed_is_set_only_by_mca_or_iati_spend(db):
    fids = [await funder(db, f"Zz Filed Funder {tag()}") for _ in range(3)]
    for fid, source in zip(fids, ("mca_csr", "iati_d_portal", "research")):
        await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, classified_by, "
                         "source_key, external_ref) VALUES (%s, 'spend', 'FY2022-23', 10, 'report', %s, %s)",
                         (fid, source, f"zz-{tag()}"))
    got = {f.id: f.filed for f in await matching._funders(db, fids, await matching._taxonomy(db))}
    assert [got[fid] for fid in fids] == [True, True, False]


async def test_a_filing_outside_india_grants_does_not_make_a_funder_filed(db):
    fids = [await funder(db, f"Zz Unfiled Funder {tag()}") for _ in range(3)]
    for fid, amount, flow, country in zip(fids, (10, 10, 0), ("loan", "grant", "grant"), ("IN", "KE", "IN")):
        await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, classified_by, source_key, "
                         "external_ref, flow_type, recipient_country) VALUES (%s, 'spend', 'FY2022-23', %s, 'report', "
                         "'iati_d_portal', %s, %s, %s)", (fid, amount, f"zz-{tag()}", flow, country))
    got = {f.id: f.filed for f in await matching._funders(db, fids, await matching._taxonomy(db))}
    assert [got[fid] for fid in fids] == [False, False, False]


async def _caller(db, *, staff: bool) -> tuple[str, str]:
    auth = uuid.uuid4()
    await db.execute("INSERT INTO users (email, auth_user_id, is_staff) VALUES (%s, %s, %s)",
                     (f"zz-{auth.hex[:8]}@zz.test", auth, staff))
    return _db_identity(CurrentUser(id=uuid.uuid4(), is_staff=staff, auth_user_id=auth, email="zz@zz.test"))


async def test_a_described_org_never_sees_a_hidden_funder_unless_staff(db):
    assam = await _state(db, "Assam")
    sub = await _tag(db, "sub_theme-vocational-foundational")
    shown = await funder(db, f"Zz Shown {tag()}")
    hidden = await funder(db, f"Zz Hidden {tag()}", registry_status="hidden")
    for fid in (shown, hidden):
        await db.execute("INSERT INTO funder_locations (funder_id, location_id, role) VALUES (%s, %s, 'funds')",
                         (fid, assam))
    member, staff = await _caller(db, staff=False), await _caller(db, staff=True)
    seen = {}
    for who, caller in (("member", member), ("staff", staff)):
        # Each read sets the caller for the rest of the test's transaction, so it runs in its own savepoint.
        async with db.transaction(force_rollback=True):
            d = await matching.load_described(_PoolOf(db), caller, [shown, hidden], [assam], [sub], [])
        seen[who] = {f.id for f in d.funders}
        assert d.unknown == [] and d.org.described and "Assam (state" in d.read_as
    assert seen == {"member": {shown}, "staff": {shown, hidden}}


async def test_a_caller_without_a_role_never_sees_a_hidden_funder_in_a_match(db):
    oid = await org(db, f"Zz Seen Org {tag()}")
    shown = await funder(db, f"Zz Shown {tag()}")
    hidden = await funder(db, f"Zz Hidden {tag()}", registry_status="hidden")
    seen = {}
    for who, caller in (("owner", None), ("member", await _caller(db, staff=False))):
        async with db.transaction(force_rollback=True):
            found, funders, _ = await matching.load(_PoolOf(db), oid, [shown, hidden], caller=caller)
        seen[who] = {f.id for f in funders}
        assert found.id == oid and found.restricted is (caller is not None)
    assert seen == {"owner": {shown, hidden}, "member": {shown}}


async def test_an_internal_partner_line_counts_for_the_owner_and_not_for_a_member(db):
    oid = await org(db, f"Zz Partner Org {tag()}")
    fid = await funder(db, f"Zz Partner Funder {tag()}")
    await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, partner_name, partner_org_id, "
                     "is_public) VALUES (%s, 'partner', 'FY2023-24', 'Zz', %s, false)", (fid, oid))
    member = await _caller(db, staff=False)
    await db.execute("INSERT INTO org_members (org_id, user_id, role) SELECT %s, id, 'member' FROM users "
                     "WHERE auth_user_id::text = %s", (oid, json.loads(member[1])["sub"]))
    lines = {}
    for who, caller in (("owner", None), ("member", member)):
        async with db.transaction(force_rollback=True):
            found, _, _ = await matching.load(_PoolOf(db), oid, [fid], caller=caller)
        lines[who] = [p.funder_id for p in found.partner_lines]
    assert lines == {"owner": [fid], "member": []}


async def test_only_a_caller_outside_the_org_reads_it_as_restricted(db):
    oid = await org(db, f"Zz Member Org {tag()}")
    outsider, member = await _caller(db, staff=False), await _caller(db, staff=False)
    await db.execute("INSERT INTO org_members (org_id, user_id, role) SELECT %s, id, 'member' FROM users "
                     "WHERE auth_user_id::text = %s", (oid, json.loads(member[1])["sub"]))
    flags = {}
    for who, caller in (("outsider", outsider), ("member", member)):
        async with db.transaction(force_rollback=True):
            found, _, _ = await matching.load(_PoolOf(db), oid, [], caller=caller)
        flags[who] = found.restricted
    assert flags == {"outsider": True, "member": False}


async def test_a_described_org_refuses_ids_that_do_not_exist_or_are_the_wrong_kind(db):
    assam = await _state(db, "Assam")
    women = await _tag(db, "population-women")
    d = await matching.load_described(_PoolOf(db), await _caller(db, staff=False), None, [assam, -1], [women], [women])
    assert d.unknown == ["place -1", f"theme {women}"] and d.funders == []


async def test_a_stated_tag_reaches_match_neither_as_a_tag_nor_through_a_research_line(db):
    fid = await funder(db, f"Zz Stated Funder {tag()}")
    sub = await _tag(db, "sub_theme-vocational-foundational")
    clause = await _tag(db, "csr-rural-development")
    other = await one(db, "SELECT id, slug FROM tags WHERE kind = 'theme' AND slug <> 'theme-skilling' "
                          "AND status <> 'deprecated' LIMIT 1")
    await db.execute("INSERT INTO funder_tags (funder_id, tag_id, role, tagged_by) VALUES (%s, %s, 'stated', "
                     "'sangam-import')", (fid, sub))
    line = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, theme_tag_id, csr_sector_id, "
            "classified_by, source_key, project_name) VALUES (%s, 'spend', %s, 10, %s, %s, 'report', %s, %s)")
    await db.execute(line, (fid, "FY2021-22", sub, None, "research", "open year, stated tag"))
    await db.execute(line, (fid, "FY2023-24", None, clause, "mca_csr", "filed"))
    await db.execute(line, (fid, "FY2023-24", other["id"], None, "research", "research in a filed year"))
    f = (await matching._funders(db, [fid], await matching._taxonomy(db)))[0]
    assert "sub_theme-vocational-foundational" not in f.themes.sub_themes
    assert other["slug"] not in f.themes.themes and "csr-rural-development" in f.themes.clauses
    assert f.sub_theme_count == 0


async def test_a_990_filing_outranks_research_for_the_same_year(db):
    fid = await funder(db, f"Zz 990 Funder {tag()}")
    state = await _state(db, "Assam")
    for source, amount in (("irs990pf", 10), ("research", 20)):
        await db.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, amount, classified_by, source_key, "
                         "external_ref, project_name, state_location_id) VALUES (%s, 'spend', 'FY2022-23', %s, "
                         "'report', %s, %s, %s, %s)", (fid, amount, source, f"zz-{tag()}", source, state))
    f = (await matching._funders(db, [fid], await matching._taxonomy(db)))[0]
    assert f.spend_places == [(10, None, state)]
