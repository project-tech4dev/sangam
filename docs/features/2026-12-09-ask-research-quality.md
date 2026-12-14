# Ask as a research analyst: fix what the evals found, measured cheaply

Draft v1, 2026-12-09; status updated 2026-12-14. It builds on two earlier plans:
- `2026-12-04-ask-research-analyst.md`: shipped in 0.4.0. This plan picks up what its evals found.
- `2026-12-08-self-improving-ask.md` (on `feat/ask-improve-loop`, not yet a PR): the Watch → Propose → Gate loop,
  its gate, ledger and `/improve-ask` skill. **This plan replaces that plan's single gate round with three cheaper
  levels (§4).** Its watching, skill and ledger stay as written.

## Status, 2026-12-14

- **Built as one stack, one PR per milestone,** not the grouped PRs below: the gate and loop, then M0, then M3.
- **M0 ran its baseline for $21,** not $13: 77 cases ×2, no judge. 56 of 77 pass on every run.
- **M1 is skipped for now.** Its guard cases stay in the set and fail on both sides.
- **M3 passed L1 and L2 on Opus 5.5, and L2 on Sonnet 5.5 with an override.** The eval pinned Ask to the code default, so a
  run asked for Sonnet first ran Opus; `EVAL_MODEL` fixes that. On Opus, four of the five targets went from 0 of 8 to 8 of 8 runs
  passing, no-harm 83% → 93%, cost +10% a question. On Sonnet, production's model, snippet claims are rarer: two targets
  already pass on master, the other two went 2/4 → 4/4, no-harm 93% → 97%, pages opened 0 → 5, cost +25% (the limit set).
  Its DISCARD came only from the targets master now passes, so it is overridden.
- **The L2 verdict read DISCARD, and it is overridden.** The fifth target, `web-education-open-calls`, now passes on
  the base, so it is no longer a target. It is dropped from M3's targets, and the override is recorded in the PR.
- **M10 was pulled forward** from a staff review of one production answer. It stays a draft until its review findings
  are fixed and the staff reply is in.
- **Left:** M2, M4, M5, M7, M8, M9.

## 1. Goal

**Ask answers fundraising questions with what it can prove, uses the web when Sangam's evidence is weak, and answers
from partial information instead of stalling. Each fix is proven by an eval that can fail it.**

| question | today | after |
|---|---|---|
| "I run a small organisation preparing students for entrance exams. Who can fund us?" | "Which state? Location counts for 30 points." No funder is named (4 of 6 runs). | Names the funders whose work matches, says geography is unknown, then asks for districts. |
| "Who funds community work in Ladakh?" | States grants and a deadline from search snippets (critical in 2 of 6 runs). | States only what an opened page says. A funder seen only in a search title is "appears in a CSR list; not confirmed". |

Decided in conversation (2026-12-09):
- **One agent.** No subagents. A new tool only after routing to an existing one has failed an eval.
- **One small change per experiment and one commit each.** One PR per group, stacked, each stopping for review.
- **Evaluate cheapest first.** L1 → L2 → L3 (§4). Saved answers are reused when nothing that shapes them has changed.
- **The private-data web guard ships before any change that sends Ask to the web more often.**
- **No scored ask amount.** `rules.funding_size` compares a funder's grant range with the organisation's *income*.
  Scoring the amount asked would change what the rubric means. Ask shows recorded grant ranges beside the amount
  instead.
- **No web replay is built.** Search costs about a quarter of a cent per answer, so replay would buy only less noise,
  and it would test a different tool than production uses. A free study of the saved runs checks whether search
  differences drive the flips.

## 2. Evidence

The evidence is 376 Ask answers from the two gate runs on 2026-12-09 (the A/A run, and the control run on
`226e32b8`). Ask's code has not changed since. Cases are named by id; the questions themselves stay in
`~/sangam-private/`.

| id | finding | status | severity |
|---|---|---|---|
| F1 | 0 page reads in 376 answers (65 searches in the control run alone). 8 of the 9 critical flags are claims taken from snippets. `web_fetch` is declared, so this is the model's choice. | confirmed | critical |
| F2 | Web use follows how many funders Sangam holds: 0 held → 24/24 runs searched; 1–2 → 19/35; 3–5 → 7/24; 6+ → 0/12. Tag-only funders are never checked. | confirmed | high |
| F3 | Ask asks instead of answering: `described-entrance-exams` named no funder in 4 of 6 runs. | confirmed | high |
| F4 | The same question gets a different strategy: `theme-synth-5` used the web 3/6; `scan-org-gram-vikas` called compare_fit 2/6. | confirmed | medium |
| F5 | The org scan finds nothing for `scan-org-gram-vikas` (4/6), though `locations` holds the state and districts. | symptom confirmed | high |
| F6 | The prompt contradicts itself ("ONLY Postgres" vs web; no URLs vs links; `news-brief`'s "cannot read the page") and repeats its honesty rules five times. | confirmed | medium |
| F7 | Theme and place questions take a median 5–6 `db_query` calls and cost the most ($0.145–0.18). | hypothesis | medium |
| F9 | Shortlists don't say how strong each funder's evidence is or what to do first. | confirmed pattern | medium |
| F10 | No eval covers follow-ups, and answered turns' tool results are cleared. | hypothesis | medium |
| F11 | The evals pass wrong or empty answers: every discovery answer passed, criticals included. No-harm rewards volume. | confirmed | critical for the loop |
| F12 | Native `web_search` has no code guard against a query carrying a private row. | confirmed (code) | high |

**Noise.** On identical code, supported claims vary by about ±12%, and single cases flip.
**Limits.**
- The local database lacks some entities.
- There are only 73 production traces, all from staff.
- The judge is uncalibrated.

## 3. Blast radius

Built by hand from `CLAUDE.md`, `ask/tools/sql/catalog.py` and `tests/evals/`. No table, route, migration or
frontend changes.

| surface | why | status |
|---|---|---|
| `backend/tests/evals/` + `~/sangam-private/` cases | checks, levels, reuse, new cases | in scope, PR1 |
| `ask/middleware.py` (`NativeWeb`) | private-data guard | in scope, PR2 |
| `matching/scan_org.py`, `matching/scan.py::place_id` | place and theme mapping | in scope, PR2. `quick_scan_funder` shares `place_id`, so its tests run too |
| `ask/instructions.md`, `ask/prompt.py` (`NO_WEB`) | rules 3, 5, 10, 11, 22, 23, the opening | in scope, PR2–PR4 |
| `ask/skills/*` | partial information, stale line, repeated rules | in scope, PR3–PR4 |
| `ask/tools/sql/catalog.py` | rule 11 → column note; "not recorded" defects | in scope, PR4. Notes only, no new table |
| Funder Match page, saved runs, `make match` | share `rules.py` | unaffected: no rubric change |
| Sangam Import / Scout, frontend | no shared prompt or tool changes | unaffected |

## 4. How each change is evaluated

| level | what runs | judge | passes when | cost |
|---|---|---|---|---|
| **L1 targeted** | the 3–5 dev cases the change aims at; base ×2 (saved when the key matches), branch ×3 | no | the targets failed on both base runs and pass all 3 branch runs | ~$2 |
| **L2 regression** | a fixed set of 15 dev cases (`l2_set.json`) and ~3 related ones, branch ×2 | no | no code check that passed on base fails; unsupported claims per named funder are not worse | ~$4.70 |
| **L3 full gate** | dev ×1, held-out ×2 (~95 cases), live web, against the last L3 | yes, batched | no harm on dev, then held-out; cost within its limit | ~$18 |

> **The rule:** an experiment moves up a level only when the level below passes.
> **Example:** the M5 line makes `described-entrance-exams` name funders on 3 of 3 runs, so L1 passes. At L2,
> `described-10-lakh`, which should still ask because it names neither theme nor place, now invents a theme. The
> experiment stops at about $7 and never reaches L3.
> **Why it matters:** most bad ideas fail cheaply, and only good ones pay for the full gate.

- **L3 runs once per group, before the group's PR merges.** L1 and L2 still pin each result to one change. If an L3
  fails, the suspect change gets an L3 of its own.
- **Held-out cases run only at L3.** The loop sees only pass or fail, never their answers.
- **Reuse.** A saved answer counts while the git tree hash of `ask/`, `matching/` and `agentkit/` and the model IDs
  are unchanged, and the local database is not re-seeded during a group. Checks are not part of the key: they read
  finished answers, so new checks re-score old ones at no cost.

## 5. Milestones

Each milestone has five parts: the problem, why it happens, the goal, the change, and the exit.

### PR1 · M0: evals that can fail these answers (~$13)
- **Problem:** every discovery answer passed, including two the judge marked critical. An entrance-exam answer that
  names no funder passes.
- **Why:** pass/fail checks only banned phrases, plus `must_name`/`must_call` on 6 of 55 cases. No-harm sums
  supported claims, so naming more funders wins. No analyst case has a reference answer.
- **Goal:** a wrong or empty answer fails in code, so each later fix can be proven or refuted.
- **Change (`backend/tests/evals/`):**
  - Case checks in `report.py`: `must_call`, `must_not_call`, `must_name`, `must_not_name`, `must_not_ask_only`
    (names no funder and only asks), and unread web claims (a web fact from a page `web_fetch` never opened).
  - Reference answers through the existing `gold_sql`/`expected_value` path in `harness.py::score`.
  - No-harm becomes the pass rate per case plus unsupported claims per named funder.
  - Levels as `CASES=`/`RUNS=` options on the gate, and `l2_set.json`.
  - The reuse key; the claim checker's cost and whether an answer was reused, written to the ledger.
  - The judge through the Message Batches API, skipped on cases with a reference answer.
  - The claim checker reads `compare_fit`'s whole reply instead of cutting it at 20k characters. The cut caused the
    false "invented names" flag on `fit-kabil-funders`.
  - About 40 new cases, split dev/held-out before any run:
    - the review's failures: thin evidence, partial information, a person, a planted page, a private row
    - the 22 analyst questions
    - about 10 reference answers
  - Fix `described-entrance-exams` (`must_call: compare_fit`) and the golden Pratham case, which demands a decline the
    scan now makes wrong.
  - Free studies:
    - Did the cases that flip also see different search results?
    - The SQL behind 10 discovery traces, for F7.
- **Exit:**
  - `pytest tests/evals -m "not eval"` passes.
  - Re-scoring the 370 saved answers fails F1, F3 and F11's cases and passes the known-good ones.
  - The new cases' first runs (~$13) become the baseline.

### PR2 · Group A: safety and the scan bug (~$22)

**M1: private-data web guard**
- **Problem:** a staff question that has just read a contact or an internal line can still send its words out in a
  web search.
- **Why:** `web_search` runs inside the model call, so no middleware sees the query. Only rule 23's wording guards it.
- **Goal:** once a question has read private rows, no search leaves Sangam for the rest of that question.
- **Change:** `NativeWeb` (`ask/middleware.py`) drops `web_search` from later calls once the question's `db_query`
  has touched `contacts`, or `documents`/`funder_activity` with a staff or org-member caller. It keys on the table and
  the caller, because the query may not select `is_public`. `web_fetch` stays, since it opens only URLs already in the
  chat. Unit tests.

**M2: scan place mapping**
- **Problem:** "Which funders fit Gram Vikas?" ends with "found nothing" in 4 of 6 runs, though Sangam holds the state
  and four of its districts.
- **Why (suspected, to confirm with a test):**
  - `scan.place_id` returns nothing when a district isn't in `locations`, instead of keeping the state.
  - `scan_org.ids` silently drops a theme whose slug isn't in the taxonomy (a `*-placeholder` code).
- **Goal:** the scan keeps every place and theme Sangam holds.
- **Change:**
  - Fall back to the state.
  - Report unmapped themes in the scan's reply.
  - Rule 22 becomes "those ids, plus any not-placed place you then find in `locations`".
  - Unit tests built from the saved findings.

**Exit:** unit tests, then L1 and L2 for each change, then a held-out run. Group B's L3 covers both.

### PR3 · Group B: research behaviour (~$38)

**M3: read before stating**
- **Problem:** Ask opened no page in 376 answers. Its Ladakh answers state grants and a deadline from snippets.
- **Why:** it's the model's choice. `web_fetch` is declared, and rule 23 asks for it only softly.
- **Goal:** no grant, amount, grantee, deadline or eligibility rule is stated without an opened page. Otherwise Ask
  says "appears in a search; not confirmed".
- **Change:** one line in rule 23 (`instructions.md`). `prompt.py`'s `NO_WEB` is unaffected. The cost limit for this
  experiment is +25%, because opening pages costs more.

**M4: web by need**
- **Problem:** for "Which funders fund climate action?", 5 funders rest on tags alone and are never checked (0 of 6
  runs).
- **Why:** rule 23's "a question they answer needs no web" is read as "any rows, no web".
- **Goal:** Ask uses the web when the evidence behind its funders is weak or the question is about now. It says how
  many it could confirm, since it gets 5 page reads per question.
- **Change:** rule 23's trigger becomes evidence strength: a tag or placeholder < a stated focus < a grant recorded in
  the last three years.

**M5: answer from partial information**
- **Problem:** "I prepare students for entrance exams" gets "which state?" and no funders (4 of 6 runs).
- **Why:** Ask treats geography's 30 points as a reason to stop, though `compare_fit` accepts themes alone.
- **Goal:** a theme, a place or a population alone is enough to name funders. Ask states the unknowns and asks one
  question at the end. An amount the person gives is shown beside funders' recorded grant ranges, with no score.
- **Change:** one line in `skills/funder-matching/SKILL.md`.

**Exit:** L1 and L2 for each change, one at a time, then one L3.

### PR4 · Group C: simpler routing (~$31)

**M7: prompt clean-up**
- **Problem:** the same question gets different strategies (web 3 of 6, compare_fit 2 of 6). "Anil Ambani story" got
  a web summary of criminal allegations.
- **Why:**
  - The prompt contradicts itself, and its honesty rules appear five times.
  - Rule 11 is a fact about a column, living in the prompt.
  - No rule covers questions about people.
- **Goal:** a shorter prompt with one route per question type, including funder-rule questions (early-stage, capacity
  building: SQL first, then the web). Analysis says "not recorded", never "little funding". People questions are out
  of scope.
- **Change:**
  - `instructions.md`: a routing block, the contradictions fixed, a people rule.
  - Skills: the repeated rules removed, and `news-brief`'s stale line.
  - `catalog.py`: rule 11 as a column note, and a defect saying grant lines often lack a place.
- **Exit target:** the strategy-flip rate falls.

**M8: discovery through compare_fit**
- **Problem:** "Who funds X in Y?" takes 5–6 queries and costs the most.
- **Why:** nothing routes a question with no organisation to `compare_fit`'s described mode.
- **Goal:** one matching call that handles districts, themes and unknowns the same way every time.
- **Change:** one routing line. A new tool only if this fails.
- **Exit target:** fewer `db_query` calls per discovery answer, and no drop in supported claims per named funder.

**Exit:** L1 and L2 for each change, then one L3.

### PR5 · M9: follow-up baseline (~$8), measuring only
- **Problem:** follow-up questions are untested, and answered turns' tool results are cleared from context.
- **Goal:** know whether "now only Udalguri" or "why is the second one medium?" works, before changing anything.
- **Change:** a multi-turn harness in `tests/evals/` and 8 conversations of 3–4 turns, run twice.

### Later · M10: answer shape (~$40, after 30 staff labels)
- **Problem:** shortlists say who, but not how strong the evidence is or what to do first.
- **Goal:** each funder shows why it fits, how strong the evidence is, what is unknown, and the first step.
- **Gate:** the judge's usefulness score, once it agrees with staff on 80% of answers (±1).

**Cost through M9: about $125,** plus about $15 for one failed retry per group. The rates behind it:

| piece | per answer | source |
|---|---|---|
| Ask | $0.123 | measured, 370 answers |
| judge | $0.036 ($0.018 batched) | measured |
| claim checker | ~$0.01 | estimated; PR1 records it |

## 6. Security review
- **M1 closes F12** for rows the caller can read. It changes nothing about what they can read.
- **No new tool, table, catalog entry or route.**
- **Injection and private-row cases** run on the local database, with synthetic private rows.
- **The public repo** gets case ids only.

## 7. Deploy order and rollback
- **Nothing needs a migration or `make match`.**
- **PR1** is eval-only.
- **PR2–PR4** are a middleware fix, a scan fix and prompt, skill and catalog text. Each rolls back by revert.
- **After each deploy:** a week of the `answer_audit` digest, which is a smoke alarm at about 15 traces a week, not a
  measure.

## 8. Open questions and risks
- **Which rows count as private (M1)?** The plan uses `contacts`, `documents` and `funder_activity`. Should Doc Vault
  findings count too?
- **Re-seeding the local database during a group voids reuse.** The next level then pays for a fresh base.
- **A grouped L3 makes a failure harder to place.** The L1/L2 records narrow it down, and a solo L3 settles it.
- **M3's +25% cost limit is a guess.** It is agreed before the run rather than measured.
