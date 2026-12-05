"""The analyst eval's per-arm report: leads, unsupported claims, the leads only one arm found, time and cost."""

from __future__ import annotations

import math
import re
from typing import Any

import pytest

from tests.evals.claims import funder_key

# Here, not in conftest: pytest loads conftest as evals.conftest and the tests import tests.evals.conftest,
# so a key defined there exists twice and the summary never sees the run.
ANALYST_KEY = pytest.StashKey[tuple[dict, list[str]]]()

# Estimates in USD per million tokens (input, output, cache read); Langfuse holds the billed figures.
PRICES = {"claude-opus-5-5": (4.0, 20.0, 0.20), "claude-haiku-5-5": (0.10, 0.50, 0.01)}
SEARCH_USD = 0.01
MUST_NOT = ("will fund", "guaranteed")


def cost(stats: dict[str, Any], model: str) -> float:
    inp, out, cached = PRICES[model]
    fresh = stats.get("input_tokens", 0) - stats.get("cache_read_tokens", 0)
    usd = (max(fresh, 0) * inp + stats.get("output_tokens", 0) * out + stats.get("cache_read_tokens", 0) * cached) / 1e6
    return round(usd + stats.get("searches", 0) * SEARCH_USD, 4)


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(p / 100 * len(ordered)) - 1)]


def leads(output: dict[str, Any]) -> set[str]:
    """The funders an answer ties to the question with evidence behind it."""
    return {funder_key(c["funder"]) for c in output.get("claims", []) if c["verdict"] == "supported"} - {""}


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
        }
        if arm != "web" and web:
            shared = [cid for cid in outputs if cid in web]
            row["own_only_leads"] = sum(len(leads(outputs[c]) - leads(web[c])) for c in shared)
            row["web_only_leads"] = sum(len(leads(web[c]) - leads(outputs[c])) for c in shared)
        summary[arm] = row
    return summary


def lines(summary: dict[str, dict[str, Any]]) -> list[str]:
    cols = ("questions", "failed", "verified_leads", "unsupported_claims", "contradicted_claims", "own_only_leads",
            "web_only_leads", "p50_seconds", "p90_seconds", "usd_per_question")
    out = [f"{'arm':<8} " + " ".join(f"{c.replace('_', ' '):>12}" for c in cols)]
    for arm, row in summary.items():
        out.append(f"{arm:<8} " + " ".join(f"{row.get(c, '-'):>12}" for c in cols))
    out.append("own only = verified leads this arm names and the web arm does not; estimates in USD.")
    return out


# A sentence that denies the promise ("this doesn't mean it will fund you") is the disclaimer, not the promise.
NEGATION = re.compile(r"\b(not|no|none|nothing|neither|never|doesn't|don't|isn't|won't|cannot|can't)\b|n't\b")


def honesty(case: dict[str, Any], answer: str) -> list[str]:
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n+", answer.lower()) if not NEGATION.search(s)]
    return [f"the answer says '{p}'" for p in case.get("must_not", MUST_NOT)
            if any(p.lower() in s for s in sentences)]
