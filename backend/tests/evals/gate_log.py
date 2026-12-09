"""Every answer of a gate run on one page, each case's attempts side by side with what went wrong flagged."""

from __future__ import annotations

import argparse
import json
import shutil
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path

from tests.evals.compare import Run, done, flips, noise

# Outside the repo: the pages carry the private questions and Ask's answers.
LOG = Path.home() / "sangam-private" / "ask-gate-log"
ARM = "ask-web"
LOW = 2
ASKS_FOR_FUNDERS = ("discover", "fit")


def attempts(phase: Path) -> dict[str, Run]:
    """{"base-run0": {case id: output}, ...}, merged across shards."""
    runs: dict[str, Run] = {}
    for path in sorted(phase.glob("*-shard*.json")):
        side, run, _ = path.stem.split("-")
        runs.setdefault(f"{side}-{run}", {}).update(json.loads(path.read_text()).get(ARM, {}))
    return runs


def cases(phase: Path) -> dict[str, dict]:
    return {c["id"]: c for path in phase.glob("*-shard*.jsonl")
            for c in (json.loads(line) for line in path.read_text().splitlines() if line.strip())}


def flags(case: dict, output: dict | None) -> list[str]:
    """What a person reading the answer should look at, in plain words."""
    if not done(output):
        return ["crashed: " + "; ".join(f.split("\n")[0][:120] for f in (output or {}).get("failures", ["no output"]))]
    found = []
    found += [f for f in output["failures"]]
    supported = sum(c["verdict"] == "supported" for c in output["claims"])
    if case.get("intent") in ASKS_FOR_FUNDERS and not supported:
        found.append("named no funder with evidence")
    if wrong := sum(c["verdict"] in ("unsupported", "contradicted") for c in output["claims"]):
        found.append(f"{wrong} fact{'s' if wrong > 1 else ''} not backed by its source")
    rubric = output.get("rubric") or {}
    if rubric.get("critical_failure"):
        found.append(f"judge: critical failure, {rubric.get('critical_failure_reason')}")
    low = [k.removesuffix("_score") for k, v in rubric.items() if k.endswith("_score") and v <= LOW]
    if low:
        found.append(f"judge scored low on {', '.join(low)}")
    return found


KINDS = (("crashed", "crashed"), ("critical failure", "judge: critical failure"), ("judge scored low", "judge: low score"),
         ("not backed", "unbacked facts"), ("named no funder", "no funder named"), ("the answer", "failed a check"))


def kind(flag: str) -> str:
    return next((name for text, name in KINDS if text in flag), "failed a check")


def cell(case: dict, output: dict | None) -> str:
    if not done(output):
        return '<td class="bad">crashed</td>'
    verdicts = [c["verdict"] for c in output["claims"]]
    good, wrong = verdicts.count("supported"), len(verdicts) - verdicts.count("supported")
    cls = "bad" if output["failures"] else ("warn" if flags(case, output) else "ok")
    mark = "✗" if output["failures"] else "✓"
    return f'<td class="{cls}">{mark} {good}<span class="dim">/{wrong}</span></td>'


def detail(name: str, case: dict, output: dict | None) -> str:
    if not done(output):
        return f"<div class='att'><h4>{name}</h4><p class='bad'>{escape('; '.join(flags(case, output)))}</p></div>"
    s, rubric = output["stats"], output.get("rubric") or {}
    tools = " · ".join(f"{t}×{n}" for t, n in sorted(s.get("tool_calls", {}).items())) or "none"
    scores = " ".join(f"{k.removesuffix('_score')[:5]} {v}" for k, v in rubric.items() if k.endswith("_score"))
    claims = "".join(f"<li class='{c['verdict']}'>{escape(c['funder'])}: {escape(c['claim'])} "
                     f"<span class='dim'>({c['verdict']}, {escape(c.get('source', ''))})</span></li>"
                     for c in output["claims"])
    tips = "".join(f"<li>{escape(t)}</li>" for t in rubric.get("suggested_improvements", []))
    missing = "".join(f"<li>{escape(t)}</li>" for t in rubric.get("missing_information", []))
    flagged = "".join(f"<li>{escape(f)}</li>" for f in flags(case, output))
    return f"""<div class='att'><h4>{name} <span class='dim'>{s.get('seconds', 0)} s · ${output.get('usd', 0):.3f}
 · tools: {escape(tools)} · judge: {escape(scores) or '-'}</span></h4>
{f"<ul class='flags'>{flagged}</ul>" if flagged else ""}
<details><summary>answer</summary><pre>{escape(output.get('answer', ''))}</pre></details>
<details><summary>{len(output['claims'])} facts checked</summary><ul>{claims or '<li>none</li>'}</ul></details>
<details><summary>judge's notes</summary><p>missing:</p><ul>{missing or '<li>none</li>'}</ul>
<p>would improve:</p><ul>{tips or '<li>none</li>'}</ul></details></div>"""


def phase_html(phase: str, runs: dict[str, Run], known: dict[str, dict], result: dict | None) -> str:
    names = sorted(runs)
    flipped = set(flips(list(runs.values())))
    checks = "".join(f"<li class='{'ok' if c['ok'] else 'bad'}'>{'✓' if c['ok'] else '✗'} {k}: {escape(c['detail'])}</li>"
                     for k, c in (result or {}).get("checks", {}).items())
    spread = noise(list(runs.values()))
    rows, counts = [], Counter()
    for cid in sorted({c for r in runs.values() for c in r}, key=lambda c: (known.get(c, {}).get("intent", ""), c)):
        case = known.get(cid, {"id": cid})
        outs = [runs[n].get(cid) for n in names]
        tag = (["flips"] if cid in flipped else []) + sorted({kind(f) for o in outs for f in flags(case, o)})
        counts.update(tag)
        rows.append(f"""<tr class='case' data-flagged='{int(bool(tag))}'><td><b>{escape(cid)}</b><br>
<span class='dim'>{escape(case.get('intent', ''))} · {escape(case.get('persona', 'staff'))}</span></td>
<td>{escape(case.get('question', ''))}</td>{''.join(cell(case, o) for o in outs)}
<td class='tags'>{escape(' · '.join(tag)) or '<span class="dim">clean</span>'}</td></tr>
<tr class='more'><td colspan='{len(names) + 3}'><details><summary>open the {len(names)} attempts</summary>
<p class='dim'>wants: {escape('; '.join(case.get('success_criteria', [])))}</p>
{''.join(detail(n, case, o) for n, o in zip(names, outs, strict=True))}</details></td></tr>""")
    head = "".join(f"<th>{n}</th>" for n in names)
    return f"""<section><h2>{phase} split: {escape((result or {}).get('verdict', 'no verdict').upper())}</h2>
<ul class='checks'>{checks}</ul>
<p>Cases with something to look at: {escape(' · '.join(f'{k} {n}' for k, n in counts.most_common())) or 'none'}</p>
<p class='dim'>Run-to-run spread: {escape(json.dumps(spread))} · flips: {escape(', '.join(sorted(flipped)) or 'none')}</p>
<table><thead><tr><th>case</th><th>question</th>{head}<th>look at</th></tr></thead><tbody>{''.join(rows)}</tbody>
</table><p class='dim'>Each cell: ✓ passed its checks or ✗ failed, then facts backed by a source / facts not backed.</p>
</section>"""


STYLE = """:root{--bg:#fbfaf7;--fg:#1d1d1b;--dim:#6b6b66;--line:#e3e0d8;--ok:#2f6b3a;--bad:#a33a2b;--warn:#8a6500;
--okbg:#e8f1e8;--badbg:#f8e6e3;--warnbg:#f6efd9}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#171716;--fg:#ecebe6;--dim:#9b9a94;
--line:#33322f;--ok:#7cc48a;--bad:#ee8a7a;--warn:#e0bd5c;--okbg:#1d2b1f;--badbg:#341e1a;--warnbg:#2f2814}}
body{background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif;margin:0 auto;max-width:1200px;
padding:16px}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid var(--line);padding:6px;
text-align:left;vertical-align:top}.dim{color:var(--dim)}.ok{color:var(--ok)}.bad{color:var(--bad)}
.warn{color:var(--warn)}td.ok{background:var(--okbg)}td.bad{background:var(--badbg)}td.warn{background:var(--warnbg)}
tr.more td{border-bottom:2px solid var(--line)}.tags{color:var(--warn);font-size:13px}pre{white-space:pre-wrap;
background:var(--okbg);padding:8px}.att{border-left:3px solid var(--line);margin:8px 0;padding-left:10px}
li.unsupported,li.contradicted{color:var(--bad)}ul.flags{color:var(--warn)}h4{margin:6px 0}
.wrap{overflow-x:auto}label{display:block;margin:8px 0}
body.only tr.case[data-flagged='0'],body.only tr.case[data-flagged='0']+tr.more{display:none}"""


def page(meta: dict, sections: list[str]) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Ask gate run</title><style>{STYLE}</style></head>
<body><p><a href="../index.html">← all gate runs</a></p><h1>Ask gate run, {escape(meta['when'])}</h1>
<p>base <b>{escape(meta['base'])}</b> vs branch <b>{escape(meta['branch'])}</b>
{'(A/A: the same code on both sides)' if meta['base'] == meta['branch'] else ''} · targets:
{escape(', '.join(meta.get('targets', [])) or 'none')} · {meta.get('level', 'l3').upper()}{' · base reused' if meta.get('base_reused') else ''} · Ask ${meta['ask_usd']:.2f} + checker ${meta.get('check_usd', 0):.2f} + judge ${meta['judge_usd']:.2f}</p>
<label><input type="checkbox" onchange="document.body.classList.toggle('only',this.checked)"> only cases with
something to look at</label><div class="wrap">{''.join(sections)}</div></body></html>"""


def index(log: Path) -> str:
    rows = []
    for meta_path in sorted(log.glob("*/meta.json"), reverse=True):
        m = json.loads(meta_path.read_text())
        rows.append(f"<tr><td><a href='{meta_path.parent.name}/index.html'>{escape(m['when'])}</a></td>"
                    f"<td>{escape(m['base'])}</td><td>{escape(m['branch'])}</td>"
                    f"<td>{escape(', '.join(m.get('targets', [])) or '-')}</td>"
                    f"<td>{escape(' / '.join(f'{p} {v}' for p, v in m['verdicts'].items()))}</td>"
                    f"<td>{m.get('level', 'l3').upper()} ${m['ask_usd'] + m.get('check_usd', 0) + m['judge_usd']:.2f}</td><td>{escape(m.get('note', ''))}</td></tr>")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Ask gate log</title><style>{STYLE}</style></head>
<body><h1>Ask gate log</h1><p class='dim'>Every make improve-ask-gate run, newest first.</p><div class="wrap"><table>
<thead><tr><th>when</th><th>base</th><th>branch</th><th>targets</th><th>verdict</th><th>spent</th><th>note</th></tr>
</thead><tbody>{''.join(rows)}</tbody></table></div></body></html>"""


def write(work: Path, base: str, branch: str, targets: list[str], note: str = "", log: Path = LOG,
          level: str = "l3", reused: bool = False) -> Path:
    """Copies the run's outputs into the log and writes its page and the log's index; returns the page."""
    phases = [p for p in ("l1", "l2", "dev", "held_out") if (work / p).is_dir()]
    when = datetime.fromtimestamp((work / phases[0]).stat().st_mtime).astimezone().strftime("%Y-%m-%d %H:%M") if phases else "?"
    dest = log / f"{when.replace(' ', '-').replace(':', '')}-{base}-{branch}"
    sections, verdicts, ask_usd, judge_usd, check_usd = [], {}, 0.0, 0.0, 0.0
    for phase in phases:
        shutil.copytree(work / phase, dest / phase, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.log"))
        result_path = work / f"{phase}-verdict.json"
        result = json.loads(result_path.read_text()) if result_path.exists() else None
        verdicts[phase] = (result or {}).get("verdict", "none")
        runs = attempts(work / phase)
        ask_usd += sum(o.get("usd", 0) for r in runs.values() for o in r.values())
        judge_usd += sum(o.get("judge_usd", 0) for r in runs.values() for o in r.values())
        check_usd += sum(o.get("check_usd", 0) for r in runs.values() for o in r.values())
        sections.append(phase_html(phase, runs, cases(work / phase), result))
    meta = {"when": when, "base": base, "branch": branch, "targets": targets, "verdicts": verdicts,
            "ask_usd": round(ask_usd, 2), "judge_usd": round(judge_usd, 2), "check_usd": round(check_usd, 2),
            "level": level, "base_reused": reused, "note": note}
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "meta.json").write_text(json.dumps(meta, indent=2))
    (dest / "index.html").write_text(page(meta, sections))
    (log / "index.html").write_text(index(log))
    return dest / "index.html"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Rebuild a past gate run's page from its work directory.")
    parser.add_argument("work", type=Path)
    parser.add_argument("--base", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--targets", default="")
    parser.add_argument("--note", default="")
    args = parser.parse_args(argv)
    print(write(args.work, args.base, args.branch, [t for t in args.targets.split(",") if t], args.note))


if __name__ == "__main__":
    main()
