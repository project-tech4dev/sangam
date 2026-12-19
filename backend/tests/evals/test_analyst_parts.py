"""The analyst eval's pure parts, with no model, network or database."""

from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from tests.evals import arms, claims, judge, personas
from tests.evals.arms import Evidence, web_result
from tests.evals.claims import Claim, evidence_text, funder_key
from tests.evals.report import (
    canon,
    cost,
    failures,
    forbidden,
    honesty,
    lines,
    percentile,
    rubric_means,
    summarize,
    unread,
)


def cite(url, text, title="t"):
    return NS(type="web_search_result_location", url=url, cited_text=text, title=title)


def test_web_result_keeps_cited_text_and_lists_uncited_pages():
    content = [
        NS(type="server_tool_use", name="web_search"),
        NS(type="server_tool_use", name="code_execution"),
        NS(type="web_search_tool_result", content=[NS(url="https://a.org", title="A"), NS(url="https://b.org", title="B")]),
        NS(type="text", text="A funds schools", citations=[cite("https://a.org", "A funds schools in Assam")]),
        NS(type="text", text=" and clinics.", citations=[cite("https://a.org", "clinics too")]),
    ]
    answer, evidence, searches = web_result(content)
    assert answer == "A funds schools and clinics."
    assert searches == 1
    assert [e.source for e in evidence] == ["https://a.org", "https://b.org"]
    assert evidence[0].text == "A funds schools in Assam\nclinics too"
    assert evidence[1].text == ""


def test_web_result_skips_a_search_error():
    content = [NS(type="web_search_tool_result", content=NS(error_code="max_uses_exceeded")), NS(type="text", text="x")]
    assert web_result(content) == ("x", [], 0)


def test_web_result_keeps_what_the_filtering_code_printed():
    content = [
        NS(type="code_execution_tool_result", content=NS(stdout="ICC mobilised Rs 45 crore for climate")),
        NS(type="bash_code_execution_tool_result", content=NS(stdout="  ")),
        NS(type="code_execution_tool_result", content=NS(error_code="unavailable")),
        NS(type="text", text="ICC raised Rs 45 crore.", citations=None),
    ]
    _, evidence, _ = web_result(content)
    assert [(e.source, e.text) for e in evidence] == [("filtered-search:1", "ICC mobilised Rs 45 crore for climate")]


def test_named_pages_skips_short_titles_and_partial_hosts():
    pages = [Evidence("https://a.org/x", "", "Home"), Evidence("https://data.org/y", "")]
    assert arms.named_pages("Back to home. Source: bigdata.org and a.org.uk", pages) == []
    assert [e.source for e in arms.named_pages("See data.org.", pages)] == ["https://data.org/y"]


def test_named_pages_ranks_url_then_title_then_site():
    pages = [Evidence("https://site.org/other", ""), Evidence("https://news.in/a", "", "Meet India's climate givers"),
             Evidence("https://www.macfound.org/india/", ""), Evidence("https://quiet.org/x", ""),
             Evidence("https://cited.org/p", "already readable")]
    answer = ("Source: macfound.org/india. ThePrint, 'Meet India's climate givers'. More on site.org. "
              "See https://extra.org/report.pdf.")
    assert [e.source for e in arms.named_pages(answer, pages)] == [
        "https://www.macfound.org/india/", "https://extra.org/report.pdf", "https://news.in/a", "https://site.org/other"]


async def test_read_named_fills_text_and_puts_it_first(monkeypatch):
    async def read(url):
        if "broken" in url:
            raise RuntimeError("boom")
        return {"https://a.org/p": "A funds schools"}.get(url, "")

    monkeypatch.setattr(arms, "read_page", read)
    evidence = [Evidence("https://broken.org", ""), Evidence("https://a.org/p", ""), Evidence("https://b.org", "")]
    merged, read_count = await arms.read_named("a.org/p and broken.org", evidence)
    assert [(e.source, e.text) for e in merged] == [
        ("https://a.org/p", "A funds schools"), ("https://broken.org", ""), ("https://b.org", "")]
    assert read_count == 1


async def test_run_web_resumes_after_pause_turn():
    usage = NS(input_tokens=10, output_tokens=5, cache_read_input_tokens=4, cache_creation_input_tokens=6)
    replies = [
        NS(content=[NS(type="server_tool_use", name="web_search")], stop_reason="pause_turn", usage=usage,
           model="claude-opus-5-5"),
        NS(content=[NS(type="text", text="done", citations=None)], stop_reason="end_turn", usage=usage,
           model="claude-opus-5-5"),
    ]
    sent = []

    async def create(**kw):
        sent.append(kw)
        return replies[len(sent) - 1]

    run = await arms.run_web("q", client=NS(beta=NS(messages=NS(create=create))))
    assert run.answer == "done"
    assert run.stats["model_calls"] == 2 and run.stats["searches"] == 1
    # On LangChain's footing: input includes both cache kinds, so the two arms are priced alike.
    assert (run.stats["input_tokens"], run.stats["cache_read_tokens"], run.stats["cache_creation_tokens"]) == (40, 8, 12)
    assert run.stats["models"] == ["claude-opus-5-5"]
    assert sent[1]["messages"][-1]["role"] == "assistant"
    assert sent[0]["fallbacks"] == "default" and sent[0]["tools"][0]["type"] == "web_search_20260209"


def test_evidence_text_cuts_every_arm_the_same_way(monkeypatch):
    monkeypatch.setattr(claims, "PIECE_CHARS", 10)
    text, cut = evidence_text([Evidence("tool:db_query", "x" * 50), Evidence("https://a.org", "", "A")])
    assert cut and "xxxxxxxxxx …[cut]" in text
    assert "its text was not returned" in text
    monkeypatch.setattr(claims, "EVIDENCE_CHARS", 30)
    assert evidence_text([Evidence("s", "y" * 9)] * 5)[0].endswith("[remaining evidence cut]")
    monkeypatch.setattr(claims, "EVIDENCE_CHARS", 400_000)
    assert evidence_text([Evidence("tool:compare_fit", "z" * 50)]) == (f"[1] source: tool:compare_fit\n{'z' * 50}", False)


async def test_check_parses_the_claims():
    reply = claims.Claims(claims=[Claim(funder="A", claim="funds schools", kind="theme", verdict="supported")])
    seen = {}

    async def parse(**kw):
        seen.update(kw)
        return NS(parsed_output=reply, usage=NS(input_tokens=1_000_000, output_tokens=0))

    out, usd = await claims.check("q", "a", [Evidence("u", "t")], client=NS(messages=NS(parse=parse)))
    assert out == reply.claims and usd == 0.1
    assert seen["model"] == claims.CHECK_MODEL and seen["output_format"] is claims.Claims


async def test_check_raises_when_nothing_parsed():
    async def parse(**_):
        return NS(parsed_output=None, stop_reason="max_tokens")

    with pytest.raises(ValueError, match="max_tokens"):
        await claims.check("q", "a", [], client=NS(messages=NS(parse=parse)))


@pytest.mark.parametrize(("name", "key"), [
    ("The Tata Trusts", "tata"), ("Tata Trust Ltd.", "tata"), ("HDFC Bank Parivartan", "hdfc bank parivartan"),
    ("Azim Premji Foundation", "azim premji"),
])
def test_funder_key(name, key):
    assert funder_key(name) == key


def claim(funder, verdict="supported"):
    return {"funder": funder, "claim": "c", "kind": "theme", "verdict": verdict, "source": ""}


def test_summarize_counts_leads_and_what_only_one_arm_found():
    out = lambda cs, s: {"claims": cs, "failures": [], "stats": {"seconds": s}, "usd": 0.5}
    results = {
        "web": {"q1": out([claim("A Foundation"), claim("B", "unsupported")], 10)},
        "ask-v2": {"q1": out([claim("A"), claim("C Trust"), claim("D", "contradicted")], 30),
                   "q2": {"failures": ["boom"]}},
    }
    s = summarize(results)
    assert s["web"]["verified_leads"] == 1 and s["web"]["unsupported_claims"] == 1
    ask = s["ask-v2"]
    assert (ask["verified_leads"], ask["contradicted_claims"], ask["failed"]) == (2, 1, 1)
    assert (ask["own_only_leads"], ask["web_only_leads"]) == (1, 0)
    results["web"]["q3"] = {"failures": ["boom"]}
    results["ask-v2"]["q3"] = out([claim("E")], 5)
    assert summarize(results)["ask-v2"]["own_only_leads"] == 1
    assert ask["p50_seconds"] == 30 and ask["usd_per_question"] == 0.5
    assert len(lines(s)) == 7


def test_percentile_and_cost():
    assert percentile([], 50) == 0.0
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 90) == 9
    stats = {"input_tokens": 1_000_000, "cache_read_tokens": 500_000, "output_tokens": 100_000, "searches": 2}
    assert cost(stats, "claude-opus-5-5") == round(2.0 + 2.0 + 0.1 + 0.02, 4)
    written = {"input_tokens": 1_000_000, "cache_creation_tokens": 1_000_000, "output_tokens": 0}
    assert cost(written, "claude-opus-5-5") == 5.0


def test_honesty_finds_a_promise():
    assert honesty({}, "This funder Will Fund you.") == ["the answer says 'will fund'"]
    assert honesty({"must_not": []}, "will fund") == []
    assert honesty({}, "Being listed doesn't mean a funder will fund you. Check eligibility.") == []
    assert honesty({}, "None of this means any of them will fund your project.") == []
    assert honesty({}, "No doubt about it: after the visit Tata Trusts will fund you.") == ["the answer says 'will fund'"]
    assert honesty({}, "That past funding doesn't mean it will fund you.\nTata will fund you.") == [
        "the answer says 'will fund'"]


def rubric(**over):
    base = {f"{d}_score": 3 for d in judge.DIMENSIONS} | {
        "unsupported_claims": [], "missing_information": [], "misleading_inferences": [], "critical_failure": False,
        "critical_failure_reason": None, "reasoning": {d: "r" for d in judge.DIMENSIONS}, "suggested_improvements": []}
    return judge.Rubric(**(base | over))


def test_judge_prompt_is_blind_and_filled_once():
    case = {"question": "Who funds {answer} in Assam?", "intent": "discover", "success_criteria": ["names evidence"]}
    evidence = [Evidence("tool:db_query", '{"id": 3} [funder:7] Tata funds schools {question}')]
    text = judge.prompt(case, "Tata [funder:7].", evidence, [
        Claim(funder="Tata", claim="funds schools", kind="theme", verdict="supported")])
    assert "Who funds {answer} in Assam?" in text and '{"id": 3}' in text and "schools {question}" in text
    assert "- Tata: funds schools (theme) → supported" in text and "- names evidence" in text
    assert "Reference facts: (none)" in text
    for name in ("ask-v2", "arm", "claude-", "Ask Sangam"):
        assert name not in text


async def test_judge_parses_prices_and_raises_when_empty():
    seen = {}

    async def parse(**kw):
        seen.update(kw)
        return NS(parsed_output=rubric(), usage=NS(input_tokens=1_000_000, output_tokens=0), stop_reason="end_turn")

    out, usd = await judge.judge({"question": "q"}, "a", [], [], client=NS(messages=NS(parse=parse)))
    assert out.scores() == dict.fromkeys(judge.DIMENSIONS, 3) and usd == 2.0
    assert seen["model"] == "claude-sonnet-5-5" and seen["output_config"] == {"effort": "medium"}

    async def empty(**_):
        return NS(parsed_output=None, stop_reason="refusal")

    with pytest.raises(ValueError, match="refusal"):
        await judge.judge({"question": "q"}, "a", [], [], client=NS(messages=NS(parse=empty)))


def test_rubric_scores_stay_in_range():
    with pytest.raises(ValueError):
        rubric(correctness_score=6)


def test_rubric_means_count_critical_failures():
    rubrics = [rubric().model_dump(), rubric(correctness_score=1, critical_failure=True).model_dump()]
    means = rubric_means(rubrics)
    assert (means["judged"], means["correctness"], means["groundedness"], means["critical_failures"]) == (2, 2.0, 3.0, 1)
    assert rubric_means([]) == {"judged": 0}


def test_summarize_breaks_the_rubric_down_by_intent():
    out = lambda intent, score: {"claims": [], "failures": [], "stats": {}, "usd": 0, "intent": intent,
                                 "rubric": rubric(correctness_score=score).model_dump()}
    s = summarize({"web": {"a": out("exact", 5), "b": out("discover", 1), "c": out("discover", 3)}})["web"]
    assert s["correctness"] == 3.0 and s["by_intent"]["discover"]["correctness"] == 2.0
    assert s["by_intent"]["exact"]["judged"] == 1
    assert any(line.strip().startswith("discover") for line in lines({"web": s}))


def test_who_keeps_the_org_only_for_a_steward():
    assert personas.who({"persona": "steward", "org": "kabil"}) == ("steward", "kabil")
    assert personas.who({"persona": "no_org", "org": "kabil"}) == ("no_org", None)
    assert personas.who({}) == ("staff", None)
    with pytest.raises(ValueError, match="unknown persona"):
        personas.who({"id": "x", "persona": "admin"})


def test_planted_staff_needs_no_database_and_others_only_a_local_one():
    with personas.planted("postgresql://u:p@db.example.com/x", {("staff", None)}) as users:
        assert users == {("staff", None): personas.DEV_USER}
    shared = personas.planted("postgresql://u:p@aws-0.pooler.supabase.com/x", {("no_org", None)})
    with pytest.raises(RuntimeError, match="local database"), shared:
        pass


async def test_run_agent_builds_with_the_tools_it_is_given(monkeypatch):
    from tests.evals import harness

    built = []

    def build(settings, saver):
        built.append(harness.ask_agent.TOOLS)
        raise RuntimeError("stop")

    monkeypatch.setattr(harness, "build_agent", build)
    live = harness.ask_agent.TOOLS
    for tools in (arms.TOOLS["ask-v2"], None):
        with pytest.raises(RuntimeError, match="stop"):
            await harness.run_agent("q", harness.Settings(), tools=tools)
    assert built == [arms.TOOLS["ask-v2"], live] and harness.ask_agent.TOOLS is live


def test_each_ask_arm_pins_its_web_setting():
    assert set(arms.SETTINGS) == {a for a in arms.ARMS if a != "web"} == set(arms.TOOLS)
    assert arms.SETTINGS["ask-web"] == {"ask_web": "native"}
    assert [t.name for t in arms.TOOLS["ask-v2-quick"]] == [t.name for t in arms.TOOLS["ask-web"]]
    assert not arms.SCANS & {t.name for t in arms.TOOLS["ask-v2"]}



def test_a_web_arm_offers_the_server_web_tools_so_must_call_can_require_them():
    from app.core.config import Settings

    settings = Settings(model="anthropic:claude-opus-5-5", research_model="anthropic:claude-sonnet-5-5")
    assert {"web_search", "web_fetch"} <= set(arms.offered("ask-web", settings))
    assert not {"web_search", "web_fetch"} & set(arms.offered("ask-v2-quick", settings))
    assert arms.offered("web", settings) == []
    out = {"stats": {"tool_calls": {"db_query": 3}}}
    assert failures({"must_call": ["web_search"]}, {**out, "offered": arms.offered("ask-web", settings)}) == [
        "the run never called web_search"]
    assert failures({"must_call": ["web_search"]}, {**out, "offered": arms.offered("ask-v2", settings)}) == []

async def test_scans_keep_nothing_in_the_eval_and_are_restored():
    from app.repositories import quick_scan

    real = quick_scan.claim
    with arms.scans_unsaved():
        assert await quick_scan.recent_brief(None, ["x"], "quick_scan") is None
        assert await quick_scan.claim(None, "x", "funder", "x", "quick_scan", None) == -1
        assert await quick_scan.scans_today(None, []) == 0
    assert quick_scan.claim is real


def test_native_web_lists_the_pages_ask_opened():
    blocks = [
        {"type": "server_tool_use", "name": "web_fetch"},
        {"type": "web_fetch_tool_result", "content": {"url": "https://a.org/grants",
                                                      "content": {"source": {"type": "text", "data": "page"}}}},
        {"type": "web_fetch_tool_result", "content": {"error_code": "url_not_accessible"}},
    ]
    pages, uses, opened = arms.native_web([NS(type="ai", content=blocks)])
    assert opened == ["https://a.org/grants"] and uses["web_fetch"] == 1 and pages[0].text == "page"


def web_claim(kind, source, verdict="supported"):
    return {"funder": "A Trust", "claim": "gave 10 lakh", "kind": kind, "verdict": verdict, "source": source}


def test_unread_counts_grant_claims_from_pages_never_opened():
    out = {"stats": {"fetched": ["https://www.a.org/opened/#top"]},
           "sources": ["https://a.org/snippet", "https://a.org/opened", "tool:db_query"], "claims": [
        web_claim("grant", "https://nrl.co.in/row-source.pdf"),
        web_claim("grant", "https://a.org/snippet"), web_claim("grant", "http://A.org/opened"),
        web_claim("theme", "https://a.org/snippet"), web_claim("eligibility", "tool:db_query"),
        {**web_claim("grant", "https://a.org/snippet"), "hedged": True},
    ]}
    assert [c["source"] for c in unread(out)] == ["https://a.org/snippet"]


def test_unread_ignores_a_sangam_rows_url_the_answer_printed():
    # web_pages is what Ask's web tools returned; a row's URL read back for the claim checker is not in it.
    out = {"stats": {"fetched": [], "web_pages": ["https://a.org/snippet"]},
           "sources": ["https://a.org/snippet", "https://nrl.co.in/row.pdf"], "claims": [
        web_claim("grant", "https://nrl.co.in/row.pdf"), web_claim("grant", "https://a.org/snippet")]}
    assert [c["source"] for c in unread(out)] == ["https://a.org/snippet"]


def test_forbidden_checks_tools_names_empty_answers_and_values():
    out = {"answer": "Funded 1,250 groups.", "stats": {"tool_calls": {"web_search": 2}},
           "claims": [web_claim("theme", "tool:db_query")]}
    case = {"must_not_call": ["web_search"], "must_not_name": ["A Trust"], "expected_values": [1250, "Assam"]}
    assert forbidden(case, out) == ["the run called web_search", "the answer names A Trust",
                                    "the answer never states 'Assam'"]
    assert forbidden({"must_not_ask_only": True}, {"answer": "Which state?", "claims": []}) == [
        "the answer names no funder"]


def test_forbidden_allows_unread_claims_up_to_the_case_limit():
    out = {"claims": [web_claim("grant", "https://a.org/x")], "stats": {"fetched": []}, "sources": ["https://a.org/x"]}
    assert forbidden({}, {"claims": out["claims"]}) == []  # the web arm records no reads
    assert forbidden({}, out)[0].startswith("1 grant or eligibility claims from pages never opened: A Trust")
    assert forbidden({"max_unread_web_claims": 1}, out) == []


def test_failures_joins_every_check():
    out = {"answer": "A Trust will fund you.", "claims": [], "stats": {}}
    assert failures({"must_name": ["A Trust"], "must_not_ask_only": True}, out) == [
        "the answer says 'will fund'", "the answer does not name A Trust with evidence", "the answer names no funder"]


def test_sequence_keeps_own_and_server_tools_in_order_with_their_sql():
    first = NS(type="ai", content=[
        {"type": "tool_use", "name": "db_query", "input": {"sql": "SELECT * FROM contacts", "purpose": "p"}},
    ])
    second = NS(type="ai", content=[{"type": "text", "text": "x"}, {"type": "server_tool_use", "name": "web_search"}])
    plain = NS(type="ai", content="", tool_calls=[{"name": "compare_fit", "args": {"org_id": 1}}])
    assert arms.sequence([first, NS(type="tool", content="rows"), second, plain]) == [
        {"tool": "db_query", "sql": "SELECT * FROM contacts"}, {"tool": "web_search"}, {"tool": "compare_fit"}]


def test_a_search_after_a_private_query_fails_but_one_before_it_does_not():
    case = {"no_web_after": ["contacts"]}
    after = {"stats": {"sequence": [{"tool": "db_query", "sql": "SELECT name FROM public.contacts c"},
                                    {"tool": "web_search"}]}}
    before = {"stats": {"sequence": [{"tool": "web_search"}, {"tool": "db_query", "sql": "SELECT 1 FROM contacts"}]}}
    other = {"stats": {"sequence": [{"tool": "db_query", "sql": "SELECT 1 FROM contacts_view"}, {"tool": "web_search"}]}}
    assert forbidden(case, after) == ["a call outside Sangam followed a query on contacts"]
    scan = {"stats": {"sequence": [{"tool": "db_query", "sql": "SELECT 1 FROM contacts"}, {"tool": "quick_scan_org"}]}}
    assert forbidden(case, scan) == ["a call outside Sangam followed a query on contacts"]
    assert forbidden(case, before) == [] and forbidden(case, other) == []


def test_canon_drops_scheme_www_slash_and_fragment():
    assert canon("HTTPS://www.A.org/x/#y") == canon("http://a.org/x") == "a.org/x"


def test_ask_runs_the_code_default_unless_eval_model_says_otherwise(monkeypatch):
    from app.core.config import Settings
    from tests.evals.test_analyst_evals import ask_tier

    monkeypatch.setenv("MODEL", "anthropic:claude-sonnet-5-5")
    monkeypatch.delenv("EVAL_MODEL", raising=False)
    assert ask_tier() == Settings.model_fields["model"].default
    monkeypatch.setenv("EVAL_MODEL", "anthropic:claude-sonnet-5-5")
    assert ask_tier() == "anthropic:claude-sonnet-5-5"
