"""The analyst eval: each arm answers, and every funder claim is checked against that arm's own evidence."""

from __future__ import annotations

import json
import os
import pathlib
from typing import Any

import pytest

from app.core.config import Settings
from tests.evals.arms import (
    ARMS,
    SETTINGS,
    TOOLS,
    WEB_MODEL,
    WEB_RESUMES,
    offered,
    run_ask,
    run_web,
    scans_unsaved,
)
from tests.evals.claims import CHECK_MODEL, check
from tests.evals.compare import split
from tests.evals.conftest import DSN, agent_pool, load_analyst_cases
from tests.evals.experiment import run_cases
from tests.evals.judge import DIMENSIONS, judge
from tests.evals.personas import planted, who
from tests.evals.report import ANALYST_KEY, cost, failures, leads, summarize

pytestmark = pytest.mark.eval

DATASET = "ask-analyst"
PREFIX = "analyst:"


def ask_tier() -> str:
    """Ask's model: the code default, so .env cannot move a baseline; EVAL_MODEL picks another tier on purpose."""
    return os.environ.get("EVAL_MODEL") or Settings.model_fields["model"].default


ASK_MODEL = ask_tier().split(":", 1)[1]
# The summarizer answers on the utility tier; anything else means a fallback or a compat tier ran.
ALLOWED = (ASK_MODEL, Settings.model_fields["utility_model"].default.split(":", 1)[1])
PINNED = ("model", "research_model", "utility_model", "sql_audit_model")
# The gate turns the judge off below L3: the code checks decide a keep, the rubric only describes.
JUDGE = os.environ.get("ANALYST_JUDGE", "on") != "off"


def arms(config) -> list[str]:
    chosen = [a.strip() for a in config.getoption("--arm").split(",") if a.strip()]
    unknown = set(chosen) - set(ARMS)
    if unknown:
        raise pytest.UsageError(f"unknown arm {sorted(unknown)}; choose from {ARMS}")
    return chosen


def pytest_generate_tests(metafunc):
    if "analyst_case" not in metafunc.fixturenames:
        return
    cases = load_analyst_cases(metafunc.config.getoption("--eval-tag"))
    if part := metafunc.config.getoption("--split"):
        cases = [c for c in cases if split(c["id"]) == part]
    params = [pytest.param(arm, case, id=f"{arm}:{case['id']}") for arm in arms(metafunc.config) for case in cases]
    metafunc.parametrize(("arm", "analyst_case"), params)


def _make_task(arm: str, settings: Settings, users: dict):
    async def task(case: dict[str, Any]) -> dict[str, Any]:
        try:
            if arm == "web":
                run = await run_web(case["question"])
                if run.stats["stop_reason"] == "pause_turn":
                    return {"failures": [f"web was still searching after {WEB_RESUMES} resumes"], "stats": run.stats}
                allowed, model = (WEB_MODEL,), WEB_MODEL
            else:
                async with agent_pool():
                    arm_settings = settings.model_copy(update=SETTINGS.get(arm, {}))
                    run = await run_ask(case["question"], arm_settings, user=users[who(case)], tools=TOOLS[arm])
                allowed, model = ALLOWED, ASK_MODEL
            # A fallback or a compat tier answered: this is not the pinned model, and its price is wrong.
            # Prefix, not equality: a provider may report a dated snapshot of the same model.
            strays = [m for m in run.stats["models"] if not m.startswith(allowed)]
            if strays or not run.stats["models"]:
                return {"failures": [f"{arm} answered with {strays or 'no model named'}, not {model}"],
                        "stats": run.stats}
            usd = cost(run.stats, model)
            claims, check_usd = await check(case["question"], run.answer, run.evidence)
        except Exception as exc:  # noqa: BLE001 - one broken case must not lose the rest of the run
            return {"failures": [f"{arm} raised {type(exc).__name__}: {exc}"]}
        verdict = {}
        try:
            if JUDGE:
                rubric, judged_usd = await judge(case, run.answer, run.evidence, claims)
                verdict = {"rubric": rubric.model_dump(), "judge_usd": judged_usd}
        except Exception as exc:  # noqa: BLE001 - a failed judging keeps the claims and the honesty check
            verdict = {"judge_error": f"{type(exc).__name__}: {exc}"}
        output = {
            **verdict,
            "intent": case.get("intent", "discover"),
            "answer": run.answer,
            "claims": [c.model_dump() for c in claims],
            "sources": sorted({e.source for e in run.evidence}),
            # Whole, so a changed claim checker re-checks saved answers instead of re-running Ask.
            "evidence": [{"source": e.source, "text": e.text, "title": e.title} for e in run.evidence],
            "stats": run.stats,
            "usd": usd,
            "check_usd": check_usd,
            # What the arm was given, so a rescore does not hold a missing tool against it.
            "offered": offered(arm, settings),
        }
        return {**output, "failures": failures(case, output)}

    return task


def evaluator(*, output: Any, **_: Any) -> list[Any]:
    from langfuse import Evaluation

    if not output or "claims" not in output:
        return [Evaluation(name="passed", value=False, comment="\n".join((output or {}).get("failures", [])) or None)]
    verdicts = [c["verdict"] for c in output["claims"]]
    return [
        Evaluation(name="passed", value=not output["failures"], comment="\n".join(output["failures"]) or None),
        Evaluation(name="verified_leads", value=len(leads(output))),
        Evaluation(name="unsupported_claims", value=verdicts.count("unsupported")),
        Evaluation(name="contradicted_claims", value=verdicts.count("contradicted")),
        Evaluation(name="seconds", value=output["stats"].get("seconds", 0)),
        Evaluation(name="usd", value=output["usd"]),
        *rubric_scores(output.get("rubric")),
    ]


def rubric_scores(rubric: dict | None) -> list[Any]:
    from langfuse import Evaluation

    if not rubric:
        return []
    why = rubric["reasoning"]
    return [
        *(Evaluation(name=f"rubric.{d}", value=rubric[f"{d}_score"], comment=why[d]) for d in DIMENSIONS),
        Evaluation(name="rubric.critical_failure", value=rubric["critical_failure"],
                   comment=rubric["critical_failure_reason"]),
    ]


@pytest.fixture(scope="session")
def analyst_outputs(request, eval_settings) -> dict[str, dict[str, dict]]:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        pytest.skip(f"ANTHROPIC_API_KEY is not set: {WEB_MODEL} and {CHECK_MODEL} are called directly")
    settings = eval_settings.model_copy(update={f: Settings.model_fields[f].default for f in PINNED} | {"model": ask_tier()})
    params = [getattr(getattr(i, "callspec", None), "params", {}) for i in request.session.items]
    chosen: dict[str, list[dict]] = {}
    for p in params:
        if "analyst_case" in p:
            chosen.setdefault(p["arm"], []).append(p["analyst_case"])
    results, urls = {}, []
    # Only Ask reads Sangam's rows, so only its cases need a caller.
    wanted = {who(c) for arm, cases in chosen.items() if arm != "web" for c in cases}
    with planted(DSN, wanted) as users, scans_unsaved():
        for arm, cases in chosen.items():
            results[arm], url = run_cases(
                cases, _make_task(arm, settings, users), traced=settings.langfuse_enabled,
                dataset=DATASET, prefix=PREFIX, label=arm, evaluator=evaluator,
            )
            urls += [url] if url else []
    request.config.stash[ANALYST_KEY] = (summarize(results), urls)
    if out := os.environ.get("ANALYST_OUT"):
        # Every answer, source and verdict, to read without Langfuse keys.
        pathlib.Path(out).write_text(json.dumps(results, indent=2, default=str))
    return results


def test_analyst_case(arm, analyst_case, analyst_outputs):
    output = analyst_outputs.get(arm, {}).get(analyst_case["id"])
    if output is None:
        pytest.fail(f"[{arm}:{analyst_case['id']}] produced no output; see the Langfuse run", pytrace=False)
    if output["failures"]:
        report = [f"[{arm}:{analyst_case['id']}] {analyst_case['question']}", ""]
        report += [f"  FAIL: {f}" for f in output["failures"]]
        report.append(f"  answer: {output.get('answer', '')[:600]}")
        pytest.fail("\n".join(report), pytrace=False)
