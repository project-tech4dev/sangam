"""Re-apply the code checks to saved gate answers: a new check is tried on old answers for free, before any run."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

from tests.evals.gate import ARM
from tests.evals.report import failures

Outputs = dict[str, list[dict]]  # {case id: every saved output for it}


def load(dirs: list[Path], side: str) -> Outputs:
    """Every saved output of one side (base or branch) across gate work dirs, by case."""
    found: Outputs = {}
    for d in dirs:
        for path in sorted(d.glob(f"*/{side}-run*.json")):
            for case_id, output in json.loads(path.read_text()).get(ARM, {}).items():
                if "claims" in output:
                    found.setdefault(case_id, []).append(output)
    return found


def rescore(cases: dict[str, dict], outputs: Outputs) -> dict[str, dict]:
    """Per case: how many saved answers pass the current checks, and why the rest fail."""
    table = {}
    for case_id, outs in sorted(outputs.items()):
        case = cases.get(case_id)
        if case is None:
            continue
        why = [failures(case, o) for o in outs]
        reasons = Counter(re.sub(r"\d+", "N", r.split(":")[0]) for w in why for r in w)
        table[case_id] = {"passed": sum(not w for w in why), "runs": len(outs), "reasons": dict(reasons)}
    return table


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dirs", nargs="+", type=Path, help="gate work dirs (improve-ask-gate-*)")
    parser.add_argument("--side", default="base")
    args = parser.parse_args(argv)
    if not (path := os.environ.get("ANALYST_CASES")):
        parser.error("ANALYST_CASES must name the private case file")
    cases = {c["id"]: c for c in map(json.loads, Path(path).read_text().splitlines()) if c}
    table = rescore(cases, load(args.dirs, args.side))
    for case_id, row in table.items():
        reasons = "; ".join(f"{k} ×{v}" for k, v in row["reasons"].items())
        print(f"{row['passed']}/{row['runs']}  {case_id:<34} {reasons}")
    print(f"\n{sum(r['passed'] == r['runs'] for r in table.values())} of {len(table)} cases pass on every saved run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
