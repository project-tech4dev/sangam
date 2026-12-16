"""A brief's executive summary and data summary, built from its facts: every sentence cited, nothing invented."""

from __future__ import annotations

import re
from datetime import date
from types import SimpleNamespace

import pytest

from app.ingest import brief, brief_refresh
from app.ingest import brief_summary as bs

TODAY = date(2026, 12, 16)
SITE = "https://example-trust.org/about"
CSR = "https://example-trust.org/csr-report.pdf"
DIRECTORY = "https://ngo-directory.example.com/example-trust"


def money(value, unit="crore"):
    return {"value": value, "unit": unit, "text": f"Rs {value} {unit}"}


def fact(concept, url=SITE, **fields):
    return {"concept": concept, "source_url": url, "evidence": "the sentence that says it, in full.",
            "confidence": "high", **fields}


FUNDER = [
    fact("identity", name="Example Trust", legal_form="Section 8 Company", founded_year=1998, website=SITE),
    fact("eligibility_guideline", title="CSR policy", own_bar="Partners must have three years of audited accounts.",
         disqualifiers="No religious or political bodies.", source_class=1),
    fact("eligibility_guideline", DIRECTORY, title="Directory view", own_bar="Funds anything.", source_class=3),
    *[fact("csr_year", CSR, fiscal_year=fy, prescribed_csr=money(p), total_spent=money(s))
      for fy, p, s in (("FY2020-21", 1, 1), ("FY2021-22", 2, 2), ("FY2022-23", 3, 3.1), ("FY2023-24", 4.2, 4.31))],
    fact("csr_spend", CSR, fiscal_year="FY2023-24", amount=money(2), theme="education", state="Assam",
         partner_name="Learning Partners", domain="education", classified_by="report"),
    fact("csr_spend", CSR, fiscal_year="FY2023-24", amount=money(1.5), theme="health", state="Bihar",
         district="Patna", partner_name="Health Partners", domain="health", classified_by="report"),
    fact("csr_spend", CSR, fiscal_year="FY2023-24", amount=money(0.5), theme="education", state="Assam",
         partner_name="Small Partner", domain="education", classified_by="report"),
    fact("rfp", title="Open call for school partners", status="open", deadline="2027-01-31"),
    fact("rfp", title="An old call", status="open", deadline="2025-01-31"),
]

NGO = [
    fact("org_identity", name="Example Society", legal_form="Society", registration_date="2001-04-01",
         source_type="org_document", evidence_tier="evidenced"),
    fact("org_identifier", id_type="fcra", id_value="123456789", status="registered", valid_until="2028-03-31",
         check_method="registry", source_type="registry", evidence_tier="evidenced"),
    fact("org_identifier", id_type="80g", id_value="AAATE1234F", status="expired", valid_until="2024-03-31",
         check_method="document", source_type="org_document", evidence_tier="evidenced"),
    fact("org_identifier", DIRECTORY, id_type="csr1", id_value="CSR00012345", status="registered",
         check_method="aggregator", source_type="aggregator", evidence_tier="claimed", source_class=3),
    fact("org_identifier", id_type="12a", status="check_blocked", check_method="registry",
         source_type="registry", evidence_tier="claimed"),
    fact("org_location", state="Odisha", district="Koraput", role="operates", source_type="org_document",
         evidence_tier="claimed"),
    fact("org_financials", fiscal_year="FY2023-24", total_income=money(80, "lakh"), program_spend=money(60, "lakh"),
         foreign_contribution=money(20, "lakh"), is_audited=True, source_type="org_document",
         evidence_tier="evidenced"),
    fact("program", name="Girls' Learning", description="Remedial classes for girls.",
         source_type="org_document", evidence_tier="claimed"),
    fact("metric", name="girls reached", value=1200, unit="people", program_name="Girls' Learning",
         source_type="org_document", evidence_tier="claimed"),
]


def text_of(sheet):
    return " ".join(line.text for line in sheet)


# The fact sheet

def test_a_funder_sheet_runs_in_topic_order():
    topics = [line.topic for line in bs.fact_sheet(FUNDER, "funder", today=TODAY)]
    order = ["identity", "looks_for", "call", "csr_year", "theme", "place", "partner"]
    assert [t for t in order if t in topics] == order
    assert topics == sorted(topics, key=order.index)


def test_what_a_funder_looks_for_comes_from_its_own_site_only():
    text = text_of(bs.fact_sheet(FUNDER, "funder", today=TODAY))
    assert "three years of audited accounts" in text and "religious" in text
    assert "Funds anything" not in text


def test_what_it_looks_for_says_where_it_was_read():
    own = {**FUNDER[1], "source_class": 2}
    lines = {g["source_class"]: bs.fact_sheet([FUNDER[0], g], "funder", today=TODAY)[1].text for g in (FUNDER[1], own)}
    assert lines[1].startswith("In official records, ") and lines[2].startswith("On its own site, ")


def test_a_deadline_that_is_not_a_date_never_reads_as_open():
    calls = [fact("rfp", title="Undated call", status="open", deadline="31/01/2027")]
    assert not [x for x in bs.fact_sheet(FUNDER[:1] + calls, "funder", today=TODAY) if x.topic == "call"]


def test_a_funder_sheet_keeps_three_csr_years_newest_first():
    years = [line.text for line in bs.fact_sheet(FUNDER, "funder", today=TODAY) if line.topic == "csr_year"]
    assert len(years) == 3 and "FY2023-24" in years[0] and not any("FY2020-21" in y for y in years)


def lines(findings, topic, kind="funder"):
    return [line for line in bs.fact_sheet(findings, kind, today=TODAY) if line.topic == topic]


def test_theme_totals_add_up_one_sources_newest_year():
    themes = [line.text for line in lines(FUNDER, "theme")]
    assert themes[0] == "In FY2023-24 its recorded CSR projects add up to ₹4.00 cr across 3 projects"
    assert "education" in themes[1] and "₹2.50 cr across 2 recorded projects" in themes[1]
    assert "health" in themes[2] and "₹1.50 cr across 1 recorded project" in themes[2]


def test_totals_never_add_two_sources():
    copy = fact("csr_spend", DIRECTORY, fiscal_year="FY2023-24", amount=money(2), theme="education",
                state="Assam", domain="education", classified_by="report", source_class=3)
    themes = lines(FUNDER + [copy], "theme")
    assert "₹2.50 cr" in themes[1].text and {line.source for line in themes} == {CSR}


def test_place_totals_are_by_state():
    places = [line.text for line in lines(FUNDER, "place")]
    assert "Assam" in places[0] and "₹2.50 cr" in places[0] and "Bihar" in places[1] and "₹1.50 cr" in places[1]


def test_a_funder_says_how_it_takes_partners_and_its_grant_band():
    ident = {**FUNDER[0], "intake_mode": "invitation_only", "money_origin": "domestic", "india_csr": True,
             "grant_size_min": money(10, "lakh"), "grant_size_max": money(50, "lakh"), "typical_duration_months": 24}
    text = text_of(lines([ident], "identity"))
    assert "by invitation only" in text and "under India's CSR law" in text
    assert "₹10 lakh to ₹50 lakh" in text and "24 months" in text


def test_partners_name_their_project():
    given = fact("partner", CSR, fiscal_year="FY2022-23", partner_name="Reading Trust", amount=money(0.8),
                 project_name="Library corners")
    partners = [line.text for line in lines(FUNDER + [given], "partner")]
    assert any("Reading Trust" in t and "Library corners" in t for t in partners)


def test_a_partners_grants_add_up_within_one_source_and_year():
    given = [fact("csr_spend", CSR, fiscal_year="FY2023-24", partner_name="Reading Trust", amount=money(a),
                  project_name=p) for a, p in ((3.2, "Reading Camps"), (2.1, "Reading Camps"), (1.0, "Math Labs"))]
    given.append(fact("csr_spend", DIRECTORY, fiscal_year="FY2023-24", partner_name="Reading Trust",
                      amount=money(5.0), project_name="Reading Camps"))
    partner = [line.text for line in lines(given, "partner") if "Reading Trust" in line.text]
    assert partner == ["It gave Reading Trust ₹6.30 cr in FY2023-24 for Reading Camps and Math Labs"]


def test_an_ngos_funder_grants_add_up():
    given = NGO + [fact("partner", CSR, funder_name="Example Trust", fiscal_year="FY2023-24",
                        amount=money(a, "lakh"), project_name="Girls' Learning") for a in (15, 10)]
    funders = [line.text for line in lines(given, "funder", "org") if "Example Trust" in line.text]
    assert funders == ["Example Trust gave it ₹25 lakh in FY2023-24 for Girls' Learning"]


def test_a_funder_programme_carries_its_reach():
    work = [fact("program", name="School Readiness", description="Pre-school support."),
            fact("metric", name="children reached", value=5000, unit="children", program_name="School Readiness")]
    text = text_of(lines(FUNDER + work, "programme"))
    assert "School Readiness" in text and "Pre-school support" in text and "5000" in text


def test_an_open_call_says_its_size_place_and_who_may_apply():
    call = fact("rfp", title="Open call for school partners", status="open", deadline="2027-01-31",
                amount_min=money(10, "lakh"), amount_max=money(25, "lakh"), state="Assam", sector="education",
                eligibility=["registered NGOs with 12A and 80G", "three years of work in schools"])
    text = text_of(lines(FUNDER[:1] + [call], "call"))
    assert "₹10 lakh to ₹25 lakh" in text and "Assam" in text and "education" in text
    assert "registered NGOs with 12A and 80G" in text


def test_a_csr_year_says_what_moved_to_the_unspent_account():
    year = fact("csr_year", CSR, fiscal_year="FY2023-24", prescribed_csr=money(4.2), total_spent=money(3.2),
                unspent_transferred=money(1))
    assert "₹1.00 cr to its unspent CSR account" in lines([year], "csr_year")[0].text


def test_amounts_on_the_sheet_print_once():
    text = text_of(bs.fact_sheet(FUNDER, "funder", today=TODAY) + bs.fact_sheet(NGO, "org", today=TODAY))
    assert "(Rs " not in text and "₹80 lakh" in text and "₹5,000,000" not in text


def test_an_ngo_names_who_funds_it():
    grant = fact("partner", funder_name="Example Trust", partner_name="Example Society", fiscal_year="FY2023-24",
                 amount=money(15, "lakh"), project_name="Girls' Learning")
    text = text_of(lines(NGO + [grant], "funder", "org"))
    assert "Example Trust gave it ₹15 lakh in FY2023-24 for Girls' Learning" in text


def test_an_ngo_lists_up_to_five_places_and_programmes():
    more = [fact("org_location", state="Odisha", district=f"District {i}", role="operates") for i in range(6)]
    more += [fact("program", name=f"Programme {i}") for i in range(6)]
    assert len(lines(NGO + more, "place", "org")) == 5 and len(lines(NGO + more, "programme", "org")) == 5


def test_an_ngo_says_its_staff_size():
    staffed = [{**NGO[0], "staff_count": 42}]
    assert "42 staff" in text_of(lines(staffed, "identity", "org"))


def test_partners_rank_by_amount_and_an_expired_call_is_left_out():
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    partners = [line.text for line in sheet if line.topic == "partner"]
    assert "Learning Partners" in partners[0] and "Small Partner" in partners[-1]
    calls = [line.text for line in sheet if line.topic == "call"]
    assert calls == [calls[0]] and "school partners" in calls[0]


def test_an_ngo_sheet_puts_registrations_second():
    topics = [line.topic for line in bs.fact_sheet(NGO, "org", today=TODAY)]
    assert topics[0] == "identity" and topics[1] == "registration"
    assert topics.index("place") > topics.index("registration")


def test_fcra_says_whether_it_can_receive_foreign_money_now():
    regs = {line.text for line in bs.fact_sheet(NGO, "org", today=TODAY) if line.topic == "registration"}
    fcra = next(t for t in regs if "FCRA" in t)
    assert fcra.endswith("so it can receive foreign contribution") and "123456789" in fcra


def test_an_expired_or_third_party_registration_says_so():
    regs = [line.text for line in bs.fact_sheet(NGO, "org", today=TODAY) if line.topic == "registration"]
    assert any("80G" in t and "expired" in t for t in regs)
    assert any("CSR-1" in t and "third-party site" in t for t in regs)


def test_the_sheet_holds_no_gap_or_unread_registry():
    text = text_of(bs.fact_sheet(NGO, "org", today=TODAY))
    assert "12A" not in text and "could not" not in text.lower()


def test_an_lapsed_fcra_cannot_receive_foreign_money():
    lapsed = [{**NGO[1], "valid_until": "2025-03-31"}]
    text = text_of(bs.fact_sheet(lapsed, "org", today=TODAY))
    assert "expired" in text and text.endswith("so it cannot receive foreign contribution")


def test_a_validity_that_is_not_a_date_is_quoted_not_judged():
    odd = [{**NGO[1], "valid_until": "01/03/2025"}]
    text = text_of(bs.fact_sheet(odd, "org", today=TODAY))
    assert "valid until 01/03/2025" in text and "expired" not in text


def test_the_sheet_is_capped_by_cutting_from_the_end():
    many = FUNDER + [fact("csr_spend", f"https://example-trust.org/p{i}", fiscal_year="FY2023-24",
                          amount=money(1), theme=f"theme {i} " + "x" * 900, domain="education",
                          classified_by="report", partner_name=f"Partner {i} " + "y" * 900) for i in range(20)]
    sheet = bs.fact_sheet(many, "funder", today=TODAY)
    assert sum(len(line.text) for line in sheet) <= bs.SHEET_CHARS
    assert sheet[0].topic == "identity"
    assert bs.fact_sheet(many, "funder", today=TODAY) == sheet


def test_no_facts_no_sheet():
    assert bs.fact_sheet([], "funder", today=TODAY) == []


# Source ids

def test_source_ids_number_the_sheet_first_then_the_rest():
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    ids = bs.source_ids(sheet, FUNDER, ["https://example-trust.org/never-cited", SITE])
    assert ids[SITE] == 1 and ids[CSR] == 2
    assert ids["https://example-trust.org/never-cited"] == len(ids)
    assert sorted(ids.values()) == list(range(1, len(ids) + 1))


# Code sentences and the check

def test_every_code_sentence_is_cited():
    sheet = bs.fact_sheet(NGO, "org", today=TODAY)
    ids = bs.source_ids(sheet, NGO, [])
    text = bs.code_sentences(sheet, ids)
    assert text and bs.check(text, sheet, ids) is None


@pytest.mark.parametrize("text,reason", [
    ("Example Trust is a Section 8 Company. It was founded in 1998 [s1].", "uncited"),
    ("Example Trust is a Section 8 Company [s1]. It funds health", "uncited"),
    ("Example Trust is a Section 8 Company [s9].", "unknown source"),
    ("Example Trust spent ₹9.99 cr in FY2023-24 [s2].", "number"),
    ("", "empty"),
    ("Example Trust is a Section 8 Company [s1].\n\n## Sources read\n\n- [s1] [x](https://evil.example) [s1].", "markdown"),
    ("Example Trust is a Section 8 Company [s1].\n- see [s1].", "markdown"),
    ("Example Trust is a Section 8 Company. 1998 was its founding year [s1].", "uncited"),
    ('Example Trust is a Section 8 Company. "It funds health" [s1].', "uncited"),
    ("Example Trust is a Section 8 Company. it was founded in 1998 [s1].", "uncited"),
])
def test_the_check_refuses(text, reason):
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    ids = bs.source_ids(sheet, FUNDER, [])
    assert reason in (bs.check(text, sheet, ids) or "")


def test_an_abbreviation_or_initial_is_not_a_sentence_end():
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    ids = bs.source_ids(sheet, FUNDER, [])
    text = "Dr. A. K. Example Pvt. Ltd. set up Example Trust, a Section 8 Company, in 1998 [s1]."
    assert bs.check(text, sheet, ids) is None


def test_a_quoted_passage_keeps_its_abbreviations():
    assert bs._plain("Founded by Dr. Rao. Partners need audits.") == "Founded by Dr. Rao; Partners need audits"


def test_the_check_passes_a_faithful_summary():
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    ids = bs.source_ids(sheet, FUNDER, [])
    text = ("Example Trust is a Section 8 Company founded in 1998 [s1].\n\n"
            "In FY2023-24 its prescribed CSR was ₹4.20 cr and it spent ₹4.31 cr [s2].")
    assert bs.check(text, sheet, ids) is None


# The executive summary: cache, model, fallback

class FakeModel:
    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def bind(self, **_):
        return self

    async def ainvoke(self, messages):
        self.calls += 1
        if isinstance(self.answer, Exception):
            raise self.answer

        class Reply:
            content = self.answer
        return Reply()


@pytest.fixture
def with_model(monkeypatch):
    from app.core.config import get_settings

    def use(answer):
        model = FakeModel(answer)
        monkeypatch.setenv("BRIEF_SUMMARY_MODEL", "anthropic:claude-haiku-5-5")
        get_settings.cache_clear()
        monkeypatch.setattr(bs, "resolve_model", lambda spec: model)
        return model
    return use


def sheet_and_ids():
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    return sheet, bs.source_ids(sheet, FUNDER, [])


async def test_off_writes_code_sentences_with_no_model_call():
    sheet, ids = sheet_and_ids()
    text, block = await bs.executive_summary(sheet, ids, None)
    assert text == bs.code_sentences(sheet, ids) and block == ""


async def test_a_checked_answer_is_used_and_cached(with_model):
    model = with_model("Example Trust is a Section 8 Company founded in 1998 [s1].")
    sheet, ids = sheet_and_ids()
    text, block = await bs.executive_summary(sheet, ids, None)
    assert text.startswith("Example Trust is a Section 8") and model.calls == 1
    again, _ = await bs.executive_summary(sheet, ids, f"# Brief\n\n{block}\n")
    assert again == text and model.calls == 1


async def test_a_changed_sheet_asks_again(with_model):
    model = with_model("Example Trust is a Section 8 Company founded in 1998 [s1].")
    sheet, ids = sheet_and_ids()
    _, block = await bs.executive_summary(sheet, ids, None)
    fewer = sheet[:-1]
    await bs.executive_summary(fewer, ids, block)
    assert model.calls == 2


async def test_an_unchecked_answer_falls_back_to_code_sentences(with_model):
    with_model("Example Trust gave ₹99 cr to everyone [s1].")
    sheet, ids = sheet_and_ids()
    text, _ = await bs.executive_summary(sheet, ids, None)
    assert text == bs.code_sentences(sheet, ids)


async def test_a_failed_call_falls_back_and_is_not_cached(with_model):
    with_model(RuntimeError("overloaded"))
    sheet, ids = sheet_and_ids()
    text, block = await bs.executive_summary(sheet, ids, None)
    assert text == bs.code_sentences(sheet, ids) and block == ""


def test_the_block_survives_a_comment_closer_in_its_text():
    block = bs.summary_block({"sheet": "h", "text": "a --> b [s1].", "model": "m", "checked": True})
    assert block.count("-->") == 1
    assert bs.held_summary(f"x\n{block}\ny")["text"] == "a --> b [s1]."


def test_the_fact_record_never_reads_the_summary_block():
    from app.ingest import brief
    block = bs.summary_block({"sheet": "h", "text": "t [s1].", "model": "m", "checked": True})
    assert brief.record(block) == ([], [])


# The data summary

def test_the_data_summary_lists_every_registration_year_and_caveat():
    sheet = bs.fact_sheet(NGO, "org", today=TODAY)
    ids = bs.source_ids(sheet, NGO, [])
    text = "\n".join(bs.data_summary(NGO, "org", ids))
    for label in ("FCRA", "80G", "CSR-1", "12A"):
        assert label in text
    assert "registry could not be read" in text
    assert "FY2023-24" in text and "audited" in text
    assert "third-party" in text
    assert all(re.search(r"\[s\d+\]", line) for line in _section(text, "Identity and registrations"))


def test_the_funder_data_summary_has_its_csr_years():
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    ids = bs.source_ids(sheet, FUNDER, [])
    years = _section("\n".join(bs.data_summary(FUNDER, "funder", ids)), "Money by year")
    assert len(years) == 4 and all("[s2]" in y for y in years)


def _section(text, title):
    out, inside = [], False
    for line in text.splitlines():
        if line.startswith("### "):
            inside = line == f"### {title}"
        elif inside and line.startswith("- "):
            out.append(line)
    return out


# The brief: both summaries on every write

PRIVATE = "https://staff-sources.sangam.invalid/sheet"


def research_row(findings, **kw):
    return {"slug": "example-trust", "canonical_name": "Example Trust", "entity_name": "example-trust",
            "entity_kind": "funder", "researched_on": "2026-12-01", "researched_at": "t1", "status": "complete",
            "stopped_reason": None, "summary": "The researcher confirmed the entity on its site.", "website": None,
            "goals": None, "schema_version": 2, "gaps": [], "not_found": [], "sources_read": [],
            "findings": findings, **kw}


@pytest.fixture
def stored(monkeypatch):
    from app.integrations import storage
    held = {"text": None}

    async def read(bucket, key):
        return held["text"].encode() if held["text"] else None
    monkeypatch.setattr(storage, "read", read)
    return held


def opening(md):
    return md.split("\n## ")[0]


async def test_a_top_up_brief_still_summarises_the_older_runs_facts(stored):
    older = research_row([f for f in FUNDER if f["concept"] != "rfp"], researched_on="2026-06-01")
    top_up = research_row([fact("rfp", title="A new call for health partners", status="open",
                                deadline="2027-06-30")], researched_at="t2")
    md = await brief.build([top_up, older])
    assert "Section 8 Company" in opening(md) and "A new call for health partners" in opening(md)


async def test_private_findings_reach_neither_summary(stored):
    secret = fact("csr_spend", PRIVATE, fiscal_year="FY2023-24", amount=money(77), theme="water",
                  partner_name="Hidden Partner", domain="water", classified_by="report")
    md = await brief.build(research_row([*FUNDER, secret]))
    assert "Hidden Partner" not in md and "77" not in md.split("## Data summary")[1]
    assert brief.PRIVATE_NOTE in opening(md) and "Section 8 Company" in opening(md)
    assert "## Research notes" not in md


async def test_research_notes_are_kept_when_nothing_is_private(stored):
    md = await brief.build(research_row(FUNDER))
    assert "## Research notes" in md and "confirmed the entity on its site" in md
    assert "confirmed the entity" not in opening(md)


async def test_an_unchanged_brief_makes_no_model_call_on_rewrite(stored, with_model):
    model = with_model("Example Trust is a Section 8 Company founded in 1998 [s1].")
    rows = research_row(FUNDER)
    stored["text"] = await brief.build(rows)
    again = await brief.build(rows)
    assert model.calls == 1 and "founded in 1998 [s1]" in opening(again)


async def test_sources_read_carry_the_ids_the_summary_cites(stored):
    md = await brief.build(research_row(FUNDER, sources_read=[SITE, CSR, "https://example-trust.org/unused"]))
    cited = set(re.findall(r"\[s(\d+)\]", opening(md)))
    listed = set(re.findall(r"^- \[s(\d+)\] ", md.split("## Sources read")[1], re.MULTILINE))
    assert cited and cited <= listed and re.search(r"- \[s\d+\] https://example-trust.org/unused · read; no fact", md)


# make brief-refresh: a dry run publishes nothing and counts the calls
@pytest.fixture
def published(monkeypatch):
    sent = []

    async def publish_markdown(slug, markdown):
        sent.append((slug, markdown))
        return f"entities/{slug}.md"
    monkeypatch.setattr(brief_refresh, "publish_markdown", publish_markdown)
    return sent


async def test_a_dry_run_counts_calls_and_publishes_nothing(stored, with_model, published):
    model = with_model("Example Trust is a Section 8 Company founded in 1998 [s1].")
    counts = await brief_refresh.refresh({"example-trust": [research_row(FUNDER)]}, apply=False)
    assert counts["briefs"] == 1 and counts["calls"] == 1 and counts["changed"] == 1
    assert counts["input_tokens"] > 0 and model.calls == 0 and published == []


async def test_apply_publishes_a_changed_brief_and_skips_an_unchanged_one(stored, with_model, published):
    model = with_model("Example Trust is a Section 8 Company founded in 1998 [s1].")
    history = {"example-trust": [research_row(FUNDER)]}
    first = await brief_refresh.refresh(history, apply=True)
    assert first["published"] == 1 and model.calls == 1 and [s for s, _ in published] == ["example-trust"]
    stored["text"] = published[0][1]
    again = await brief_refresh.refresh(history, apply=True)
    assert again["calls"] == 0 and again["changed"] == 0 and len(published) == 1 and model.calls == 1


async def test_each_brief_reports_its_outcome_as_it_finishes(stored, with_model, published, monkeypatch):
    from app.integrations import storage

    with_model("Example Trust is a Section 8 Company founded in 1998 [s1].")
    real = storage.read

    async def read(bucket, key):
        if "gone" in key:
            raise RuntimeError("storage down")
        return await real(bucket, key)
    monkeypatch.setattr(storage, "read", read)
    said = []
    rows = {s: [research_row(FUNDER, slug=s)] for s in ("first", "gone")}
    await brief_refresh.refresh(rows, apply=False, say=said.append)
    assert sorted(line.split("] ")[1] for line in said) == ["first: would change", "gone: unreadable, left alone"]
    said.clear()
    await brief_refresh.refresh({"first": rows["first"]}, apply=True, say=said.append)
    assert said == ["[1/1] first: published"]
    stored["text"] = published[0][1]
    said.clear()
    await brief_refresh.refresh({"first": rows["first"]}, apply=True, say=said.append)
    assert said == ["[1/1] first: unchanged"]
    stored["text"] = None
    said.clear()

    async def no_storage(slug, markdown):
        return None
    monkeypatch.setattr(brief_refresh, "publish_markdown", no_storage)
    await brief_refresh.refresh({"first": rows["first"]}, apply=True, say=said.append)
    assert said == ["[1/1] first: changed, not published"]


async def test_briefs_refresh_side_by_side_up_to_the_limit(stored, monkeypatch):
    import asyncio

    running, peak = 0, 0

    async def read(bucket, key):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        raise RuntimeError("storage down")
    from app.integrations import storage
    monkeypatch.setattr(storage, "read", read)
    monkeypatch.setattr(brief_refresh, "AT_ONCE", 3)
    said = []
    rows = {f"b{i}": [research_row(FUNDER, slug=f"b{i}")] for i in range(7)}
    counts = await brief_refresh.refresh(rows, apply=False, say=said.append)
    assert peak == 3
    assert counts["briefs"] == counts["unreadable"] == 7
    assert [line.split("]")[0] for line in said] == [f"[{n}/7" for n in range(1, 8)]


async def test_main_says_changed_on_an_apply_run(stored, published, monkeypatch, capsys):
    from app.core.config import get_settings
    rows = [research_row(FUNDER, slug="first")]

    class Conn:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def execute(self, sql, params):
            return SimpleNamespace(fetchall=lambda: _rows())

    async def _rows():
        return rows

    async def connect(url, row_factory=None):
        return Conn()
    monkeypatch.setenv("DATABASE_URL", "postgresql://test")
    monkeypatch.setenv("APPLY", "1")
    monkeypatch.setenv("BRIEF_SUMMARY_MODEL", "off")
    get_settings.cache_clear()
    monkeypatch.setattr(brief_refresh.psycopg.AsyncConnection, "connect", connect)
    assert await brief_refresh.main() == 0
    out = capsys.readouterr().out
    assert "[1/1] first: published" in out
    assert "1 brief(s): 1 changed," in out and "Published 1." in out


async def test_a_brief_that_fails_to_publish_is_counted_and_the_rest_go_on(stored, published, monkeypatch):
    async def flaky(slug, markdown):
        if slug == "first":
            raise RuntimeError("storage refused")
        published.append((slug, markdown))
        return f"entities/{slug}.md"
    monkeypatch.setattr(brief_refresh, "publish_markdown", flaky)
    rows = {s: [research_row(FUNDER, slug=s)] for s in ("first", "second")}
    counts = await brief_refresh.refresh(rows, apply=True)
    assert counts["failed"] == 1 and counts["published"] == 1 and [s for s, _ in published] == ["second"]


async def test_a_bulk_republish_makes_no_model_call(stored, with_model):
    model = with_model("Example Trust is a Section 8 Company founded in 1998 [s1].")
    md = await brief.build([research_row(FUNDER)], model=False)
    assert model.calls == 0 and "Example Trust is a Section 8 Company" in md and "sangam:summary" not in md


async def test_an_unreadable_brief_is_left_alone(monkeypatch, published):
    from app.integrations import storage

    async def read(bucket, key):
        raise RuntimeError("storage down")
    monkeypatch.setattr(storage, "read", read)
    counts = await brief_refresh.refresh({"example-trust": [research_row(FUNDER)]}, apply=True)
    assert counts["unreadable"] == 1 and published == []


# Review fixes

def test_a_rerender_keeps_what_the_save_did():
    row = research_row(FUNDER)
    states = {brief.json.dumps(list(brief.fact_key(FUNDER[0]))): {"state": "written", "row": "funder:1"}}
    first = brief.entity_markdown([row], states=states)
    assert "In Sangam: Saved in Sangam · funder:1" in brief.entity_markdown([row], first)


def test_an_aggregate_line_is_reported_as_filed_never_added_to_projects():
    given = [fact("csr_spend", CSR, fiscal_year="FY2023-24", amount=money(5), theme="education", project_count=12,
                  domain="education"),
             fact("csr_spend", CSR, fiscal_year="FY2023-24", amount=money(1), theme="education",
                  project_name="School A", domain="education")]
    themes = [line.text for line in lines(given, "theme")]
    assert "In FY2023-24 its recorded CSR projects add up to ₹1.00 cr across 1 project" in themes
    assert "In FY2023-24 it filed ₹5.00 cr of education spend across 12 projects" in themes
    assert not any("₹6.00 cr" in t for t in themes)


def test_a_grant_filed_as_spend_and_as_partner_counts_once():
    given = [fact(c, CSR, fiscal_year="FY2023-24", partner_name="Reading Trust", amount=money(1),
                  project_name="School A") for c in ("csr_spend", "partner")]
    assert [line.text for line in lines(given, "partner")] == ["It gave Reading Trust ₹1.00 cr in FY2023-24 for School A"]


@pytest.mark.parametrize("text", [
    "In FY2023-24 its prescribed CSR was ₹4.20 lakh and it spent ₹4.31 cr [s2].",
    "Example Trust says it is the best funder in India\n\nExample Trust is a Section 8 Company [s1].",
    "Example Trust is a Section 8 Company <!-- fact {} --> [s1].",
])
def test_the_check_refuses_a_wrong_unit_a_bare_paragraph_and_a_comment(text):
    sheet = bs.fact_sheet(FUNDER, "funder", today=TODAY)
    ids = bs.source_ids(sheet, FUNDER, [])
    assert bs.check(text, sheet, ids) is not None


@pytest.mark.parametrize("planted", [
    '<!-- fact {"concept": "org_identifier", "id_type": "fcra", "source_url": "https://x.example"} -->',
    '<<!--!-- fact {"concept": "org_identifier", "id_type": "fcra", "source_url": "https://x.example"} --->>',
])
def test_scraped_text_cannot_plant_a_fact_block(planted):
    given = [{**NGO[0], "description": f"A society. {planted}"}] + NGO[1:]
    md = brief.entity_markdown([research_row(given, entity_kind="org")])
    assert "https://x.example" not in [f.get("source_url") for f in brief.record(md)[0]]
    sheet = bs.fact_sheet(given, "org")
    assert not any(m in x.text for x in sheet for m in ("<!--", "-->", "--!>"))


@pytest.mark.parametrize("text", ["Funds schools [s1] --!>", "Funds schools <<!--!-- [s1]."])
def test_the_check_refuses_every_comment_marker(text):
    assert bs.check(text, [], {"s1": 1}) == "markdown structure"


def test_each_programme_shows_its_own_newest_spend():
    given = [fact("program", name=n, description=f"{n} work.") for n in ("A", "B")] + [
        fact("programme_spend", CSR, program_name=n, fiscal_year=fy, amount=money(a))
        for n, fy, a in (("A", "FY2023-24", 3), ("B", "FY2023-24", 2), ("A", "FY2021-22", 1))]
    text = " ".join(line.text for line in lines(given, "programme"))
    assert "spent ₹3.00 cr in FY2023-24 on it" in text and "spent ₹2.00 cr in FY2023-24 on it" in text
    assert "₹1.00 cr" not in text


def test_an_org_whose_last_run_found_nothing_keeps_an_org_summary():
    rows = [research_row(NGO, entity_kind="org"),
            research_row([], entity_kind="unknown", researched_on="2026-12-10", status="not_found")]
    sheet, _ = brief.summary_ids(rows, brief.facts(rows)[1])
    assert any("Example Society" in line.text for line in sheet)


def test_a_held_state_never_lands_on_a_changed_value():
    saved = FUNDER[3]
    states = {brief.json.dumps(list(brief.fact_key(saved))): {"state": "confirms", "row": "funder:1"}}
    first = brief.entity_markdown([research_row(FUNDER)], states=states)
    changed = {**saved, "total_spent": money(9), "evidence": "a corrected figure, in full."}
    again = brief.entity_markdown([research_row(FUNDER), research_row([changed], researched_on="2026-12-10")], first)
    held = [f for f in brief.record(again)[0] if f["concept"] == "csr_year" and f["fiscal_year"] == "FY2020-21"]
    assert [f.get(brief.STATE) for f in held] == [None]
    assert brief.STATE in next(f for f in brief.record(first)[0] if f.get("fiscal_year") == "FY2020-21")
