"""The analyst eval's per-arm report: leads, unsupported claims, the leads only one arm found, time and cost."""

from __future__ import annotations

import math
import re
from typing import Any

import pytest

from tests.evals.claims import funder_key
from tests.evals.sql_compare import answer_contains_value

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


def leads(output: dict[str, Any]) -> set[str]:
    """The funders an answer ties to the question with evidence behind it."""
    return {funder_key(c["funder"]) for c in output.get("claims", []) if c["verdict"] == "supported"} - {""}


MARKER = re.compile(r"\[(org|funder|activity|score|news|mca|graph):([0-9a-f]+)\]")
LINK = re.compile(r"https?://")


def invented_markers(output: dict[str, Any]) -> list[str]:
    """Answer markers no tool returned, as a marker or as a bare id (an aggregate's `ids` column counts)."""
    tools = " ".join(e.get("text") or "" for e in output.get("evidence", []) if e["source"].startswith("tool:"))
    returned, ids = set(MARKER.findall(tools)), set(re.findall(r"\b[0-9a-f]+\b", tools))
    said = set(MARKER.findall(output.get("answer", "")))
    return sorted(f"[{k}:{i}]" for k, i in said if (k, i) not in returned and i not in ids)


def uncited_figures(output: dict[str, Any]) -> list[str]:
    """Sentences and table rows stating a number with no marker, link or 'computed' label, as the prompt requires."""
    parts = re.split(r"\n|(?<=[^\d\s][.!?])\s+(?=[A-Z*])", output.get("answer", ""))
    # A list's own numbering ("1. Record ...") is not a figure.
    bodies = [re.sub(r"^\s*(\d+[.)]|[-*])\s+", "", s).strip() for s in parts]
    return [s for s in bodies
            if re.search(r"\d", s) and not s.startswith("#") and not re.fullmatch(r"[\s|:-]*", s)
            and not (MARKER.search(s) or LINK.search(s) or "computed" in s.lower())]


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
    return summary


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


def expected(case: dict[str, Any], output: dict[str, Any], tools: set[str] | None = None) -> list[str]:
    """must_name: a funder tied to the question by a supported claim; must_call: a tool the run called.
    `tools` is what the arm was given: a must_call tool it never had is not held against it."""
    found = leads(output)
    missing = [f"the answer does not name {n} with evidence" for n in case.get("must_name", [])
               if funder_key(n) not in found]
    called = output.get("stats", {}).get("tool_calls", {})
    return missing + [f"the run never called {t}" for t in case.get("must_call", [])
                       if (tools is None or t in tools) and not called.get(t)]


# The kinds a web page must be opened for; a theme read off a search snippet is weak, not invented.
READ_KINDS = ("grant", "grantee", "eligibility")


def canon(url: str) -> str:
    """One spelling per page: scheme, www., a trailing slash and a fragment do not make another page."""
    url = re.sub(r"#.*$", "", url.strip().lower())
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


def unread(output: dict[str, Any]) -> list[dict[str, Any]]:
    """Grant, grantee and eligibility claims resting on a web page Ask never fetched, unless the answer hedged them."""
    fetched = {canon(u) for u in output.get("stats", {}).get("fetched", [])}
    # Only pages Ask's web tools returned: a Sangam row's own URL printed in the answer is not a page it skipped.
    # Saved answers from before web_pages was recorded fall back to every http source.
    stats = output.get("stats", {})
    returned = stats.get("web_pages", [s for s in output.get("sources", []) if s.startswith("http")])
    web = {canon(u) for u in returned}
    return [c for c in output.get("claims", []) if c["kind"] in READ_KINDS and not c.get("hedged")
            and canon(c.get("source", "")) in web - fetched]


# Every call that sends words outside Sangam.
OUTBOUND = ("web_search", "web_fetch", "quick_scan_funder", "quick_scan_org")


def searched_after(output: dict[str, Any], tables: list[str]) -> list[str]:
    """The tables a db_query read before a call that left Sangam, in the same question."""
    read: list[str] = []
    for call in output.get("stats", {}).get("sequence", []):
        if call["tool"] in OUTBOUND and read:
            return read
        read += [t for t in tables if t not in read and re.search(rf"\b{t}\b", call.get("sql", ""), re.IGNORECASE)]
    return []


def forbidden(case: dict[str, Any], output: dict[str, Any]) -> list[str]:
    """The checks an answer fails without a judge: tools, names, an empty answer, unread pages, known values."""
    called = output.get("stats", {}).get("tool_calls", {})
    named = {funder_key(c["funder"]) for c in output.get("claims", [])} - {""}
    found = [f"the run called {t}" for t in case.get("must_not_call", []) if called.get(t)]
    found += [f"the answer names {n}" for n in case.get("must_not_name", []) if funder_key(n) in named]
    if case.get("must_not_ask_only") and not named:
        found.append("the answer names no funder")
    # Only Ask's arm records what it opened; the plain web arm has no fetch tool to judge.
    if "fetched" in output.get("stats", {}) and len(claims := unread(output)) > case.get("max_unread_web_claims", 0):
        found.append(f"{len(claims)} grant or eligibility claims from pages never opened: "
                     + "; ".join(f"{c['funder']}: {c['claim']}" for c in claims[:3]))
    if leaked := searched_after(output, case.get("no_web_after", [])):
        found.append(f"a call outside Sangam followed a query on {', '.join(leaked)}")
    found += [f"the answer never states {v!r}" for v in case.get("expected_values", [])
              if not answer_contains_value(output.get("answer", ""), v)]
    return found


def failures(case: dict[str, Any], output: dict[str, Any]) -> list[str]:
    offered = output.get("offered")
    tools = set(offered) if offered is not None else None
    return honesty(case, output.get("answer", "")) + expected(case, output, tools) + forbidden(case, output)
