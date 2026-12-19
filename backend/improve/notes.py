"""Pull a person's notes from this month's open-coding queue, so Claude can group them into failure types.

    make improve-notes AGENT=ask [MONTH=2026-12]   # reads only; prints progress and each note

Prints the notes and trace ids, never keys.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from dataclasses import dataclass
from typing import Any

from improve.langfuse import Langfuse, queue_name


@dataclass
class Note:
    trace_id: str
    verdict: str = ""
    text: str = ""


def gather(langfuse: Any, queue_id: str) -> tuple[Counter, list[Note]]:
    """Each queue item's status, and one note per trace that has an open_coding or pass_fail score from this queue."""
    status = Counter(item["status"] for item in langfuse.numbered(f"annotation-queues/{queue_id}/items"))
    notes: dict[str, Note] = {}
    for score in langfuse.pages("v3/scores", queueId=queue_id, fields="details,subject"):
        subject = score.get("subject") or {}
        if not (trace_id := subject.get("traceId") or subject.get("id")):
            continue
        note = notes.setdefault(trace_id, Note(trace_id))
        # v3 puts a categorical score's label, and a text score's text, in `value`; a note may also sit in the comment.
        value = score.get("stringValue") or score.get("value")
        if score["name"] == "open_coding":
            note.text = " / ".join(filter(None, [str(value or "").strip(), (score.get("comment") or "").strip()]))
        elif score["name"] == "pass_fail":
            note.verdict = value if isinstance(value, str) else {1: "Pass", 0: "Fail"}.get(value, "")
            if score.get("comment") and not note.text:
                note.text = score["comment"].strip()
    return status, sorted(notes.values(), key=lambda n: (n.verdict != "Fail", n.trace_id))


def newest(langfuse: Any, agent: str, month: str | None) -> dict | None:
    """That month's queue, or the agent's latest: a read begun in December may finish in January."""
    if month:
        return langfuse.find("annotation-queues", queue_name(month, agent))
    mine = [q for q in langfuse.numbered("annotation-queues") if q["name"].endswith(queue_name("", agent))]
    return max(mine, key=lambda q: q["name"], default=None)


def report(status: Counter, notes: list[Note]) -> list[str]:
    verdicts = Counter(n.verdict or "no verdict" for n in notes)
    lines = ["queue items: " + ", ".join(f"{k.lower()} {v}" for k, v in status.most_common()),
             f"{len(notes)} traces with notes: " + ", ".join(f"{k} {v}" for k, v in verdicts.most_common())]
    lines += [f"  {n.verdict or '-':4}  {n.trace_id}  {n.text or '(no note)'}" for n in notes]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", default="ask")
    parser.add_argument("--month", help="YYYY-MM; the agent's newest queue when omitted")
    args = parser.parse_args(argv)
    langfuse = Langfuse()
    found = newest(langfuse, args.agent, args.month)
    if not found:
        sys.exit(f"No open-coding queue for {args.agent}; make improve-sample YES=1 creates it.")
    print(found["name"])
    print("\n".join(report(*gather(langfuse, found["id"]))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
