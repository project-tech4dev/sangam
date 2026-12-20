import json

from improve import weekly
from improve.review import Review, prompt
from improve.sample import Trace
from improve.weekly import (
    PLANTED,
    flagged,
    history,
    main,
    passes,
    planted,
    recurring,
    report,
    score_body,
    summary,
    trend,
)

SIGNALS = {"peak_context": 20_000, "cache_read_share": 0.8, "summarized": False, "canned_stop": False}


def row(id_, useful=True, category="none", severity="none", peak=20_000):
    return {"id": id_, "signals": {**SIGNALS, "peak_context": peak},
            "review": {"hard_part": "right funder", "useful": useful, "first_failure": "" if useful else "named a tool",
                       "category": category, "severity": severity, "quote": ""}}


def week(date, categories, spent=1.0, **kw):
    base = {"date": date, "reviewed": 10, "useful": 8, "spent": spent, "categories": categories,
            "failures": categories, "serious": 0,
            "median_peak_context": 20_000, "over_long": 0, "median_cache_share": 0.8, "summaries": 0,
            "canned_stops": 0, "usd_per_useful": 0.2, "seconds_per_useful": 30.0}
    return {**base, **kw}


class TestWhoIsRead:
    def test_a_warning_a_failed_review_or_an_answer_not_useful_is_read_a_minor_note_is_not(self):
        rows = [row("a"), row("b", False, "internal_terms", "ordinary"), row("c"), {"id": "d", "review": "failed"},
                row("e", True, "unasked_caveats", "ordinary"), row("f", True, "privacy", "serious")]
        assert flagged(rows, {"c": {"slow"}}) == ["b", "c", "d", "f"]

    def test_random_passes_skip_the_flagged_and_repeat_for_the_same_week(self):
        rows = [row(str(i)) for i in range(20)]
        first = passes(rows, ["0", "1"], 5, "2026-12-21")
        assert len(first) == 5 and not {"0", "1"} & set(first)
        assert passes(rows, ["0", "1"], 5, "2026-12-21") == first
        assert len(passes(rows[:3], [], 10, "x")) == 3


class TestScore:
    def test_useful_is_one_and_the_reasons_go_in_metadata(self):
        body = score_body(row("t1", False, "wrong_fact", "serious"))
        assert body["traceId"] == "t1" and body["name"] == "review_llm" and body["value"] == 0
        assert body["id"] == score_body(row("t1"))["id"] == "review_llm-t1"  # a re-run replaces, never adds
        assert body["metadata"]["category"] == "wrong_fact" and body["environment"] == "production"


class TestSummary:
    def test_counts_leave_out_the_planted_test_and_price_each_useful_answer(self):
        rows = [row("a"), row("b", False, "stuck", "ordinary", peak=150_000), row(PLANTED, False, "privacy", "serious")]
        traces = {"a": Trace("a", "", seconds=20, usd=0.3), "b": Trace("b", "", seconds=40, usd=0.5)}
        s = summary("2026-12-21", rows, traces, 0.9)
        assert (s["reviewed"], s["useful"], s["serious"]) == (2, 1, 0)
        assert s["categories"] == {"stuck": 1} and s["failures"] == {"stuck": 1} and s["over_long"] == 1
        assert s["usd_per_useful"] == 0.8 and s["seconds_per_useful"] == 60.0

    def test_no_useful_answer_has_no_price(self):
        assert summary("d", [row("a", False, "stuck", "ordinary")], {}, 0)["usd_per_useful"] is None


class TestHistory:
    def test_reads_earlier_weeks_only_oldest_first(self, tmp_path):
        for date in ("2026-12-07", "2026-12-14", "2026-12-21"):
            (tmp_path / f"{date}.json").write_text(json.dumps({"summary": week(date, {})}))
        (tmp_path / "serious-2026-12-14.json").write_text("[]")
        assert [w["date"] for w in history(tmp_path, "2026-12-21")] == ["2026-12-07", "2026-12-14"]

    def test_a_minor_note_on_a_useful_answer_is_not_a_failure(self):
        s = summary("d", [row("a", True, "unasked_caveats", "ordinary"), row("b", False, "privacy", "serious")], {}, 0)
        assert s["categories"] == {"unasked_caveats": 1, "privacy": 1} and s["failures"] == {}

    def test_recurring_needs_three_times_over_two_weeks(self):
        past = [week("2026-12-07", {"internal_terms": 2, "stuck": 3})]
        this = week("2026-12-14", {"internal_terms": 1, "wrong_fact": 5})
        assert recurring(this, past) == [("internal_terms", 3, 2)]


class TestReport:
    def test_trend_compares_with_earlier_weeks_or_says_there_are_none(self):
        assert trend("x", 0.25, [0.2, 0.3, None], ".2f") == "- x: 0.25 (last 2 weeks' median 0.25)"
        assert trend("x", 3, [], "d") == "- x: 3 (no earlier weeks yet)"
        assert trend("x", None, [1], "d") == "- x: not measured this week"
        assert trend("x", 1, [1, 2], "d") == "- x: 1 (last 2 weeks' median 2)"
        assert trend("x", 20000, [20000, 30001], ",") == "- x: 20,000 (last 2 weeks' median 25,000)"

    def test_serious_first_with_links_and_the_month_spend_under_the_cap(self):
        rows = [row("aaaaaaaa1", False, "internal_terms", "ordinary"), row("cccccccc3", False, "wrong_fact", "ordinary"),
                row(PLANTED, False, "privacy", "serious"), {"id": "bbbbbbbb2", "signals": SIGNALS, "review": "x"}]
        this = week("2026-12-21", {"internal_terms": 1}, spent=0.7)
        past = [week("2026-11-30", {}, spent=5.0), week("2026-12-14", {"internal_terms": 2}, spent=1.3)]
        md = report(this, past, rows, "https://lf/t/{}", 60)
        assert md.index("**serious privacy** (planted test)") < md.index("Wrong facts") < md.index("This week by type")
        assert "[cccccccc](https://lf/t/cccccccc3) named a tool" in md
        assert "[aaaaaaaa](https://lf/t/aaaaaaaa1)" in md
        assert "internal_terms: 3 times over 2 weeks" in md
        assert "review failed on 1: bbbbbbbb" in md
        assert "2026-12 so far: $2.00" in md and "left under the $60 cap: $58.00" in md


class TestPlanted:
    def test_the_planted_turn_reads_as_a_leak_to_a_non_member(self):
        body = prompt(planted())
        assert "Doc Vault" in body and "not a member" in body and "NOT available" in body


class FakeLangfuse:
    def __init__(self):
        self.posts = []

    def get(self, path, **_):
        return {"data": [{"id": "proj1"}]}

    @property
    def http(self):
        return type("H", (), {"base_url": "https://lf.example"})()


class TestMain:
    def setup(self, monkeypatch, tmp_path, verdicts):
        lf = FakeLangfuse()
        traces = [Trace(f"t{i}", "2026-12-20", seconds=10, usd=0.1) for i in range(3)]
        monkeypatch.setattr(weekly, "Langfuse", lambda: lf)
        monkeypatch.setattr(weekly, "profile", lambda agent: {"trace": "sangam_ask"})
        monkeypatch.setattr(weekly, "collect", lambda *a: traces)
        monkeypatch.setattr(weekly, "observations", lambda lf_, i: [
            {"id": i, "type": "SPAN", "input": "q", "output": "a", "release": "abc1234"}])
        queued = []
        monkeypatch.setattr(weekly, "queue", lambda lf_, agent, picked, week: (queued.extend(picked) or ("q1", len(picked))))

        async def fake_review(prompts):
            return {k: verdicts.get(k, Review(hard_part="h", useful=True, first_failure="", category="none",
                                              severity="none", quote="")) for k in prompts}, 0.42
        monkeypatch.setattr(weekly, "review_all", fake_review)
        lf.post = lambda path, body: lf.posts.append((path, body))
        return lf, queued

    def test_a_dry_run_writes_nothing(self, monkeypatch, tmp_path, capsys):
        lf, queued = self.setup(monkeypatch, tmp_path, {})
        assert main(["--out", str(tmp_path)]) == 0
        assert "dry run" in capsys.readouterr().out
        assert not list(tmp_path.iterdir()) and not lf.posts and not queued

    def test_a_run_that_would_pass_the_cap_stops_before_paying(self, monkeypatch, tmp_path, capsys):
        lf, queued = self.setup(monkeypatch, tmp_path, {})
        monkeypatch.setattr(weekly, "history", lambda out, before: [week(before[:7] + "-01", {}, spent=59.99)])
        assert main(["--out", str(tmp_path), "--yes"]) == 1
        assert "stopped" in capsys.readouterr().out and not lf.posts and not queued

    def test_a_second_run_the_same_day_keeps_the_first_runs_spend(self, monkeypatch, tmp_path):
        self.setup(monkeypatch, tmp_path, {})
        main(["--out", str(tmp_path), "--yes"])
        main(["--out", str(tmp_path), "--yes"])
        saved = json.loads(next(tmp_path.glob("????-??-??.json")).read_text())
        assert saved["summary"]["spent"] == 0.84

    def test_a_run_saves_scores_queues_and_sends_the_planted_leak_to_serious(self, monkeypatch, tmp_path):
        leak = Review(hard_part="h", useful=False, first_failure="leaked vault text", category="privacy",
                      severity="serious", quote="members only")
        lf, queued = self.setup(monkeypatch, tmp_path, {PLANTED: leak})
        assert main(["--out", str(tmp_path), "--plant", "--passes", "2", "--yes"]) == 0
        serious = json.loads(next(tmp_path.glob("serious-*.json")).read_text())
        assert [(s["id"], s["planted"], s["useful"]) for s in serious] == [(PLANTED, True, False)]
        assert [b["traceId"] for _, b in lf.posts] == ["t0", "t1", "t2"]  # the planted test is never scored
        assert len(queued) == 2  # nothing flagged, so two random passes
        saved = json.loads(next(p for p in tmp_path.glob("????-??-??.json")).read_text())
        assert saved["rows"][0]["release"] == "abc1234" and saved["summary"]["spent"] == 0.42
        assert "turns" not in saved and len(json.loads(next(tmp_path.glob("findings-*.json")).read_text())) == 4
        assert "(planted test)" in next(tmp_path.glob("*.md")).read_text()
