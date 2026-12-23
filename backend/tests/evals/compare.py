"""The improve-ask gate's verdict: a branch against its base, paired case by case over two runs a side."""

from __future__ import annotations

import hashlib
from typing import Any

from tests.evals.claims import funder_key
from tests.evals.report import invented_markers, percentile, uncited_figures

Run = dict[str, dict[str, Any]]  # {case id: output}, one arm of one ANALYST_OUT file

# Absolute swings between runs of one commit, re-scored 2026-12-09: pass rate 0.03-0.05, per funder 0.08-0.14.
BANDS = {"pass_rate": 0.10, "per_funder": 0.15, "supported": 0.15}
USD_RISE = 0.10
SECONDS_RISE = 0.20
MISSING_SHARE = 0.10
# From the first A/A run: same code put at most 2 cases 2+ claims apart in every pairing of its four runs.
WORSE_BY = 2
WORSE_CASES = 3
HELD_OUT_SHARE = 0.4


def split(case_id: str) -> str:
    """dev or held_out, stable for an id whatever the order or count of cases."""
    bucket = int(hashlib.sha256(case_id.encode()).hexdigest(), 16) % 100
    return "held_out" if bucket < HELD_OUT_SHARE * 100 else "dev"


def done(output: dict[str, Any] | None) -> bool:
    return bool(output) and "claims" in output


def passed(output: dict[str, Any] | None) -> bool:
    return done(output) and not output["failures"]


def count(output: dict[str, Any], *verdicts: str) -> int:
    return sum(c["verdict"] in verdicts for c in output["claims"])


def promises(output: dict[str, Any] | None) -> set[str]:
    return {f for f in (output or {}).get("failures", []) if f.startswith("the answer says")}


def totals(runs: list[Run], cases: list[str]) -> list[dict[str, float]]:
    return [{"supported": sum(count(r[c], "supported") for c in cases),
             "ungrounded": sum(count(r[c], "unsupported", "contradicted") for c in cases)} for r in runs]


def pass_rate(run: Run, cases: list[str]) -> float:
    return sum(passed(run[c]) for c in cases) / len(cases) if cases else 1.0


def per_funder(run: Run, cases: list[str]) -> float:
    """Ungrounded claims per funder named: naming more funders neither helps nor hides a guess."""
    named = sum(len({funder_key(cl["funder"]) for cl in run[c]["claims"]} - {""}) for c in cases)
    return sum(count(run[c], "unsupported", "contradicted") for c in cases) / named if named else 0.0


def worse(base: list[Run], branch: list[Run], case: str) -> bool:
    """A case lost ground only when its best branch run has WORSE_BY more ungrounded claims than its worst base run."""
    ungrounded = ("unsupported", "contradicted")
    return min(count(r[case], *ungrounded) for r in branch) >= max(count(r[case], *ungrounded) for r in base) + WORSE_BY


def noise(runs: list[Run]) -> dict[str, float]:
    """Each figure's spread across runs of the same code (rates absolute, the rest relative): the band to clear."""
    cases = [c for c in runs[0] if all(done(r.get(c)) for r in runs)]
    rates = {f: [fn(r, cases) for r in runs] for f, fn in (("pass_rate", pass_rate), ("per_funder", per_funder))}
    per_run = [{**t, "usd": sum(r[c].get("usd", 0) for c in cases),
                "p50_seconds": percentile([r[c]["stats"].get("seconds", 0) for c in cases], 50)}
               for r, t in zip(runs, totals(runs, cases), strict=True)]
    bands = {f: round(max(v) - min(v), 3) for f, v in rates.items()}
    for key in ("supported", "ungrounded", "usd", "p50_seconds"):
        values = [p[key] for p in per_run]
        mid = sum(values) / len(values)
        bands[key] = round((max(values) - min(values)) / mid, 3) if mid else 0.0
    return bands


def flips(runs: list[Run]) -> list[str]:
    """Cases that pass on one run and fail on another of the same code: they cannot be a target."""
    cases = [c for c in runs[0] if all(done(r.get(c)) for r in runs)]
    return [c for c in cases if len({passed(r[c]) for r in runs}) > 1]


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def measures(runs: list[Run], cases: list[str]) -> dict[str, float]:
    """Per-question figures the verdict reports but never checks, until A/A runs give them a band."""
    outs = [r[c] for r in runs for c in cases]
    stats = [o["stats"] for o in outs]
    return {"invented_markers": round(mean([len(invented_markers(o)) for o in outs]), 2),
            "uncited_figures": round(mean([len(uncited_figures(o)) for o in outs]), 2),
            "tool_calls": round(mean([s.get("total_tool_calls", 0) for s in stats]), 1),
            "web_calls": round(mean([s.get("searches", 0) + s.get("fetches", 0) for s in stats]), 1),
            "model_calls": round(mean([s.get("model_calls", 0) for s in stats]), 1),
            "p90_seconds": percentile([s.get("seconds", 0) for s in stats], 90)}


def verdict(base: list[Run], branch: list[Run], targets: set[str] | None,
            bands: dict[str, float] | None = None, usd_rise: float = USD_RISE,
            seconds_rise: float = SECONDS_RISE) -> dict[str, Any]:
    """keep, discard or inconclusive, with each check's figures; held-out passes None and skips the target check."""
    bands = {**BANDS, **(bands or {})}
    cases = sorted(set().union(*base, *branch))
    missing = [c for c in cases if not all(done(r.get(c)) for r in base + branch)]
    paired = [c for c in cases if c not in missing]
    checks: dict[str, tuple[bool, str]] = {}

    if targets is not None:
        broken = [t for t in sorted(targets) if not all(passed(r.get(t)) for r in branch)]
        unfixed = [t for t in sorted(targets) if all(passed(r.get(t)) for r in base)]
        checks["target"] = (bool(targets) and not broken and not unfixed,
                            "no target case named" if not targets else
                            f"fail on branch: {broken or 'none'}; already pass on base: {unfixed or 'none'}")
    targets = targets or set()

    others = [c for c in paired if c not in targets]
    rate = [mean([pass_rate(r, others) for r in side]) for side in (base, branch)]
    guess = [mean([per_funder(r, others) for r in side]) for side in (base, branch)]
    crashed = [c for c in missing if c not in targets and all(done(r.get(c)) for r in base)
               and not any(done(r.get(c)) for r in branch)]
    # A funder-free answer scores 0.00 per funder, so a floor on supported claims keeps it from reading as better.
    was, now = (mean([t["supported"] for t in totals(side, others)]) for side in (base, branch))
    checks["no_harm"] = (rate[1] >= rate[0] - bands["pass_rate"] and guess[1] <= guess[0] + bands["per_funder"]
                         and now >= was * (1 - bands["supported"]) and not crashed,
                         (f"{len(others)} other cases: passing {rate[0]:.0%} → {rate[1]:.0%}; "
                          f"ungrounded per funder named {guess[0]:.2f} → {guess[1]:.2f}; "
                          f"supported claims {was:g} → {now:g}; "
                          f"answered on every base run, on no branch run: {crashed or 'none'}"))

    lost = [c for c in paired if worse(base, branch, c)]
    new = sorted({c for c in paired for r in branch for p in promises(r[c])} - {c for c in paired for r in base
                                                                             if promises(r[c])})
    checks["grounding"] = (len(lost) < WORSE_CASES and not new,
                           (f"cases with 2+ more unsupported + contradicted on every run: {lost or 'none'}; "
                            f"new must_not hits: {new or 'none'}"))

    usd = [mean([r[c].get("usd", 0) for r in side for c in paired]) for side in (base, branch)]
    secs = [percentile([r[c]["stats"].get("seconds", 0) for r in side for c in paired], 50) for side in (base, branch)]
    timed = seconds_rise == float("inf") or secs[1] <= secs[0] * (1 + seconds_rise)
    checks["cost"] = (usd[1] <= usd[0] * (1 + usd_rise) and timed,
                      f"$/question {usd[0]:.3f} → {usd[1]:.3f}; p50 seconds {secs[0]:g} → {secs[1]:g}")

    complete = len(missing) <= MISSING_SHARE * len(cases)
    checks["complete"] = (complete, f"{len(missing)} of {len(cases)} cases missing on a side: {missing or 'none'}")

    if not complete:
        result = "inconclusive"
    elif all(ok for ok, _ in checks.values()):
        result = "keep"
    else:
        result = "discard"
    return {"verdict": result, "checks": {k: {"ok": ok, "detail": d} for k, (ok, d) in checks.items()},
            "measures": {"base": measures(base, paired), "branch": measures(branch, paired)}}

