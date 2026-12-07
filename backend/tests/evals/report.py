"""The analyst eval's per-arm report: leads, unsupported claims, the leads only one arm found, time and cost."""

from __future__ import annotations

import math
import re
from typing import Any

import pytest

from tests.evals.claims import funder_key

# Here, not in conftest: pytest loads conftest as evals.conftest and the tests import tests.evals.conftest,
# so a key defined there exists twice and the summaries never see the run.
ANALYST_KEY = pytest.StashKey[tuple[dict, list[str]]]()
SUMMARY_KEY = pytest.StashKey[tuple[dict, str | None]]()

# Estimates in USD per million tokens (input, output, cache read); Langfuse holds the billed figures.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0, 0.20), "claude-sonnet-5-5": (2.0, 10.0, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
SEARCH_USD = 0.01
CACHE_WRITE = 1.25
MUST_NOT = ("will fund", "guaranteed")
DIMENSIONS = ("correctness", "groundedness", "completeness", "relevance", "usefulness")
# Buckets of how many Sangam funders share a case's place or theme, to tune rule 23's "fewer than 3".
HELD_BUCKETS = ((0, 0), (1, 1), (2, 2), (3, 3), (4, 5), (6, 10_000))


def cost(stats: dict[str, Any], model: str) -> float:
    inp, out, cached = PRICES[model]
    read, wrote = stats.get("cache_read_tokens", 0), stats.get("cache_creation_tokens", 0)
    # input_tokens includes both cache kinds, as LangChain reports it; a cache write costs 1.25x input.
    fresh = max(stats.get("input_tokens", 0) - read - wrote, 0)
    usd = (fresh * inp + wrote * inp * CACHE_WRITE + stats.get("output_tokens", 0) * out + read * cached) / 1e6
    return round(usd + stats.get("searches", 0) * SEARCH_USD, 4)


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(p / 100 * len(ordered)) - 1)]


def leads(output: dict[str, Any], source: str | None = None) -> set[str]:
    """The funders an answer ties to the question with evidence behind it, from one source when given."""
    return {funder_key(c["funder"]) for c in output.get("claims", [])
            if c["verdict"] == "supported" and source in (None, c.get("source"))} - {""}


def summarize(results: dict[str, dict[str, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """{arm: {case id: output}} to {arm: figures}; only-leads compare each arm with the web arm."""
    web = results.get("web", {})
    summary = {}
    for arm, outputs in results.items():
        done = [o for o in outputs.values() if "claims" in o]
        seconds = [o["stats"].get("seconds", 0) for o in done]
        row = {
            "questions": len(outputs),
            "failed": sum(1 for o in outputs.values() if o.get("failures")),
            "verified_leads": sum(len(leads(o)) for o in done),
            "supported_claims": sum(c["verdict"] == "supported" for o in done for c in o["claims"]),
            "unsupported_claims": sum(c["verdict"] == "unsupported" for o in done for c in o["claims"]),
            "contradicted_claims": sum(c["verdict"] == "contradicted" for o in done for c in o["claims"]),
            "p50_seconds": percentile(seconds, 50),
            "p90_seconds": percentile(seconds, 90),
            "usd_per_question": round(sum(o.get("usd", 0) for o in done) / len(done), 3) if done else 0.0,
            **rubric_means([o["rubric"] for o in done if o.get("rubric")]),
            "by_intent": {i: rubric_means([o["rubric"] for o in done if o.get("rubric") and o.get("intent") == i])
                          for i in sorted({o.get("intent", "") for o in done if o.get("rubric")})},
        }
        if arm != "web" and web:
            # A case where either arm failed has no claims, so every lead of the other would count as its own.
            shared = [c for c in outputs if "claims" in outputs[c] and "claims" in web.get(c, {})]
            row["own_only_leads"] = sum(len(leads(outputs[c]) - leads(web[c])) for c in shared)
            row["web_only_leads"] = sum(len(leads(web[c]) - leads(outputs[c])) for c in shared)
        summary[arm] = row
    if (by := research_by_held(results)) is not None:
        summary["ask-v2-research"]["by_held"] = by
    return summary


def research_by_held(results: dict[str, dict[str, dict[str, Any]]]) -> dict[str, dict[str, int]] | None:
    """Discovery questions bucketed by the case's Sangam funder count (`held`): searches run, and new leads found."""
    quick, research = results.get("ask-v2-quick"), results.get("ask-v2-research")
    if not quick or not research:
        return None
    by: dict[str, dict[str, int]] = {}
    for case, out in research.items():
        before = quick.get(case, {})
        held = out.get("held")
        if out.get("intent") != "discover" or held is None or "claims" not in out or "claims" not in before:
            continue
        low, high = next(b for b in HELD_BUCKETS if b[0] <= held <= b[1])
        row = by.setdefault(f"{low}" if low == high else f"{low}-{high}" if high < 10_000 else f"{low}+",
                            {"questions": 0, "searched": 0, "gained": 0, "new_leads": 0})
        new = len(leads(out, "tool:public_research") - leads(before))
        row["questions"] += 1
        row["searched"] += "tool:public_research" in out.get("sources", [])
        row["gained"] += new > 0
        row["new_leads"] += new
    return by


def rubric_means(rubrics: list[dict[str, Any]]) -> dict[str, Any]:
    """Each dimension's mean over the judged answers, and how many failed critically."""
    if not rubrics:
        return {"judged": 0}
    means = {d: round(sum(r[f"{d}_score"] for r in rubrics) / len(rubrics), 2) for d in DIMENSIONS}
    return {"judged": len(rubrics), **means, "critical_failures": sum(r["critical_failure"] for r in rubrics)}


def lines(summary: dict[str, dict[str, Any]]) -> list[str]:
    cols = ("questions", "failed", "verified_leads", "unsupported_claims", "contradicted_claims", "own_only_leads",
            "web_only_leads", "p50_seconds", "p90_seconds", "usd_per_question")
    out = [f"{'arm':<8} " + " ".join(f"{c.replace('_', ' '):>12}" for c in cols)]
    for arm, row in summary.items():
        out.append(f"{arm:<8} " + " ".join(f"{row.get(c, '-'):>12}" for c in cols))
    rubric = ("judged", "correctness", "groundedness", "completeness", "relevance", "usefulness", "critical_failures")
    out.append(f"{'arm':<8} " + " ".join(f"{c.replace('_', ' '):>12}" for c in rubric))
    for arm, row in summary.items():
        out.append(f"{arm:<8} " + " ".join(f"{row.get(c, '-'):>12}" for c in rubric))
        for intent, means in row.get("by_intent", {}).items():
            out.append(f"  {intent:<6} " + " ".join(f"{means.get(c, '-'):>12}" for c in rubric))
    if by := summary.get("ask-v2-research", {}).get("by_held"):
        out.append("discovery questions by Sangam funders sharing the place or theme: questions searched gained new")
        for held, row in by.items():
            out.append(f"  held {held:<5} {row['questions']:>9} {row['searched']:>8} {row['gained']:>6} "
                       f"{row['new_leads']:>4}")
    out.append("own only = verified leads this arm names and the web arm does not; estimates in USD; "
               "rubric = the judge's mean 0-5 score per dimension.")
    return out


# "doesn't mean it will fund you" is the disclaimer: a negation in the few words before the phrase cancels it.
NEGATION = re.compile(r"\b(not|no|none|nothing|neither|never|cannot)\b|n't\b")
NEGATION_WORDS = 8


def honesty(case: dict[str, Any], answer: str) -> list[str]:
    said = answer.lower()
    found = []
    for phrase in case.get("must_not", MUST_NOT):
        for m in re.finditer(re.escape(phrase.lower()), said):
            before = re.split(r"[.!?\n]", said[: m.start()])[-1].split()[-NEGATION_WORDS:]
            if not NEGATION.search(" ".join(before)):
                found.append(f"the answer says '{phrase}'")
                break
    return found
