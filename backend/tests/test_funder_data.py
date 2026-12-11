import collections
from decimal import Decimal

from app.ingest.funder_data import mca
from app.ingest.funder_data.themes import Line, Taxonomy, tag_plan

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
