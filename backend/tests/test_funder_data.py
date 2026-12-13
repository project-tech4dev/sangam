import collections
from decimal import Decimal

from app.ingest.funder_data import mca, themes
from app.ingest.funder_data.themes import Line, Taxonomy, stated_plan, tag_plan
from app.repositories.matching import Taxonomy as MatchTaxonomy

CR = 10_000_000  # rupees in a crore


def test_norm_folds_suffixes_and_punctuation():
    assert mca.norm("The Tata Power Company Limited") == mca.norm("TATA POWER CO. LTD")
    assert mca.norm("A&B Pvt. Ltd") == "A AND B PVT LTD"


def fig(company, fy="FY2022-23", anp=100 * CR, pres=2 * CR, spent=2 * CR, local=CR):
    return {"company": company, "spelling": company.lower(), "fiscal_year": fy, "average_net_profit": anp, "prescribed_csr": pres,
            "csr_spent": spent, "local_area_spent": local}


def test_read_figures_drops_a_company_year_with_two_figure_sets():
    f = mca.read_figures([fig("Acme Ltd", "FY2021-22"), fig("Acme Ltd", "FY2021-22", anp=50 * CR),
                          fig("Acme Ltd"), fig("ACME LIMITED", local=3 * CR)])
    assert ("ACME LTD", "FY2021-22") not in f.csra
    assert f.csra[("ACME LTD", "FY2022-23")][3] == 3 * CR  # the same company under two RoCs keeps the larger local spend
    assert f.spellings["ACME LTD"] == {"acme ltd", "acme limited"}
    assert f.years == {"ACME LTD": ["FY2022-23"]}


def test_match_funders_skips_a_foundation_matched_only_to_its_parent():
    years = {"ACME LTD": ["FY2022-23"], "BETA LTD": ["FY2022-23"]}
    match, skipped = mca.match_funders({1: ["Acme Ltd"], 2: ["Acme CSR Foundation", "Acme Ltd"], 3: ["Beta"]}, years)
    assert match == {1: ["ACME LTD"]}
    assert skipped == [("foundation matched only to its parent company", 2, ["ACME LTD"])]


def test_settle_refuses_shared_companies_and_two_filings_in_one_year():
    years = {"ACME LTD": ["FY2022-23"], "BETA LTD": ["FY2022-23"], "BETA INDIA LTD": ["FY2022-23"],
             "GAMMA LTD": ["FY2021-22"]}
    skipped = []
    match = mca.settle({1: ["ACME LTD"], 2: ["BETA LTD", "BETA INDIA LTD"], 3: ["GAMMA LTD"]},
                       {"ACME LTD": (4, 0.9)}, years, skipped)
    assert match == {3: ["GAMMA LTD"]}
    assert {(why, fid) for why, fid, _ in skipped} == {("matched several companies in the same year", 2),
                                                        ("company matched by several funders", 1),
                                                        ("company matched by several funders", 4)}


def test_a_near_spelling_does_not_add_to_a_funder_matched_exactly():
    match = mca.settle({1: ["ACME LTD"]}, {"ACME INDIA LTD": (1, 0.9)},
                       {"ACME LTD": ["FY2021-22"], "ACME INDIA LTD": ["FY2022-23"]}, [])
    assert match == {1: ["ACME LTD"]}


def test_mode_reads_the_filed_mode_of_implementation():
    assert mca.mode("Directly by company") == "direct"
    assert mca.mode("Other Implementing Agency/ Trust") == "implementing_agency"
    assert mca.mode("Implementing agency set up by company itself") == "own_trust_or_section8"
    assert mca.mode("Something else") == "not_stated"
    assert mca.mode("  ") is None


def test_merge_sums_lines_on_one_key_and_keeps_the_larger_lines_mode():
    def ln(ref, amount, mode, outlay=1, project="School"):
        return {"funder_id": 1, "fiscal_year": "FY2022-23", "sector_id": 5, "state_id": 9, "district_id": None,
                "project_name": project, "mode": mode, "outlay": outlay, "amount": amount, "external_ref": ref}

    out = mca.merge([ln("mca:b", 3, "direct"), ln("mca:a", 7, "implementing_agency", outlay=None),
                     ln("mca:c", 2, "direct", project="Clinic")])
    school = next(x for x in out if x["project_name"] == "School")
    assert (school["amount"], school["mode"], school["outlay"], school["external_ref"]) == (
        10, "implementing_agency", None, "mca:a")
    assert school["notes"] == "2 filed lines with the same project and place, summed."
    assert next(x for x in out if x["project_name"] == "Clinic")["notes"] is None


def test_decide_fills_replaces_and_holds():
    assert mca.decide(None, 5 * CR, "prescribed_csr") == (True, "fill")
    assert mca.decide(5 * CR, 5 * CR, "prescribed_csr") == (False, None)
    assert mca.decide(5 * CR, 6 * CR, "prescribed_csr") == (True, "replace")
    assert mca.decide(500 * CR, 5 * CR, "prescribed_csr") == (True, "unit fix")
    assert mca.decide(2 * CR, 100 * CR, "average_net_profit") == (True, "research stored the 2% obligation")
    assert mca.decide(5 * CR, 20 * CR, "prescribed_csr") == (False, "differs more than 2x")
    assert mca.decide(5 * CR, 0, "prescribed_csr") == (False, "dataset has 0")


def test_plan_holds_projects_above_the_researched_total():
    csra = {("ACME LTD", "FY2022-23"): (100 * CR, 2 * CR, 3 * CR, None)}
    have = {(1, "FY2022-23"): {"average_net_profit": None, "prescribed_csr": Decimal(2 * CR),
                               "spent_on_projects": None, "local_area_spent": None,
                               "total_spent": Decimal(2 * CR), "source_name": "research"}}
    rows, held, _ = mca.plan({1: ["ACME LTD"]}, csra, {"ACME LTD": ["FY2022-23"]}, have, "2026-12-02")
    assert rows == [(1, "FY2022-23", 100 * CR, None, None, None,
                     "MCA load 2026-12-02; earlier source: research; filled average_net_profit", "FY2022-23")]
    assert held[0][2] == "spent_on_projects"


TAX = Taxonomy([
    {"id": 1, "kind": "domain", "code": "health", "label": "Health", "parent": None, "domain": "health"},
    {"id": 2, "kind": "theme", "code": "eye-care", "label": "Eye care", "parent": "health", "domain": "health"},
    {"id": 3, "kind": "domain", "code": "education", "label": "Education", "parent": None, "domain": "education"},
    {"id": 4, "kind": "population", "code": "elderly", "label": "Elderly", "parent": None, "domain": None},
])


def test_prompt_lists_the_tree_and_populations():
    assert "health — Health\n  eye-care — Eye care" in TAX.prompt
    assert "elderly — Elderly" in TAX.prompt


def test_verdict_keeps_known_codes_inside_the_lines_domain():
    line = {"id": 9, "domain": None}
    assert TAX.verdict(line, Line(id=9, code="eye-care", populations=["elderly", "made-up", "elderly"])) == (2, 1, [4])
    assert TAX.verdict({"id": 9, "domain": "education"}, Line(id=9, code="eye-care")) is None
    assert TAX.verdict(line, Line(id=9, code="unclear")) is None
    assert TAX.verdict(line, Line(id=9, code="invented")) is None


def test_a_theme_under_a_deprecated_domain_is_never_offered():
    tax = Taxonomy([{"id": 2, "kind": "theme", "code": "eye-care", "label": "Eye care", "parent": "health",
                     "domain": "health"}])
    assert tax.verdict({"id": 9, "domain": None}, Line(id=9, code="eye-care")) is None


def test_a_note_names_every_figure_mca_filled_and_replaced():
    csra = {("ACME LTD", "FY2022-23"): (100 * CR, 3 * CR, None, None)}
    have = {(1, "FY2022-23"): {"average_net_profit": None, "prescribed_csr": Decimal(2 * CR),
                               "spent_on_projects": None, "local_area_spent": None,
                               "total_spent": None, "source_name": "research"}}
    rows, _, _ = mca.plan({1: ["ACME LTD"]}, csra, {"ACME LTD": ["FY2022-23"]}, have, "2026-12-02")
    assert rows[0][-2] == "MCA load 2026-12-02; earlier source: research; filled average_net_profit; replaced prescribed_csr 2 cr"


def test_a_domain_answer_is_domain_only_not_a_theme():
    line = {"id": 9, "domain": None}
    assert TAX.domain(line, Line(id=9, code="health")) == 1
    assert TAX.verdict(line, Line(id=9, code="health")) is None
    assert TAX.domain(line, Line(id=9, code="eye-care")) is None
    assert TAX.domain(line, Line(id=9, code="unclear")) is None
    assert TAX.domain({"id": 9, "domain": "education"}, Line(id=9, code="health")) is None


def test_the_catch_all_domain_is_no_answer():
    tax = Taxonomy([{"id": 5, "kind": "domain", "code": "others", "label": "Others", "parent": None, "domain": "others"}])
    assert tax.domain({"id": 9, "domain": None}, Line(id=9, code="others")) is None
    assert not tax.mismatch({"id": 9, "domain": "health"}, Line(id=9, code="others"))


def test_a_line_in_another_domain_is_a_mismatch_not_a_no_fit():
    line = {"id": 9, "domain": "education"}
    assert TAX.mismatch(line, Line(id=9, code="eye-care"))
    assert TAX.mismatch(line, Line(id=9, code="health"))
    assert not TAX.mismatch(line, Line(id=9, code="unclear"))
    assert not TAX.mismatch({"id": 9, "domain": None}, Line(id=9, code="eye-care"))


def ln(funder, tag, via="theme", filed=False, lines=1, amount=None, complete=False):
    """One LINE_THEMES row: a funder's lines on one tag, priced when given an amount."""
    return {"funder_id": funder, "tag": tag, "via": via if tag else None, "filed": filed, "complete": complete,
            "lines": lines, "amount": amount, "unpriced": 0 if amount else lines}


def test_a_funder_is_tagged_only_with_themes_enough_of_its_lines_share():
    lines = [ln(1, 10, lines=95), ln(1, 11, lines=5), ln(1, 12), ln(2, 12)]
    tagged = [{"funder_id": 1, "tag": 12, "kind": "sub_theme", "n": 1},
              {"funder_id": 1, "tag": 20, "kind": "population", "n": 3}]
    keep, drop = tag_plan(lines, tagged, collections.Counter({(1, 20): 2, (1, 21): 1}))
    # 5% of 101 lines is 5.05: a population noted at 3 and seen twice more is 5, still short; a small funder's one line counts
    assert keep == {(1, 10): "from 95 of 101 themed activity lines", (2, 12): "from 1 of 1 themed activity lines"}
    assert sorted(drop) == [(1, 12), (1, 20)]


def test_a_funder_whose_every_themed_line_is_priced_is_tagged_by_its_share_of_spend():
    lines = [ln(1, 10, lines=3, amount=950), ln(1, 11, lines=3, amount=40),
             ln(1, 90, via="clause", filed=True, amount=10), ln(1, None, lines=100, amount=10_000)]
    tagged = [{"funder_id": 1, "tag": 20, "kind": "population", "n": 1}]
    keep, drop = tag_plan(lines, tagged, collections.Counter())
    # Half its themed lines, 4% of its themed money; a population stays a share of lines; the opaque line counts for nothing.
    assert keep == {(1, 10): "96% of themed India spend", (1, 20): "from 1 of 6 themed activity lines"}
    assert drop == []


def test_one_unpriced_themed_line_puts_the_funder_back_on_line_counts():
    lines = [ln(1, 10, lines=3, amount=950), ln(1, 11, lines=3), ln(1, 90, via="clause", filed=True, amount=10)]
    keep, _ = tag_plan(lines, [], collections.Counter())
    assert keep == {(1, 10): "from 3 of 6 themed activity lines", (1, 11): "from 3 of 6 themed activity lines",
                    (1, 90): "from 1 of 7 themed activity lines"}


def test_a_themed_line_keeps_the_clause_it_was_filed_under_without_counting_twice():
    lines = [ln(1, 10, lines=10), ln(1, 90, via="filed", filed=True, lines=10), ln(1, 91, via="clause", filed=True)]
    keep, _ = tag_plan(lines, [], collections.Counter({(1, 20): 10}))
    assert keep == {(1, 10): "from 10 of 10 themed activity lines", (1, 90): "from 10 of 11 themed activity lines",
                    (1, 91): "from 1 of 11 themed activity lines", (1, 20): "from 10 of 10 themed activity lines"}


def test_a_partner_orgs_themes_split_its_unthemed_line():
    keep, _ = tag_plan([ln(1, 10), ln(1, 13, via="partner", lines=2), ln(1, 14, via="partner", lines=0.5)], [],
                       collections.Counter())
    assert keep == {(1, 10): "from 1 of 3.5 themed activity lines", (1, 13): "from 2 of 3.5 themed activity lines"}


def _tax():
    def t(i, kind, parent=None, slug=None):
        return {"id": i, "slug": slug or f"{kind}-{i}", "label": str(i), "kind": kind, "parent_id": parent}
    tags = [t(1, "domain"), t(2, "theme", 1), t(3, "sub_theme", 2), t(4, "sub_theme", 2), t(6, "domain"), t(5, "theme", 6),
            t(7, "sub_theme", 5), t(8, "sub_theme", 5), t(100, "csr_sector", slug="c100"), t(101, "csr_sector", slug="c101")]
    return MatchTaxonomy(tags, [{"tag_id": 3, "clause": "c100"}, {"tag_id": 4, "clause": "c100"}, {"tag_id": 7, "clause": "c101"}])


def rt(tag, role="primary", note=None, funder=1):
    return {"funder_id": funder, "tag": tag, "role": role, "note": note}


MCA = [ln(1, 100, via="clause", filed=True, complete=True, lines=5, amount=500)]


def test_a_complete_filing_marks_a_research_tag_it_never_spent_on_stated():
    research = [rt(7, note="from the CSR policy"), rt(3, "secondary"), rt(8), rt(1)]
    # 3 shares clause c100 with the spend; 8 has no clause and 1 is a domain, so the filing cannot judge them.
    assert stated_plan(MCA, research, _tax()) == [(1, 7, "stated", "stated (was primary); from the CSR policy")]


def test_spend_that_later_backs_a_stated_tag_restores_its_role_and_note():
    lines = [*MCA, ln(1, 101, via="clause", filed=True, complete=True, lines=3, amount=100)]
    research = [rt(7, "stated", "stated (was primary); from the CSR policy"), rt(5, "stated", "stated (was secondary)")]
    assert stated_plan(lines, research, _tax()) == [(1, 7, "primary", "from the CSR policy"), (1, 5, "secondary", None)]


def test_a_thin_filing_judges_nothing():
    assert stated_plan([ln(1, 100, via="clause", filed=True, complete=True, lines=2, amount=500)], [rt(7)], _tax()) == []
    half_opaque = [ln(1, 100, via="clause", filed=True, complete=True, lines=3, amount=30),
                   ln(1, None, filed=True, complete=True, lines=1, amount=100)]
    assert stated_plan(half_opaque, [rt(7)], _tax()) == []
    assert stated_plan([ln(1, 7, lines=10)], [rt(3)], _tax()) == []  # research lines alone are no filing


def test_a_partial_filing_pools_research_lines_and_a_complete_one_does_not():
    iati = [ln(1, 100, via="clause", filed=True, lines=3), ln(1, 7, lines=1)]
    assert stated_plan(iati, [rt(7)], _tax()) == []
    mca = [ln(1, 100, via="clause", filed=True, complete=True, lines=3), ln(1, 7, lines=1)]
    assert stated_plan(mca, [rt(7)], _tax()) == [(1, 7, "stated", "stated (was primary)")]


def test_a_filed_theme_backs_its_ancestors_but_not_a_sibling():
    lines = [ln(1, 8, filed=True, lines=3)]
    assert stated_plan(lines, [rt(5), rt(7)], _tax()) == [(1, 7, "stated", "stated (was primary)")]


class _India:
    """A connection that knows only India's row."""
    def __init__(self):
        self.calls = 0

    async def execute(self, sql, *args):
        self.calls += 1
        assert sql == mca.INDIA
        return self

    async def fetchone(self):
        return {"id": 1}


async def test_a_line_filed_as_pan_india_is_placed_in_india_and_not_mentioned_is_not():
    conn, cache = _India(), {}
    assert await mca.place(conn, "PAN India", "", cache) == (None, 1)
    assert await mca.place(conn, "Pan India (Other Centralized Funds)", None, cache) == (None, 1)
    assert await mca.place(conn, "NEC/ Not Mentioned", "NEC/ Not Mentioned", cache) == (None, None)
    assert await mca.place(conn, None, None, cache) == (None, None)
    assert conn.calls == 1


class _NoLines:
    """A pool whose every read is empty: no taxonomy, no line left to ask about."""
    def connection(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def execute(self, sql, *args):
        return self

    async def fetchall(self):
        return []


async def test_a_save_retags_its_funder_even_when_every_line_already_has_a_clause(monkeypatch):
    seen = []

    async def retag(pool, funders, pops, join=None, apply=True):
        seen.append((funders, join))
        return {}

    monkeypatch.setattr(themes, "retag", retag)
    monkeypatch.setattr(themes, "resolve_model", lambda _m: (_ for _ in ()).throw(AssertionError("no model for no lines")))
    await themes.run(_NoLines(), funder=7, apply=True, today="2026-12-12", join=3)
    assert seen == [([7], 3)]


def test_a_dry_run_retag_counts_new_tags_and_drops_by_kind():
    keep = {(1, 10): "a", (1, 11): "b", (2, 12): "c"}
    tagged = [{"funder_id": 1, "tag": 10, "kind": "sub_theme", "n": 9}, {"funder_id": 1, "tag": 20, "kind": "population", "n": 1},
              {"funder_id": 3, "tag": 13, "kind": "sub_theme", "n": 1}]
    stated = [(4, 30, "stated", "stated (was primary)"), (4, 31, "secondary", None)]
    assert themes.plan_counts(keep, [(1, 20), (3, 13)], tagged, {(2, 12)}, stated) == {
        "funders": 4, "tags held": 3, "tags added": 1, "held by another tagger": 1,
        "dropped population": 1, "dropped sub_theme": 1, "made stated": 1, "restored": 1}


def test_many_filed_clause_lines_do_not_crowd_out_the_funders_own_themes():
    lines = [*(ln(1, t, lines=10) for t in (10, 11, 12, 13)),
             ln(1, 90, via="clause", filed=True, lines=880), ln(1, 91, via="clause", filed=True, lines=20)]
    tagged = [{"funder_id": 1, "tag": 20, "kind": "population", "n": 3}]
    keep, drop = tag_plan(lines, tagged, collections.Counter())
    # Themes and populations are shares of the 40 themed lines; a clause of all 940, so 20 is under 5%.
    assert set(keep) == {(1, 10), (1, 11), (1, 12), (1, 13), (1, 90), (1, 20)} and drop == []
    assert keep[(1, 10)] == "from 10 of 40 themed activity lines"
    assert keep[(1, 90)] == "from 880 of 940 themed activity lines" and keep[(1, 20)] == "from 3 of 40 themed activity lines"


async def test_a_one_funder_dry_run_with_no_line_to_ask_still_previews_its_retag(monkeypatch):
    seen = []

    async def retag(pool, funders, pops, join=None, apply=True):
        seen.append((funders, apply))
        return {"tags added": 1}

    monkeypatch.setattr(themes, "retag", retag)
    assert await themes.run(_NoLines(), funder=7, apply=False, today="2026-12-12") == {"lines": 0, "tags added": 1}
    assert seen == [([7], False)]


def test_the_classifier_takes_over_a_filed_sector_clause_rather_than_leave_it_for_sectors_to_drop():
    assert "'mca-filed-sector'" in themes.TAG and "tagged_by = excluded.tagged_by" in themes.TAG


def test_a_tag_the_retag_keeps_from_an_unfiled_years_research_is_never_made_stated():
    # MCA spent only on c100; research found theme 7 in a year with no filing, enough to keep it.
    lines = [*MCA, ln(1, 7, lines=3, amount=300)]
    keep, _ = tag_plan(lines, [], collections.Counter())
    assert (1, 7) in keep
    assert stated_plan(lines, [rt(7)], _tax(), keep) == []
    assert stated_plan(lines, [rt(7, "stated", "stated (was primary)")], _tax(), keep) == [(1, 7, "primary", None)]


def test_a_stated_tag_is_restored_once_its_filing_can_no_longer_judge_it():
    thin = [ln(1, 100, via="clause", filed=True, complete=True, lines=2, amount=500)]
    assert stated_plan(thin, [rt(7, "stated", "stated (was secondary); x")], _tax()) == [(1, 7, "secondary", "x")]
    assert stated_plan([], [rt(7, "stated", "stated (was primary)")], _tax()) == [(1, 7, "primary", None)]
