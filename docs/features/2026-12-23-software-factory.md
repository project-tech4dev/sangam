# Sangam software factory — Draft v1

## Context

**Problem.** Every Sangam feature today needs you in every step: writing the plan, steering the build, reading each diff,
running reviews, building the review page. Your time goes into reviewing code, not into deciding *what* to build and
*whether it works*.

**Idea (StrongDM's "software factory").** People write the spec and say how to tell it works. Agents plan, build and test,
and keep fixing until hidden scenarios pass. The scenarios are user stories the builder never sees, so it can't fit the
code to them. You review requirements and results, then approve a draft PR.

**Decided with you (2026-12-23):**
- It runs in Claude Code on the laptop: a `/factory` skill plus a Workflow script.
- The pilot is a real backlog issue.
- A run stops at a draft PR plus a review page, and you still approve every merge.
- Auth, permission and data changes always need a person.

**Not in this plan.** No GitHub Actions runner, no fake web (Tavily replay), and no Ask- or Scout-quality features: those
need the eval gate, not browser scenarios. They are the next plan, once the pilot works.

## What already exists (reuse, don't rebuild)

- **Isolated worktrees and a builder that can't edit the grader.** `backend/tests/evals/gate.py`: `worktree()` and
  `grader_changes()`.
- **Keep or discard with noise bands, plus an HTML evidence page.** `compare.verdict()` and `gate_log.write()`.
- **Spec to plan.** The `.claude/skills/feature-planning` skill.
- **Rule checks.** `backend/tests/test_architecture.py` (R1–R7) and the CI jobs in `.github/workflows/ci.yml`: ruff,
  unit, integration, vitest, tsc and build.
- **Secret scan.** The `~/.claude/hooks/secret-scan.sh` PreToolUse hook already blocks `git commit` and `gh pr create`
  when the diff holds a key.
- **Dev login.** `frontend/lib/devAuth.ts` (admin, steward, member, stranger at `@local.test`) and `Bearer dev:<email>`
  in `core/security.py:_local_test_user`.
- **Private storage outside the public repo.** `~/sangam-private/`.

**Gaps found:**
- `docker-compose.yml` hard-codes all five host ports, and the backend needs Neo4j healthy. That is why a second stack
  dies.
- No `@local.test` users are seeded, so role scenarios can't log in.
- There are no browser tests at all. #224 asks for Playwright but isn't built.
- Nothing loops or opens a PR on its own.

## How it works

```
 YOU                            FACTORY (Workflow script, laptop)                                ~/sangam-private/factory/<slug>/
 ───                            ──────────────────────────────────                              (never inside the builder's worktree)
 issue #N ──► [1] spec agent: drafts spec.md from the issue ──► YOU APPROVE the spec  (gate 1)
                  [2] scenario agent (fresh context): writes hidden scenarios ───────────────► scenarios/*.spec.ts
                      runs them on master, where they must FAIL ──► YOU APPROVE them  (gate 2)
                  [3] planner: feature-planning ──► docs/features/<date>-<slug>.md
              ┌─► [4] builder (own worktree, branch factory/<slug>): code + unit tests
              │   [5] fixed gates: ruff · pytest -m "not integration" · test_architecture · vitest · tsc · build
              │   [6] sandbox: compose project factory-<slug>, own ports, seeded DB, no Neo4j
              │   [7] scenario runner (code, not an agent): Playwright × 2 runs ──► satisfaction %
              │        failures ──► builder sees only "story title + what it saw + screenshot", never the spec file
              └── fail, round < 4 and under the $ cap
                  pass ──► [8] /code-review · /security-review · sensitive-path check · leak check
                           [9] review page (HTML) + draft PR ──► YOU APPROVE the outcome and merge  (gate 3)
```

**New parts:**
- The spec template
- The scenario writer
- Sandbox ports
- The Playwright runner
- The Workflow loop
- The sensitive-path and leak checks
- The factory review page

**Kept from today:**
- feature-planning
- The CI checks
- code-review and security-review
- The secret-scan hook
- Your sign-off and merge

**Rules the factory enforces:**
- **Hidden scenarios.**
  - They live in `~/sangam-private/factory/<slug>/`. The builder's prompt never names that path.
  - A user-settings deny rule blocks reads of that path for every agent. Only the runner script reads it.
  - A leak check fails the run if the diff contains a scenario's distinctive strings (test ids, fixture names).
- **The builder can't touch the grader.** That means `frontend/e2e/**`, `backend/tests/evals/**`, `.github/**`, `.claude/**`
  and the factory scripts, using the same idea as `grader_changes()`.
- **Sensitive paths are flagged for a person.** That means `db/migrations/**`, `core/security.py`, any RLS policy,
  `core/egress.py`, `ask/tools/sql/**` and `catalog.py`.
  - The run still finishes, but the PR is labelled `needs-human` and the review page lists those files first.
- **Design system.** The factory can't sync Claude Design. When the diff touches `components/`, `globals.css` or a UI-kit
  screen, the review page lists what to sync, and you or a follow-up do it before merging.
- **Stop conditions.** At most 4 build rounds, and a spend cap per run: $30 by default, to be set from the M5 numbers.
  Hitting either stops the run with a report, never a PR.

**Scenario format.** Each scenario is a Playwright test written as a user story, run against the sandbox with a role.
API checks use Playwright's `request`; screen checks use a page. Example for #632:

```ts
test('a fundraiser can tell a stated theme from a spent one', async ({ page }) => {
  await loginAs(page, 'member');                       // dev login, member@local.test
  await page.goto('/registry/funders/<fixture-funder>');
  await expect(page.getByText(/says it works on, not seen in filings/i)).toBeVisible();
  await expect(themeChip(page, '<stated-tag>')).toHaveClass(/muted|stated/);
  await expect(themeChip(page, '<spent-tag>')).not.toHaveClass(/muted|stated/);
});
```

**Satisfaction** is the passed share of (scenario × run) over 2 runs, and 100% is required. A scenario that passes once
and fails once is reported as flaky, not counted as a pass.

## Milestones (one stacked PR each)

### M0 — Plan doc
- **Problem / why:** an approved plan is committed before any code.
- **Change:** this plan, as `docs/features/2026-12-23-software-factory.md` on `docs/software-factory`.
- **Exit:** you approve it.

### M1 — A second stack that doesn't collide
- **Problem:** `make up` in a worktree dies because ports 5433, 7474, 7687, 8010 and 3000 are fixed and Neo4j is required.
  A role scenario also can't log in, because no `@local.test` users exist.
- **Change:**
  - Ports become `${PG_PORT:-5433}` and so on, so defaults are unchanged for normal dev.
  - Neo4j goes behind a `graph` profile with `depends_on` `required: false`, and `NEO4J_URI` becomes overridable.
  - New `make factory-up SLUG=` / `factory-down SLUG=` targets set `COMPOSE_PROJECT_NAME=factory-<slug>`, an offset port
    set, `STORAGE_BUCKET_SUFFIX=-factory`, `ASK_WEB=off`, an empty `TAVILY_API_KEY`,
    `LANGFUSE_TRACING_ENVIRONMENT=factory` and `NEXT_PUBLIC_DEV_AUTH=1`.
  - A seed script, `seed/local_test_users.py`, adds admin, steward, member and stranger `@local.test` users with org
    roles, for local use only.
- **Exit evidence:**
  - Main stack and factory stack run side by side.
  - `SMOKE_SKIP_LLM=1 make smoke BACKEND_URL=… FRONTEND_URL=…` passes on the factory ports.
  - Normal `make up` is unchanged.

### M2 — Browser and API runner (builds the harness #224 asks for)
- **Problem:** there are no browser tests, so "does the screen do it" can't be checked by code.
- **Change:**
  - `@playwright/test` in `frontend/e2e/`, with a `loginAs(role)` fixture.
  - Two or three Registry specs from #224, so the runner is proven on real pages.
  - `make e2e BASE_URL= SCENARIOS=<dir> RUNS=2` writes a JSON report: per scenario × run, pass or fail, message, and
    screenshot.
- **Exit evidence:**
  - The specs pass on a seeded sandbox in about 2 minutes.
  - A deliberately broken branch fails with a message a builder could act on.

### M3 — Spec and scenarios for the pilot
- **Problem:** the factory is only as good as what it's told. Requirements need one shape, and scenarios must prove they
  test something.
- **Change:**
  - A `.claude/skills/factory/` skill with `spec-template.md`: behaviour, who it's for, acceptance criteria per role,
    out of scope, a text mock for UI, and whether it touches a sensitive path.
  - Scenario conventions.
  - Run on #632: you approve the spec and its text mock; the scenarios are written and shown to fail on master.
- **Exit evidence:** the spec and 6–10 scenarios are approved by you, and each one fails on master for the expected reason.

### M4 — The loop
- **Problem:** stages exist but nothing runs them in order, retries, or stops safely.
- **Change:**
  - A Workflow script, started by `/factory <issue>`, runs stages 3–9 above.
  - Stop conditions, grader-path refusal, sensitive-path and leak checks.
  - A factory review page modelled on `gate_log.write()`. It shows the spec, scenario results per round, diff summary,
    cost, sensitive files, design-sync list, deploy order and a public-repo check.
  - `gh pr create --draft`.
- **Exit evidence:**
  - A dry run on a toy issue reaches a draft PR.
  - A planted grader edit is refused.
  - A planted scenario string in the diff trips the leak check.

### M5 — Pilot #632 end to end
- **Change:** run `/factory 632` and don't touch the code.
- **Exit evidence, reported plainly:**
  - Rounds, cost, wall time, and what the scenarios caught.
  - What you still had to fix by hand.
  - Your review time against a normal PR.
- Then you decide on a second, larger feature, or on the next plan (fake web, GitHub tester, eval-backed scenarios for Ask).

## Critical files

- **Change:** `docker-compose.yml`, `Makefile`, `scripts/smoke.sh` (ports only), `frontend/package.json`.
- **New:** `frontend/e2e/**`, `seed/local_test_users.py`, `.claude/skills/factory/**` (skill, spec template, Workflow
  script, review-page builder).
- **Reuse:**
  - `backend/tests/evals/gate.py` (`worktree`, `grader_changes`)
  - `gate_log.py`
  - `frontend/lib/devAuth.ts`
  - `core/security.py:_local_test_user`

## Verification

- **M1:** two stacks up at once; smoke passes on both; `pytest` and `npm test` unchanged.
- **M2:** `make e2e` green on a seeded sandbox, and red with readable failures on a broken branch.
- **M3:** every pilot scenario is red on master.
- **M4:** planted-cheat tests (grader edit, scenario leak) are caught; `/code-review` and `/security-review` run inside the
  loop.
- **M5:** the draft PR for #632 passes CI, its review page shows all three gates, and you sign it off or reject it.
- **Each PR:** tests for deterministic code, `/code-review`, `/security-review`, a review page and your sign-off. Offer
  `make wiki-update`, don't run it.
