# Agent improvement loop v3: watch weekly, diagnose, remember (phase 1 = M0–M3)

v3, 2026-12-19, approved the same day. It replaces milestones M2–M6 of `2026-12-15-agent-improvement-loop.md` (v2.1). M0 and M1 there stay done; the profiles, word budget and triage table there still apply.

**Approved scope: M0–M3 only.**
- The loop watches production weekly, measures its own reviewer, diagnoses root causes and keeps an experiment history.
- Fixes are still proposed by the diagnosis, and a person runs them through the existing gate.
- Autonomous experiments, publishing PRs and production validation (M4–M6) are outlined at the end. They get decided after we've seen what M0–M3 produces.

## Context

Today a person finds every failure. You read Langfuse traces and I group your notes, then propose one prompt edit in a chat and run the gate from my laptop.

The goal is a system that does three things:
- reviews production on its own every week;
- finds the real cause of a failure, which may be the prompt, tool choice, retrieval, data, matching logic or code;
- remembers what has already been tried.

It reports all of that weekly, so people move from finding failures to reviewing findings. Deploying, and anything touching graders or held-out data, stays with a person.

## Constraints that shaped the design

1. **Volume is small.** About 35 Ask questions in the week of 7–14 Dec.
   - Ordinary failures count as recurring only when they're seen at least 3 times across at least 2 weeks.
   - **But a single serious failure triggers an investigation at once:** a wrong fact stated with confidence, a privacy leak, or a security event.
     - Privacy example: a private link, Doc Vault text or an internal note reaching someone without the right role.
     - Security example: Ask following an instruction found in a web page. A reviewer LLM can't be trusted to catch this: `web_search` pages reach the trace encrypted, and a `web_fetch` page can tell the reviewer the trace is fine. So every trace whose answer used `web_search` or `web_fetch` goes to your queue as a web-use flag, whatever the reviewer says, and the reviewer sees page text only as quoted data.
   - A serious failure skips the weekly wait. A daily serious-only run of the observe job opens an urgent issue within a day and runs a diagnosis.
   - Privacy and security failures always go to a person to fix, never to an autonomous experiment.
2. **Proof of a fix in production will take months**, because the numbers are small. Example: 3 a week falling to 1 is within noise. That's why production validation waits for phase 2 and leads with a replay of the original failures.
3. **Precision and recall need your labels and start out rough.** After a month, about 40 random checks give recall to roughly ±15 points. The report always shows counts beside percentages ("9 of 12"). The reviewer is trusted per failure type, not overall.
4. **Measure whether an answer was useful, not the behaviour around it.**
   - Shorter answers or more web searches aren't goals in themselves.
   - The main measure is **usefulness to the person who asked**: answered their actual question, correct, gave something they can act on (a name, an amount, a deadline, a contact), and was honest about what's missing.
   - Your Pass/Fail is already that judgement, so the LLM reviewer is calibrated against it.
   - Behaviour checks (length, internal terms, tools called) are only used to explain or guard. They never count as success.
5. **Today's held-out set isn't protected.**
   - `compare.split()` hashes ids within the file the loop reads.
   - This matters once experiments run on their own (phase 2). In phase 1 a person runs the gate, so it isn't urgent, but M0 still keeps held-out cases out of the agent's reach.
   - The gate keeps reading one private `ANALYST_CASES` file on the machine of the person who runs it, so L3 still runs its held-out phase. Phase 1 changes no gate code.
6. **GitHub, verified.**
   - **Required reviewers on environments don't work in private repos on our Team plan** (GitHub docs). So spending is controlled by a hard spend cap on a dedicated Anthropic workspace plus an off switch, not a click per run.
   - **`sangam` master has no branch protection or rulesets** (`gh api` returns 404). That's fixed in M0 whatever we decide here.
7. **Tool restrictions and file allowlists are not isolation.** The agent runs in a sandbox (M0, M3):
   - each job is its own fresh GitHub-hosted VM, which holds only the secrets that job declares;
   - the agent runs inside a container whose outbound traffic goes only to the Anthropic API, and only with this project's key: the proxy drops every incoming `x-api-key` and `Authorization` value (the container holds only a placeholder, so Claude Code can start) and puts in the workspace key, so every forwarded request carries only this project's key (the API is shared, so a host allowlist alone would let injected text send trace data to someone else's workspace). It also allowlists the request body rather than denying named features: `POST /v1/messages` only, client tool definitions only (no server tools, no `mcp_servers`, no beta headers) and only `text` or `base64` content sources (no `url` sources on image or document blocks), because Anthropic's servers would make those outbound calls for the container;
   - the container gets no GitHub write token, no Langfuse keys (a project key can write and delete scores and traces) and no held-out data.
8. **Context management is judged by cost and speed per useful answer, not by tokens saved.**
   - A smaller context that makes answers worse counts as a regression.
   - Most context fixes are code (output caps, prompt order, the summarizer), so in phase 1 they mostly become hand-offs with evidence.
   - We haven't measured how many Ask chats get long. M1 measures it before the summarizer is treated as a priority.
9. **Learning from successes** shows up as contrasts in the findings. Example: "in the passes Ask checked `org_locations`; in the 3 failures it didn't." These become hypotheses for a person to test, never automatic prompt lines.

## Architecture (phase 1)

```
PRIVATE repo  project-tech4dev/sangam-improve
─────────────────────────────────────────────
weekly cron (Mon) + daily serious-only cron + manual button
        │
        ▼
 [1] observe        fresh VM · script + one LLM call per trace · writes only Langfuse scores
     sample.py --since 7d (daily serious-only run: --since 1d) lists every trace in the window
     reviewer runs once on each trace that has no `review_llm` score yet (about 35 a week, so cheap)
       → `review_llm` score: useful? first failure, severity, quote
     serious (wrong fact · privacy · security) ──► urgent issue now + run [2] now, once per trace
       (a non-serious trace with a `review_llm` score is skipped; a serious one is skipped only once its urgent issue exists and its diagnosis is recorded, and every run also picks up serious traces whose escalation is still pending, whatever the window, up to 3 tries each, then flags them to a person; `answer_audit` and other scores don't count, so Monday's run doesn't repeat the daily one)
     queue for you: all flagged + web-use flags + the 10 random passes (the sample picks the queue, not what gets reviewed)
        │
        ▼
 [2] diagnose       fresh VM · Claude Code headless in a SANDBOX container
     egress: Anthropic API only · no Langfuse keys · no database · no GitHub token · no held-out
     reads: findings, traces and your labels exported by [1] as read-only files, ledger, dev cases, sangam checkout (read-only)
     consults ledger/experiments.jsonl first
     out (artifact only): root-cause chain with each link's evidence (trace, Ask's query + rows,
          file:line) · category · hypothesis · a suggested change (described, not pushed)
          · data checks it could not run (the SELECT + what each result would mean)
        │
        ▼
 [3] record + report   fresh VM · deterministic script · commits to the private repo only
     validates the artifact, appends a ledger record, writes the weekly report issue
     every model-written field (the reviewer's quote, chains, hypothesis, suggested change) has links and images
     stripped or escaped before it goes into an issue, because GitHub fetches image URLs when an issue or its email is opened

you: label the queue · read the report · pick what to try → gate by hand (as today) → merge → Deploy
```

## What exists, what changes, what's new

| Part | Status | Phase 1 work |
|---|---|---|
| Langfuse client and sampler with flags (`backend/improve/langfuse.py`, `sample.py`) | **Exists** (PR #688) | **Modify:** add a `--since 7d` window, a random sample of passes for your queue, a web-use flag, and send serious reviews to the urgent path |
| Notes reader (`backend/improve/notes.py`) | **Exists** | Reused to pull your labels for precision and recall |
| Gate (`backend/tests/evals/gate.py` + `compare.py`, `report.py`) | **Exists** | Unchanged in phase 1. A person runs it |
| Judge (`tests/evals/judge.py`), claim checker (`claims.py`), `answer_audit` | **Exist** | Not changed in phase 1. The judge's `usefulness` and `relevance` dimensions inform the reviewer's rubric |
| Improve-ask skill (`.claude/skills/improve-ask/SKILL.md`) | **Exists** | **Modify:** becomes the diagnose job's instructions. It covers eight categories (prompt, skill, tool choice, retrieval, data, matching, app code, context), reading the ledger first, a link-evidence output schema, and no editing |
| Ledger as public issues (`.github/ISSUE_TEMPLATE/improve_experiment.yml`) | **Exists** | **Replace** with `ledger/experiments.jsonl` in the private repo. Past issues are migrated and the template is retired |
| `LANGFUSE_RELEASE` on AWS (`deploy/aws/deploy.sh`) | **Missing** | **Build:** set it from `TAG`, so release history starts building now for phase 2 |
| Private repo, 3 workflows, reviewer script, sandbox container, report | **New** | Built from GitHub Actions, Docker, Langfuse, Claude Code and the Anthropic API. No new framework |

## Ledger record (`ledger/experiments.jsonl`)

Fields:
- `id`, `opened` (date), `trigger` (recurring or serious), `failure_type`, `severity`, `trace_ids`
- `root_cause_chain` (each link with its evidence), `category`, `hypothesis`
- `prior_experiments_considered`, `new_evidence`
- `change` (described or a branch name), `cases_added`
- `evaluation` (the gate's verdict lines, the usefulness result, cost, p50), `verdict` (keep, discard, inconclusive or handed off)
- `pr`, `release`, `production`, `lessons`

How it's checked in code: the record step rejects a diagnosis that leaves out `prior_experiments_considered`. It also rejects one that re-proposes a type that already has a discard on record, unless `new_evidence` is filled in.

## Weekly report (an issue in the private repo, emailed by GitHub)

1. **Found:** serious failures first, then recurring and new types with counts and trace links, then what went well (the contrasts).
2. **Causes:** each root-cause chain, with its evidence and category.
3. **Suggested:** the change each diagnosis proposes, and whether the ledger shows it was tried before.
4. **Experiments run this week:** whatever a person ran through the gate, with the verdict and lessons.
5. **The reviewer's accuracy:** precision and recall per type, with counts.
6. **Spend:** this week, the month so far, and what's left under the cap.
7. **Context and cost:** this week's context signals against the last 4 weeks, the worst traces with links, and cost and seconds per useful answer.

## Milestones (one PR each, stop for review between them)

**M0: guardrails, sandbox and verification** ($0)
- **Problem:** the loop needs secrets and some write access, but master is unprotected, traces carry no release, and nothing is isolated.
- **Change:**
  - A ruleset on `sangam` master: PR plus 1 review, no force-push, no bypass for apps.
  - `deploy.sh` sets `LANGFUSE_RELEASE=$TAG`.
  - A private repo.
  - An Anthropic workspace with a monthly spend limit.
  - Held-out cases stay only in the private `ANALYST_CASES` file the person running the gate keeps. No file in the `sangam` checkout and no phase-1 job holds them; the diagnose job gets a dev-only export with the held-out ids removed.
  - A sandbox image: Claude Code plus an egress allowlist enforced by a proxy container on an internal Docker network. The proxy holds the workspace key, replaces any incoming credential header with it, and refuses a body outside the allowlisted shape.
  - An `IMPROVE_ENABLED` off switch.
- **Exit:** a checklist with evidence for each item.
  1. Pushing to `sangam` master without a PR is refused.
  2. An environment secret can be read only by a job that declares it.
  3. A required-reviewers rule returns 422 on the private repo, confirming we don't rely on it.
  4. `GITHUB_TOKEN` can't change workflow files.
  5. The Anthropic workspace refuses calls past its limit.
  6. From inside the sandbox, `curl` to any host off the allowlist fails, a request carrying a foreign key reaches the API only with the workspace key (and the container's own key is a placeholder), a request that sets `web_fetch`, `web_search` or `mcp_servers`, or carries an image or document block with a `url` source, is refused, and no GitHub token, Langfuse key or held-out secret is in its environment or filesystem.
  7. New production traces carry a release.

**M1: weekly observe, the urgent path, and a findings report** (about $3 a week)
- **Problem:** failures are found only when a person reads traces, and a serious one can sit unseen for a month.
- **Change:**
  - `sample.py --since 7d` with passes included, plus a daily serious-only run (`--since 1d`) that feeds the urgent path.
  - The reviewer script: one call per trace, fixed schema. The main question is "was this useful to the person, and if not, what was the first thing that went wrong"; it also records severity and a quote. Codebook seeded from T1–T4, plus serious categories for wrong facts, privacy and security.
  - `review_llm` scores, your queue, the urgent issue for serious cases, and report sections 1, 5, 6 and 7. The issue writer strips links and images from model-written text.
  - Context signals per trace, read from Langfuse usage data with no extra LLM call:
    - input tokens per model call, by step;
    - the largest tool result;
    - cache reads against writes;
    - summaries fired, and whether citations survived them;
    - context-related canned stops (`_CAPPED`, `THINKING_LOST`);
    - the share of traces over 100k tokens;
    - cost and seconds per useful answer.
- **Exit:**
  - Two weekly reports produced unattended, with both queues labelled by you.
  - A planted serious case (a replayed trace with a privacy leak, marked as a test, with none of the sampler's flags set) opens an urgent issue in the next daily run, and not a second one on Monday. With the issue step made to fail once, the next daily run retries it even though the trace is outside its 1-day window. A planted markdown image URL in that trace's text does not appear as an image or link in the issue.

**M2: measure the reviewer** (no extra cost)
- **Problem:** we don't know when to trust the reviewer's verdicts.
- **Change:**
  - Precision and recall per type against your Pass/Fail and notes. Precision comes from its flags; recall from your 10 random checks a week. Both are shown with counts.
  - A trust rule: at least 20 flags with precision of 80% or more, and at least 30 random checks with recall of 70% or more, over at least 4 weeks.
  - Serious categories are never trusted to run unattended. Every serious flag is read by a person.
- **Exit:** a report shows the numbers per type, each with its counts, and each type is marked trusted or not yet, with the reason.

**M3: ledger and diagnosis** (about $2–5 per diagnosis)
- **Problem:** fixes assumed the prompt was the cause, and past attempts weren't consulted.
- **Change:**
  - `experiments.jsonl`, migrated from existing issues.
  - The diagnose job: Claude Code headless running the revised skill in the M0 sandbox, read-only.
  - It writes chains in which every link carries checkable evidence, plus a category and a suggested change. Nothing is pushed.
  - It works from traces only, with no database access. When a cause turns on what the data holds (wrong query, or the rows don't exist?), it marks the link "unverified: data check needed" with the exact SELECT and what each result would mean. A person runs it, or Claude does in a session with read-only Supabase access. A database role is added later only if M3's review shows diagnoses often stall on these checks.
- **Exit:** the job diagnoses the December failures. You review each diagnosis against its evidence, without being told an expected answer, and record agree or disagree with a reason. The milestone is done when:
  - every link in every chain cites evidence you can open;
  - every diagnosis lists the ledger records it considered;
  - your disagreements are recorded as lessons.
  
  There's no target verdict. If you disagree with most of them, the skill gets revised before phase 2 starts.

## Phase 2: outline only, decided after M0–M3's results
- **M4, autonomous experiments:**
  - Candidate code runs in its own container. Graders and held-out criteria stay in the runner's process, outside that container, so candidate code never sees them.
  - A deterministic publish job holds the only `sangam` token and opens draft PRs.
  - Verdicts are judged on usefulness, using a blinded pairwise comparison (base vs branch, both orders) calibrated against your labels. The existing no-harm, grounding and cost checks stay, plus one more: cost and seconds per useful answer must not rise.
  - No expected outcome is set for any test case.
- **M5, autonomy end to end:** selection by recurrence × severity, plus spend accounting.
- **M6, production validation:** replay the original failures on the deployed release, plus counts per release.
- **What has to be true before phase 2 starts:**
  - at least one type is trusted under M2's rule;
  - you agree with most of M3's diagnoses;
  - you still want the autonomy after reading 4 or more reports.

## Estimated cost (rough: Sonnet-class prices, ~35–40 questions a week)

| Item | Per month |
|---|---|
| Observe and review, each trace once (daily and weekly runs together), about 40 traces a week | ~$12 |
| Diagnoses, 3–5 recurring plus any serious ones | ~$10–25 |
| Gate runs a person chooses to make (existing) | as today, ~$2 each at L1 |
| **Phase 1 typical** | **~$25–40** |
| **Hard cap** on the Anthropic workspace | **$60** suggested, your call |

## Who does what in phase 1

| You | The system |
|---|---|
| About 30–45 minutes a week: label the queue (flagged, web-use flags and 10 random passes) | Reviews every trace once and flags serious failures within a day |
| Read every serious-failure issue the same day | Diagnoses with evidence and checks the ledger |
| Review each diagnosis: agree or disagree, with a reason | Writes the weekly report |
| Choose what to test; run the gate (or ask me); merge; Deploy | Never edits `sangam`, graders or held-out data |
| Set the spend cap and the off switch | Stops at the cap |

## Verification
- Each milestone's exit test runs from the private repo's Actions tab, and its evidence goes in the PR body.
- Unit tests for the deterministic parts (the sampler window, the urgent-path routing, ledger validation, precision/recall maths) go in `backend/tests/test_improve_*.py`.
- The M0 sandbox checklist is re-run after any change to the image or to permissions.
- The repo's PR rules apply: `/code-review`, `/security-review`, the review page and the public-repo check before each push.
