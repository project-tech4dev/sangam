"""Pull a person's notes from this month's open-coding queue, so Claude can group them into failure types.

    make improve-notes AGENT=ask [MONTH=2026-12]   # reads only; prints progress and each note

Prints the notes and trace ids, never keys.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from improve.sample import Langfuse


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
        trace_id = subject.get("traceId") or subject.get("id")
        note = notes.setdefault(trace_id, Note(trace_id))
        # v3 puts a categorical score's label, and a text score's text, in `value`; a note may also sit in the comment.
        value = score.get("stringValue") or score.get("value")
        if score["name"] == "open_coding":
            note.text = " / ".join(filter(None, [str(value or "").strip(), (score.get("comment") or "").strip()]))
        elif score["name"] == "pass_fail":
            note.verdict = value if isinstance(value, str) else ("Pass" if value == 1 else "Fail")
            if score.get("comment") and not note.text:
                note.text = score["comment"].strip()
    return status, sorted(notes.values(), key=lambda n: (n.verdict != "Fail", n.trace_id))


def report(status: Counter, notes: list[Note]) -> list[str]:
    verdicts = Counter(n.verdict or "no verdict" for n in notes)
    lines = ["queue items: " + ", ".join(f"{k.lower()} {v}" for k, v in status.most_common()),
             f"{len(notes)} traces with notes: " + ", ".join(f"{k} {v}" for k, v in verdicts.most_common())]
    lines += [f"  {n.verdict or '-':4}  {n.trace_id}  {n.text or '(no note)'}" for n in notes]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", default="ask")
    parser.add_argument("--month", default=f"{datetime.now(UTC):%Y-%m}")
    args = parser.parse_args(argv)
    langfuse = Langfuse()
    name = f"{args.month} Open coding - {args.agent.title()}"
    found = langfuse.find("annotation-queues", name)
    if not found:
        sys.exit(f"No queue named {name!r}; make improve-sample YES=1 creates it.")
    print("\n".join(report(*gather(langfuse, found["id"]))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
