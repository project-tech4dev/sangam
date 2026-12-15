# Self-improving Ask v2: the loop fixes the agent, and hands everything else to a person

Draft v1.1, 2026-12-15. v1.1 adds patterns before edits, a word budget, closing a hand-off with a trial, and a trend
table, from a review the same day. Revises `docs/features/2026-12-08-self-improving-ask.md` (v1.2).

**Which plan is live:**
- **v1.2 stays live for:** the Langfuse watching, the eval changes and the verdict rule (§5.1–5.3).
- **This document replaces:** the skill's steps (v1.2 §5.4), the ledger (§5.5), the Action's output (§5.6) and the
  milestones after M2 (§8).
- `2026-11-29-self-improving-agents.md` (#519) stays the plan for Scout.

## 1. Goal

**Each round of the loop ends in one of two ways: a small edit to Ask's own instructions that the gate keeps, or an
issue that tells a person exactly what is broken outside Ask and how to see it.**

This version exists because of what the first two rounds showed:

| Round | What failed | Real cause | Could the loop fix it? |
|---|---|---|---|
| Control (#587, #588) | Ask missed a funder in one district | partner lines in the data have no place | only half: a catalog caveat line, but the data gap is still there |
| Scan round (9–15 Dec) | Ask ignored one state in an organisation's work | the quick scan dropped a list of districts, and its model made up theme codes | no: a code bug, fixed by a person (`fix/scan-search-error`) |

Neither real cause was in the prompt. Both rounds also took most of a day to diagnose, because the eval's checks
passed answers that were wrong.

Success, after 8 weeks:

| Measure | Today | Target |
|---|---|---|
| Rounds closed with an outcome (edit kept, or handed off with a cause) | 1 of 2 | every round |
| Target cases whose check reads the tool output, not only the answer | 0 | every new target |
| Gate runs on a target that turned out to be noise | 1 (scan round, inconclusive) | 0: the cheap trial catches it first |
| Agent edits kept by the gate | 1 | at least 2 more |
| Hand-offs a person acted on | 0 filed | each one closed or scheduled |

> **The rule:** the loop changes only what Ask reads. Everything else is a hand-off.
> **Example:** Ask skipped Odisha because `scan.place_id` failed on "Balangir, Ganjam, …, Odisha". The loop files a
> `code` hand-off naming `app/matching/scan.py` and the case id; a person writes the fix.
> **Why it matters:** a prompt rule that tells Ask "re-read the scan's places" would hide the bug and cost tokens on
> every question.

## 2. What others do, and what we take

Summary of the research on 15 Dec (sources at the end):

| Practice | Who | Taken here as |
|---|---|---|
| One small edit at a time, citing the failure, and a person approves | Pydantic Logfire, Warp | unchanged: one edit per round, a person merges |
| The loop may change instructions, skills and tool descriptions, never tool code | Microsoft Foundry, Google ADK | the allowed list (§5.3), with tool descriptions as an open question |
| A gate before anything ships | everyone | unchanged: `make improve-ask-gate` |
| Sort failures into types before fixing them | Hamel Husain's error analysis | the triage step (§5.1) |
| Automatic optimisers (GEPA) grow prompts and overfit | Terminal-Bench study: a prompt grew from 5 lines to 195 | not doing: about 10 answers a week is too few, and one edit a round keeps prompts small |

## 3. Blast radius

Built by hand from `CLAUDE.md`, `backend/tests/evals/` and `.claude/skills/improve-ask/`; there is no domain map.

| Surface | Hop | Why affected | Status | Notes |
|---|---|---|---|---|
| `.claude/skills/improve-ask/SKILL.md` | 1 | gains triage, the trial and the hand-off | in scope (M2) | — |
| `.github/ISSUE_TEMPLATE/improve_experiment.yml` | 1 | gains an outcome dropdown and hand-off fields | in scope (M2) | GitHub labels made by a person |
| `backend/tests/evals/report.py` | 1 | new case fields that read tool output | in scope (M1) | grader: a person's PR on master |
| `backend/tests/evals/trial.py` (new), `Makefile` | 1 | `make improve-ask-trial`: one case, three runs, tool output kept | in scope (M1) | grader |
| `backend/tests/evals/gate.py` | 1 | refuses a branch that edits outside the allowed list | in scope (M3) | grader |
| `~/sangam-private/ask-analyst-50.jsonl` | 1 | targets gain tool-output checks | in scope (M1, M4) | never in the repo |
| `app/ask/instructions.md`, `app/ask/skills/*`, catalog `defects` | 1 | what the loop may edit | unchanged | the edits themselves come in M4 |
| `@tool` docstrings in `app/ask/tools/*.py` | 1 | may become editable | **open question 1** | docstring text only, checked by M3 |
| Ask's tool code, `matching/`, migrations | 2 | the loop never edits them | out of scope | a hand-off |
| Langfuse watching (v1.2 M3) and the Action (v1.2 M4) | 2 | their output feeds triage; the Action can open a hand-off | deferred to M5, M6 | — |
| Scout, Pitch | 2 | — | deferred | Scout reuses this under #519 |
| App runtime, frontend, SQL catalog tables | 2 | no runtime change at all | unaffected | everything here is tooling |

## 4. High-level design (HLD)

```
 failing case (gate log, eval, later the Langfuse digest)
        │
        ▼
 1 TRIAL   make improve-ask-trial CASE=<id>      3 runs, ~$0.40, keeps every tool's output
        │   passes 3 of 3, tool output read and correct? ──▶ NOISE: note it, pick another case
        ▼
 2 CHAIN   question → tool calls → what each tool returned → what the data holds → what Ask said
        │   (read from the trial's saved tool output, checked against the local DB)
        ▼
 3 TRIAGE  where did the chain first go wrong?
        │
        ├─ Ask misread or misused correct tool output ─────▶ AGENT ─▶ one edit ─▶ gate ─▶ PR, a person merges
        │
        └─ a tool returned something wrong, or the data is missing,
           or a service broke, or the case's check is wrong ─▶ HAND-OFF issue: code | data | infra | eval
                                                              routed to a person; the round ends
```

**Triage is decided by the first wrong link in the chain.** If every tool returned correct output and Ask still
answered wrongly, it is Ask's fault. If a tool's output was already wrong, nothing Ask reads can fix it.

| First wrong link | Outcome | Example |
|---|---|---|
| Ask's reasoning over correct tool output | **agent** | the rows hold a Kandhamal grant; Ask filtered on `registered_location_id` only, against rule 10 |
| A tool returned wrong or partial output | **code** | `quick_scan_org` returned `places=[462]` for an organisation working across Odisha |
| The data has no row or no field for it | **data** | 0 of 2,289 partner lines have a place, so no district query can find them |
| A service failed or timed out | **infra** | `compare_fit` hit its statement timeout for one organisation twice on 13 Dec |
| The case's own check is wrong | **eval** | the case demanded a funder the data shows never funded that state |

A data gap can have an agent half: a `defects` line tells Ask the data is incomplete. The round makes that one edit
**and** files the data hand-off, so the gap itself is not forgotten.

**Key trade-off: hand-offs instead of a wider loop.** The loop could be allowed to edit tool code, as some coding agents
do. We do not, because the gate measures answers, not code: a code edit that passes the gate can still be wrong for
cases the eval lacks. A hand-off costs a person's time, but the round's hard part, the diagnosis, is already done.

**Touches:** GitHub (labels, issue template), the eval code under `backend/tests/evals/`, the private cases. No app
code, no database, no Langfuse change until M5.

## 5. Low-level design (LLD)

### 5.1 The skill: `.claude/skills/improve-ask/SKILL.md`

The rules at the top stay as they are. The steps become:

1. **Read what was tried**: `gh issue list --label improve-experiment --state all`. Count outcomes by label and print
   the tally (§5.4).
2. **Pick one failure pattern, not one answer.** Group the failing cases by what went wrong ("misreads a scan's
   places", "filters on the registered office only"), using `rescore.py` over every saved gate log (free). An agent
   edit needs the pattern in at least 2 cases or traces; a pattern seen once is noted on the ledger and waits for a
   second. A hand-off needs only one: a code bug is a bug however often it shows.
   *Example:* Udalguri's miss and a Kandhamal miss with the same cause make one pattern and one edit, not two rules.
3. **Run the trial** (§5.2), after saying its cost (~$0.40). It is **noise** only when all three runs pass **and**
   the case has a tool-output check, or each run's tool output was read and was correct. Then close it and go back
   to step 2.
   *Example:* on 15 Dec the scan case passed 3 of 3 on `must_call`, but run 1 sent `places=[462]` to compare_fit.
   That is a code fault, not noise.
4. **Write the chain** from the trial's saved tool output: question → each tool call → what it returned → what the
   database holds (read-only, local) → what Ask said. Mark the first wrong link.
5. **Triage** by the first wrong link (§4 table). Open the ledger issue now, with its outcome set.
6. **Agent:** make the one edit on `improve/<cause>`. The edit may add, **replace or remove** a rule; when a new rule
   overlaps an old one, rewrite the old one instead of adding a second. Then add a case whose check fails today (a tool-output check when the
   fault was in how Ask used a tool's output), run the gate, post the verdict. Keep → PR for a person.
7. **Anything else:** fill the hand-off fields (§5.3), add the label, and stop. A data gap with a caveat line does
   both 6 and 7.
8. **Close a hand-off with a trial.** When a person's fix merges, rerun `make improve-ask-trial` on its case. The
   issue closes only when the case passes 3 of 3; the result goes on the issue. This is how the agent checks the new
   capability actually reaches its answers.

### 5.2 The trial and the tool-output checks (`backend/tests/evals/`)

**`make improve-ask-trial CASE=<id> [RUNS=3]`**, a new `tests/evals/trial.py`:
- runs the case `RUNS` times in parallel on the `ask-web` arm, against the local DB, as the probe on 15 Dec did by hand;
- writes `~/sangam-private/ask-trial-log/<date>-<case>/run{n}.json`, which already holds every tool's output, whole, as
  `evidence` (`harness.py:154` keeps each ToolMessage untrimmed; `test_analyst_evals.py:96` saves it; only the judge's
  copy is cut to 1,500 characters);
- prints, per run: pass or fail, the failures, and the first 400 characters of each tool's output.
- Asks before spending, like the gate.

**Two new case fields** in `report.py`, checked inside `forbidden()`:

| Field | Fails when | Example on the scan case |
|---|---|---|
| `tool_says` | a tool's output does not match the regex | `{"quick_scan_org": "places=\\[[^\\]]*\\b23\\b"}`: Odisha (id 23) must reach compare_fit |
| `tool_never_says` | a tool's output matches the regex | `{"quick_scan_org": "themes=\\[\\]"}`: no empty themes |

A tool the run never called fails `tool_says` ("never called"), and passes `tool_never_says`.

> **The rule:** a target case checks what the tools returned, not only what the answer says.
> **Example:** on 15 Dec all three scan runs passed `must_call`, but run 1 passed `places=[462]` to compare_fit, and
> its answer matched on Jharkhand only.
> **Why it matters:** a check on the answer passes a wrong answer that sounds right.

### 5.3 The ledger: one issue per round, with an outcome

`improve_experiment.yml` gains:

| Field | Type | Notes |
|---|---|---|
| Outcome | dropdown, required | agent edit · code · data · infra · eval · noise |
| First wrong link | input | e.g. "quick_scan_org output: places list" |
| Where to look | input | file and function, e.g. `app/matching/scan.py::place_id` |
| How to see it | textarea | the trial command and what to read in its output; case id, no names |

Labels, made once by a person: `improve-experiment` (exists in the template, not yet in GitHub), and `handoff:code`,
`handoff:data`, `handoff:infra`, `handoff:eval`. A noise round is closed at once. A hand-off stays open until a person
fixes it or schedules it, and links the fix PR.

A data hand-off names a funder or organisation only in `~/sangam-private/handoffs.md`, keyed by issue number; staff
research it in Scout from there.

**The allowed list** for an agent edit, checked by the gate in M3:

| File | What may change |
|---|---|
| `backend/app/ask/instructions.md` | anything |
| `backend/app/ask/skills/*/SKILL.md` | anything |
| `backend/app/ask/tools/sql/catalog.py` | lines inside a `defects` list |
| `backend/app/ask/tools/*.py` | a `@tool` docstring (agreed 15 Dec) |

The gate compares the branch with its base and refuses to run ("this is a hand-off, not an agent edit") when:
- any other file changed;
- in `catalog.py`, anything changed other than string items inside a `defects` list: the check blanks those strings
  in both versions' syntax trees and requires the rest to be equal;
- in a tool file, anything changed other than a `@tool` function's docstring: the same compare, blanking docstrings;
- the edit breaks the word budget below.

**The word budget.** Today `instructions.md` is 23 rules and 2,809 words; the four skills are 2,128 words together.
- One round may add at most 80 words, net, across all the editable files. A replacing or removing edit may shrink them
  by any amount.
- `instructions.md` has a ceiling of 3,200 words (+14%). At the ceiling, only an edit that is word-neutral or smaller
  passes; that forces a merge or a removal.
- Every fifth round is a **consolidation round**: the edit merges overlapping rules or removes one the eval no longer
  needs, and the gate must show no harm.

> **The rule:** the prompt may not only grow.
> **Example:** a round adds "check every district a scan lists" beside rule 10's "read every place column". The skill
> rewrites rule 10 to cover both, and the round adds 15 words instead of 40.
> **Why it matters:** in the Terminal-Bench study an optimiser grew a prompt from 5 lines to 195 and did worse on new
> tasks.

### 5.4 The tally and the trend

Step 1 of the skill prints, from GitHub labels:

```
rounds 7 · agent kept 2, discarded 1 · hand-offs: code 2, data 1, infra 0, eval 0 · noise 1 · open hand-offs 2
```

A **trend table** in this document gets one row per round that ran the gate, copied from the gate's printout:

| Round | Outcome | Held-out supported claims | Ungrounded | $/question | p50 s | `instructions.md` words |
|---|---|---|---|---|---|---|
| control (#587) | agent kept | 357.5 → 400 | — | — | — | 2,809 |

It shows accuracy, cost, speed and prompt size moving together, round after round, and the tally adds the share of
rounds the agent resolved itself.

After about 10 rounds the tally answers whether the loop pays for itself. If most rounds are hand-offs, its value is
diagnosis, and the plan says so rather than widening what the loop may edit.

## 6. Security review

- **No new endpoint, table, catalog entry, migration or runtime change.**
- **The loop's write power shrinks.** Today the skill's "one edit" rule is advice to the model; M3 makes the gate refuse
  anything outside the allowed list, so a planted instruction in a trace cannot get a code change through the loop.
- **Tool docstrings (if allowed)** are model-facing text, but they are code files. The AST check refuses any change but
  the docstring, so a "description" edit cannot add an argument or a query.
- **Public repo.** Hand-off issues carry case ids, file and function names, counts and the trial command. Names live in
  `~/sangam-private/`. The trial log is written there too, never in the repo.
- **Prompt injection.** Trial output includes web text. The skill already treats it as data; a hand-off quotes no page
  text.
- **Credentials.** None new. The trial uses the same local `.env` through `make`, as the gate does.

## 7. Testing

Unit tests, no database or network:
- `tool_says` / `tool_never_says`: match, no match, tool never called, a tool called twice (any output may match).
- `rescore.py` with the new fields on saved outputs: the 15 Dec probe runs (run 1 fails `tool_says`, run 3 passes).
- the allowed-list check: an instructions edit passes; a docstring-only edit passes (or refuses, per open question 1);
  a defects line passes; a changed function body, a new import or a file under `matching/` refuses.
- `trial.py`'s printing, on a saved run.

Unrecorded is not zero: a run that crashed has no tool output, and counts as "crashed", not as a `tool_says` failure.

Paid runs, each asked first: the trial ~$0.40 a case; the gate ~$23 a round.

## 8. Milestones (stacked PRs, stop for review after each)

#### M0: This plan
- **Deliverable:** this document, reviewed.
- **Acceptance:** the user signs off and answers open question 1.

#### M1: See what the tools returned ($0 to build, ~$0.40 to try)
- **Problem:** the hard checks passed 3 of 3 scan runs, while 2 of 3 answers were wrong. A day went on probing by hand.
- **Change:** `tool_says`, `tool_never_says` in `report.py`; `trial.py` and `make improve-ask-trial` (§5.2). A person's
  PR on master, since the gate grades with master's harness. It comes first because the skill's noise rule and
  triage both read tool output.
- **Key tasks:** [ ] fields + tests [ ] trial + tests [ ] add `tool_says` to the scan case (private file, backed up).
- **Depends on:** the trial step needs `fix/scan-search-error` merged; the rescore step does not.
- **Acceptance:** `pytest tests/evals/test_compare.py tests/evals/test_rescore.py` green; `rescore.py` on the 15 Dec
  probe runs fails run 1 on `tool_says` and passes run 3, for $0. One `make improve-ask-trial
  CASE=<scan case>` on master after the scan fix passes 3 of 3.

#### M2: Triage and hand-off (no code, $0)
- **Problem:** the scan round found a code bug, and the skill had no way to end the round except "write it up for a
  person". It sat in memory notes for a week.
- **Change:** the skill's new steps (§5.1); the template's outcome and hand-off fields (§5.3); the five labels.
- **Key tasks:** [ ] skill, with patterns, replace-or-remove and closing a hand-off (§5.1) [ ] template
  [ ] labels (person) [ ] trend table (§5.4) [ ] back-file the two past rounds: #587 as agent kept +
  `handoff:data`; the scan round as `handoff:code`, linked to the `fix/scan-search-error` PR.
- **Acceptance:** `gh issue list --label improve-experiment --state all` shows both rounds with outcomes, and the skill's
  tally prints `rounds 2 · agent kept 1 · hand-offs: code 1, data 1`.

#### M3: The gate refuses anything but an agent edit ($0)
- **Problem:** "one edit of the narrowest kind" is a sentence in the skill. Nothing stops a branch that edits
  `scan.py` from going through the gate and being called a loop result.
- **Change:** `gate.py` checks the branch's diff against the allowed list and the word budget (§5.3) before spending
  anything, and prints the word change.
- **Acceptance:** unit tests for each row of the list and for the budget (+81 words refuses, a removal passes);
  `make improve-ask-gate BRANCH=fix/scan-search-error` refuses at
  once with "this is a hand-off".

#### M4: Three rounds under the new flow (~$1 of trials, ~$23 per gate)
- **Problem:** after one control and one real round, we do not know how often the loop can fix Ask itself.
- **Before it starts:** the 30 staff ratings of the judge, open since v1.2 M1 (~2 hours of staff time). Until the
  judge agrees with staff, "understood the question" and "useful answer" are scores we read, not checks that gate.
- **Change:** no code. Rescore every saved gate log with the M1 checks (free); group the failures into patterns;
  run three rounds through the skill.
- **Acceptance:** three ledger issues closed or handed off with an outcome; the tally and trend rows filled; the
  judge's agreement with staff printed; a note in this document
  on what the split looks like so far.

#### M5, M6: Langfuse watching and the Action (v1.2 M3, M4, unchanged except their output)
- The weekly digest becomes a list of cases for step 2.
- The Action opens a ledger issue with the outcome set: a draft PR when it is an agent edit, a hand-off issue
  otherwise. It never runs the gate, which stays on the Mac with a person's yes.
- Not started until 5–10 rounds by hand, and the tally shows the loop finds agent edits often enough to automate.

## 9. Open questions and risks

1. **Tool descriptions are part of the agent (settled 15 Dec).** Docstring text only, checked by M3's syntax compare.
   *Example:* "Ask called `compare_fit` with an org id when the organisation was only described" is fixed in
   `compare_fit`'s docstring, where the model reads it.
2. **Triage is a judgement.** "Ask misused correct output" and "the tool's output was misleading" can blur. When the
   chain is unclear, the round files a hand-off; the gate never sees a guess.
3. **Most rounds may be hand-offs.** That is a result, not a failure (§5.4). If it happens, the loop's value is a
   faster diagnosis, and M5, M6 wait.
4. **Regex checks are brittle.** `tool_says` depends on the tool's output format. A format change breaks the case,
   not the answer. When it happens, that round is an `eval` hand-off. The ids in "for compare_fit:" have been stable
   since the scans shipped.
5. **Case ids name real organisations.** The scan case's id names the organisation, and hand-offs carry case ids.
   M1 renames such ids in the private file to neutral ones (`scan-org-1`), so the public issues stay clean.
6. **The trial is three runs.** A case that fails 1 in 5 may pass three times and be called noise. That is accepted:
   such a case is also too weak a target for the gate.
7. **Two cases per pattern slows the loop.** With 55 cases, a real pattern may show in only one. Accepted: the
   pattern waits for a production trace or a new case, and a code fault still hands off at once.
8. **The word budget is a guess.** 80 words a round and a 3,200 ceiling come from today's size, not evidence. The trend
   table shows whether cost and p50 rise with words; the numbers move if they do not.

## Sources

- [Pydantic Logfire prompt optimization](https://pydantic.dev/articles/logfire-prompt-optimization.md)
- [How Warp builds self-improving agents on Claude](https://claude.com/blog/how-warp-builds-self-improving-agents-on-claude)
- [Microsoft Foundry: the agent optimization loop](https://commandline.microsoft.com/the-agent-optimization-loop-and-how-we-built-it-in-foundry/)
- [Google: self-optimizing agents, co-evolving prompts and skills](https://discuss.google.dev/t/self-optimizing-agents-on-agent-platform-co-evolve-prompts-and-skills-promote-without-a-redeploy/414757)
- [Hamel Husain: why error analysis matters](https://hamel.dev/blog/posts/evals-faq/why-is-error-analysis-so-important-in-llm-evals-and-how-is-it-performed.html)
- [GEPA paper](https://arxiv.org/abs/2507.19457)
- [Do agent optimizers compound? (Terminal-Bench 2.0)](https://arxiv.org/pdf/2607.14004)
- [OpenAI Cookbook: Self-Evolving Agents](https://developers.openai.com/cookbook/examples/partners/self_evolving_agents/autonomous_agent_retraining)
