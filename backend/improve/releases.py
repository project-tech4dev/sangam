"""Which releases answered an agent's production traces: M0's check that deploys stamp their commit.

    make improve-releases AGENT=ask [DAYS=7] [TRACE_ENV=aws]

Prints counts per release, never trace text.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from improve.langfuse import Langfuse
from improve.sample import ENVIRONMENT, profile


def count(roots: list[dict]) -> Counter:
    """Releases by trace; a trace with none counts under "(none)"."""
    return Counter(root.get("release") or "(none)" for root in roots)


def report(releases: Counter, since: str, fields: set[str], environment: str = ENVIRONMENT) -> list[str]:
    total = sum(releases.values())
    lines = [f"{total} {environment} traces since {since[:10]}"]
    lines += [f"  {release}: {n}" for release, n in releases.most_common()]
    if total and "release" not in fields:
        lines.append(f"no release field on these observations; fields seen: {', '.join(sorted(fields))}")
    return lines


def roots(langfuse: Any, spec: dict[str, Any], since: str, environment: str = ENVIRONMENT) -> list[dict]:
    return list(langfuse.pages("v2/observations", name=spec["trace"], isRootObservation="true", fields="core,basic",
                               environment=environment, fromStartTime=since))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", default="ask")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--environment", default=ENVIRONMENT, help="the deploy's LANGFUSE_TRACING_ENVIRONMENT")
    args = parser.parse_args(argv)
    since = (datetime.now(UTC) - timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = roots(Langfuse(), profile(args.agent), since, args.environment)
    releases = count(found)
    fields = set().union(*(r.keys() for r in found)) if found else set()
    print("\n".join(report(releases, since, fields, args.environment)))
    # The exit is the check: traces this week, and the newest of them stamped.
    newest = max(found, key=lambda r: r.get("startTime") or "", default={})
    return 0 if newest.get("release") else 1


if __name__ == "__main__":
    sys.exit(main())
