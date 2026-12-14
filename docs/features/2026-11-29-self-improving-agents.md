# Self-improving agents: a reliable improvement loop, Scout first

## Context

Finding why an agent underperforms is manual today. Edelweiss (trace `1321e019…`) took an hour of trace reading to
show two things:
- The CSR figure was in the search provider's raw output but hidden from the model.
- The coverage report called "blocked" "not attempted".

Those fixes became #517 and PR #518.

v1 of this plan automated "trace → PR → replay". It does not yet survive a critical review:
- Its headline could rise on wrong facts.
- 3 runs on 10 funders could pass noise as a gain.
- It found only the failures we already knew.
- It forgot what it tried.
- It counted merged PRs as success.

v2 fixes those, and stays small by reusing what exists.

v3 (6 Dec) follows an outside review and the trace pull of all 4,295 production researcher runs (10 Oct – 3 Dec).
It changes six things:
- **A verified figure must also mean what it is saved as.** It must be the right field, the right unit and add up.
- **A daily health check**, apart from the weekly loop.
- **A keep rule for fixes that target one failure.**
- **Incomplete replays never earn "keep".**
- **The replay time limit matches production.**
- **The budget check uses the latest cost.**

Section 2 lists what v3 deliberately leaves out.

**What already exists, from reading the code:**
- Langfuse readers: `scripts/jev_replay.py` uses `observations.get_many`, and `scripts/audit_review.py` uses raw v2 observations plus an annotation queue.
- `tests/evals/experiment.py`: Langfuse dataset experiments with `run_name` = branch-sha-RUN and numeric scores.
- `tests/evals/import_harness.py`: `run_import`, `ToolCalls`, and a 900 s timeout.
- `research/contract.py::quoted_only`: numbers that appear only inside quotes.
- `reading/fetch.py::archive_page` and `snapshots.py`: archived page text.
- `deploy/aws/deploy.sh`: records the deployed sha in `deployed.txt`, but prod traces carry no `LANGFUSE_RELEASE`.
- The funder pool: `funder_pool`, one `ingest_runs` row per funder, sessions `funder-pool-*`, no batch id.

## 1. Goal

**Make Scout measurably better in production every month, where "better" means more correct facts per funder, not
more PRs, and learn from every experiment, whether it worked or not.**

**Success criteria, all measured on production pool traces before vs after a release:**

| Measure | Baseline (M1 measures it) | Target in 8 weeks |
|---|---|---|
| **Verified CSR years:** asked fiscal years with a CSR figure that passes all the fact checks (§3), including the meaning checks | below the raw rate: 38% of saved funders since 27 Nov have any CSR-year figure | +15 points |
| **Wrong-fact rate** on the answer key, graded at each replay | measured in M2 | not higher than baseline |
| **$ per verified CSR year** | measured in M1 | falls |
| **$ per funder** | $0.48 median on 2 Dec | ≤ $1.10 |
| **Failing runs explained** by a known pattern | measured in M1 | ≥ 80% |
| **Experiments confirmed in production** | — | tracked, no target, because honesty matters more |

Merged PR count is not a success measure.

## 2. What v1 got wrong, and the fix

| Gap | v1 | v2 |
|---|---|---|
| **Accuracy** | headline "cited CSR figure" counted any number, even the parent company's (the Edelweiss BSE snippet) | headline counts only *verified* figures (§3); a 10-funder answer key hard-gates wrong facts; a weekly human sample in production |
| **Noise** | mean gain > spread, 3 runs | paired per-funder comparison plus a consistency rule, an A/A test to measure noise, and a known-good change (#518) as positive control |
| **Overfitting** | fixed 10 funders forever | the proposer never sees replay output (one shot per hypothesis); 3 of 10 funders rotate monthly from fresh failures; production is the final judge |
| **Unknown failures** | predefined checks only | weekly error analysis on *unexplained* failures; new categories become checks only after a person confirms them |
| **Root cause** | "read 3 traces" | a required root-cause chain with trace evidence; the "available vs shown" check (raw tool output vs what the model saw) is built in |
| **Memory** | none | an experiment ledger, one GitHub issue per experiment, read before proposing; a discarded idea can't return without new evidence |
| **Generality** | a profile framework for 3 agents up front | Scout end to end; Ask copies it; shared code is extracted only when Ask needs it; the Pitch stub is dropped |
| **Cost and credentials** | a budget check against Langfuse | a dedicated Anthropic workspace key with a hard spend limit, split credentials per workflow, and a pre-flight plus in-run cap |
| **Success** | 3 merged PRs | production before/after by release |

**What v3 adds, from the review and the 4,295-run pull:**

| Gap | v2 | v3 |
|---|---|---|
| **Verified isn't correct** | the 4 checks pass "obligation ₹10 crore" saved as spend, because the number is in the quote | meaning checks (§3, 5–7): field word, unit, arithmetic. The judge flagged "value differs from its quote" in 1,187 runs |
| **Monitoring** | weekly only | a daily health check that can pause the pool. On 3 Dec, 840 runs had a 1.5-minute median and 6 facts, and nothing stopped them |
| **Targeted fixes** | "positive on 6 of 10" rejects a fix that solves 3 funders and harms none | gain on the funders with the target pattern, plus no harm on the rest |
| **Incomplete replays** | not stated | a timed-out or budget-stopped case is missing, never zero; too many missing makes the verdict inconclusive |
| **Time limit** | replay 2,100 s | 1,800 s, the pool worker's `RUN_TIMEOUT_SECONDS` |
| **Budget** | pre-flight uses "last mean cost" | it uses the 80th-percentile cost over 7 production days, on the replay funders' own history; a 5-run rerun that would pass $100 runs fewer funders |

**Left out on purpose:**
- **Memory Scout writes for itself** (per-host or per-funder) stays a future item. A page can plant "always trust site X". Learnings land as reviewed changes instead, and most of the mechanism exists already: the source registry, and the one-hour skip of a host that fails twice.
- **Three evaluation sets** wait for #448's 30-org sheet; the rotating 3 of 10 stays.
- **A production canary or shadow run** waits; one EC2 instance runs one version at a time.

## 3. Design

```
 ┌─ Claude scheduled task, weekly (Mon): runs `make improve-report` from master's code ───────────┐
 │ improve/traces.py ─▶ improve/facts.py ─▶ improve/metrics.py ─▶ improve/checks.py ─▶ report     │
 │  reader (jev_replay)   verify each saved    verified CSR years,    known patterns         │     │
 │                        figure from the       $/funder, refusals…    + UNEXPLAINED list ───┘     │
 │                        trace itself                                                             │
 └──────────────────────────────────────┬──────────────────────────────────────────────────────────┘
                                        ▼
 ANALYST task (holds the Langfuse key), prompt = .claude/skills/improve-scout/SKILL.md (by hand with /improve-scout too)
   1. read the ledger (closed `improve-experiment` issues written by the owner or a maintainer; any other author is ignored, and so is any comment not by the owner, a maintainer or the replay workflow)
   2. error analysis: open-code ~15 unexplained traces → candidate new patterns → you confirm
   3. pick the top pattern by verified-years lost, write a sanitised evidence brief (root-cause chain, no trace text)
   4. write the ledger entry (hypothesis, expected move, evidence brief) into the task's own session output, which is private. It creates no issue and applies no label: you read it, open the issue from the template and apply `improve-ready` yourself
                                        ▼
 PROPOSER task (one GitHub App token, no Langfuse), prompt = .claude/skills/improve-fix/SKILL.md, fires only when you label an issue you wrote `improve-ready`
   5. read that issue and the repo → ONE change in a worktree → draft PR
                                        ▼
 replay.yml, dispatched by a person on the PR's `claude/` branch (environment `replay`, required reviewer, eval-only keys)
   `run` jobs: 10 funders × 3 runs × {base, branch} as Langfuse experiments → `compare` job (master's improve/compare.py, no branch code) → a no-keys `verdict` job posts the verdict on the PR and the ledger issue
                                        ▼
 You merge or close → deploy (by hand; deploy.sh now sets LANGFUSE_RELEASE)
                                        ▼
 2 weeks later the report compares production before/after that release → you record it in the ledger issue: confirmed | not confirmed | revert
```

**Verified fact (`improve/facts.py`, pure, computed from the trace alone, so CI needs no Storage):** a saved CSR figure
counts only if all of these hold:
1. its number appears in its own quote;
2. the quote appears in text a tool returned in that run: `read_page`, `read_document_pages`, a search excerpt, or a `read_file` of an evicted result or an already-read page. Traces clip every string to 4,000 characters (`MAX_IO_CHARS`), so a quote deep in a long page or PDF is not in the trace. The save tool already holds the full text the run read, so it writes a `quote_in_read_text` flag on the save span, and `facts.py` reads that flag, not the clipped text. `facts.py` applies one rule to every trace, with no branch on the environment tag: where the tool result was under the cap, the clipped text is complete, so `facts.py` matches the quote itself and ignores the flag; the flag is used only for a result that was clipped. That keeps replay and production measuring the same thing. A replayed branch can still write a false flag on a clipped result, and the diff review before approval is the control for that, as it is for forged eval traces (section 4). M1 tests that a flag claiming a quote that is absent from a complete result is ignored;
3. that source names the entity (name or CIN), not only the parent;
4. its fiscal year matches the year asked;
5. **the field word sits by the number:** a spend's text says "spent" or "expenditure", an obligation's says "prescribed", "obligation" or "2%". So "obligation of ₹10 crore" saved as `spent_on_projects` fails;
6. **the unit matches the text:** "Rs. 258.16 Lakhs" needs `unit: "lakh"`;
7. **the parts add up** where all are present: projects + overheads + impact assessment = total spent, within rounding.

Checks 1–4 say the number exists in the source; 5–7 say it means what it is saved as. Neither proves the figure is
true, which is the answer key's job. The report shows the rate after 1–4 and after 1–7, so the gap between them is
visible. If any fails, it counts as **unverified**. Unverified figures are a counter-metric that must not rise, so a change
can't raise the headline by saving loose numbers.

**Metrics and checks are one place, from traces.** The weekly report, the replay verdict and the production
confirmation all call the same `metrics.py` on traces: production uses env `production`, replay uses env `eval`. The
proposer may not edit any of these:
- `improve/`
- `tests/evals/`
- `research/{coverage,contract,judge}.py`
- the workflows

CODEOWNERS and an architecture test enforce this at merge and in CI, and `replay.yml` refuses any PR that touches a path in this list (the workflows included), so replay never runs a branch that edits its own scoring.

**Verdict rule (`improve/compare.py`, code).** Runs are paired per funder (base vs branch, 3 runs each). Each
experiment names its **target funders** up front: the replay funders that show the pattern in base runs. Keep only if
all of these hold:
- (a) on the target funders, the mean verified-years gain is above the A/A noise band, and it is positive on most of them, so one funder can't carry it;
- (b) on the other funders, verified years are not lower beyond the noise band (no harm);
- (c) wrong facts on the answer key are not higher;
- (d) unverified figures, $/funder and refusals are each within their own noise band.

**Incomplete runs.** A case that times out or is stopped by the budget is *missing*, never counted as zero facts or as
a pass. If more than one case in ten is missing on either side, the verdict is inconclusive. Replay runs use the pool
worker's 1,800 s limit, so a replay can't win on time production never gives.

Otherwise the verdict is **discard**. Anything borderline is **inconclusive**: rerun once at 5 runs, then discard.

**Answer key (the smallest version of #448).** For the 10 replay funders, a person records the true:
- CIN,
- CSR obligation and spend for each asked year,
- implementing agency.

That's about 3 hours, done once. The replay marks each saved fact right, wrong, missing or not-checkable. The answer
key is versioned, and only a person edits it, in its own PR.

**Production accuracy sample.** Each week, 20 newly saved verified figures go to a Langfuse annotation queue,
"Scout fact check", using the `audit_review.py` mechanism. A person marks each right or wrong. Its job is to **find**
wrong facts the checks miss, and to test the verified-fact rule. It can't prove accuracy held: at a true 10% wrong,
20 facts can't tell 10% from 20%. So the answer key, not the sample, gates a change. A wrong fact the sample finds
becomes a candidate pattern for error analysis.

**Daily health check (`make improve-health`, code, apart from the weekly loop).** Once a day it reads the last 24 hours
of pool traces and compares them with the 7 days before:
- median minutes per run;
- median facts saved;
- share of saved funders with a CSR year;
- the judge's completeness mean;
- the share of runs with no accepted save.

If the median run falls below 3 minutes or the judge's completeness mean below 2.5, it pauses the pool and
posts a fixed-template alert (counts and the category names it paused). A person resumes it.

Where it runs and what it holds: a scheduled Actions job from master (`health.yml`, daily), with the report job's Langfuse key (same limits as the key fallback in section 4) and `issues: write` for the alert issue. The pause reuses the switch the worker already honours: `funder_ingest_settings.enabled`, which the worker reads before it claims a job. The job sets `enabled` to false on the categories that are on and names them in the alert; a person resumes by setting those back to true, so a category an operator had already turned off stays off. The job gets one dedicated database role: `SELECT (category, enabled)` and `UPDATE (enabled)` on that table, nothing else. The table has row-level security with a SELECT-only policy, so the M1 migration also adds a SELECT and an UPDATE policy for that role alone. There is no worker change. A test on CI Postgres proves the role can turn off enabled categories and can't touch any other column or table. The first production run does the pause inside a transaction it rolls back and checks the row count, so a pause that matches zero rows fails loudly.

3 Dec is the test case: 840 runs, a 1.5-minute median, 6 facts, CSR years found for 67 of 834 funders, and a judge mean of 1.96. $282 was spent with nothing paused.
Monitoring says something broke; the weekly loop says what to improve. They stay separate.

**What a learning becomes.** Every confirmed pattern ends as one reviewed change, of the narrowest kind that fixes it:
- a **source registry entry**, e.g. registry copies that answer 403: zaubacorp, thecompanycheck and tofler gave 2,904 of 5,399 production 403s;
- a **skill line** in `skills/research/*`;
- a **code check** in `improve/checks.py`;
- a **code fix**, e.g. #518's "available vs shown".

Scout writes no memory for itself in this plan: a lesson enters only through a PR a person reads (section 7).

**Error analysis, so we find what we don't know yet:**
- Each week the report lists failing funders that no check explains.
- `/improve-scout` reads about 15 of them and writes open notes: what was tried, what was available versus what was shown, and where it went wrong. It proposes candidate categories.
- A person confirms or rejects each one. Confirmed ones become code checks in a separate PR.
- "Failing runs explained" is tracked, so we know when the checks have gone stale.

**Ledger: one GitHub issue per experiment, label `improve-experiment`.** The label is applied by a person, never by the issue template, and only issues written by the owner or a maintainer count as entries. Of an entry's comments, only those by the owner, a maintainer or the replay workflow are read; each ledger issue is also locked when it closes, so outsiders can't add to it. Fixed template:
- pattern;
- evidence brief: a sanitised root-cause chain made of step names, tool names, counts, error codes and trace ids, with no page or trace text (the hand-off to the proposer; a person reads it before opening the issue);
- hypothesis and expected move;
- change PR;
- replay table and verdict;
- production result;
- what we learned.

Closed issues are the memory. The analyst reads them in step 1 and may not propose a discarded hypothesis again
without naming new evidence in its brief; the proposer does not read closed issues. The repo is public, so issues hold
only counts, ids and pattern names: no trace text, emails or org names. Code enforces this, not the model: the weekly
report is filled from a fixed template by `improve/report.py` (counts, ids, pattern names only) and a person posts it as the report issue (in the key fallback in section 4, the report job posts the same template instead). GitHub issues
have no draft state, so the analyst never creates one: what it writes in its own words stays in its private session
output until a person posts it. The proposer's PR is opened as a draft. No task posts free text from a trace to a
public place.

**Generalising without a framework.** The shared pieces are only:
- the trace reader,
- the verdict rule,
- the ledger template.

Scout-specific pieces are `facts.py`, `metrics.py` and `checks.py`. Ask (M5) copies the Scout shape and pulls shared
code out only when there are really two users of it.

**Where the code lives (my call):** `backend/app/improve/`, as a new group with one line in CLAUDE.md's layout.
- Why: checks need an importable, unit-tested package, and piped scripts can't import siblings.
- `app.main` never imports it; an architecture test pins that.

**Where each part runs, and why:**

| Part | Runs on | Why |
|---|---|---|
| Report and error analysis (the **analyst**), and a separate **proposer** | **Two Claude scheduled tasks** (claude.ai/code, `/schedule`): the analyst on a weekly cron Monday, the proposer on a GitHub event when a person labels an issue `improve-ready` | The analyst reads traces and holds the Langfuse key; it cannot create issues or labels. The proposer holds no secret but its GitHub App token: it reads the evidence brief a person copied into the issue and opens code PRs. Each run is a fresh clone of master, so it scores with code it can't change. It opens PRs on a `claude/` branch, uses subscription usage rather than an API bill, and can also fire on a GitHub event. |
| Replay | **GitHub Actions** `replay.yml`, dispatched on the PR's branch | Real Scout runs need about 6 × 80-minute jobs, Postgres, and API keys. A scheduled task caps commands at 10 minutes (30 in the background), pauses when idle, and doesn't document a total run limit. Actions gives 6-hour jobs, a matrix, and a required reviewer. |
| Merge, deploy | A person | — |

Keeping the replay out of the scheduled task is also maker/checker separation: the session that writes a fix never
runs the test that judges it.

Caveats:
- Scheduled tasks are a research preview.
- A task that runs as the account owner's GitHub identity can't be told from a person, and a branch ruleset can't single out one session of the owner. So the proposer pushes as its own GitHub App, installed with contents and pull-requests write only (no issues, labels, actions or deployments). One ruleset covers every ref except `claude/**` with Restrict creations, Restrict updates and Restrict deletions all on. Its bypass list names every human push role (Write, Maintain, admin) but not that App, so the App can't create, change or delete any other branch and maintainers can still push and merge. A second ruleset restricts tag creation, updates and deletion with the same bypass list, so the App can't push a tag such as `origin/master`; `deploy/aws/deploy.sh` also checks out `refs/remotes/origin/master` explicitly when given no ref. The first run tests the App's branch and tag creation, deletion and update outside `claude/**` and a non-owner maintainer's push. The App's installation token expires after an hour, so it is minted outside the session, by a small Actions job from master that holds the App key, and attached as the task's network secret for github.com only. That token is the proposer's one secret. If that path can't be set up, the proposer isn't scheduled and a person runs `/improve-fix` by hand. The App is not a maintainer or a `replay` reviewer, and the label trigger checks that the person who applied `improve-ready` is a maintainer. The analyst gets no GitHub write access at all, and the first run checks that. If that can't be set, the analyst isn't scheduled: a person runs `/improve-scout` by hand, as in the key fallback below.
- Whether a Langfuse public+secret key pair works as a "username and password" network secret is checked on the first run.

## 4. Cost and security

- **Credentials are split by workflow:**
  - The **analyst task** gets the prod Langfuse key only, as a *network secret* for cloud.langfuse.com. The proxy attaches it, so it never enters the VM's env or files. It gets no Anthropic, Tavily or DB key. Network access is Limited, with cloud.langfuse.com added.
  - The **proposer task** gets no Langfuse access and no secret but its short-lived GitHub App token (section 3, caveats), and it can't be given more: it is a separate task from the analyst, so the session that writes a fix cannot write the data that scores it. It reads only the body of the issue a person labelled `improve-ready` (its evidence brief) and the repo. It ignores that issue's comments and refuses an issue whose author is not the owner or a maintainer. It runs only after that label, never on the weekly cron.
  - Langfuse keys are project-wide, so the analyst's key counts as write-capable (scores, ingestion, the annotation queue) unless the network secret can be limited to read calls. The first run checks this. If it can't be limited, the analyst is not scheduled and gets no key. The report runs as a deterministic Actions job with the key and posts its fixed-template counts as the weekly report issue (`issues: write`, nothing else). Error analysis and the evidence brief then move to you: run `/improve-scout` by hand in a local session with your own Langfuse access.
  - The **replay** gets a dedicated Anthropic API key in its own workspace with a hard monthly spend limit (the real backstop), plus its own Tavily key and the Langfuse key, writing only env `eval`.
  - **The health check** gets the report job's Langfuse key and one database role that can read and update `funder_ingest_settings.enabled` only. **No other database credentials** anywhere: the replay uses CI Postgres.
- **Replay runs proposer-written code,** so the `replay` GitHub environment has a required reviewer. You read the diff before any key is exposed. The reviewer is a person, and the proposer App can't approve: it is not a reviewer and has no `actions` or `deployments` permission, so it can't dispatch a run either. "Prevent self-review" is off, because the one person who dispatches the run is also the one who approves it, and with it on that person could never approve. You dispatch with the SHA of the commit you read as a required `sha` input. Every `run` job checks out exactly that SHA, and its first step, which runs after the approval, fails the run if the branch head is no longer that SHA, so a commit pushed after the review never runs with the keys. Dispatching and approving are two separate steps after you read the diff; a second reviewer with the setting on would be the stricter alternative. The person dispatches `replay.yml` on the PR's `claude/` branch, never on master, and the `replay` environment accepts only `claude/**` refs. An Actions cache is scoped to the ref that saved it, so branch code can't poison master's cache, which `ci.yml` and the AWS image build restore. The workflow file on that ref is master's, because the App has no `workflows` permission and can't push a change to it, and a PR that touches any path in the off-limits list in section 3 is refused for replay. There are no fork triggers. The jobs come in three kinds. `run` jobs execute proposer code, hold the keys, have `contents: read` and nothing else, and upload raw results, so branch code can't comment on or edit the PR. A `compare` job runs no branch code and restores no cache: it makes a clean checkout of master, installs from master's lockfile with caching off, reads the experiments from Langfuse, computes the verdict numbers itself, and has no write permission. A `verdict` job has `issues: write`, which covers PR comments, and posts only the `compare` job's numbers in a fixed template; it reads no output or artifact from a `run` job. Branch code can still write env `eval` traces with the Langfuse key it holds, and a false `quote_in_read_text` flag on a clipped result, so the diff review before approval is the control for both. No automated part posts anywhere else, except the report job in the key fallback above and the daily health check's alert (each `issues: write`, fixed template); the production result is posted by you.
- **Budget:**
  - The workspace limit is $400 a month, which is the hard cap.
  - A pre-flight estimate refuses to start over the weekly $100. It multiplies cases × runs × sides by the 80th-percentile cost per funder over the last 7 production days, using the replay funders' own past runs where they have any. Cost per run is skewed and the total follows the mean, not the median, so the estimate never uses the median. The numbers are read by the report, not written here. A 5-run rerun is sized to fit the cap by running fewer funders, not by a lower estimate.
  - Each job stops starting new cases once its share is spent.
  - Spending plan: a Scout round about $66, a monthly A/A about $33, the answer-key replays inside those rounds.
- **Untrusted text:** traces and pages can carry instructions. The proposer treats them as data; its edits are bounded to allowed paths and always reviewed. Learned skill lines come only from confirmed patterns, never from copied page text.
- **PII:** the reader keeps an allow-list of trace fields and drops everything else, including `userId` (the caller's email), `version` (org names), `tags` and caller metadata. A unit test with an interactive trace asserts none survive. Committed fixtures are anonymised.

## 5. Blast radius (built by hand from CLAUDE.md, tests/evals, workflows, deploy.sh)

| Surface | Why affected | Status |
|---|---|---|
| `tests/evals/experiment.py` | Import gets its own dataset `import-replay` that reuses `run_name` and the score helpers | in scope; Ask's `ask-golden` names and scores unchanged, pinned by `test_run_stats.py` |
| `test_import_evals.py`, `TAG=import` canaries | Import runs as an experiment; per-case timeout honoured (1,800 s for replay, the pool worker's `RUN_TIMEOUT_SECONDS`) | in scope; canary checks unchanged |
| `deploy/aws/deploy.sh` and compose | sets `LANGFUSE_RELEASE=$sha`, so production traces are attributable to a release | in scope; one line plus a pre-deploy check that traces show the sha |
| `ci.yml` | `replay.yml` copies its Postgres, migrate and seed steps | unaffected |
| Agents, REST, SQL catalog | read-only use of traces; no table or endpoint | unaffected |
| DB role and `funder_ingest_settings` | the health check's role can read and update `enabled` and nothing else, through its own RLS policies; the worker already honours that column, so there is no new table and no worker change | in scope; a migration adds the grant; the first run checks the role's limits |
| Langfuse | `eval` runs, the annotation queue "Scout fact check" | in scope |
| GitHub | ledger issues, weekly report issue, `replay` environment, CODEOWNERS | in scope |

## 6. Milestones: essential (stacked PRs, stop for review after each)

#### M0: Design doc
- **Deliverable:** this document, committed before any code.
- **Acceptance:** you approve it.

#### M1: Measure (code only, $0)
- **Touches:** `backend/app/improve/{traces,facts,metrics,checks,report}.py`, the save tool's `quote_in_read_text` flag, `scripts/improve_report.py`, `.github/workflows/health.yml`, a migration with that role's grants and RLS policies, Makefile, deploy.sh, CLAUDE.md.
- **Tasks:**
  - [ ] the reader
  - [ ] the verified-fact rule, checks 1–7, with the rate reported after 1–4 and after 1–7
  - [ ] the Scout metrics, including $ per verified CSR year
  - [ ] the daily health check: `make improve-health`, `health.yml`, the role's grants and policies, the fixed-template alert
  - [ ] the known checks: available-vs-shown, own site blocked with no CSR portal tried, host failed twice, typed URL 404, refusal by field
  - [ ] the unexplained list
  - [ ] `make improve-report SINCE= UNTIL=`
  - [ ] `LANGFUSE_RELEASE` in deploy.sh
  - [ ] anonymised fixtures and unit tests
- **Acceptance:**
  - Over 27–28 Nov, the raw numbers match the known batch: CSR year 108/175, refusals 179/358, read_page fail about 32%.
  - The verified baseline is recorded.
  - Edelweiss is flagged by available-vs-shown.
  - The explained-failure share is reported.
  - The meaning checks catch a fixture where an obligation is saved as spend, and one where lakh is saved as crore.
  - A fixture with a quote past character 4,000 of a page passes check 2, and a true flag on a complete result that lacks the quote does not.
  - Replayed over 1–3 Dec, the health check stays quiet on 1–2 Dec and would have paused on 3 Dec.

#### M2: Trustworthy replay (~$100: A/A $33 plus #518 control $66)
- **Touches:** tests/evals (`replay.jsonl`, Import experiment, timeout), `improve/compare.py`, `answer_key.jsonl`.
- **Tasks:**
  - [ ] choose 10 funders from the M1 report, Edelweiss among them
  - [ ] a person writes the answer key
  - [ ] replay as experiment
  - [ ] paired verdict
- **Acceptance:**
  - A/A (master vs master) says **no change**, and the noise band is recorded.
  - **Positive control:** pre-#518 master vs #518 says **keep**, and Edelweiss gains verified years.
  - **Negative control:** a branch whose skill says "skip CSR" says **discard**.
  - **Targeted fix:** a change that helps only the target funders and leaves the rest alone says **keep**, under the target / no-harm rule.
  - **Incomplete run:** a replay with 2 of 10 cases timed out says **inconclusive**, never keep.
  - If a control fails, the gate is wrong; fix it before going on.

#### M3: Learn, the analyst and proposer tasks plus the ledger (one real round, ~$66)
- **Touches:** `.claude/skills/improve-scout/SKILL.md` (analyst) and `.claude/skills/improve-fix/SKILL.md` (proposer), both also runnable by hand; the issue template `.github/ISSUE_TEMPLATE/improve-experiment.md` (it sets no labels); two Claude scheduled tasks: the analyst (weekly, Limited network plus cloud.langfuse.com, Langfuse network secret) and the proposer (fires on the `improve-ready` label, network secret is its short-lived GitHub App token only, no Langfuse).
- **First round:** run both by hand, then schedule them.
- **Steps:** analyst: read ledger → error analysis on unexplained runs → pick pattern → evidence brief in its private session output; you open the ledger issue and apply `improve-ready`; proposer: one change → draft PR; then replay → verdict recorded in the ledger.
- **Acceptance:** one full experiment is recorded, whatever its verdict, and at least one new candidate pattern from error analysis is confirmed or rejected by you.

#### M4: Production truth plus Actions
- **Touches:** `.github/workflows/replay.yml`, the `replay` environment (refs `claude/**` only), `deploy/aws/deploy.sh` (default ref `refs/remotes/origin/master`), the branch and tag rulesets, CODEOWNERS, the Anthropic workspace key, the annotation queue.
- **Acceptance:**
  - The weekly report, posted by you or by the fallback job, has no PII, and the Langfuse key's write access is checked as in section 4.
  - The replay is dispatched on the PR's `claude/` branch and runs after reviewer approval, and a cache entry saved by a `run` job is restored neither on master nor by the `compare` job. A commit pushed to the branch after the dispatch fails the run before any key is used.
  - The budget pre-flight refuses at a $1 test cap.
  - The first merged change gets a production before/after in its ledger issue 2 weeks after deploy.
  - The 20-fact sample is labelled.

#### M5: Ask
- **Touches:** `improve/checks_ask.py`, plus Ask metrics: held-out pass rate on a seeded 40/21 split of `golden.jsonl`, `answer_audit`, $/question.
- **Acceptance:** an A/A run and one Ask experiment go through the same verdict and ledger; shared code is extracted then, not before.

## 7. Future (not now)

- Pitch, once it has an eval set.
- Trigger the scheduled task on a GitHub event (the replay verdict comment) to update the ledger at once, instead of the next Monday.
- The full 30-org answer sheet (#448), replacing the 10-funder key.
- Several candidate fixes per round (GEPA-style), once a round is cheaper.
- Automatic clustering of unexplained failures.
- Learned per-host and per-funder memory ("site X blocks bots"), from verified outcomes only, each entry with its evidence and an expiry date. Until then a learning lands as a reviewed registry or skill change (section 3).
- Three evaluation sets: regression (the 10), failure (10–20 funders with fresh patterns) and held-out (#448's 30), run on different schedules.
- A production canary or shadow run, once the worker can run two versions side by side.
- Monthly A/A to catch model or provider drift (scheduled; until then, by hand).

## 8. Open questions and risks

- **Does CI `seed` hold enough catalog for Scout?** If not, M2 adds a small fixture seed. Check first.
- **Quote-in-page matching needs normalisation** (spaces, ₹/Rs, lakh/crore commas). Tune it on fixtures; the weekly human sample checks it.
- **Production comparisons can be confounded** by the funder mix. Compare within category (`funder_pool.category`) and within company type (listed vs private), and report counts alongside rates. The mix moves results a lot: across 1–2 Dec, the cheapest fifth of runs found a CSR year 2% of the time and the costliest fifth 94%.
- **The meaning checks can be too strict.** A filing that writes "Amount spent: 2% of average net profit" would fail check 5. Tune the word lists on fixtures, and treat a figure failing only 5–7 as "unverified, meaning", reported apart.
- **Noise may exceed realistic gains.** If the A/A band is over about 8 points, move to 5 runs per side and alternate weeks.
- **Person time:** the answer key is about 3 h once, plus about 20 min a week for the sample. Someone needs to own it.
- **#518's two open decisions** (shared-host exemption, excerpt-only facts) gate M2's positive control.
