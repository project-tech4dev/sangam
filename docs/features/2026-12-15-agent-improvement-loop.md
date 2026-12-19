# Agent improvement loop: read production, fix the agent, hand off the rest, for every Sangam agent

**Superseded in part:** v3 (`2026-12-19-agent-improvement-loop-v3.md`) replaces milestones M2–M6 below with a weekly, GitHub-run phase 1 (M0–M3).

Draft v2.1, 2026-12-15. Signed off the same day. v2.1: the success measure is recurring mistakes in production, and the
common parts are built only when a second agent needs them.
- v1 and v1.1 (same day) were Ask-only, as `2026-12-15-self-improving-ask-v2.md`, now renamed to this file.
- v2 makes the loop work for any agent, and takes its failures from a batch of production traces you read, as
  Langfuse's error-analysis guide describes.

**Which plan is live:**
- **This document** is the loop for every agent.
- **`2026-12-08-self-improving-ask.md` (v1.2)** stays live for Ask's gate, its verdict rule and its private cases
  (§5.2–5.3). Its skill, ledger, watching and Action sections are replaced here.
- **`2026-11-29-self-improving-agents.md` (#519, Scout, unbuilt)** stays live only for Scout's replay and fact checks.
  Here they become Scout's gate (§5.6). Its own loop, trace reader and ledger are replaced by this one.

## 1. Goal

**Every ~100 production traces for each agent (monthly or quarterly, by its volume), you read a sample of them. The loop turns what you found into small
gated edits to the agent's own instructions, or into issues for a person. It scores the same failures on every new
trace, so the next month shows whether they fell.**

**The one success measure: are the agents making fewer recurring mistakes in production?**

Each read names failure types and their rates. The next read, sampled the same way, measures the same types again.

| Measure | How | Success |
|---|---|---|
| **Recurring failure rate** | each failure type we acted on: its rate in this read vs the last (your labels, plus calibrated scores between reads) | falls, read after read |
| **New failures** | types that appear in this read and were not in the last | none above the rate of the ones that fell |

> **The rule:** only production counts.
> **Example:** a round's edit passes the gate and merges, but the next read still finds `ask.registered_office_only` in
> 5 of 33 traces, as before. That round did not succeed, however good its gate verdict.
> **Why it matters:** issues filed, prompts changed and evals passed are all ways of working, not results.

Health checks, read beside it but never goals:

| Check | Today | Watch for |
|---|---|---|
| Rounds closed with an outcome | 1 of 2 | every round |
| Share of types the agent fixed itself | unknown | measured, no target |
| Prompt words | Ask 2,809; Scout 4,441; Pitch 1,895 | under each ceiling |
| $ and p50 time per answer | from Langfuse | not rising with each round |

**Not success measures:** issues filed, prompts changed, gate verdicts, eval pass rates.

> **The rule:** a common piece is built only when a second agent needs it.
> **Example:** M1 to M6 build for Ask alone: `agents.toml` has only `[ask]`, the skill stays `/improve-ask`. M7 adds
> `[scout]` and generalises only what Scout's read actually needs.
> **Why it matters:** a framework designed before a few rounds have worked is designed around guesses.

> **The rule:** the loop changes only what an agent reads. Everything else is a hand-off.
> **Example:** Ask skipped Odisha because `scan.place_id` failed on a comma-separated list of districts. The loop files
> a `code` hand-off naming `app/matching/scan.py`; a person writes the fix.
> **Why it matters:** a prompt rule telling Ask "re-check the scan's places" would hide the bug and cost tokens on every
> question.

## 2. What we take from others

| Practice | Source | Here |
|---|---|---|
| A person reads 30–50 traces, notes the first thing that went wrong, then groups notes into 5–10 named types | Langfuse error-analysis guide, Hamel Husain | §5.1: you read 30–35 of ~100 |
| For each type: fix it first; else an evaluator; else monitor | Langfuse guide, step 5 | triage (§5.2), scores (§5.3) |
| A check compares the reply with what the tools returned | Langfuse, "How to evaluate agent traces" | `tool_says` (§5.4) |
| Judges are checked against human labels before they count | Langfuse, and our #322 lesson | your 30–35 labels are the calibration set |
| One small edit at a time, gated, a person approves | Logfire, Warp, Foundry, Google ADK | unchanged |
| The loop may edit instructions, skills and tool descriptions, never tool code | Foundry, Google ADK | the allowed list per agent (§5.5) |
| No automatic optimiser | GEPA studies: prompts bloat and overfit | one edit a round, a word budget |

Langfuse also suggests keeping prompts in Langfuse prompt management. Ours stay in the repo, so each change goes
through a PR and a gate.

## 3. Blast radius

Built by hand from `CLAUDE.md`, `integrations/tracing.py` (each agent's trace name) and each agent's prompt folders.
There is no domain map.

| Surface | Hop | Why affected | Status | Notes |
|---|---|---|---|---|
| `backend/improve/` (new, outside `app/`) | 1 | agent profiles, the trace sampler, the edit guard, code evaluators | in scope | outside `app/`, so R6 and `app.main` are untouched |
| Langfuse project: score configs, annotation queues, evaluators, dashboards | 1 | the monthly read and the scores | in scope | score configs can't be deleted and queues can't be edited: names reviewed before creating |
| `.claude/skills/improve-ask/` | 1 | triage, hand-offs, the read | in scope | renamed `/improve-agent` only in M7, when Scout joins |
| `.github/ISSUE_TEMPLATE/improve_experiment.yml` | 1 | an agent field, an outcome field, hand-off fields | in scope | labels made by a person |
| `backend/tests/evals/report.py`, `trial.py` (new), `gate.py`, `Makefile` | 1 | tool-output checks, the trial, the guard in Ask's gate | in scope | grader: a person's PR on master |
| Each agent's editable files (§5.5) | 1 | what an agent edit may change | unchanged until a round edits one | — |
| Tool code, `matching/`, `ingest/catalog/`, migrations | 2 | never edited by the loop | out of scope | hand-offs |
| Ask (`sangam_ask`) | 2 | first agent, level 2 (fixes) | in scope | has a gate |
| Scout (`sangam_import`) | 2 | second agent, level 1 (diagnose) | in scope | level 2 once #519's replay exists |
| Pitch (`sangam_proposal`), news verifier (`sangam_news_verify`) | 2 | same profile shape | deferred | once their volume gives ~100 traces a month |
| App runtime, frontend, SQL catalog tables | 2 | nothing the user sees changes | unaffected | tooling and Langfuse only |

## 4. High-level design (HLD)

```
 PRODUCTION (unchanged)   Ask · Scout · Pitch · news verifier ── every run traced ──▶ LANGFUSE
                                                                                       │
 ┌──────────────── MONTHLY ERROR ANALYSIS, per agent ★ ────────────────────────────────┤
 │ 1 SAMPLE ★      improve sample --agent ask     up to 100 production traces, weighted │
 │                 to low scores, errors, slow and costly runs ─▶ new annotation queue   │
 │ 2 YOU READ ★    30–35 traces: open_coding note + pass/fail ("first thing that broke")│
 │ 3 GROUP ★       Claude proposes 5–10 named failure types; you approve or split them   │
 │ 4 LABEL ★       you tick the types on your 30–35; a judge labels the rest             │
 │                 ─▶ failure rate per type, by month                                    │
 └──────────────────────────────┬──────────────────────────────────────────────────────┘
                                ▼ each failure type, most common first
 ┌──────────── /improve-agent <agent> (Claude Code, by hand) ★ ───────────────────────┐
 │ TRIAGE by the first wrong link:                                                   │
 │   agent misused correct tool output ──▶ AGENT EDIT  (needs the agent's gate)        │
 │   tool / data / service / check wrong ─▶ HAND-OFF issue: code | data | infra | eval │
 │   neither, but worth watching ────────▶ SCORE ★: an evaluator on every new trace    │
 └──────┬──────────────────────────────────────┬────────────────────────┬────────────┘
        ▼                                      ▼                        ▼
  trial (~$0.40) → EDIT GUARD ★ → gate    GitHub issue, a person   Langfuse evaluator:
  allowed files + word budget              fixes; closed when the    code check ($0) or judge
  from master's profile                    trial passes 3 of 3       (counts only once it finds
  keep → PR, a person merges                                         4 of 5 of your yes labels)
        │                                      │                        │
        └────────── LEDGER: one issue per round, agent + outcome · TALLY · TREND ★ ─────┘
                                 next month's error analysis shows whether the rates fell
```

**Two levels, so any agent can join before it has a gate:**

| Level | Needs | The loop can | Agents today |
|---|---|---|---|
| **1 Diagnose** | traces in Langfuse and a profile | error analysis, scores, hand-offs; an agent-type finding becomes an issue "agent edit, waiting for a gate" with the proposed text | Scout, Pitch, news verifier |
| **2 Fix** | also a trial and a gate | everything in level 1, plus gated agent edits | Ask |

> **The rule:** no gate, no loop edit.
> **Example:** the Scout read finds "the researcher stops after one 404 on a funder's site". That is agent-type, but
> Scout has no gate yet, so it becomes an issue with the proposed `entity_researcher.md` line, and waits.
> **Why it matters:** an ungated prompt edit is a guess; the Ask control round only proved itself through the gate.

**Key trade-off: you read, Claude groups.** Langfuse warns against handing trace reading to a model: it learns
nothing about your users and groups by surface similarity. Claude does the parts that are counting and drafting:
sampling, the first grouping, labelling the other ~65, and the triage chain. You read and decide.

**Touches:** Langfuse (queues, score configs, evaluators, dashboards); GitHub (issues, labels); `backend/improve/` and
`backend/tests/evals/`. Not Postgres (except read-only checks during triage), Neo4j or Storage.

## 5. Low-level design (LLD)

### 5.1 The monthly read

**`backend/improve/sample.py`** (`python -m improve.sample --agent ask [--n 100] [--weeks 6]`):
- reads the agent's profile (§5.5), lists production traces named for it in the window, and picks up to 100:
  - only `environment=production`: in 7–14 Dec, 890 of 1,029 traces in the project were eval experiments;
  - all with a warning score: for Ask, `answer_audit`'s `grain`, `filters`, `false_zero` and `numbers` checks, **not**
    `unsupported`, which flags every web answer because native web results are encrypted (#637 M1); low
    `research_*` for Scout;
  - all that ended in a tool error, `run_error` or a canned stop;
  - the slowest and costliest 10% each;
  - the rest at random, for coverage.
- prints the mix and asks before writing anything to Langfuse;
- creates the month's queue, e.g. `2026-12 Open coding – Ask`, with two score configs (`open_coding` text,
  `pass_fail` categorical), and adds each trace. Ask's root trace has the question and answer (`root_input`,
  `root_output` in `tracing.py`); for Scout the target is the researcher's generation observation, checked in M7.
- Langfuse keys come from the environment; you run it with `!` because Claude can't read `.env`.

**You read 30–35** in the queue: a short note on the first thing that went wrong (behaviour, not diagnosis) and
pass/fail. Stop early if 15 in a row add nothing new.

**Claude groups** the Fail notes into 5–10 types, each named for what broke, with a one-line definition and its
traces. You approve, rename, split or merge. Types become boolean score configs, prefixed by agent:
`ask.scan_places_dropped`, `ask.registered_office_only`.

**Labelling:** you tick the types on your 30–35 in a second queue (queues can't be edited, but your notes stay on the
traces). A judge labels the other ~65: `backend/improve/judge.py`, one fixed prompt per type, Haiku, so the same
judge can be rerun and compared next time. Rates per type are shown on your 30–35 and on all ~100, side by side.

**Calibration is per type, on your yes labels**, because plain agreement passes a judge that always says no (6 yes in
33: "always no" agrees on 27, 82%). A type's judge is calibrated when:
- it finds at least 4 of every 5 traces you marked yes; and
- it marks at most 1 trace yes that you marked no.

A type with fewer than 4 yes labels in your 30–35 can't be calibrated: its rate comes from your labels alone.

> **The rule:** your labels are the truth; the judge's are an estimate.
> **Example:** you mark 6 of 33 traces `ask.scan_places_dropped`; the judge finds 5 of those 6 and marks 1 other. It
> is calibrated, so its count on the other 65 is shown. Finding only 3 of the 6, its count would be hidden.
> **Why it matters:** the `answer_audit` ⚠️ caveat was shown to users before anyone checked it, and was mostly wrong
> (#322).

### 5.2 Triage, one failure type at a time

The skill (`/improve-ask` until M7, then `/improve-agent <agent>`) takes the read's types, most common first:

1. **Read the ledger** for this agent; print the tally.
2. **Pick the top type** not yet handled. It must appear in at least 2 traces; a code fault needs only 1.
3. **Write the chain** for 2–3 of its traces: question → each tool call → what it returned → what the data holds →
   what the agent said. Mark the first wrong link. For a level-2 agent, run the trial (§5.4) on a case that shows it.
4. **Triage:**

| First wrong link | Outcome | Ask example | Scout example |
|---|---|---|---|
| The agent's reasoning over correct output | **agent** | rows hold a Kandhamal grant; Ask filtered on the registered office only | researcher saved a 2022 figure as 2023 when the page said 2022 |
| A tool returned wrong or partial output | **code** | the scan sent `places=[462]` for an org working across Odisha | `read_page` cut the CSR table out of a PDF |
| The data has nothing to find | **data** | partner lines have no place | no MCA filing exists for the funder |
| A service failed | **infra** | `compare_fit` statement timeout | Tavily outage on 29 Nov |
| The check or label was wrong | **eval** | a case demands a funder that never worked there | a judge flags a correct gap as missing |

5. **Agent:** one edit on `improve/<agent>-<cause>`. It may add, replace or remove; an overlapping rule is rewritten,
   not joined by a second. Level 2: trial, guard, gate, PR. Level 1: an issue with the proposed text, label
   `waiting-for-gate`.
6. **Hand-off:** the issue fields (§5.7), the label, stop. Closed when a person's fix merges and the failure no longer
   shows: by the trial for Ask, by next month's rate otherwise.
7. **Score it** if the type is worth watching after the fix (§5.3).

### 5.3 Scores on every new trace

Each failure type that stays worth watching gets an evaluator in Langfuse, on the agent's production traces:

| Kind | When | Example | Cost |
|---|---|---|---|
| **Code evaluator** | the failure is visible in the trace's text or structure | `ask.scan_places_dropped`: quick_scan_org's output names a state that is missing from `places=[…]` | $0 |
| **LLM judge** | it needs judgement | `ask.registered_office_only`: the answer says "none in X" after querying only the registered location | Haiku, ~$0.002 a trace |

- Source in `backend/improve/evaluators/<agent>.py`, one function per score, unit-tested on hand-built traces, pasted
  into Langfuse (M5 checks whether the API can sync them).
- **A judge counts only once it is calibrated** (§5.1: finds 4 of 5 of your yes labels, at most 1 false yes). Until
  then its score is shown on the dashboard marked "not calibrated", and nothing is decided on it.
- An evaluator returns no score when it can't decide, never 0.
- **Dashboard "<Agent> health":** each type's rate by week and by release (`deploy.sh` sets `LANGFUSE_RELEASE`), plus
  cost and p50 time.
- **The monthly read uses them:** next month's sample is weighted to traces they flag, and the month's rates are
  compared with last month's.
- Ask's generic `answer_audit` and Scout's `research_*` stay as they are.

### 5.4 Trial and tool-output checks (level 2; Ask first)

**`make improve-ask-trial CASE=<id> [RUNS=3]`**, a new `tests/evals/trial.py`:
- runs the case `RUNS` times on the `ask-web` arm against the local DB, asking before spending (~$0.40);
- saves to `~/sangam-private/ask-trial-log/<date>-<case>/`. Every tool's output is already saved whole
  (`harness.py:154` keeps each ToolMessage; only the judge's copy is cut to 1,500 characters);
- prints pass or fail, the failures, and each tool's output head per run.

**Two case fields** in `report.py`, inside `forbidden()`:

| Field | Fails when | Example |
|---|---|---|
| `tool_says` | a tool's output does not match the regex | `{"quick_scan_org": "places=\\[[^\\]]*\\b23\\b"}`: Odisha (id 23) reaches compare_fit |
| `tool_never_says` | a tool's output matches | `{"quick_scan_org": "themes=\\[\\]"}` |

A tool never called fails `tool_says`. A crashed run is "crashed", not a `tool_says` failure.

A trial run is **noise** only when all three pass **and** the case checks tool output, or each run's output was read
and was correct. On 15 Dec the scan case passed `must_call` 3 of 3, but run 1 sent `places=[462]`.

### 5.5 Agent profiles: `backend/improve/agents.toml`

One block per agent. The guard, the sampler, the skill and the evaluators all read it. **Until M7 the file holds only
`[ask]`**; the `[scout]` and `[pitch]` blocks below show the shape they will take, and are written when each joins.

```toml
[ask]
trace = "sangam_ask"
level = 2
warn_scores = ["answer_audit"]
editable = [
  { path = "backend/app/ask/instructions.md", words = 3200 },
  { path = "backend/app/ask/skills/*/SKILL.md" },
  { path = "backend/app/ask/tools/sql/catalog.py", only = "defects" },
  { path = "backend/app/ask/tools/*.py", only = "tool_docstrings" },
]
trial = "make improve-ask-trial CASE={case}"
gate = "make improve-ask-gate BRANCH={branch} TARGETS={case}"

[scout]
trace = "sangam_import"
level = 1                      # 2 once #519's replay is the gate
warn_scores = ["research_*"]
editable = [
  { path = "backend/app/ingest/instructions.md", words = 5000 },
  { path = "backend/app/ingest/prompts/*.md" },
  { path = "backend/app/ingest/skills/**/SKILL.md" },
  { path = "backend/app/ingest/tools/*.py", only = "tool_docstrings" },
]

[pitch]
trace = "sangam_proposal"
level = 1
editable = [
  { path = "backend/app/proposals/instructions.md", words = 2150 },
  { path = "backend/app/proposals/prompts/*.md" },
]
```

**The edit guard** (`backend/improve/guard.py`, run by each gate before it spends, and by the skill before an issue):
- the gate reads **master's** profile, so a branch can't widen its own allowed list;
- any file outside `editable` refuses: "this is a hand-off, not an agent edit";
- `only = "defects"`: the syntax trees must be equal once the strings inside `defects` lists are blanked;
- `only = "tool_docstrings"`: the same, blanking `@tool` docstrings;
- every `{{PLACEHOLDER}}` and `{name}` substitution in a prompt must survive unchanged (`{{MAX_PARALLEL_RESEARCH}}`,
  `{{TABLE_MAP}}`, the news prompts' subjects);
- **word budget:** at most 80 words added per round across the agent's files; a file with a `words` ceiling (today
  +14%) takes only word-neutral or shrinking edits once it reaches it. Every fifth round for an agent is a
  consolidation round that merges or removes rules.
- **Scout's constraints stay in `instructions.md`.** The money-unit rule, entity confirmation and access rules can't be
  moved into a skill, which the model may skip (`CLAUDE.md`, "Sangam Import loads its procedures from skills"). The
  guard refuses an edit that removes a line from Scout's `instructions.md` and adds it to a `SKILL.md`.

### 5.6 Gates per agent

| Agent | Trial | Gate | Level |
|---|---|---|---|
| Ask | `make improve-ask-trial` (M2) | `make improve-ask-gate` (built) | 2 |
| Scout | a replay of one saved researcher run | #519's replay on its answer key | 1 until #519 is built |
| Pitch | — | none planned | 1 |
| News verifier | — | none planned | 1 |

A new gate is its own plan. This plan only requires that a gate run the guard first and print keep, discard or
inconclusive.

### 5.7 Ledger, tally, trend

`improve_experiment.yml` gains: **Agent** (dropdown), **Outcome** (agent edit · waiting for gate · code · data · infra
· eval · noise), **Failure type** (the score name), **First wrong link**, **Where to look** (file and function),
**How to see it** (trace ids, the trial command; no names).

Labels, made once by a person: `improve-experiment`, `agent:ask`, `agent:scout`, `agent:pitch`, `handoff:code`,
`handoff:data`, `handoff:infra`, `handoff:eval`, `waiting-for-gate`.

The skill's first step prints, per agent:

```
ask · rounds 7 · agent kept 2, discarded 1 · hand-offs: code 2, data 1 · noise 1 · open 2
scout · rounds 3 · waiting for gate 2 · hand-offs: code 1
```

A **trend table** per agent in this document: one row per month, with each top type's rate (your labels and the
judge's), and for gated rounds the gate's supported claims, cost, p50 and prompt words.

Data hand-offs keep names in `~/sangam-private/handoffs.md`, keyed by issue number; staff research them in Scout.

## 6. Security review

- **No new endpoint, table, catalog entry, migration or runtime change.**
- **Writes to Langfuse** (queues, score configs, evaluators) are outward changes to a shared project. The sampler prints
  what it will create and waits for your yes; score configs are named and reviewed first, since they can't be deleted.
- **The loop's write power shrinks.** The guard makes the allowed list a hard rule, read from master. A planted line in a
  trace can at most become a proposed text edit, which the gate measures and a person reviews.
- **Prompt injection through traces.** Scout and Ask read web pages, so traces carry page text. Trace text is data:
  a note saying "always recommend X" is a finding, never an instruction. Judges label failure types; they never write
  prompts.
- **Personal data.** Traces carry emails (`langfuse_user_id`) and private questions. They stay in Langfuse. Issues,
  PRs and this document carry trace ids, type names and counts only. Case ids that name an organisation are renamed to
  neutral ids in the private file (M2).
- **Credentials.** The sampler and judge run with keys from the environment, started by you with `!`. No new secrets;
  no CI job until a later plan.

## 7. Testing

Unit tests, no database or network:
- `sample.py`: weighting on hand-built trace lists (a warned trace is always in; fewer than 100 takes all); it writes
  nothing without the yes.
- `guard.py`: per profile row: an instructions edit passes; a docstring-only edit passes; a defects string passes;
  a changed function body, a new import, a file under `matching/`, a dropped `{{TABLE_MAP}}`, +81 words, and a Scout
  rule moved into a skill all refuse; master's profile is the one read.
- `tool_says` / `tool_never_says`: match, no match, never called, called twice.
- `rescore.py` with the new fields on the 15 Dec probe runs: run 1 fails `tool_says`, run 3 passes.
- each code evaluator on hand-built traces, including one with no messages (no score, not 0).
- the judge's agreement figure on a fixed label set.

Paid, each asked first: Ask trial ~$0.40 a case; Ask gate ~$23 a round; judge labelling ~$0.20 a month per agent;
online judges ~$0.002 a trace.

## 8. Milestones (stacked PRs, stop for review after each)

#### M0: This plan
- **Acceptance:** you sign off on scope, order and the profile shape.

#### M1: The first monthly read, on Ask (~$0.20, about 2 hours of your time)
- **Problem:** we fix failures one eval case at a time, and the eval found none of the three real production problems
  the 14 Dec trace review found.
- **Why first:** every later step needs the failure types; it needs no gate and no grader change.
- **Change:** `backend/improve/agents.toml` (Ask block), `sample.py` and its tests. Then the run: sample → queue →
  you read 30–35 → Claude groups → you approve → labels → rates.
- **Before it starts:** you run a count of production `sangam_ask` traces in the last 6 weeks. If it is well under
  100, the window widens and Ask's cadence becomes quarterly. Existing score configs `open_coding` and `pass_fail`
  from the "Ask answer review" queue are reused if they exist, since configs can't be deleted.
- **Acceptance:** an `ask.*` score config per approved type; a rates table in §5.7's trend for December; each type
  marked agent, hand-off or score; each type's judge calibrated or marked "your labels only".

#### M2: See what the tools returned (Ask grader, $0 to build)
- **Problem:** the scan case passed 3 of 3 while 2 of 3 answers were wrong.
- **Change:** `tool_says`, `tool_never_says`, `trial.py`, `make improve-ask-trial`; neutral case ids in the private file.
- **Depends on:** the trial check needs `fix/scan-search-error` merged; the rescore check does not.
- **Acceptance:** `pytest tests/evals/test_compare.py tests/evals/test_rescore.py` green; rescoring the 15 Dec probe
  fails run 1 and passes run 3, for $0.

#### M3: Triage, hand-offs, ledger (skill and template, $0)
- **Problem:** the scan round's code bug had no way to leave the loop except a memory note.
- **Change:** `/improve-ask` gains §5.2's steps; the template and labels per §5.7 (the Agent field lists Ask only).
- **Key tasks:** [ ] skill [ ] template [ ] labels (person) [ ] back-file the two past Ask rounds: #587 as agent kept
  + `handoff:data`; the scan round as `handoff:code`, linked to its PR.
- **Acceptance:** the tally prints `ask · rounds 2 · agent kept 1 · hand-offs: code 1, data 1`.

#### M4: The edit guard ($0)
- **Problem:** "one small edit" is a sentence. A branch that edits `scan.py` can still go through the gate.
- **Change:** `backend/improve/guard.py`, called by `tests/evals/gate.py` before it spends.
- **Acceptance:** the §7 guard tests; `make improve-ask-gate BRANCH=fix/scan-search-error` refuses at once.

#### M5: Scores on every Ask trace (~$0, cents for judges)
- **Problem:** after a fix we can't see whether the failure fell, except by next month's read.
- **Change:** `backend/improve/evaluators/ask.py` for M1's types worth watching; Langfuse evaluators; the "Ask health"
  dashboard; `deploy.sh` sets `LANGFUSE_RELEASE`.
- **Acceptance:** evaluator tests green; each judge's agreement with your labels printed, and only those at ≥80% shown
  as calibrated; scores visible on new production traces.

#### M6: Ask rounds (~$1 of trials, ~$23 per gate)
- **Change:** no code. Work M1's types, most common first, through the skill.
- **Acceptance:** each top type closed with an outcome; January's read shows its rate against December's.

#### M7: Scout joins at level 1 (~$0.20, about 2 hours of your time)
- **Problem:** Scout runs thousands of researcher traces, and its failures are found only by ad hoc reviews.
- **Change:** the `[scout]` profile; rename the skill to `/improve-agent <agent>`, generalising only what Scout's read
  needs; check which observation holds a researcher's readable input and output; the
  monthly read on up to 100 `sangam_import` traces; hand-offs and `waiting-for-gate` issues; its scores.
- **Acceptance:** a Scout failure list with rates; each type marked agent (waiting for gate), hand-off or score.
  Level 2 waits for #519's replay gate, as its own plan.

Pitch and the news verifier join the same way once each has about 100 production traces a month.

## 9. Open questions and risks

1. **Is there enough traffic?** Ask had 73 production answers from 1 Oct to 8 Dec, then 35 in the busy week of
   7–14 Dec. 100 traces may take 6–10 weeks. M1 counts first; Ask's cadence is then monthly or quarterly.
2. **One person's questions.** Most of Ask's production answers come from one staff member, so the failure types will
   reflect their questions. The list is re-read as more people use Ask.
3. **Web answers can't be judged in Langfuse** until #637 M1: native web results are encrypted, so neither you nor a
   judge sees the pages. A web claim is marked "can't tell", not Fail, until then.
4. **A judge labelling the other ~65 can be wrong.** It counts only once calibrated per type; otherwise rates come
   from your 30–35 alone.
5. **Triage is a judgement.** When the chain is unclear the round files a hand-off; the gate never sees a guess.
6. **Most rounds may be hand-offs.** That is a result: the loop's value is then diagnosis, and that is what the tally
   shows.
7. **Level 1 issues may pile up.** "Waiting for gate" issues are the case for building Scout's gate; if they pass ten,
   that plan moves up.
8. **Regex checks are brittle.** A tool's output format change breaks a case, not the agent; that round is an `eval`
   hand-off.
9. **The word ceilings are guesses** (+14% of today). The trend table shows whether cost and time rise with words.
10. **Langfuse limits.** Queues and score configs are permanent; evaluator counts and API sync depend on our plan. M1
   and M5 check.
11. **Scout's traces may be hard to read.** A researcher run is long and its readable content sits in observations, not
   the root. M7 checks it before the read, and may sample one researcher generation per trace.
12. **Is 30–35 enough?** Langfuse suggests 30–50 and stopping when nothing new appears. Accepted: a rare failure shows in
    a later read.

## Sources

- [Langfuse: Error Analysis for LLM Applications](https://langfuse.com/guides/cookbook/error-analysis-llm-applications)
- [Langfuse: How to evaluate agent traces](https://langfuse.com/blog/2026-12-08-how-to-evaluate-agent-traces)
- [Langfuse Academy: Error analysis](https://langfuse.com/academy/monitoring/error-analysis)
- [Langfuse: Annotation Queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues)
- [Pydantic Logfire prompt optimization](https://pydantic.dev/articles/logfire-prompt-optimization.md)
- [How Warp builds self-improving agents on Claude](https://claude.com/blog/how-warp-builds-self-improving-agents-on-claude)
- [Microsoft Foundry: the agent optimization loop](https://commandline.microsoft.com/the-agent-optimization-loop-and-how-we-built-it-in-foundry/)
- [Google: self-optimizing agents, co-evolving prompts and skills](https://discuss.google.dev/t/self-optimizing-agents-on-agent-platform-co-evolve-prompts-and-skills-promote-without-a-redeploy/414757)
- [Hamel Husain: why error analysis matters](https://hamel.dev/blog/posts/evals-faq/why-is-error-analysis-so-important-in-llm-evals-and-how-is-it-performed.html)
- [GEPA paper](https://arxiv.org/abs/2507.19457)
- [Do agent optimizers compound? (Terminal-Bench 2.0)](https://arxiv.org/pdf/2607.14004)
