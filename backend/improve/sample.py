"""Pick up to 100 production traces of one agent for a person to read, and queue them in Langfuse.

    make improve-sample AGENT=ask [WEEKS=6 N=100]   # prints the count and the mix; writes nothing
    make improve-sample AGENT=ask YES=1             # also creates this month's queue and adds the traces

Prints counts, reasons and trace ids, never keys or trace text.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import tomllib
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from app.ask.middleware import CANNED_STOPS

PROFILES = Path(__file__).with_name("agents.toml")
ENVIRONMENT = "production"
# The two notes of a first read: no failure categories yet, so the categories come from what the person sees.
CONFIGS = [
    {"name": "open_coding", "dataType": "TEXT",
     "description": "The first thing that went wrong, as behaviour you saw, not a diagnosis. 'none' if nothing did."},
    {"name": "pass_fail", "dataType": "CATEGORICAL",
     "categories": [{"label": "Fail", "value": 0}, {"label": "Pass", "value": 1}],
     "description": "Did the agent handle this question well?"},
]


@dataclass
class Trace:
    id: str
    start: str
    seconds: float = 0.0
    usd: float = 0.0
    flags: set[str] = field(default_factory=set)


def profile(agent: str) -> dict[str, Any]:
    profiles = tomllib.loads(PROFILES.read_text())
    if agent not in profiles:
        sys.exit(f"no profile for {agent!r} in {PROFILES.name}; known: {', '.join(profiles)}")
    return profiles[agent]


def pick(traces: list[Trace], n: int, seed: int = 0) -> list[tuple[Trace, str]]:
    """Every flagged trace, then the slowest and the costliest tenth, then the rest at random: up to n, oldest first."""
    rng = random.Random(seed)
    reasons: dict[str, str] = {}
    flagged = [t for t in traces if t.flags]
    for t in rng.sample(flagged, min(n, len(flagged))):
        reasons[t.id] = ", ".join(sorted(t.flags))
    tenth = math.ceil(len(traces) / 10)
    for reason, key in (("slow", lambda t: t.seconds), ("costly", lambda t: t.usd)):
        for t in sorted(traces, key=key, reverse=True)[:tenth]:
            if len(reasons) < n:
                reasons.setdefault(t.id, reason)
    rest = [t for t in traces if t.id not in reasons]
    for t in rng.sample(rest, max(0, min(n - len(reasons), len(rest)))):
        reasons[t.id] = "random"
    return [(t, reasons[t.id]) for t in sorted(traces, key=lambda t: t.start) if t.id in reasons]


def checked(response: httpx.Response) -> dict:
    """Langfuse explains a 400 in the body, which raise_for_status drops."""
    if response.is_error:
        sys.exit(f"Langfuse {response.status_code} on {response.request.url}: {response.text[:500]}")
    return response.json()


class Langfuse:
    def __init__(self) -> None:
        public, secret = os.environ.get("LANGFUSE_PUBLIC_KEY"), os.environ.get("LANGFUSE_SECRET_KEY")
        if not (public and secret):
            sys.exit("LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are not set.")
        host = os.environ.get("LANGFUSE_BASE_URL") or os.environ.get("LANGFUSE_HOST") or "https://cloud.langfuse.com"
        self.http = httpx.Client(base_url=host, auth=(public, secret), timeout=60)

    def get(self, path: str, **params: Any) -> dict:
        return checked(self.http.get(f"/api/public/{path}", params=params))

    def post(self, path: str, body: dict) -> dict:
        return checked(self.http.post(f"/api/public/{path}", json=body))

    def pages(self, path: str, **params: Any) -> Iterator[dict]:
        cursor = None
        while True:
            page = self.get(path, limit=100, **params, **({"cursor": cursor} if cursor else {}))
            yield from page["data"]
            if not (cursor := page.get("meta", {}).get("cursor")):
                return

    def numbered(self, path: str) -> Iterator[dict]:
        """The older list endpoints page by number, not cursor."""
        page = 1
        while rows := self.get(path, page=page, limit=100)["data"]:
            yield from rows
            page += 1

    def find(self, path: str, name: str) -> dict | None:
        return next((row for row in self.numbered(path) if row["name"] == name), None)


def seconds(start: str, end: str | None) -> float:
    if not end:
        return 0.0
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def collect(langfuse: Any, spec: dict[str, Any], since: str) -> list[Trace]:
    """The agent's production traces since `since`, each with its time, cost and the warnings worth a read."""
    within = {"environment": ENVIRONMENT, "fromStartTime": since}
    of_agent = json.dumps([{"type": "string", "column": "traceName", "operator": "=", "value": spec["trace"]}])
    traces: dict[str, Trace] = {}
    for root in langfuse.pages("v2/observations", name=spec["trace"], isRootObservation="true",
                               fields="core,basic,io", **within):
        t = traces.setdefault(root["traceId"], Trace(root["traceId"], root["startTime"]))
        t.seconds = seconds(root["startTime"], root.get("endTime"))
        if any(stop in str(root.get("output") or "") for stop in CANNED_STOPS):
            t.flags.add("canned_stop")
    usd: dict[str, float] = defaultdict(float)
    for gen in langfuse.pages("v2/observations", type="GENERATION", fields="core,usage", filter=of_agent, **within):
        usd[gen["traceId"]] += gen.get("totalCost") or 0.0
    for error in langfuse.pages("v2/observations", level="ERROR", filter=of_agent, **within):
        if error["traceId"] in traces:
            traces[error["traceId"]].flags.add("error")
    # Tools return "<tool> failed: ..." rather than raise; v2 refuses `contains` on output, so `matches`.
    failed = json.dumps(json.loads(of_agent) + [
        {"type": "string", "column": "output", "operator": "matches", "value": "failed:"}])
    for tool in langfuse.pages("v2/observations", filter=failed, **within):
        if tool["traceId"] in traces:
            traces[tool["traceId"]].flags.add("tool_failed")
    for score in langfuse.pages("v3/scores", name=spec["audit_score"], value=0, dataType="NUMERIC", environment=ENVIRONMENT,
                                fromTimestamp=since, fields="details,subject"):
        meta = score.get("metadata") or {}
        check = (json.loads(meta) if isinstance(meta, str) else meta).get("check")
        subject = score.get("subject") or {}
        trace = traces.get(subject.get("traceId") or subject.get("id"))
        if trace and check in spec["audit_checks"]:
            trace.flags.add(f"audit:{check}")
    for t in traces.values():
        t.usd = round(usd[t.id], 4)
    return list(traces.values())


def queue(langfuse: Any, agent: str, picked: list[tuple[Trace, str]], month: str) -> tuple[str, int]:
    """This month's queue for the agent, with the two notes; adds each picked trace once. Returns its id and how many."""
    configs = [langfuse.find("score-configs", c["name"]) or langfuse.post("score-configs", c) for c in CONFIGS]
    name = f"{month} Open coding - {agent.title()}"
    found = langfuse.find("annotation-queues", name) or langfuse.post("annotation-queues", {
        "name": name, "scoreConfigIds": [c["id"] for c in configs],
        "description": "Read each trace: write the first thing that went wrong, then Pass or Fail.",
    })
    have = {item["objectId"] for item in langfuse.numbered(f"annotation-queues/{found['id']}/items")}
    added = 0
    for t, _ in picked:
        if t.id not in have:
            langfuse.post(f"annotation-queues/{found['id']}/items", {"objectId": t.id, "objectType": "TRACE"})
            added += 1
    return found["id"], added


def report(traces: list[Trace], picked: list[tuple[Trace, str]], since: str) -> list[str]:
    flags = Counter(f for t in traces for f in t.flags)
    reasons = Counter("flagged" if r not in ("slow", "costly", "random") else r for _, r in picked)
    lines = [f"{len(traces)} production traces since {since[:10]}; picked {len(picked)}",
             "  picked by: " + ", ".join(f"{k} {v}" for k, v in reasons.most_common()),
             "  warnings in all traces: " + (", ".join(f"{k} {v}" for k, v in flags.most_common()) or "none")]
    lines += [f"  {t.start[:10]}  {t.id}  {t.seconds:6.1f}s  ${t.usd:.3f}  {reason}" for t, reason in picked]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", default="ask")
    parser.add_argument("--weeks", type=int, default=6)
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--yes", action="store_true", help="create the queue and add the traces")
    args = parser.parse_args(argv)
    spec = profile(args.agent)
    now = datetime.now(UTC)
    since = (now - timedelta(weeks=args.weeks)).strftime("%Y-%m-%dT%H:%M:%SZ")
    langfuse = Langfuse()
    traces = collect(langfuse, spec, since)
    picked = pick(traces, args.n, args.seed)
    print("\n".join(report(traces, picked, since)))
    if not args.yes:
        print("dry run: nothing written to Langfuse. YES=1 creates the queue and adds these traces.")
        return 0
    queue_id, added = queue(langfuse, args.agent, picked, f"{now:%Y-%m}")
    print(f"queue {queue_id}: {added} traces added")
    return 0


if __name__ == "__main__":
    sys.exit(main())
