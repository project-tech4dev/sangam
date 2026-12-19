import json
from dataclasses import asdict
from types import SimpleNamespace

from app.ask.prompt import NO_WEB
from improve.review import (
    CLIP,
    Review,
    agreement,
    context_report,
    estimate,
    findings_report,
    prompt,
    review_all,
    signals,
    turn,
)


def observations() -> list[dict]:
    return [
        {"id": "root", "startTime": "2026-12-15T10:00:00Z", "type": "SPAN", "name": "sangam_ask",
         "input": "Which funders support education in Assam?", "output": "None exist [funder:4]."},
        {"id": "g1", "parentObservationId": "root", "startTime": "2026-12-15T10:00:01Z", "type": "GENERATION",
         "name": "ChatAnthropic", "usageDetails": {"input": 2000, "input_cache_read": 15000, "input_cache_creation": 1000,
                                                    "output": 300}, "output": {"content": []},
         "input": [{"role": "system", "content": [{"type": "text", "text": "rules... 23. The web. Search when thin."}]},
                   {"role": "user", "content": "[memory redacted]"},
                   {"role": "user", "content": "Who funds KABIL?"}, {"role": "assistant", "content": "Tata Trusts."},
                   {"role": "user", "content": "Which funders support education in Assam?"}]},
        {"id": "t1", "parentObservationId": "root", "startTime": "2026-12-15T10:00:02Z", "type": "TOOL",
         "name": "db_query", "input": {"sql": "SELECT 1"}, "output": "x" * (CLIP + 500) + " [funder:4] [org:9]"},
        {"id": "g2", "parentObservationId": "root", "startTime": "2026-12-15T10:00:03Z", "type": "GENERATION",
         "name": "ChatAnthropic", "usageDetails": {"input": 6000, "input_cache_read": 18000},
         "output": "server_tool_use web_search_tool_result web_search_tool_result"},
    ]


class TestTurn:
    def test_reads_question_answer_tools_and_context_per_call(self):
        t = turn("tr1", observations())
        assert t.question.startswith("Which funders")
        assert t.answer == "None exist [funder:4]."
        assert [name for name, _, _ in t.tools] == ["db_query"]
        assert t.contexts == [18000, 24000]  # cached tokens count as context
        assert t.cache_read == 33000
        assert t.web["web_search"] == 2

    def test_a_turn_serializes_to_json(self):
        t = turn("tr1", observations())
        assert json.loads(json.dumps(asdict(t)))["web"] == {"web_search": 2, "web_fetch": 0}

    def test_reads_the_chat_so_far_saved_preferences_and_web(self):
        t = turn("tr1", observations())
        assert t.earlier == ["person: Who funds KABIL?", "Ask: Tata Trusts."]
        assert t.memory and t.web_offered is True

    def test_reads_messages_kept_as_a_json_string(self):
        rows = observations()
        rows[1]["input"] = json.dumps(rows[1]["input"])
        t = turn("tr1", rows)
        assert t.earlier == ["person: Who funds KABIL?", "Ask: Tata Trusts."] and t.memory

    def test_a_clipped_system_prompt_leaves_web_unknown_unless_a_search_ran(self):
        rows = observations()
        rows[1]["input"][0]["content"][0]["text"] = "rules, clipped before rule 23"
        rows[3]["output"] = ""
        assert turn("tr1", rows).web_offered is None
        rows[3]["output"] = "web_search_tool_result"
        assert turn("tr1", rows).web_offered is True

    def test_the_no_web_rule_means_web_was_not_offered(self):
        rows = observations()
        rows[1]["input"][0]["content"][0]["text"] = NO_WEB
        rows[3]["output"] = ""
        assert turn("tr1", rows).web_offered is False

    def test_a_trace_with_no_prompt_leaves_web_unknown(self):
        t = turn("tr1", observations()[:1])
        assert t.web_offered is None and t.earlier == [] and not t.memory

    def test_a_summary_observation_is_noticed(self):
        rows = observations() + [{"id": "s", "parentObservationId": "root", "startTime": "2026-12-15T10:00:04Z",
                                  "type": "SPAN", "name": "SummarizationMiddleware.before_model"}]
        assert turn("tr1", rows).summarized


    def test_the_judge_and_the_summarizer_are_not_ask_model_calls(self):
        extra = [
            {"id": "j", "parentObservationId": "root", "startTime": "2026-12-15T10:00:00.5Z", "type": "GENERATION",
             "name": "sangam_ask/answer_audit.after_agent", "usageDetails": {"input": 900}, "input": "judge this"},
            {"id": "s", "parentObservationId": "root", "startTime": "2026-12-15T10:00:00.6Z", "type": "GENERATION",
             "name": "sangam_ask/model", "usageDetails": {"input": 5000},
             "input": [{"role": "user", "content": "List every page or document read, by its full URL"}]},
        ]
        t = turn("tr1", extra + observations())
        assert t.contexts == [18000, 24000] and t.summarized
        assert t.web_offered is True and t.earlier == ["person: Who funds KABIL?", "Ask: Tata Trusts."]


class TestSignals:
    def test_measures_peak_cache_share_largest_tool_and_citations(self):
        s = signals(turn("tr1", observations()))
        assert s["calls"] == 2 and s["first_context"] == 18000 and s["peak_context"] == 24000
        assert s["cache_read_share"] == round(33000 / 42000, 2)
        assert s["largest_tool"] == "db_query" and s["largest_tool_chars"] > CLIP
        assert s["citations_in_answer"] == 1 and s["citations_in_tools"] == 2
        assert s["web_searches"] == 2 and not s["canned_stop"]

    def test_a_turn_with_no_model_call_has_no_cache_share(self):
        assert signals(turn("tr1", observations()[:1]))["cache_read_share"] is None


class TestPrompt:
    def test_clips_long_tool_output_and_names_encrypted_web_calls(self):
        body = prompt(turn("tr1", observations()))
        assert "…[clipped]" in body
        assert "x" * (CLIP + 1) not in body
        assert "web_search ×2 (results encrypted" in body
        assert "Which funders support education in Assam?" in body
        assert "person: Who funds KABIL?" in body
        assert "web search: available to this person" in body
        assert "saved preferences: yes, but their text is redacted" in body

    def test_a_turn_with_no_tools_says_so(self):
        assert "Tool calls, in order:\n(none)" in prompt(turn("tr1", observations()[:1]))

    def test_estimate_grows_with_the_prompts(self):
        assert estimate(["a" * 40_000]) < estimate(["a" * 40_000] * 3)


class FakeModel:
    def __init__(self, answers):
        self.answers, self.messages = answers, self

    async def parse(self, **kw):
        answer = self.answers[kw["messages"][0]["content"]]
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(parsed_output=answer, stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=10_000, output_tokens=1_000))


def review(useful=False, category="wrong_fact", severity="serious") -> Review:
    return Review(hard_part="find the funders", useful=useful, first_failure="said none exist", category=category, severity=severity, quote="None exist")


class TestReviewAll:
    async def test_a_serious_flaw_is_never_useful(self):
        out, _ = await review_all({"a": "p1"}, client=FakeModel({"p1": review(useful=True)}))
        assert out["a"].useful is False

    async def test_one_failed_call_keeps_the_others_and_costs_are_summed(self):
        model = FakeModel({"p1": review(), "p2": RuntimeError("overloaded")})
        out, spent = await review_all({"a": "p1", "b": "p2"}, client=model)
        assert isinstance(out["a"], Review)
        assert out["b"].startswith("review failed: RuntimeError")
        assert spent == round((10_000 * 2 + 1_000 * 10) / 1e6, 2)


def row(id_, useful, category="none", severity="none"):
    return {"id": id_, "signals": signals(turn(id_, observations())),
            "review": review(useful, category, severity).model_dump()}


class TestReports:
    def test_findings_put_serious_first_and_count_failed_reviews(self):
        rows = [row("a", False, "internal_terms", "ordinary"), row("b", False, "wrong_fact", "serious"),
                row("c", True), {"id": "d", "signals": {}, "review": "review failed: x"}]
        lines = findings_report(rows)
        assert lines[0] == "reviewed 3: useful 1; review failed on 1"
        assert "internal_terms 1" in lines[1] and "wrong_fact 1" in lines[1]
        assert lines[2].split()[:5] == ["serious", "wrong_fact", "NOT", "useful", "b"]

    def test_cost_per_useful_answer_only_when_some_were_useful(self):
        rows = [row("a", True), row("b", False)]
        assert "cost per useful answer: $0.300" in context_report(rows, 1, 0.30)[-1]
        assert not any("per useful" in line for line in context_report(rows, 0, 0.30))

    def test_agreement_counts_recall_precision_and_passes(self):
        rows = [row("a", False), row("b", False), row("c", True), row("d", True), row("e", False)]
        verdicts = {"a": "Fail", "b": "Pass", "c": "Fail", "d": "Pass", "e": "Fail"}
        lines = agreement(rows, verdicts)
        assert "caught 2 of 3 Fails" in lines[1]
        assert "2 of 3 of its flags were Fails" in lines[2]
        assert "agreed on 1 of 2 Passes" in lines[3]
