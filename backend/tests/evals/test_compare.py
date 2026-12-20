"""The improve-ask gate's verdict on fixed outputs, with no model, network or database."""

from __future__ import annotations

import json

import pytest

from tests.evals import gate, judge
from tests.evals.compare import flips, noise, per_funder, split, verdict
from tests.evals.gate import L2_SET, level_cases, main, merge, phase_cases, reused, shards
from tests.evals.report import expected, invented_markers, uncited_figures


def out(supported=3, unsupported=0, failures=(), usd=0.40, seconds=30):
    claims = [{"funder": f"F{i}", "claim": "funds x", "verdict": "supported"} for i in range(supported)]
    claims += [{"funder": "X", "claim": "funds y", "verdict": "unsupported"}] * unsupported
    return {"claims": claims, "failures": list(failures), "usd": usd, "stats": {"seconds": seconds}}


def run(n=10, **special):
    return {f"c{i}": special.get(f"c{i}", out()) for i in range(n)}


FAILING = out(supported=0, failures=["the answer does not name Axis Bank Foundation with evidence"])


def test_a_fixed_target_with_nothing_else_moving_is_kept():
    base = [run(c0=FAILING), run(c0=FAILING)]
    result = verdict(base, [run(), run()], {"c0"})
    assert result["verdict"] == "keep", result


def test_an_a_a_run_is_never_kept():
    # Both sides the same code: no target was failing, so there is nothing to keep.
    assert verdict([run(), run()], [run(), run()], set())["verdict"] == "discard"
    assert verdict([run(c0=FAILING)] * 2, [run(c0=FAILING)] * 2, {"c0"})["verdict"] == "discard"


def test_a_target_that_fails_on_one_branch_run_is_discarded():
    result = verdict([run(c0=FAILING)] * 2, [run(), run(c0=FAILING)], {"c0"})
    assert result["verdict"] == "discard" and not result["checks"]["target"]["ok"]


def test_harm_elsewhere_beyond_the_band_is_discarded():
    failing = {f"c{i}": FAILING for i in range(1, 4)}
    result = verdict([run(c0=FAILING)] * 2, [run(**failing)] * 2, {"c0"})
    assert result["verdict"] == "discard" and "passing 100% → 67%" in result["checks"]["no_harm"]["detail"]
    # Within the band: one case in nine failing is 11 points, the band 10, so a band of 0.15 lets it through.
    one = {"c1": FAILING}
    assert verdict([run(c0=FAILING)] * 2, [run(**one)] * 2, {"c0"}, {"pass_rate": 0.15})["checks"]["no_harm"]["ok"]


def test_guessing_more_per_funder_is_harm_even_when_more_funders_are_named():
    more = {f"c{i}": out(supported=5, unsupported=2) for i in range(1, 10)}
    result = verdict([run(c0=FAILING)] * 2, [run(**more)] * 2, {"c0"})["checks"]["no_harm"]
    assert not result["ok"] and "0.00 → 0.33" in result["detail"]


def test_answering_other_cases_with_no_funder_is_harm_not_an_improvement():
    silent = {f"c{i}": out(supported=0) for i in range(1, 10)}
    result = verdict([run(c0=FAILING)] * 2, [run(**silent)] * 2, {"c0"})
    assert result["verdict"] == "discard" and "supported claims 27 → 0" in result["checks"]["no_harm"]["detail"]


def test_grounding_counts_cases_worse_on_every_run_and_any_new_promise():
    two = {f"c{i}": out(unsupported=3) for i in (1, 2)}
    assert verdict([run(c0=FAILING)] * 2, [run(**two)] * 2, {"c0"})["checks"]["grounding"]["ok"]
    three = {f"c{i}": out(unsupported=3) for i in (1, 2, 3)}
    result = verdict([run(c0=FAILING)] * 2, [run(**three)] * 2, {"c0"})["checks"]["grounding"]
    assert not result["ok"] and "c3" in result["detail"]
    one_more = {f"c{i}": out(unsupported=1) for i in (1, 2, 3)}
    assert verdict([run(c0=FAILING)] * 2, [run(**one_more)] * 2, {"c0"})["checks"]["grounding"]["ok"]
    # The A/A swing: 0 and 8 on base, 6 and 1 on the branch, is not worse.
    swing = verdict([run(c0=FAILING, c1=out(unsupported=0)), run(c0=FAILING, c1=out(unsupported=8))],
                    [run(c1=out(unsupported=6), c2=out(unsupported=6), c3=out(unsupported=6)),
                     run(c1=out(unsupported=1), c2=out(unsupported=6), c3=out(unsupported=6))], {"c0"})
    assert "'c1'" not in swing["checks"]["grounding"]["detail"]
    promise = verdict([run(c0=FAILING)] * 2, [run(c1=out(failures=["the answer says 'will fund'"]))] * 2, {"c0"})
    assert not promise["checks"]["grounding"]["ok"] and "c1" in promise["checks"]["grounding"]["detail"]


def test_a_cost_rise_within_an_allowed_limit_is_kept():
    dear = {f"c{i}": out(usd=0.48) for i in range(10)}
    assert not verdict([run(c0=FAILING)] * 2, [run(**dear)] * 2, {"c0"})["checks"]["cost"]["ok"]
    assert verdict([run(c0=FAILING)] * 2, [run(**dear)] * 2, {"c0"}, usd_rise=0.25)["checks"]["cost"]["ok"]


def test_a_cost_or_time_rise_is_discarded():
    dear = {f"c{i}": out(usd=0.50) for i in range(1, 10)}
    assert not verdict([run(c0=FAILING)] * 2, [run(**dear)] * 2, {"c0"})["checks"]["cost"]["ok"]
    slow = {f"c{i}": out(seconds=40) for i in range(1, 10)}
    assert not verdict([run(c0=FAILING)] * 2, [run(**slow)] * 2, {"c0"})["checks"]["cost"]["ok"]


def test_reused_answers_skip_the_seconds_check_even_from_zero():
    instant = {f"c{i}": out(seconds=0) for i in range(10)}
    result = verdict([run(c0=FAILING, **{k: v for k, v in instant.items() if k != "c0"})] * 2, [run()] * 2, {"c0"},
                     seconds_rise=float("inf"))
    assert result["checks"]["cost"]["ok"]


def test_a_claim_with_no_funder_is_not_counted_as_a_funder_named():
    nameless = {"claims": [{"funder": "", "claim": "x", "verdict": "unsupported"}] * 2
                + [{"funder": "F0", "claim": "y", "verdict": "supported"}], "failures": [], "usd": 0.4,
                "stats": {"seconds": 30}}
    assert per_funder(run(1, c0=nameless), ["c0"]) == 2.0


def test_more_than_one_case_in_ten_missing_is_inconclusive():
    broken = {"failures": ["ask-web raised TimeoutError"]}
    one = verdict([run(c0=FAILING, c1=broken), run(c0=FAILING)], [run(c1=broken), run()], {"c0"})
    assert one["verdict"] == "keep" and "c1" in one["checks"]["complete"]["detail"]
    two = verdict([run(c0=FAILING)] * 2, [run(c1=broken), run(c2=broken)], {"c0"})
    assert two["verdict"] == "inconclusive"
    gone = run(c0=FAILING)
    del gone["c3"], gone["c4"]
    assert verdict([gone, run(c0=FAILING)], [run()] * 2, {"c0"})["verdict"] == "inconclusive"


def test_a_case_that_only_the_branch_fails_to_answer_on_every_run_is_harm():
    broken = {"failures": ["ask-web raised TimeoutError"]}
    # One transient failure on one branch run is noise, as it is on the base side.
    assert verdict([run(c0=FAILING)] * 2, [run(c1=broken), run()], {"c0"})["verdict"] == "keep"
    result = verdict([run(c0=FAILING)] * 2, [run(c1=broken)] * 2, {"c0"})
    assert result["verdict"] == "discard" and not result["checks"]["no_harm"]["ok"]
    assert "c1" in result["checks"]["no_harm"]["detail"]


def test_noise_is_each_figures_spread_over_its_mean():
    assert noise([run(), run()]) == {"pass_rate": 0.0, "per_funder": 0.0, "supported": 0.0, "ungrounded": 0.0,
                                     "usd": 0.0, "p50_seconds": 0.0}
    assert noise([run(c0=FAILING), run()])["pass_rate"] == 0.1
    bands = noise([run(c0=out(supported=0)), run(c0=out(supported=6))])
    assert bands["supported"] == round(6 / 30, 3)
    dear = {f"c{i}": out(usd=0.44) for i in range(10)}
    assert noise([run(), run(**dear)])["usd"] == round(0.4 / 4.2, 3)


def test_flips_are_cases_whose_pass_changes_between_runs():
    assert flips([run(), run(c2=FAILING), run()]) == ["c2"] and flips([run(c2=FAILING)] * 2) == []


def test_split_is_stable_and_near_sixty_forty():
    ids = [f"case-{i}" for i in range(500)]
    parts = [split(i) for i in ids]
    assert parts == [split(i) for i in ids] and set(parts) == {"dev", "held_out"}
    assert 0.33 < parts.count("held_out") / len(ids) < 0.47


def test_expected_checks_named_funders_and_called_tools():
    output = {"claims": [{"funder": "Axis Bank Foundation", "verdict": "supported"},
                         {"funder": "Tata Trusts", "verdict": "unsupported"}],
              "stats": {"tool_calls": {"db_query": 3}}}
    assert expected({"must_name": ["Axis Bank Foundation"]}, output) == []
    assert expected({"must_name": ["Tata Trusts"]}, output) == ["the answer does not name Tata Trusts with evidence"]
    assert expected({"must_call": ["quick_scan_funder"]}, output) == ["the run never called quick_scan_funder"]
    assert expected({}, output) == []
    # An arm that was never given the tool is not failed for not calling it.
    assert expected({"must_call": ["quick_scan_funder"]}, output, {"db_query"}) == []
    assert expected({"must_call": ["quick_scan_funder"]}, output, {"quick_scan_funder"}) == [
        "the run never called quick_scan_funder"]


def test_the_judge_is_told_who_asked():
    for persona, says in (("staff", "private ones included"), ("no_org", "public rows only")):
        text = judge.prompt({"question": "q", "persona": persona}, "a", [], [])
        assert f"Asked by: {judge.PERSONA_READS[persona]}" in text and says in text
    assert "Asked by: staff" in judge.prompt({"question": "q"}, "a", [], [])
    steward = judge.prompt({"question": "q", "persona": "steward", "org": "kabil"}, "a", [], [])
    assert "steward of kabil: may read public rows and kabil's own private rows" in steward


def test_held_out_has_no_target_check():
    result = verdict([run()] * 2, [run()] * 2, None)
    assert result["verdict"] == "keep" and "target" not in result["checks"]


def test_targets_run_on_dev_and_never_on_held_out():
    cases = [{"id": f"case-{i}"} for i in range(40)]
    held = next(c["id"] for c in cases if split(c["id"]) == "held_out")
    dev = phase_cases(cases, "dev", {held})
    assert held in {c["id"] for c in dev}
    assert held not in {c["id"] for c in phase_cases(cases, "held_out", {held})}
    assert len(dev) + len(phase_cases(cases, "held_out", {held})) == 40


def test_shards_cover_every_case_once_and_merge_skips_a_lost_shard(tmp_path):
    cases = [{"id": f"c{i}"} for i in range(7)]
    parts = shards(cases, 3)
    assert sorted(c["id"] for p in parts for c in p) == sorted(c["id"] for c in cases) and len(shards(cases[:2], 3)) == 2
    (tmp_path / "a.json").write_text('{"ask-web": {"c0": {"claims": []}}}')
    assert merge([tmp_path / "a.json", tmp_path / "lost.json"]) == {"c0": {"claims": []}}


def test_gate_log_flags_and_page(tmp_path):
    from tests.evals import gate_log

    case = {"id": "c0", "intent": "discover", "question": "Who funds <b>Assam</b>?"}
    assert gate_log.flags(case, {"failures": ["ask-web raised X\nmore"]}) == ["crashed: ask-web raised X"]
    empty = out(supported=0, unsupported=1) | {"rubric": {"completeness_score": 1, "critical_failure": False}}
    assert [gate_log.kind(f) for f in gate_log.flags(case, empty)] == [
        "no funder named", "unbacked facts", "judge: low score"]
    work = tmp_path / "work"
    (work / "dev").mkdir(parents=True)
    for name in ("base-run0", "branch-run0"):
        (work / "dev" / f"{name}-shard0.json").write_text(json.dumps({"ask-web": {"c0": out()}}))
        (work / "dev" / f"{name}-shard0.jsonl").write_text(json.dumps(case) + "\n")
    page = gate_log.write(work, "aaa", "bbb", ["c0"], log=tmp_path / "log").read_text()
    assert "Who funds &lt;b&gt;Assam&lt;/b&gt;?" in page and "base-run0" in page
    assert "bbb" in (tmp_path / "log" / "index.html").read_text()


def test_l2_is_fifteen_dev_cases_so_held_out_stays_unseen():
    ids = json.loads(L2_SET.read_text())
    assert len(ids) == len(set(ids)) == 15 and {split(i) for i in ids} == {"dev"}


def test_a_held_out_case_never_runs_below_l3():
    with pytest.raises(SystemExit, match="held out"):
        level_cases([{"id": "fit-ngos-for-tdh"}], "l2", set(), {"fit-ngos-for-tdh"})


def test_each_level_picks_its_cases():
    cases = [{"id": i} for i in ("fit-blf-axis", "theme-climate", "x")]
    assert [c["id"] for c in level_cases(cases, "l1", {"x"}, set())] == ["x"]
    assert [c["id"] for c in level_cases(cases, "l2", set(), {"x"})] == ["fit-blf-axis", "theme-climate", "x"]


def test_reused_base_answers_are_rescored_and_refused_on_another_key(tmp_path):
    (tmp_path / "dev").mkdir()
    stale = {"answer": "Which state?", "claims": [], "failures": [], "stats": {}}
    for n in range(3):
        (tmp_path / "dev" / f"base-run{n}-shard0.json").write_text(json.dumps({"ask-web": {"q1": stale}}))
    (tmp_path / "key.json").write_text(json.dumps({"base": "k1"}))
    case = [{"id": "q1", "must_not_ask_only": True}]
    runs = reused(tmp_path, "k1", case)
    assert len(runs) == 3 and runs[0]["q1"]["failures"] == ["the answer names no funder"]
    with pytest.raises(SystemExit, match="cannot be reused"):
        reused(tmp_path, "k2", case)
    with pytest.raises(SystemExit, match="fewer than two base"):
        reused(tmp_path, "k1", case + [{"id": "q2"}])
    # A kept branch's answers stand in for the next experiment's base.
    (tmp_path / "key.json").write_text(json.dumps({"base": "k0", "branch": "k1"}))
    for n in range(2):
        (tmp_path / "dev" / f"branch-run{n}-shard0.json").write_text(json.dumps({"ask-web": {"q1": stale}}))
    assert len(reused(tmp_path, "k1", case)) == 2
    # A crashed saved run stays a crash, so the verdict counts it as missing.
    (tmp_path / "dev" / "branch-run1-shard0.json").write_text(json.dumps({"ask-web": {"q1": {"failures": ["boom"]}}}))
    assert reused(tmp_path, "k1", case)[1]["q1"] == {"failures": ["boom"]}
    # An edited question makes its saved answers stale.
    (tmp_path / "dev" / "branch-run0-shard0.jsonl").write_text(json.dumps({"id": "q1", "question": "old"}) + "\n")
    with pytest.raises(SystemExit, match="asked differently"):
        reused(tmp_path, "k1", [{**case[0], "question": "new"}])


def test_the_reuse_key_follows_the_app_trees_and_the_harness(monkeypatch):
    head = gate.git("rev-parse", "--short", "HEAD")
    assert gate.key(head, head) == gate.key(head, head)
    monkeypatch.setattr(gate, "HARNESS_FILES", ("report.py",))
    seen = []
    monkeypatch.setattr(gate, "git", lambda *a, **_: seen.append(a[1]) or "h")
    gate.key("abc", "def")
    assert "abc:backend/app" in seen and "def:backend/tests/evals/report.py" in seen


def test_the_reuse_key_changes_with_the_model(monkeypatch):
    monkeypatch.setattr(gate, "git", lambda *a, **_: "h")
    monkeypatch.delenv("EVAL_MODEL", raising=False)
    default = gate.key("abc", "def")
    monkeypatch.setenv("MODEL", "anthropic:claude-sonnet-5-5")
    assert gate.key("abc", "def") == default, ".env's MODEL must not move the key"
    monkeypatch.setenv("EVAL_MODEL", "anthropic:claude-sonnet-5-5")
    assert gate.key("abc", "def") != default


def test_baseline_runs_the_base_alone_split_by_phase(tmp_path, monkeypatch, capsys):
    asked = []

    def fake(sides, chosen, runs, n_shards, work, judge):
        asked.append((set(sides), {c["id"] for c in chosen}, runs, judge))
        work.mkdir()
        return {"base": [{c["id"]: out() for c in chosen}] * runs["base"]}

    monkeypatch.setattr(gate, "run_phase", fake)
    cases = [{"id": i} for i in ("fit-blf-axis", "theme-climate", "fit-ngos-for-tdh")]
    assert gate.baseline((tmp_path, "abc"), cases, 2, 3, tmp_path, "off", yes=True) == 0
    assert [a[1] for a in asked] == [{"fit-blf-axis", "theme-climate"}, {"fit-ngos-for-tdh"}]
    assert all(a[0] == {"base"} and a[2] == {"base": 2} and a[3] == "off" for a in asked)
    assert "REUSE=" in capsys.readouterr().out


def test_baseline_skips_a_phase_with_no_cases(tmp_path, monkeypatch, capsys):
    asked = []

    def fake(sides, chosen, runs, n_shards, work, judge):
        asked.append({c["id"] for c in chosen})
        work.mkdir()
        return {"base": [{c["id"]: out() for c in chosen}] * runs["base"]}

    monkeypatch.setattr(gate, "run_phase", fake)
    assert gate.baseline((tmp_path, "abc"), [{"id": "fit-blf-axis"}], 2, 3, tmp_path, "off", yes=True) == 0
    assert asked == [{"fit-blf-axis"}] and "held_out: no cases, skipped" in capsys.readouterr().out


def test_a_changed_persona_or_org_makes_saved_answers_stale(tmp_path):
    (tmp_path / "dev").mkdir()
    saved = {"answer": "ok", "claims": [], "failures": [], "stats": {}}
    for n in range(2):
        (tmp_path / "dev" / f"base-run{n}-shard0.json").write_text(json.dumps({"ask-web": {"q1": saved}}))
    (tmp_path / "dev" / "base-run0-shard0.jsonl").write_text(
        json.dumps({"id": "q1", "question": "q", "persona": "staff"}) + "\n")
    (tmp_path / "key.json").write_text(json.dumps({"base": "k1"}))
    same = {"id": "q1", "question": "q", "persona": "staff", "must_name": ["x"]}
    assert len(reused(tmp_path, "k1", [same])) == 2
    with pytest.raises(SystemExit, match="asked differently"):
        reused(tmp_path, "k1", [{**same, "persona": "no_org"}])


def _gate_args(monkeypatch, tmp_path, changed=""):
    cases = tmp_path / "cases.jsonl"
    cases.write_text(json.dumps({"id": "c0"}) + "\n")
    monkeypatch.setenv("ANALYST_CASES", str(cases))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(gate, "git", lambda *a, **k: changed if a[0] == "diff" else a[-1])


def test_the_gate_refuses_a_branch_that_changes_its_grader(monkeypatch, tmp_path, capsys):
    _gate_args(monkeypatch, tmp_path, changed="backend/tests/conftest.py")
    with pytest.raises(SystemExit):
        main(["--branch", "fix", "--base", "base", "--targets", "c0", "--yes"])
    assert "backend/tests/conftest.py" in capsys.readouterr().err


def test_the_gate_wants_targets_before_it_spends(monkeypatch, tmp_path, capsys):
    _gate_args(monkeypatch, tmp_path)
    with pytest.raises(SystemExit):
        main(["--branch", "fix", "--base", "base", "--yes"])
    assert "--targets" in capsys.readouterr().err


def test_reuse_is_refused_when_limits_or_database_rows_changed(tmp_path):
    (tmp_path / "dev").mkdir()
    ok = {"answer": "Which state?", "claims": [], "failures": [], "stats": {}}
    for n in range(2):
        (tmp_path / "dev" / f"base-run{n}-shard0.json").write_text(json.dumps({"ask-web": {"q1": ok}}))
    (tmp_path / "key.json").write_text(json.dumps({"base": "k1", "world": "w1"}))
    case = [{"id": "q1"}]
    assert len(reused(tmp_path, "k1", case, "w1")) == 2
    with pytest.raises(SystemExit, match="other limits or database rows"):
        reused(tmp_path, "k1", case, "w2")


def test_world_counts_only_tables_ask_can_read(monkeypatch):
    counted = []

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, query, params=None):
            if params:
                return type("R", (), {"fetchone": lambda s: (params[0],)})()
            counted.append(query.as_string())
            return type("R", (), {"fetchone": lambda s: (1,)})()

    monkeypatch.setattr(gate.psycopg, "connect", lambda *a, **k: Conn())
    gate.world()
    assert counted and not any("checkpoint" in q or '"threads"' in q for q in counted)


def _shared_db_args(monkeypatch, tmp_path, **flags):
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://u:p@pooler.example.com:5432/postgres")
    return gate.argparse.Namespace(**{"reuse": None, "baseline": False, "shards": 3} | flags)


def test_a_shared_database_runs_staff_cases_alone_in_one_shard(monkeypatch, tmp_path, capsys):
    args = _shared_db_args(monkeypatch, tmp_path)
    cases = [{"id": "s"}, {"id": "w", "persona": "steward", "org": "x"}, {"id": "n", "persona": "no_org"}]
    assert [c["id"] for c in gate.on_shared_db(cases, args)] == ["s"]
    assert args.shards == 1
    assert "['n', 'w']" in capsys.readouterr().out


def test_a_shared_database_never_saves_or_reuses_answers(monkeypatch, tmp_path):
    for flags in ({"reuse": tmp_path}, {"baseline": True}):
        with pytest.raises(SystemExit, match="neither saved nor reused"):
            gate.on_shared_db([{"id": "s"}], _shared_db_args(monkeypatch, tmp_path, **flags))


def test_the_local_database_keeps_every_case(monkeypatch, tmp_path):
    monkeypatch.setenv("TEST_DATABASE_URL", gate.LOCAL_DSN)
    args = gate.argparse.Namespace(reuse=tmp_path, baseline=False, shards=3)
    assert len(gate.on_shared_db([{"id": "s"}, {"id": "n", "persona": "no_org"}], args)) == 2
    assert args.shards == 3


def test_a_target_needing_a_planted_persona_is_refused_on_a_shared_database(monkeypatch, tmp_path, capsys):
    _gate_args(monkeypatch, tmp_path)
    (tmp_path / "cases.jsonl").write_text(json.dumps({"id": "c0", "persona": "no_org"}) + "\n")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://u:p@pooler.example.com:5432/postgres")
    with pytest.raises(SystemExit):
        main(["--branch", "fix", "--base", "base", "--targets", "c0", "--yes"])
    assert "planted persona" in capsys.readouterr().err


def answered(answer, *tool_texts, web=""):
    evidence = [{"source": "tool:db_query", "text": t} for t in tool_texts]
    evidence += [{"source": "https://example.org", "text": web}] if web else []
    return {**out(), "answer": answer, "evidence": evidence}


def test_a_marker_counts_as_invented_only_when_no_tool_returned_it_or_its_id():
    rows = "[funder:194] Zoho | 7 | 8500000 | [377107,498323]\n[activity:460026] AstraZeneca"
    said = "Zoho [funder:194] spent 85 lakh [activity:377107]; AstraZeneca [activity:460026]; Tata [funder:9]."
    assert invented_markers(answered(said, rows)) == ["[funder:9]"]
    # Text on a web page is not a tool result, so a marker found only there is still invented.
    assert invented_markers(answered("Tata [funder:9].", rows, web="[funder:9]")) == ["[funder:9]"]


def test_a_figure_needs_its_own_marker_unless_it_is_labelled_computed():
    answer = ("## Top 3 funders\n"
              "Zoho spent 85 lakh in FY2024-25 [activity:377107]. It ran from 2018 to 2022.\n"
              "1. Record the target population.\n"
              "Together they spent 3 crore, computed by Sangam from the rows cited above.\n"
              "| Funder | Lines |\n|---|---|\n| Zoho [funder:194] | 7 |\n| Tata | 4 |")
    assert uncited_figures(answered(answer)) == ["It ran from 2018 to 2022.", "| Tata | 4 |"]
    assert uncited_figures(answered("Sangam holds nothing on this funder.")) == []


def test_the_verdict_reports_measures_for_both_sides_without_checking_them():
    bare = answered("Zoho spent 85 lakh. Tata [funder:9].", "[funder:194] Zoho")
    result = verdict([run(c0=bare)] * 2, [run(c0=FAILING)] * 2, set())
    base, branch = result["measures"]["base"], result["measures"]["branch"]
    assert (base["invented_markers"], base["uncited_figures"]) == (0.1, 0.1)
    assert (branch["invented_markers"], branch["uncited_figures"]) == (0, 0)
    assert set(base) == {"invented_markers", "uncited_figures", "tool_calls", "web_calls", "model_calls",
                         "p90_seconds"}
    assert "measures" not in result["checks"]
