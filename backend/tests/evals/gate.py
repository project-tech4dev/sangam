"""make improve-ask-gate: base and branch on the analyst eval, two runs a side in parallel shards, then the verdict."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tests.evals import gate_log
from tests.evals.compare import Run, flips, noise, split, verdict

ARM = "ask-web"
# Ask, the claim checker and the judge per question, from the 50-case run of 2026-12-07.
USD_PER_QUESTION = 0.11
BANDS = Path(__file__).parent / "gate_bands.json"
REPO = Path(__file__).resolve().parents[3]
HARNESS = "backend/tests/evals"
# What grades a run: a branch that changes any of it would grade itself.
GRADER = ("backend/tests", "backend/pyproject.toml")


def shards(cases: list[dict], n: int) -> list[list[dict]]:
    return [part for part in (cases[i::n] for i in range(n)) if part]


def merge(paths: list[Path]) -> Run:
    """One run's shards into {case id: output}; a shard that wrote nothing leaves its cases missing."""
    run: Run = {}
    for path in paths:
        if path.exists():
            run.update(json.loads(path.read_text()).get(ARM, {}))
    return run


def phase_cases(cases: list[dict], phase: str, targets: set[str]) -> list[dict]:
    """Targets run on dev whatever their hash, so held-out stays the cases no fix was aimed at."""
    if phase == "dev":
        return [c for c in cases if split(c["id"]) == "dev" or c["id"] in targets]
    return [c for c in cases if split(c["id"]) == "held_out" and c["id"] not in targets]


def git(*args: str, cwd: Path = REPO) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def worktree(ref: str, path: Path, harness: str) -> tuple[Path, str]:
    """ref's app/ under the gate's own eval harness, so both sides are graded alike and a branch cannot grade itself."""
    sha = git("rev-parse", "--short", ref)
    git("worktree", "add", "--detach", str(path), sha)
    git("checkout", harness, "--", HARNESS, cwd=path)
    return path, sha


def grader_changes(base: str, branch: str) -> str:
    """What the branch changed in the grader since it left the base, or ''."""
    return git("diff", "--name-only", f"{base}...{branch}", "--", *GRADER)


def pytest_shard(tree: Path, sha: str, cases: list[dict], out: Path) -> None:
    cases_file = out.with_suffix(".jsonl")
    cases_file.write_text("".join(json.dumps(c) + "\n" for c in cases))
    env = {**os.environ, "ANALYST_CASES": str(cases_file), "ANALYST_OUT": str(out), "LANGFUSE_RELEASE": sha}
    # The host venv's python from the worktree's backend/: `-m` puts that directory first, so its app/ is imported.
    cmd = [sys.executable, "-m", "pytest", "tests/evals/test_analyst_evals.py", "--run-evals", "--eval-tag",
           "analyst", "--arm", ARM, "-q", "-p", "no:cacheprovider"]
    with out.with_suffix(".log").open("w") as log:
        subprocess.run(cmd, cwd=tree / "backend", env=env, stdout=log, stderr=subprocess.STDOUT, check=False)


def run_phase(sides: dict[str, tuple[Path, str]], cases: list[dict], runs: int, n_shards: int,
              work: Path) -> dict[str, list[Run]]:
    work.mkdir()
    jobs = [(side, r, i, part) for side in sides for r in range(runs) for i, part in enumerate(shards(cases, n_shards))]
    outs = {job[:3]: work / f"{job[0]}-run{job[1]}-shard{job[2]}.json" for job in jobs}
    with ThreadPoolExecutor(len(jobs)) as pool:
        list(pool.map(lambda j: pytest_shard(*sides[j[0]], j[3], outs[j[:3]]), jobs))
    return {side: [merge([p for k, p in outs.items() if k[:2] == (side, r)]) for r in range(runs)] for side in sides}


def lost(work: Path) -> list[str]:
    """Shards that wrote no output: a missing key or database skips the run, which must not read as inconclusive."""
    return [log.name for log in sorted(work.glob("*.log")) if not log.with_suffix(".json").exists()]


def confirm(what: str, questions: int, yes: bool) -> bool:
    usd = questions * USD_PER_QUESTION
    print(f"{what}: {questions} questions through Ask, about ${usd:.0f}.")
    return yes or input("Spend it? [y/N] ").strip().lower() == "y"


def report(phase: str, result: dict) -> None:
    print(f"\n{phase}: {result['verdict'].upper()}")
    for name, check in result["checks"].items():
        print(f"  {'ok ' if check['ok'] else 'NO '} {name:<10} {check['detail']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--branch", required=True, help="the fix branch; the base itself for an A/A run")
    parser.add_argument("--base", default="origin/master")
    parser.add_argument("--targets", default="", help="comma-separated case ids the fix is aimed at")
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--shards", type=int, default=3)
    parser.add_argument("--yes", action="store_true", help="spend without asking")
    parser.add_argument("--dry", action="store_true", help="build both sides, show what differs, spend nothing")
    args = parser.parse_args(argv)

    cases_path = os.environ.get("ANALYST_CASES")
    if not cases_path:
        parser.error("ANALYST_CASES must name the private case file")
    cases = [json.loads(line) for line in Path(cases_path).read_text().splitlines() if line.strip()]
    targets = {t.strip() for t in args.targets.split(",") if t.strip()}
    if unknown := targets - {c["id"] for c in cases}:
        parser.error(f"no case with id {sorted(unknown)}")
    bands = json.loads(BANDS.read_text()) if BANDS.exists() else None
    if not args.dry and not os.environ.get("ANTHROPIC_API_KEY"):
        parser.error("ANTHROPIC_API_KEY is not set: run it through make, which loads .env")

    try:
        base_sha, branch_sha = git("rev-parse", "--short", args.base), git("rev-parse", "--short", args.branch)
    except subprocess.CalledProcessError as exc:
        parser.error(f"cannot resolve {args.base} or {args.branch}: {exc.stderr.strip()}")
    same = base_sha == branch_sha
    if not args.dry and not same and not targets:
        parser.error("--targets names the case ids the fix is aimed at; without one the verdict can never be keep")
    if changed := grader_changes(base_sha, branch_sha):
        parser.error(f"the branch changes what grades it, so the gate will not run it:\n{changed}")

    work = Path(tempfile.mkdtemp(prefix="improve-ask-gate-"))
    harness = git("rev-parse", "--short", "HEAD")
    sides: dict[str, tuple[Path, str]] = {}
    status, ran = 0, False
    try:
        for name, ref in (("base", args.base), ("branch", args.branch)):
            sides[name] = worktree(ref, work / name, harness)
        print(f"base {sides['base'][1]} vs branch {sides['branch'][1]}, both graded by the harness at {harness}")
        if args.dry:
            print(git("diff", "--stat", sides["base"][1], sides["branch"][1], "--", "backend/app") or "no app change")
            return 0
        for phase in ("dev", "held_out"):
            chosen = phase_cases(cases, phase, targets)
            if not chosen:
                print(f"\n{phase}: no cases in this split, skipped")
                continue
            if not confirm(f"{phase} split, {args.runs} runs a side", len(chosen) * args.runs * 2, args.yes):
                status = 1
                break
            runs = run_phase(sides, chosen, args.runs, args.shards, work / phase)
            ran = True
            if missing := lost(work / phase):
                print(f"{len(missing)} shards wrote nothing; read their logs in {work / phase}: {missing}")
                status = 2
                break
            result = verdict(runs["base"], runs["branch"], targets if phase == "dev" else None, bands)
            (work / f"{phase}-verdict.json").write_text(json.dumps(result, indent=2))
            report(phase, result)
            if same:
                # A/A: both sides are one commit, so all four runs measure the noise a real change must clear.
                every = runs["base"] + runs["branch"]
                print(f"  A/A spread: {noise(every)} (save the first two to {BANDS.name})")
                print(f"  A/A flips, never a target: {flips(every) or 'none'}")
            if same or result["verdict"] != "keep":
                break
        if ran:
            print(f"\noutputs and logs: {work}")
            print(f"every answer: {gate_log.write(work, sides['base'][1], sides['branch'][1], sorted(targets))}")
        return status
    finally:
        for name in ("base", "branch"):
            subprocess.run(["git", "worktree", "remove", "--force", str(work / name)], cwd=REPO, check=False,
                           capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
