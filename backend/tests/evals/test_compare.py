"""The improve-ask gate's verdict on fixed outputs, with no model, network or database."""

from __future__ import annotations

from tests.evals import judge
from tests.evals.compare import noise, split, verdict
from tests.evals.report import expected


def out(supported=3, unsupported=0, failures=(), usd=0.40, seconds=30):
    claims = [{"funder": f"F{i}", "verdict": "supported"} for i in range(supported)]
    claims += [{"funder": "X", "verdict": "unsupported"}] * unsupported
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


def test_one_more_unsupported_claim_is_slack_but_a_new_promise_is_not():
    one = verdict([run(c0=FAILING)] * 2, [run(c1=out(unsupported=1))] * 2, {"c0"})
    assert one["checks"]["grounding"]["ok"]
    many = verdict([run(c0=FAILING)] * 2, [run(c1=out(unsupported=3))] * 2, {"c0"})
    assert not many["checks"]["grounding"]["ok"]
    promise = verdict([run(c0=FAILING)] * 2, [run(c1=out(failures=["the answer says 'will fund'"]))] * 2, {"c0"})
    assert not promise["checks"]["grounding"]["ok"] and "c1" in promise["checks"]["grounding"]["detail"]


def test_a_cost_or_time_rise_is_discarded():
    dear = {f"c{i}": out(usd=0.50) for i in range(1, 10)}
    assert not verdict([run(c0=FAILING)] * 2, [run(**dear)] * 2, {"c0"})["checks"]["cost"]["ok"]
    slow = {f"c{i}": out(seconds=40) for i in range(1, 10)}
    assert not verdict([run(c0=FAILING)] * 2, [run(**slow)] * 2, {"c0"})["checks"]["cost"]["ok"]


def test_more_than_one_case_in_ten_missing_is_inconclusive():
    broken = {"failures": ["ask-web raised TimeoutError"]}
    one = verdict([run(c0=FAILING)] * 2, [run(c1=broken), run()], {"c0"})
    assert one["verdict"] == "keep" and "c1" in one["checks"]["complete"]["detail"]
    two = verdict([run(c0=FAILING)] * 2, [run(c1=broken), run(c2=broken)], {"c0"})
    assert two["verdict"] == "inconclusive"
    gone = run(c0=FAILING)
    del gone["c3"], gone["c4"]
    assert verdict([gone, run(c0=FAILING)], [run()] * 2, {"c0"})["verdict"] == "inconclusive"


def test_noise_is_each_totals_spread_over_its_mean():
    assert noise([run(), run()]) == {"supported": 0.0, "ungrounded": 0.0}
    bands = noise([run(c0=out(supported=0)), run(c0=out(supported=6))])
    assert bands["supported"] == round(6 / 30, 3)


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


def test_the_judge_is_told_who_asked():
    for persona, says in (("staff", "private ones included"), ("no_org", "public rows only")):
        text = judge.prompt({"question": "q", "persona": persona}, "a", [], [])
        assert f"Asked by: {judge.PERSONA_READS[persona]}" in text and says in text
    assert "Asked by: staff" in judge.prompt({"question": "q"}, "a", [], [])
