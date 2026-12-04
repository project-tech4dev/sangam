import collections
from decimal import Decimal

from app.ingest.funder_data import mca
from app.ingest.funder_data.themes import Line, Taxonomy, tag_plan

CR = mca.CR


def test_norm_folds_suffixes_and_punctuation():
    assert mca.norm("The Tata Power Company Limited") == mca.norm("TATA POWER CO. LTD")
    assert mca.norm("A&B Pvt. Ltd") == "A AND B PVT LTD"


def row(fy, company, anp=100, pres=2, spent=2, local=1):
    return (fy, company, *[None] * 6, anp, pres, spent, local)


def test_read_workbook_drops_a_company_year_with_two_figure_sets():
    csra = mca.read_workbook([row("2021-22", "Acme Ltd"), row("2021-22", "Acme Ltd", anp=50),
                              row("2022-23", "Acme Ltd"), row("2022-23", "Acme Ltd", local=3)])
    assert ("ACME LTD", "FY2021-22") not in csra
    assert csra[("ACME LTD", "FY2022-23")][3] == 3  # the same company under two RoCs keeps the larger local spend


def test_match_funders_skips_shared_and_parent_only_matches():
    years = {"ACME LTD": ["FY2022-23"], "ACME FOUNDATION": ["FY2022-23"], "BETA LTD": ["FY2022-23"]}
    match, skipped = mca.match_funders(
        {1: ["Acme Ltd"], 2: ["Acme CSR Foundation", "Acme Ltd"], 3: ["Beta Ltd"], 4: ["Gamma", "Beta Ltd"]}, years)
    assert match == {1: ["ACME LTD"]}
    reasons = {fid: why for why, fid, _ in skipped}
    assert reasons[2] == "foundation matched only to its parent company"
    assert reasons[3] == reasons[4] == "company matched by several funders"


def test_decide_fills_replaces_and_holds():
    assert mca.decide(None, 5 * CR, "prescribed_csr") == (True, "fill")
    assert mca.decide(5 * CR, 5 * CR, "prescribed_csr") == (False, None)
    assert mca.decide(5 * CR, 6 * CR, "prescribed_csr") == (True, "replace")
    assert mca.decide(500 * CR, 5 * CR, "prescribed_csr") == (True, "unit fix")
    assert mca.decide(2 * CR, 100 * CR, "average_net_profit") == (True, "research stored the 2% obligation")
    assert mca.decide(5 * CR, 20 * CR, "prescribed_csr") == (False, "differs more than 2x")
    assert mca.decide(5 * CR, 0, "prescribed_csr") == (False, "dataset has 0")


def test_plan_holds_projects_above_the_researched_total():
    csra = {("ACME LTD", "FY2022-23"): (100, 2, 3, None)}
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


def test_read_workbook_skips_a_year_the_table_would_refuse():
    assert mca.read_workbook([row("2021-2022", "Acme Ltd"), row(None, "Acme Ltd")]) == {}


def test_a_theme_under_a_deprecated_domain_is_never_offered():
    tax = Taxonomy([{"id": 2, "kind": "theme", "code": "eye-care", "label": "Eye care", "parent": "health",
                     "domain": "health"}])
    assert tax.verdict({"id": 9, "domain": None}, Line(id=9, code="eye-care")) is None


def test_a_note_names_every_figure_mca_filled_and_replaced():
    csra = {("ACME LTD", "FY2022-23"): (100, 3, None, None)}
    have = {(1, "FY2022-23"): {"average_net_profit": None, "prescribed_csr": Decimal(2 * CR),
                               "spent_on_projects": None, "local_area_spent": None,
                               "total_spent": None, "source_name": "research"}}
    rows, _, _ = mca.plan({1: ["ACME LTD"]}, csra, {"ACME LTD": ["FY2022-23"]}, have, "2026-12-02")
    assert rows[0][-2] == "MCA load 2026-12-02; earlier source: research; filled average_net_profit; replaced prescribed_csr 2 cr"


def test_a_line_in_another_domain_is_a_mismatch_not_a_no_fit():
    line = {"id": 9, "domain": "education"}
    assert TAX.mismatch(line, Line(id=9, code="eye-care"))
    assert not TAX.mismatch(line, Line(id=9, code="unclear"))
    assert not TAX.mismatch({"id": 9, "domain": None}, Line(id=9, code="eye-care"))


def test_a_funder_is_tagged_only_with_themes_enough_of_its_lines_share():
    lines = [{"funder_id": 1, "tag": 10, "n": 95}, {"funder_id": 1, "tag": 11, "n": 5}, {"funder_id": 1, "tag": 12, "n": 1},
             {"funder_id": 2, "tag": 12, "n": 1}]
    tagged = [{"funder_id": 1, "tag": 12, "kind": "sub_theme", "n": 1},
              {"funder_id": 1, "tag": 20, "kind": "population", "n": 3}]
    keep, drop, themed = tag_plan(lines, tagged, collections.Counter({(1, 20): 2, (1, 21): 1}))
    assert themed == {1: 101, 2: 1}
    # 5% of 101 lines is 5.05: a population noted at 3 and seen twice more is 5, still short; a small funder's one line counts
    assert keep == {(1, 10): 95, (2, 12): 1}
    assert sorted(drop) == [(1, 12), (1, 20)]
