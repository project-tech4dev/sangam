"""The improve-ask gate's verdict on fixed outputs, with no model, network or database."""

from __future__ import annotations

import json

import pytest

from tests.evals import gate, judge
from tests.evals.compare import flips, noise, split, verdict
from tests.evals.gate import main, merge, phase_cases, shards
from tests.evals.report import expected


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
    worse = {f"c{i}": out(supported=1) for i in range(1, 10)}
    result = verdict([run(c0=FAILING)] * 2, [run(**worse)] * 2, {"c0"})
    assert result["verdict"] == "discard" and not result["checks"]["no_harm"]["ok"]
    # Within the band: 27 supported claims to 25 is under 15%.
    slight = {"c1": out(supported=1)}
    assert verdict([run(c0=FAILING)] * 2, [run(**slight)] * 2, {"c0"})["checks"]["no_harm"]["ok"]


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


def test_a_cost_or_time_rise_is_discarded():
    dear = {f"c{i}": out(usd=0.50) for i in range(1, 10)}
    assert not verdict([run(c0=FAILING)] * 2, [run(**dear)] * 2, {"c0"})["checks"]["cost"]["ok"]
    slow = {f"c{i}": out(seconds=40) for i in range(1, 10)}
    assert not verdict([run(c0=FAILING)] * 2, [run(**slow)] * 2, {"c0"})["checks"]["cost"]["ok"]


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
    assert noise([run(), run()]) == {"supported": 0.0, "ungrounded": 0.0, "usd": 0.0, "p50_seconds": 0.0}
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
