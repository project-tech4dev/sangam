"""make improve-ask-gate: base and branch on the analyst eval at one level, in parallel shards, then the verdict."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg import sql as pgsql

from app.ask.tools.sql.catalog import TABLE_NAMES
from app.core.config import Settings
from tests.evals import gate_log
from tests.evals.compare import Run, flips, noise, split, verdict
from tests.evals.personas import LOCAL_HOSTS, who
from tests.evals.report import failures

ARM = "ask-web"
# Per question, estimated from the 2026-12-09 control run: Ask and the claim checker, and the judge on top.
USD_PER_QUESTION = {"off": 0.13, "on": 0.17}
BANDS = Path(__file__).parent / "gate_bands.json"
L2_SET = Path(__file__).parent / "l2_set.json"
REPO = Path(__file__).resolve().parents[3]
HARNESS = "backend/tests/evals"
LOCAL_DSN = "postgresql://sangam:sangam@localhost:5433/sangam"
# L1 is the targets alone, L2 a fixed regression set, L3 the dev split then held-out; the judge runs only at L3.
LEVELS = {"l1": {"base": 2, "branch": 3, "judge": "off"}, "l2": {"base": 2, "branch": 2, "judge": "off"},
          "l3": {"base": 2, "branch": 2, "judge": "on"}}
# What decides an answer and its claims: Ask's code and settings (the eval pins every tier to their defaults), and
# the harness files that run it and check it. Scoring files are left out: reused answers are re-scored.
KEY_PATHS = ("backend/app",)
HARNESS_FILES = ("arms.py", "claims.py", "conftest.py", "experiment.py", "harness.py", "personas.py",
                 "test_analyst_evals.py")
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


def level_cases(cases: list[dict], level: str, targets: set[str], extra: set[str]) -> list[dict]:
    """L1: the targets; L2: the fixed set, the targets and any named case. L3 picks its cases by phase."""
    if held := sorted(i for i in targets | extra if split(i) == "held_out"):
        raise SystemExit(f"{held} are held out: L1 and L2 never run them, so L3 still sees cases no fix was tuned on")
    wanted = targets | extra | (set(json.loads(L2_SET.read_text())) if level == "l2" else set())
    return [c for c in cases if c["id"] in wanted]


def key(sha: str, harness: str) -> str:
    """Saved answers are reused only under the same app trees, harness and EVAL_MODEL; unset keeps old keys."""
    trees = [git("rev-parse", f"{sha}:{p}") for p in KEY_PATHS]
    files = [git("rev-parse", f"{harness}:{HARNESS}/{f}") for f in HARNESS_FILES]
    model = [f"EVAL_MODEL={m}"] if (m := os.environ.get("EVAL_MODEL")) else []
    return hashlib.sha256("\n".join(trees + files + model).encode()).hexdigest()[:16]


# The non-model limits an answer depends on; the eval pins only the model tiers, so these follow .env.
SHAPING_SETTINGS = ("ask_model_call_limit", "ask_web", "recursion_limit", "sql_max_rows", "sql_timeout_ms")


def world() -> str:
    """The limits Ask runs under and the rows of the tables it can read; chats and checkpoints do not count."""
    dsn = os.environ.get("TEST_DATABASE_URL", LOCAL_DSN)
    settings = Settings()
    limits = {f: getattr(settings, f) for f in SHAPING_SETTINGS}
    try:
        with psycopg.connect(dsn, connect_timeout=5) as conn:
            rows = {t: conn.execute(pgsql.SQL("SELECT count(*) FROM {}").format(pgsql.Identifier(t))).fetchone()[0]
                    for t in sorted(TABLE_NAMES) if conn.execute("SELECT to_regclass(%s)", (t,)).fetchone()[0]}
    except psycopg.Error:
        rows = "unreachable"
    return hashlib.sha256(json.dumps([limits, rows], sort_keys=True, default=str).encode()).hexdigest()[:16]


def on_shared_db(cases: list[dict], args: argparse.Namespace) -> list[dict]:
    """On a shared database only staff cases run, one shard a side, never saved for reuse: other personas plant users."""
    if urlparse(os.environ.get("TEST_DATABASE_URL", LOCAL_DSN)).hostname in LOCAL_HOSTS:
        return cases
    if args.reuse or args.baseline:
        raise SystemExit("a shared database changes under the run, so its answers are neither saved nor reused")
    args.shards = 1
    if skipped := sorted(c["id"] for c in cases if who(c)[0] != "staff"):
        print(f"shared database: {len(skipped)} cases need a planted persona and are skipped: {skipped}")
    return [c for c in cases if who(c)[0] == "staff"]


def load(dirs: list[Path], side: str) -> dict[str, list[dict]]:
    """Every saved output of one side across gate work dirs, by case id; a crashed run is kept as one."""
    found: dict[str, list[dict]] = {}
    for d in dirs:
        for path in sorted(d.glob(f"*/{side}-run*.json")):
            for case_id, output in json.loads(path.read_text()).get(ARM, {}).items():
                found.setdefault(case_id, []).append(output)
    return found


def reused(saved: Path, want: str, cases: list[dict], now: str = "") -> list[Run]:
    """Either side's runs from an earlier work dir keyed as this base, re-scored: a kept branch is the next base."""
    keys = json.loads((saved / "key.json").read_text()) if (saved / "key.json").exists() else {}
    side = next((s for s in ("base", "branch") if keys.get(s) == want), None)
    if side is None:
        raise SystemExit(f"{saved} was run with keys {keys or 'none'}, not {want}: its answers cannot be reused")
    # Dirs saved before the fingerprint existed carry none, so they cannot be checked, only warned about.
    if (was := keys.get("world")) and now and was != now:
        raise SystemExit(f"{saved} was saved with other limits or database rows ({was}, now {now}): rerun the baseline")
    if now and not was:
        print(f"warning: {saved} has no limits or database fingerprint, so drift since it was saved is unchecked")
    found = load([saved], side)
    by_id = {c["id"]: c for c in cases}
    asked = {c["id"]: c for f in saved.glob(f"*/{side}-run*.jsonl") for c in map(json.loads, f.read_text().splitlines())}
    # What shapes an answer: the question and who asks it. Scoring fields may differ; saved answers are re-scored.
    shaping = ("question", "persona", "org")
    if changed := sorted(c for c in by_id if c in asked and any(asked[c].get(k) != by_id[c].get(k) for k in shaping)):
        raise SystemExit(f"{changed} were asked differently in {saved}: their saved answers cannot be reused")
    if short := [c for c in by_id if len(found.get(c, [])) < 2]:
        raise SystemExit(f"{saved} has fewer than two {side} answers for {short}")
    # Every saved run, so a target that passes on some base runs is still a target; aligned to the shortest case.
    n = min(len(found[c]) for c in by_id)
    return [{c: rescored(by_id[c], found[c][i]) for c in by_id} for i in range(n)]


def rescored(case: dict, output: dict) -> dict:
    """A saved answer under today's checks; a crashed run keeps its crash."""
    return {**output, "failures": failures(case, output)} if "claims" in output else output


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


def pytest_shard(tree: Path, sha: str, cases: list[dict], out: Path, judge: str = "on") -> None:
    cases_file = out.with_suffix(".jsonl")
    cases_file.write_text("".join(json.dumps(c) + "\n" for c in cases))
    env = {**os.environ, "ANALYST_CASES": str(cases_file), "ANALYST_OUT": str(out), "LANGFUSE_RELEASE": sha,
           "ANALYST_JUDGE": judge}
    # The host venv's python from the worktree's backend/: `-m` puts that directory first, so its app/ is imported.
    cmd = [sys.executable, "-m", "pytest", "tests/evals/test_analyst_evals.py", "--run-evals", "--eval-tag",
           "analyst", "--arm", ARM, "-q", "-p", "no:cacheprovider"]
    with out.with_suffix(".log").open("w") as log:
        subprocess.run(cmd, cwd=tree / "backend", env=env, stdout=log, stderr=subprocess.STDOUT, check=False)


def run_phase(sides: dict[str, tuple[Path, str]], cases: list[dict], runs: dict[str, int], n_shards: int,
              work: Path, judge: str = "on") -> dict[str, list[Run]]:
    work.mkdir()
    jobs = [(side, r, i, part) for side in sides for r in range(runs[side])
            for i, part in enumerate(shards(cases, n_shards))]
    outs = {job[:3]: work / f"{job[0]}-run{job[1]}-shard{job[2]}.json" for job in jobs}
    with ThreadPoolExecutor(len(jobs)) as pool:
        list(pool.map(lambda j: pytest_shard(*sides[j[0]], j[3], outs[j[:3]], judge), jobs))
    return {side: [merge([p for k, p in outs.items() if k[:2] == (side, r)]) for r in range(runs[side])]
            for side in sides}


def lost(work: Path) -> list[str]:
    """Shards that wrote no output: a missing key or database skips the run, which must not read as inconclusive."""
    return [log.name for log in sorted(work.glob("*.log")) if not log.with_suffix(".json").exists()]


def confirm(what: str, questions: int, yes: bool, judge: str = "on") -> bool:
    usd = questions * USD_PER_QUESTION[judge]
    print(f"{what}: {questions} questions through Ask, about ${usd:.0f}.")
    return yes or input("Spend it? [y/N] ").strip().lower() == "y"


def report(phase: str, result: dict) -> None:
    print(f"\n{phase}: {result['verdict'].upper()}")
    for name, check in result["checks"].items():
        print(f"  {'ok ' if check['ok'] else 'NO '} {name:<10} {check['detail']}")
    base, branch = result["measures"]["base"], result["measures"]["branch"]
    print("  per question, reported only: " + "; ".join(f"{k.replace('_', ' ')} {base[k]:g} → {branch[k]:g}"
                                                       for k in base))


def baseline(base: tuple[Path, str], cases: list[dict], runs: int, n_shards: int, work: Path, judge: str,
             yes: bool) -> int:
    """Base answers for every case, saved for --reuse; held-out stays in its own folder, read only by L3."""
    for phase in ("dev", "held_out"):
        chosen = [c for c in cases if split(c["id"]) == phase]
        if not chosen:
            print(f"baseline {phase}: no cases, skipped")
            continue
        if not confirm(f"baseline {phase}: {len(chosen)} cases, base ×{runs}", len(chosen) * runs, yes, judge):
            return 1
        got = run_phase({"base": base}, chosen, {"base": runs}, n_shards, work / phase, judge)["base"]
        if missing := lost(work / phase):
            print(f"{len(missing)} shards wrote nothing; read their logs in {work / phase}: {missing}")
            return 2
        print(f"{phase} spread: {noise(got)}; flips: {flips(got) or 'none'}")
    print(f"\nbaseline saved: {work}  (pass REUSE={work})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--branch", required=True, help="the fix branch; the base itself for an A/A run")
    parser.add_argument("--base", default="origin/master")
    parser.add_argument("--level", choices=LEVELS, default="l3")
    parser.add_argument("--targets", default="", help="comma-separated case ids the fix is aimed at")
    parser.add_argument("--cases", default="", help="comma-separated case ids to add at L1 or L2")
    parser.add_argument("--runs", type=int, help="runs a side, instead of the level's")
    parser.add_argument("--reuse", type=Path, help="an earlier work dir whose base answers stand in for the base runs")
    parser.add_argument("--baseline", action="store_true",
                        help="the base alone on every case, for later --reuse; prints its noise and flips")
    parser.add_argument("--usd-rise", type=float, default=0.10, help="allowed rise in $/question, e.g. 0.25")
    parser.add_argument("--seconds-rise", type=float, default=0.20, help="allowed rise in p50 seconds")
    parser.add_argument("--shards", type=int, default=3)
    parser.add_argument("--yes", action="store_true", help="spend without asking")
    parser.add_argument("--dry", action="store_true", help="build both sides, show what differs, spend nothing")
    args = parser.parse_args(argv)

    cases_path = os.environ.get("ANALYST_CASES")
    if not cases_path:
        parser.error("ANALYST_CASES must name the private case file")
    cases = [json.loads(line) for line in Path(cases_path).read_text().splitlines() if line.strip()]
    ids = lambda text: {t.strip() for t in text.split(",") if t.strip()}
    targets, extra = ids(args.targets), ids(args.cases)
    if unknown := (targets | extra) - {c["id"] for c in cases}:
        parser.error(f"no case with id {sorted(unknown)}")
    cases = on_shared_db(cases, args)
    if dropped := targets - {c["id"] for c in cases}:
        parser.error(f"targets {sorted(dropped)} need a planted persona: run them on the local database")
    if args.level == "l1" and not targets:
        parser.error("L1 runs only the targets: name them with --targets")
    level = LEVELS[args.level]
    runs = {"base": args.runs or level["base"], "branch": args.runs or level["branch"]}
    bands = json.loads(BANDS.read_text()) if BANDS.exists() else None
    if not args.dry and not os.environ.get("ANTHROPIC_API_KEY"):
        parser.error("ANTHROPIC_API_KEY is not set: run it through make, which loads .env")

    try:
        base_sha, branch_sha = git("rev-parse", "--short", args.base), git("rev-parse", "--short", args.branch)
    except subprocess.CalledProcessError as exc:
        parser.error(f"cannot resolve {args.base} or {args.branch}: {exc.stderr.strip()}")
    same = base_sha == branch_sha
    if not args.dry and not args.baseline and not same and not targets:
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
        base_key = key(sides["base"][1], harness)
        keys = {"base": base_key, "branch": key(sides["branch"][1], harness), "level": args.level, "world": world()}
        (work / "key.json").write_text(json.dumps(keys))
        print(f"base {sides['base'][1]} vs branch {sides['branch'][1]}, both graded by the harness at {harness}")
        print(f"level {args.level}, base key {base_key}")
        if args.dry:
            print(git("diff", "--stat", sides["base"][1], sides["branch"][1], "--", "backend/app") or "no app change")
            return 0
        if args.baseline:
            return baseline(sides["base"], cases, args.runs or 2, args.shards, work, level["judge"], args.yes)
        phases = ("dev", "held_out") if args.level == "l3" else (args.level,)
        plan = {phase: phase_cases(cases, phase, targets) if args.level == "l3" else level_cases(
            cases, args.level, targets, extra) for phase in phases}
        # Every phase's reuse is checked before any is paid for, so a dir that cannot cover held-out is refused up front.
        preloaded = {phase: reused(args.reuse, base_key, chosen, keys["world"]) for phase, chosen in plan.items() if chosen} \
            if args.reuse and not same else {}
        for phase, chosen in plan.items():
            if not chosen:
                print(f"{phase}: no cases, skipped")
                continue
            saved = preloaded.get(phase)
            running = {s: n for s, n in runs.items() if not (s == "base" and saved)}
            asked = len(chosen) * sum(running.values())
            what = f"{phase}: {len(chosen)} cases, " + ", ".join(f"{s} ×{n}" for s, n in running.items())
            if not confirm(what + (" (base reused)" if saved else ""), asked, args.yes, level["judge"]):
                status = 1
                break
            result_runs = run_phase({s: sides[s] for s in running}, chosen, running, args.shards, work / phase,
                                    level["judge"])
            ran = True
            if missing := lost(work / phase):
                print(f"{len(missing)} shards wrote nothing; read their logs in {work / phase}: {missing}")
                status = 2
                break
            base_runs = saved or result_runs["base"]
            # Saved answers ran in another session under other load: their seconds are not comparable.
            result = verdict(base_runs, result_runs["branch"], targets if phase != "held_out" else None, bands,
                             args.usd_rise, float("inf") if saved else args.seconds_rise)
            (work / f"{phase}-verdict.json").write_text(json.dumps(result, indent=2))
            report(phase, result)
            if same:
                # A/A: both sides are one commit, so every run measures the noise a real change must clear.
                every = base_runs + result_runs["branch"]
                print(f"  A/A spread: {noise(every)} (save it to {BANDS.name})")
                print(f"  A/A flips, never a target: {flips(every) or 'none'}")
            if same or result["verdict"] != "keep":
                break
        if ran:
            print(f"\noutputs and logs: {work}")
            page = gate_log.write(work, sides["base"][1], sides["branch"][1], sorted(targets), level=args.level,
                                  reused=bool(args.reuse) and not same)
            print(f"every answer: {page}")
        return status
    finally:
        for name in ("base", "branch"):
            subprocess.run(["git", "worktree", "remove", "--force", str(work / name)], cwd=REPO, check=False,
                           capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
