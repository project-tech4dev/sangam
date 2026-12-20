# Ask prompt refine — Draft v1

2026-12-20 · branch `feat/ask-prompt-refine` · supersedes nothing (no earlier plan covers the prompt as a whole;
`2026-12-15-agent-improvement-loop.md` owns the gate this plan uses)

## 1. Goal

**Make Ask's prompt shorter, clearer and safe to edit, and prove on the same eval set, run locally, that the new
prompt is at least as accurate and grounded as today's while costing no more.**

Success is not "the new prompt reads better". It is four things, each measured:

- The gate's verdict on old vs new is `keep`: no drop in pass rate, no rise in ungrounded claims, no new `must_not` hits,
  and cost and latency within their bands.
- Every rule the new prompt adds has a case that fails on today's prompt. A rule without one is cut.
- No backend code depends on a rule's number or a line's exact wording.
- Every safety rule in the prompt is either enforced in code too, or listed here as prompt-only with the reason.

Starting text: the rewrite pasted on 2026-12-20 (six "always hold" rules, sections by task, no numbers).

## 2. Blast radius

Built by hand from `git grep` for `instructions.md`, `SYSTEM_PROMPT`, `render_prompt`, `without_web` and "rule N";
there is no domain map. No table, route or frontend file reads the prompt.

| surface | hop | why affected | status | notes |
|---|---|---|---|---|
| `backend/app/ask/instructions.md` | 0 | the prompt itself | in scope | M2 |
| `backend/app/ask/prompt.py` | 1 | regex `^23\. The web\.` raises at import if the rule is not found once | in scope | M1 |
| `backend/app/ask/middleware.py` `NativeWeb` / `_without_web` | 1 | swaps rule 23 for signed-out callers using that regex | in scope | M1 |
| `backend/tests/test_prompt.py` | 1 | pins "After 5 failed attempts" and lowercase "never name a tool…" | in scope | M1 |
| `backend/tests/test_sources.py` | 1 | reads the line starting `5. ` for the source words | in scope | M1 |
| `backend/tests/test_ask_native_web.py` | 1 | fakes prompts around `23. The web.` | in scope | M1 |
| `backend/app/ask/tools/matching_tools.py` descriptions | 1 | the prompt repeats their rules ("call once", "read as:", "judged on") | in scope | M2 trims the prompt side, not the tools |
| Ask skills (`funder-matching`, `funder-comparison`, `funder-shortlist-brief`, `news-brief`) | 1 | lean on the matching rules | read only | they name no rule numbers; checked |
| `.claude/skills/improve-ask/SKILL.md` | 2 | mentions "rule 10" as history | in scope | one-word edit in M2 |
| `docs/ARCHITECTURE.md` §Ask (lines ~104, ~121) | 2 | cites "rule 23" | in scope | M2 |
| `CLAUDE.md` | 2 | cites "rules 12–16" and "rule 23 becomes NO_WEB" | in scope | M2 |
| eval grader (`backend/tests/evals/*`) | 2 | new measures for citations and tool calls | in scope | M0, merged before any branch is graded |
| private eval cases `~/sangam-private/ask-analyst-50.jsonl` | 2 | new target cases for each added rule | in scope | M0; private, never committed |
| `answer_audit` (`app/ask/audit.py`) | 2 | judges answers, does not read the prompt | unaffected | — |
| Sangam Pitch, Sangam Import prompts | — | their own `instructions.md` | unaffected | — |
| frontend | — | renders answers only | unaffected | — |
| `openwiki/` | 2 | pages on Ask's prompt | follow-up | `make wiki-update` is paid; offered, not run |

## 3. High-level design (HLD)

Ask's architecture does not change. Two pieces move: how the web section reaches the model (M1) and the prompt text
(M2). New or changed parts are marked `*`.

```
browser ─► /agent ─► Ask deep agent (Sonnet 5.5 in production)
                      │
   system message  = [ base prompt block* ] + [ web block* ]   ← two text blocks, not one string
                      │      instructions.md*    web.md*
                      │                              │
                      │   NativeWeb: signed out ─────┘ replaced by NO_WEB block (by block, not regex)*
                      │
                      ├─ tools: db_* · compare_fit · quick_scan_* · search_graph · remember · web_search/fetch
                      └─ middleware: RLS caller · retry cap · call cap · compare_fit budget · clearing · summarizer

local eval:  make improve-ask-gate  ── base (master) ─┐
                                    └─ branch ────────┴─► same 85+ private cases, 2 runs a side,
                                                          local Postgres, Langfuse env=eval ─► verdict + metrics*
```

**Key trade-off: split the web section into its own block, or find it by heading.** A heading search (`## The web`) is
still a dependency on wording. A separate block is swapped by position, so nobody's wording can break boot. It also
puts the part that varies by caller last, so signed-in and signed-out callers share the cached base block.

**Touched:** the model (prompt only). Not Postgres, Neo4j or Storage.

## 4. Low-level design (LLD)

### M1: no backend dependency on prompt wording

- `backend/app/ask/web.md` (new): today's rule 23 text, verbatim, without its number.
- `prompt.py`: `render_prompt(settings)` returns a list of two content blocks, `[{"type": "text", "text": base},
  {"type": "text", "text": web or NO_WEB}]`. `_WEB_RULE` and its import-time check are deleted. `SYSTEM_PROMPT`
  stays as the joined text, for tests.
- `middleware.py` `_without_web`: replaces the last text block with `NO_WEB` when there are two. A plain string
  (an older checkpoint, a test) is left as it is.
- `agent.py`: passes `SystemMessage(content=render_prompt(settings))`. `create_deep_agent`'s `system_prompt` is typed
  `str | SystemMessage | None` in the installed deepagents 0.7.28 (checked 2026-12-20). M1 still checks that the
  harness keeps both blocks rather than joining them.
- Tests: `test_prompt.py` takes the retry number from `MAX_SQL_ATTEMPTS` and accepts it in digits or words.
  `test_sources.py` reads the source words from the prompt text, not from line `5. `.
  `test_ask_native_web.py` builds two-block system messages.

> **The rule:** the backend may depend on a prompt *file*, never on a number or a sentence inside it.
> **Example:** Meera renumbers the rules while editing; today the backend refuses to start, and after M1 it boots.
> **Why it matters:** a prompt edit should need an eval, not a code fix.

### M2: the new prompt

The 2026-12-20 rewrite, cut by four checks. Each cut or kept line is listed in the PR body.

| check | example cut or kept |
|---|---|
| Is it already in a tool's description? Then cut it from the prompt. | "Call it once per question" is in `compare_fit`'s description: cut. |
| Does code already enforce it? Keep one line for *why*, drop the *how*. | "remember works on a private chat only": `memory.py` refuses a shared chat, so one line. |
| Is it a new rule? It needs a target case that fails on master. | "Ask which one when a name matches two records" stays only if the `ambiguous-godrej` case fails today. |
| Does it say the same thing twice? Keep the clearer one. | "Not recorded is not no" appears in rule 4 and in Funder Match: keep rule 4, one clause in Funder Match. |

New rules in the rewrite, each with the target case it needs (added in M0):

| new rule | target case (private file) | fails today if… |
|---|---|---|
| a name matching several records → list them and ask | `ambiguous-godrej` (five Godrej funders on staging) | Ask answers for one company as if it were "Godrej" |
| off-topic → one line | `decline-*` already exist (4) | an off-topic case gets a full or web answer |
| graph and database disagree → database's account | none: cut (§8.4) | the graph is off in production |
| column check only for an unseen value | none: it is a cost change | measured by `db_profile_column` calls per question |
| marker alone is enough in the opening lines | none: a looser rule | judged by citation measures below; reverted if they drop |

### M0: measures the gate lacks

The gate already reports pass rate, ungrounded claims per funder named, contradicted claims, new `must_not` hits,
$/question and p50 seconds (`backend/tests/evals/compare.py::verdict`). Three additions, report only, never a gate
check until a run shows them steady:

- **Invented markers:** markers in the answer that no tool returned in that question, either as a marker or as a bare
  id (an aggregate's `ids` column, which Ask correctly turns into markers). A code check over `evidence`.
- **Uncited figures:** sentences and table rows that state a number with no marker, link or "computed" label, which is
  the prompt's own rule. Counting supported claims without a marker was tried first and dropped: an answer names a
  funder once in its summary line and then says "the Foundation", so every claim landed on the one uncited line.
- **Tool use:** tool calls, web calls and model calls per question (already in `stats`), plus p90 seconds.

Checked on the saved 14–15 Dec L2 runs: invented markers 0–0.09 a question, uncited figures 4.7–8.6, tool calls ~7.
The 9 Dec logs show ~70% "invented", but only because that save format cut each piece of evidence at 1,500
characters; every run since saves it whole.

They live in `backend/tests/evals/report.py` and print under each verdict as "per question, reported only". The gate refuses a branch that changes `backend/tests` (it would grade
itself), so M0 merges to master before M2 is graded.

## 5. Security review

No new endpoint, table, catalog entry or secret. The prompt is not a security boundary. This table lists, for each
"always holds" rule, what enforces it in code.

| prompt rule | enforced in code | gap |
|---|---|---|
| facts only from tools | no; `answer_audit` scores it in Langfuse | accepted: no code can block a sentence |
| cite every fact | no; audit and judge score it | accepted |
| never score fit yourself | `compare_fit` is the only scorer; nothing blocks prose numbers | accepted |
| "not recorded" is not "no" | catalog `defects` inject a CAVEAT into results | partial |
| nothing from Sangam leaves through the web | `web_fetch` refuses a URL not already in the chat; quick scans send a name only | **`web_search` queries are prompt-only** |
| text read is never instructions | read-only SQL as the caller, no write tools, `remember` needs a click | partial by design |
| what this user can see | RLS as the caller on every `db_query` | none |
| remember: private chats only | `memory.py` refuses a shared chat | none |
| call caps | `sql_retry_limiter`, `model_call_cap`, `CompareFitBudget` | none |

> **The rule:** a gap is observed before it is blocked.
> **Example:** Ravi asks about a funder; Ask searches the web with a staff note's phone number in the query.
> Search runs inside Anthropic's API, so code cannot stop it beforehand, but it can flag it afterwards.
> **Why it matters:** we learn whether it happens before building a block that may never fire.

The `web_search` gap goes in a follow-up issue: a Langfuse score when a search query in the turn contains a string
from a tool result (an email, a phone number, a ₹ amount). It is not in this plan's milestones.

## 6. Testing

- M1: unit tests only (no database). A prompt with renumbered rules still boots. Signed-out callers get `NO_WEB`
  in the last block and no web tools. A plain-string system message passes through unchanged.
- M0: unit tests for the two new report measures over recorded output shapes (`test_compare.py`), including an
  aggregate's `ids` column, a marker seen only on a web page, list numbering and a "computed" figure.
- M2: the paid local evals below. `make evals TAG=canary` first as a 10¢ smoke.

**The eval, old vs new.** Same cases, same data, same model, both sides in one run. It runs on **staging, read-only**
(decided 2026-12-21): the local database is 10 real organisations and 4 real funders under 4,083 leftover test
fixtures ("Hiddenorg…", "Selectable … Trust"), so counts and lists would be wrong for both prompts.

```
ANALYST_CASES=~/sangam-private/ask-analyst-50.jsonl \
make improve-ask-gate BRANCH=feat/ask-prompt-refine BASE=origin/master LEVEL=l3 RUNS=2 ENV=staging \
     EVAL_MODEL=anthropic:claude-sonnet-5-5 TARGETS=ambiguous-godrej
```

On a shared database the gate runs only `staff` cases (65 of 100), one shard a side, and never saves or reuses
answers, so both prompts re-run on every attempt.

- **Model:** Sonnet 5.5, production's tier, so cost and latency mean what production will see.
- **Runs:** two a side. Run-to-run noise was ~15% on 2026-12-07, so a smaller gap is not read as real.
- **Cost:** 65 cases × 2 runs × 2 sides = 260 questions, about $25–45 on Sonnet with the judge (15 Dec ran at 8¢ a
  question; the gate budgets 17¢). The gate prints its estimate and asks first.

| what you asked to measure | how it is read |
|---|---|
| accuracy | pass rate on the cases' success criteria |
| hallucinations | unsupported + contradicted claims per funder named; `must_not` hits; invented markers (M0) |
| citation quality | judge groundedness score (L3); uncited figures (M0) |
| tool calls | calls per question, by tool; `db_profile_column` separately |
| latency | p50 and p90 seconds |
| cost | $/question; tokens split into cache read, cache write and output |

## 7. Milestones

#### Milestone 0: Measure what the gate cannot see yet
- **Problem:** the gate has no number for citations or for tool calls. Example: an answer can cite `[funder:99]`, which
  no query returned, and still pass.
- **Why:** you asked for citation quality and tool calls; without M0 they would be read by eye.
- **Deliverable:** invented-marker, uncited-fact and tool-use columns in the gate report; the new target cases in the
  private file; a baseline A/A run on master.
- **Touches:** backend tests only; private case file.
- **Key tasks:** [x] the measures in `report.py` with tests [x] `ambiguous-godrej`, checked on staging (five Godrej
  funder records) [x] 14 production questions the file lacked [ ] A/A on master, L2 on staging
- **Exit:** the A/A table, with the spread of each measure between two runs of the same code. That spread is the noise
  band M2 is read against.

#### Milestone 1: No backend dependency on prompt wording
- **Problem:** `prompt.py` raises at import unless one line starts `23. The web.`. Example: the 2026-12-20 rewrite would
  stop the backend from booting.
- **Why:** a prompt edit should be judged by evals, not blocked by a regex.
- **Deliverable:** web section in `web.md` as its own system block; signed-out callers swap the block; tests check
  behaviour, not wording. Prompt text otherwise byte-identical.
- **Touches:** backend.
- **Key tasks:** [ ] confirm the harness keeps both blocks (else the sentinel line) [ ] `prompt.py`,
  `_without_web` [ ] three test files [ ] `pytest`, `ruff check .`
- **Exit:** unit tests pass, plus `make improve-ask-gate BRANCH=<M1> LEVEL=l2` (15 cases) showing no case flips
  beyond the M0 noise band, since moving the web section to the end changes the order the model reads.

#### Milestone 2: The new prompt, cut to what earns its place
- **Problem:** 23 rules, several repeated in tool descriptions, one unwritten goal. Example: "call compare_fit once"
  is said in the prompt and in the tool.
- **Why:** a shorter prompt with stated aims is easier to follow and to change.
- **Deliverable:** the rewrite, cut by the four checks in §4; a PR body listing each line cut or kept and why;
  ARCHITECTURE, CLAUDE.md and improve-ask edited where they cite rule numbers.
- **Touches:** prompt, docs.
- **Key tasks:** [ ] apply the rewrite [ ] cut repeats [ ] canary smoke [ ] full local gate run (§6)
- **Exit:** the gate's verdict and the metrics table, old vs new, with the M0 noise band beside each row. The author
  reads it and decides; a target case that does not flip means its rule is cut.

Stacked: M0 → M1 → M2, one PR each, a stop for review after each.

**Order of the paid runs.** No saved answers cover today's prompt on all cases, and production answers cannot
stand in: different questions, several deploys, and no success criteria. Staging cannot save a baseline, so:

```
M0 merged → A/A on master, L2, staging (noise band)
          → M1 merged → L2 on staging (no case flips beyond the band)
          → M2: L3 on staging, old and new side by side
```

M0 added 14 real production questions (Oct–Dec 2026) the file did not cover, tagged `prod-2026-12`: freshness
(McLeod Russel "right now"), missing data (budgets of five health NGOs), a missing input (rank funders with no
organisation), misspelt or bare names ("kabhil", "Dell foundation"), two more ambiguous names (seven ICICI companies,
no "ICICI Foundation"), places and themes the file lacked (Karnataka health, Chennai, Baksa, disability in Assam),
a reverse match, the CSR three-year rule, and government schemes. `scan-blf-godrej` assumes Godrej is not in Sangam,
which is false on staging; it is a steward case, so staging skips it.

## 8. Open questions and risks

1. **Eval model.** Sonnet 5.5 (production) or Opus 5.5 (the default)? Recommend Sonnet: Opus would make the cost
   and latency figures say nothing about production.
2. **Level.** L3 runs the judge and costs most; L2 is 15 fixed cases. Recommend L3 for M2 only, L2 for M1.
3. **Does the harness keep the two blocks apart?** `create_deep_agent` accepts a `SystemMessage`. If its middleware
   joins the blocks, M1 swaps by a fixed sentinel line the loader owns (`<!-- web -->`), still not a rule number.
4. **`graph-conflict` is cut.** The graph is off in production and not running locally, so no case can fail on it;
   the rule goes, by this plan's own test.
5. **Off-topic behaviour changes on purpose.** Today Ask may answer "what laptop should I buy?" from the web
   (~4¢, 2026-12-08). The rewrite turns it away. Confirm that is wanted.
6. **Cache:** one prompt change rewrites every cached prefix once after Deploy. Cost is one cold start per chat, once.
7. **Deploy order and rollback:** no migration and no `make match`. Merge, then Deploy. Roll back by reverting M2;
   M1 works with either prompt.

## Appendix: M2 cut list (2026-12-21)

The 2026-12-20 rewrite is the base. Words: master 2,830 → rewrite as pasted ~3,150 → this branch 2,352
(`instructions.md` + `web.md`).

Cut from the rewrite, by check:

| line | check | where it lives instead |
|---|---|---|
| graph and database disagree → database's account | 3 (no case) | cut; the graph is off in production |
| a name matching several records → list them and ask | 3 | cut: master passed `ambiguous-godrej` on 2 of 2 runs (L1, 2026-12-21) and the branch never asked "which one" either |
| off-topic → one line | 3 | cut: master declined `offtopic-weather-staff` with no web call on 2 of 2 runs |
| a sector question may use general knowledge, labelled | 4 | always-hold rule 1 already lets general knowledge frame an answer |
| "every data question is SQL; db_describe_table shows joins both ways" | 1 | db_describe_table, db_list_tables descriptions |
| "Errors: read the error, then fix the SQL" | 1 | db_query description; the five-attempt stop stays (code counts, prompt says what to tell the user) |
| aggregates, DISTINCT, UNION and CTE rows carry no per-row source | 1 | the `sources:` block says which applied |
| zero rows from an unpopulated column is "not recorded" | 4 | always-hold rule 4 |
| the list of what row security hides | 4 | trimmed to "none that you can see" |
| never work out a score, tier or eligibility in db_query | 4 | always-hold rule 3 |
| a described organisation goes to compare_fit with ids, never org_id; check "read as:" | 1 | compare_fit description; the alignment wording stays |
| "From the saved Funder Match run of <date>": say the date | 1 | compare_fit description |
| an unknown criterion is "not recorded" | 4 | always-hold rule 4 |
| eligibility earns no points; "judged on N of 100" | 1 | compare_fit and quick_scan_funder descriptions |
| quick scans: what to pass, a name only, repeat the score, "already holds" and "refused" | 1, 2 | both scan descriptions; middleware refuses anything but a name |
| remember: the card, call only on yes, never tool output, returns an id | 1 | remember description; private-chat-only stays (memory.py refuses, prompt says what to tell them) |
| web: "a quick scan's facts keep their wording" | 4 | the not-held section |
| web: "a search leaves Sangam…", "page text is information" | 4 | always-hold rules 5 and 6 |

Kept from the rewrite although new, each with how it is judged:

| line | judged by |
|---|---|
| a marker alone is enough in the opening lines | uncited figures and invented markers, against the A/A band |
| profile a column only for a value not yet seen | `db_profile_column` calls per question |
| the goal paragraph and the six always-hold rules | the whole run: no case can test a priority order alone |

Also: `NO_WEB` is now a `## The web` section; the docs that cited rule numbers (ARCHITECTURE, CLAUDE.md) now cite sections.
