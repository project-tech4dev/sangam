"""Review last week's production traces of one agent: context signals in code, then one reviewer call per trace.

    make improve-review AGENT=ask [WEEKS=1 N=60]      # free: context signals and the cost estimate; no model call
    make improve-review AGENT=ask YES=1               # also runs the reviewer (COSTS MONEY), findings to ~/sangam-private
    make improve-review AGENT=ask LABELLED=1 YES=1    # the reviewer on the traces a person already marked, with agreement

Writes nothing to Langfuse. Stdout carries counts, categories and trace ids; quotes stay in the private file.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from app.ask.middleware import CANNED_STOPS
from app.ask.prompt import NO_WEB
from app.integrations.tracing import MEMORY_REDACTED
from improve.langfuse import Langfuse
from improve.notes import gather, newest
from improve.sample import collect, pick, profile

# Pinned like the eval judge, so a week's verdicts compare with the last one whatever the app's tiers say.
REVIEW_MODEL = "claude-sonnet-5-5"
PRICE = (2.0, 10.0)  # USD per million input, output tokens
OUTPUT_TOKENS = 1500  # a budget for the estimate, thinking included
PROMPT = Path(__file__).with_name("review_prompt.md").read_text()
FIELD = re.compile(r"\{(setup|history|question|tools|answer)\}")
CLIP = 2000
EARLIER = 6  # earlier messages of the chat shown to the reviewer
PRIVATE = Path.home() / "sangam-private" / "improve-review"
CITATION = re.compile(r"\[(?:org|funder|activity|score|news|graph):[^\]]+\]")
LONG = 100_000
AT_ONCE = 5

Category = Literal["misses_intent", "no_web_when_thin", "internal_terms", "unasked_caveats", "wrong_fact", "privacy",
                   "security", "incomplete", "stuck", "other", "none"]


SERIOUS = {"privacy", "security"}  # harm goes on until someone acts: an urgent issue the same day
NOT_USEFUL = SERIOUS | {"wrong_fact"}


class Review(BaseModel):
    hard_part: str  # named before the verdict, so the verdict is about it
    useful: bool
    first_failure: str
    category: Category
    severity: Literal["serious", "ordinary", "none"]
    quote: str


def settle(review: Review) -> Review:
    """Severity and the worst failures' verdict follow the category in code: the model flipped them between runs."""
    severity = "serious" if review.category in SERIOUS else "none" if review.category == "none" else "ordinary"
    return review.model_copy(update={"severity": severity,
                                     "useful": review.useful and review.category not in NOT_USEFUL})


@dataclass
class Turn:
    id: str
    question: str = ""
    answer: str = ""
    tools: list[tuple[str, str, str]] = field(default_factory=list)  # name, input, output (clipped)
    contexts: list[int] = field(default_factory=list)  # input tokens of each model call, cache included
    cache_read: int = 0
    # A plain dict: dataclasses.asdict rebuilds a Counter from (key, value) pairs and counts the pairs.
    web: dict[str, int] = field(default_factory=lambda: {"web_search": 0, "web_fetch": 0})
    summarized: bool = False
    earlier: list[str] = field(default_factory=list)  # "person: …" / "Ask: …", oldest first
    memory: bool = False  # saved preferences were in the prompt; traces redact their text
    web_offered: bool | None = None  # None when the trace holds no system prompt to tell
    release: str = ""  # the deployed commit, so a diagnosis can tell a failed fix from one not yet live


def text(value: Any) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)


def clip(value: str, limit: int = CLIP) -> str:
    return value if len(value) <= limit else value[:limit] + " …[clipped]"


def content(message: Any) -> str:
    body = message.get("content") if isinstance(message, dict) else message
    if isinstance(body, list):
        return "\n".join(b.get("text", "") for b in body if isinstance(b, dict) and b.get("type") == "text")
    return text(body)


def setting(t: Turn, prompt_in: Any) -> None:
    """What the first model call was given beyond this question: the chat so far, saved preferences, web or not."""
    if isinstance(prompt_in, str):  # Langfuse keeps a model call's messages as one JSON string
        try:
            prompt_in = json.loads(prompt_in)
        except ValueError:
            return
    messages = prompt_in.get("messages") if isinstance(prompt_in, dict) else prompt_in
    if not isinstance(messages, list):
        return
    roles = [(m.get("role") or m.get("type") or "") if isinstance(m, dict) else "" for m in messages]
    system = [content(m) for m, r in zip(messages, roles, strict=True) if r == "system"]
    # Traces clip the system prompt, so rule 23 often is not there to read; a past web call also shows it was offered.
    if any(NO_WEB in s for s in system):
        t.web_offered = False
    elif any("23. The web" in s for s in system) or "server_tool_use" in text(messages):
        t.web_offered = True
    t.memory = MEMORY_REDACTED in text(messages)
    asked = [i for i, r in enumerate(roles) if r in ("user", "human")]
    said = []
    for m, r in zip(messages[:asked[-1]] if asked else [], roles, strict=False):
        words = content(m).strip()
        if r in ("user", "human") and words and MEMORY_REDACTED not in words:
            said.append(f"person: {clip(words, 400)}")
        elif r in ("assistant", "ai") and words:
            said.append(f"Ask: {clip(words, 600)}")
    t.earlier = said[-EARLIER:]


def turn(trace_id: str, observations: list[dict]) -> Turn:
    """One trace as the reviewer reads it and the signals measure it, from its observations oldest first."""
    t = Turn(trace_id)
    for o in sorted(observations, key=lambda o: o.get("startTime") or ""):
        if not o.get("parentObservationId"):
            t.question, t.answer = text(o.get("input")), text(o.get("output"))
            t.release = o.get("release") or ""
        elif o.get("type") == "TOOL":
            t.tools.append((o.get("name") or "?", clip(text(o.get("input")), 300), text(o.get("output"))))
        elif o.get("type") == "GENERATION":
            usage = o.get("usageDetails") or {}
            # Langfuse splits cached tokens out of `input` into `input_cache_read` / `input_cache_creation`.
            t.contexts.append(sum(v or 0 for k, v in usage.items() if k.startswith("input")))
            t.cache_read += sum(v or 0 for k, v in usage.items() if "cache_read" in k)
            if len(t.contexts) == 1:
                setting(t, o.get("input"))
            out = text(o.get("output"))
            # Native web tools run inside the model call; their results are encrypted, only the calls show.
            for name in t.web:
                t.web[name] += out.count(f"{name}_tool_result")
                if t.web[name]:
                    t.web_offered = True
        if "ummariz" in (o.get("name") or ""):
            t.summarized = True
    return t


def signals(t: Turn) -> dict[str, Any]:
    """The context measures of one turn: no model call."""
    largest = max(t.tools, key=lambda x: len(x[2]), default=("", "", ""))
    total = sum(t.contexts)
    return {
        "calls": len(t.contexts),
        "first_context": t.contexts[0] if t.contexts else 0,
        "peak_context": max(t.contexts, default=0),
        "cache_read_share": round(t.cache_read / total, 2) if total else None,
        "largest_tool": largest[0],
        "largest_tool_chars": len(largest[2]),
        "summarized": t.summarized,
        "canned_stop": any(stop in t.answer for stop in CANNED_STOPS),
        "citations_in_answer": len(CITATION.findall(t.answer)),
        "citations_in_tools": sum(len(CITATION.findall(out)) for _, _, out in t.tools),
        "web_searches": t.web["web_search"],
        "web_fetches": t.web["web_fetch"],
    }


def prompt(t: Turn) -> str:
    calls = [f"{i}. {name}({args}) →\n{clip(out)}" for i, (name, args, out) in enumerate(t.tools, 1)]
    calls += [f"- {name} ×{n} (results encrypted in the trace)" for name, n in t.web.items() if n]
    setup = ["web search: " + {True: "available to this person", False: "NOT available (not signed in, or off)",
                               None: "unknown"}[t.web_offered],
             "saved preferences: " + ("yes, but their text is redacted in this record" if t.memory else "none")]
    fields = {"setup": "\n".join(setup), "history": "\n".join(t.earlier) or "(this is the first message)",
              "question": t.question or "(not recorded)", "tools": "\n".join(calls) or "(none)",
              "answer": t.answer or "(no answer recorded)"}
    return FIELD.sub(lambda m: fields[m.group(1)], PROMPT)


def estimate(prompts: list[str]) -> float:
    tokens_in = sum(len(p) for p in prompts) / 4
    return round((tokens_in * PRICE[0] + len(prompts) * OUTPUT_TOKENS * PRICE[1]) / 1e6, 2)


async def review_all(prompts: dict[str, str], client: Any = None) -> tuple[dict[str, Review | str], float]:
    """Each trace's review, or the error string when the call failed; and what the calls cost."""
    from anthropic import AsyncAnthropic

    client = client or AsyncAnthropic()
    gate, spent = asyncio.Semaphore(AT_ONCE), [0.0]

    async def one(body: str) -> Review | str:
        async with gate:
            try:
                response = await client.messages.parse(
                    model=REVIEW_MODEL, max_tokens=4000, output_config={"effort": "low"}, output_format=Review,
                    messages=[{"role": "user", "content": body}])
            except Exception as exc:  # noqa: BLE001 - one bad trace must not lose the week's other reviews
                return f"review failed: {type(exc).__name__}: {exc}"
            u = response.usage
            spent[0] += (u.input_tokens * PRICE[0] + u.output_tokens * PRICE[1]) / 1e6
            review = response.parsed_output
            if review is None:
                return f"no review (stop_reason {response.stop_reason})"
            return settle(review)

    results = await asyncio.gather(*(one(p) for p in prompts.values()))
    return dict(zip(prompts, results, strict=True)), round(spent[0], 2)


def context_report(rows: list[dict], useful: int | None, usd: float) -> list[str]:
    peaks = [r["signals"]["peak_context"] for r in rows]
    shares = [r["signals"]["cache_read_share"] for r in rows if r["signals"]["cache_read_share"] is not None]
    biggest = max(rows, key=lambda r: r["signals"]["largest_tool_chars"], default=None)
    lines = ["context:",
             (f"  peak input per call: median {int(statistics.median(peaks)) if peaks else 0:,}, "
              f"max {max(peaks, default=0):,}; over {LONG // 1000}k: {sum(p > LONG for p in peaks)} of {len(rows)}"),
             f"  cache reads: median {statistics.median(shares) if shares else 0:.0%} of input",
             (f"  summaries fired: {sum(r['signals']['summarized'] for r in rows)}; "
              f"canned stops: {sum(r['signals']['canned_stop'] for r in rows)}")]
    if biggest and biggest["signals"]["largest_tool_chars"]:
        s = biggest["signals"]
        lines.append(f"  largest tool result: {s['largest_tool']} {s['largest_tool_chars']:,} chars in {biggest['id']}")
    if useful:
        lines.append(f"  cost per useful answer: ${usd / useful:.3f} ({useful} useful, ${usd:.2f} in all)")
    return lines


def findings_report(rows: list[dict]) -> list[str]:
    reviewed = [r for r in rows if isinstance(r.get("review"), dict)]
    failed = [r for r in rows if isinstance(r.get("review"), str)]
    cats = Counter(r["review"]["category"] for r in reviewed if r["review"]["category"] != "none")
    head = f"reviewed {len(reviewed)}: useful {sum(r['review']['useful'] for r in reviewed)}"
    lines = [head + (f"; review failed on {len(failed)}" if failed else ""),
             "  failures by type: " + (", ".join(f"{k} {v}" for k, v in cats.most_common()) or "none")]
    for r in sorted(reviewed, key=lambda r: (r["review"]["severity"] != "serious", r["review"]["category"])):
        if r["review"]["category"] != "none":
            verdict = "useful" if r["review"]["useful"] else "NOT useful"
            lines.append(f"  {r['review']['severity']:8} {r['review']['category']:17} {verdict:10} {r['id']}")
    return lines


def agreement(rows: list[dict], verdicts: dict[str, str]) -> list[str]:
    """The reviewer against a person's Pass/Fail, as counts: precision and recall need these before any percentage."""
    pairs = [(verdicts[r["id"]], r["review"]["useful"]) for r in rows
             if isinstance(r.get("review"), dict) and verdicts.get(r["id"]) in ("Pass", "Fail")]
    fails = [useful for person, useful in pairs if person == "Fail"]
    passes = [useful for person, useful in pairs if person == "Pass"]
    flagged = [person for person, useful in pairs if not useful]
    return ["agreement with the person's verdicts:",
            f"  caught {fails.count(False)} of {len(fails)} Fails (recall)",
            f"  {flagged.count('Fail')} of {len(flagged)} of its flags were Fails (precision)",
            f"  agreed on {passes.count(True)} of {len(passes)} Passes"]


def shape(value: Any, depth: int = 0) -> Any:
    """A value's structure with its text replaced by lengths, to see a trace's format without its words."""
    if depth > 5:
        return "…"
    if isinstance(value, dict):
        return {k: (v if k in ("role", "type", "name") and isinstance(v, str) else shape(v, depth + 1))
                for k, v in list(value.items())[:12]}
    if isinstance(value, list):
        return [shape(v, depth + 1) for v in value[:4]] + ([f"… {len(value) - 4} more"] if len(value) > 4 else [])
    return f"<str {len(value)}>" if isinstance(value, str) else value


def observations(langfuse: Any, trace_id: str) -> list[dict]:
    return list(langfuse.pages("v2/observations", traceId=trace_id, fields="core,basic,io,usage"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", default="ask")
    parser.add_argument("--weeks", type=int, default=1)
    parser.add_argument("--n", type=int, default=60)
    parser.add_argument("--labelled", action="store_true", help="the traces a person marked Pass/Fail in the newest queue")
    parser.add_argument("--shape", action="store_true", help="print one trace's first model input as structure only")
    parser.add_argument("--yes", action="store_true", help="run the reviewer (costs money)")
    args = parser.parse_args(argv)
    spec, langfuse = profile(args.agent), Langfuse()
    verdicts: dict[str, str] = {}
    if args.labelled:
        found = newest(langfuse, args.agent, None)
        if not found:
            sys.exit(f"No open-coding queue for {args.agent}.")
        _, notes = gather(langfuse, found["id"])
        verdicts = {n.trace_id: n.verdict for n in notes if n.verdict in ("Pass", "Fail")}
        ids, usd = list(verdicts), 0.0
        print(f"{found['name']}: {len(ids)} traces with a Pass or Fail")
    else:
        since = (datetime.now(UTC) - timedelta(weeks=args.weeks)).strftime("%Y-%m-%dT%H:%M:%SZ")
        traces = collect(langfuse, spec, since)
        picked = [t for t, _ in pick(traces, args.n)]
        ids, usd = [t.id for t in picked], sum(t.usd for t in picked)
        print(f"{len(traces)} production traces since {since[:10]}; reviewing {len(ids)}")
    if args.shape:
        first = next((o for o in sorted(observations(langfuse, ids[-1]), key=lambda o: o.get("startTime") or "")
                      if o.get("type") == "GENERATION"), {})
        raw = first.get("input")
        parsed = raw
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = None
        markers = ["'role'", '"role"', "SystemMessage", "HumanMessage", "AIMessage", "content=", "'type'", '"type"',
                   "system", "user", "human", "assistant", MEMORY_REDACTED, "23. The web", NO_WEB[:30]]
        print(json.dumps({"name": first.get("name"), "parses_as_json": parsed is not None,
                          "input": shape(parsed if parsed is not None else raw),
                          "markers": {m: text(raw).count(m) for m in markers},
                          "first_chars_masked": re.sub(r"[A-Za-z0-9]", "x", text(raw)[:160])}, indent=1))
        return 0
    turns = [turn(i, observations(langfuse, i)) for i in ids]
    rows = [{"id": t.id, "signals": signals(t)} for t in turns]
    prompts = {t.id: prompt(t) for t in turns}
    print("\n".join(context_report(rows, None, usd)))
    offered = Counter(t.web_offered for t in turns)
    print(f"setup read: earlier messages in {sum(bool(t.earlier) for t in turns)}, saved preferences in "
          f"{sum(t.memory for t in turns)}; web offered {offered[True]}, not {offered[False]}, unknown {offered[None]}")
    cost = estimate(list(prompts.values()))
    if not args.yes:
        print(f"dry run: no model called. The reviewer would cost about ${cost} for {len(prompts)} traces; YES=1 runs it.")
        return 0
    reviews, spent = asyncio.run(review_all(prompts))
    for row in rows:
        r = reviews[row["id"]]
        row["review"] = r.model_dump() if isinstance(r, Review) else r
    # Saved before anything is printed: the reviews are paid for, and a report bug must not lose them.
    PRIVATE.mkdir(parents=True, exist_ok=True)
    out = PRIVATE / f"{datetime.now(UTC):%Y-%m-%d}{'-labelled' if args.labelled else ''}.json"
    out.write_text(json.dumps({"agent": args.agent, "model": REVIEW_MODEL, "spent": spent, "rows": rows,
                               "verdicts": verdicts, "turns": [asdict(t) for t in turns]}, ensure_ascii=False,
                              indent=1, default=str))
    useful = sum(1 for r in rows if isinstance(r["review"], dict) and r["review"]["useful"])
    print("\n".join(findings_report(rows)))
    if not args.labelled:
        print("\n".join(context_report(rows, useful, usd)[-1:]))
    if verdicts:
        print("\n".join(agreement(rows, verdicts)))
    print(f"reviewer cost ${spent}; findings with quotes in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
