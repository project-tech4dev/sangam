# Phase 1: Dependabot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Get a PR as soon as a package already in the repo has a new vulnerability, and a weekly PR for outdated ones.

**Solves (issue #702):**
- "Packages already in the repo are never re-checked": **Dependabot alerts and security updates** (Task 1, Step 5). This is the main fix.
- "There is no `.github/dependabot.yml` or `renovate.json`": **the new `.github/dependabot.yml`** (Task 1, Step 1).

**Architecture:** One config file tells Dependabot where the lock files are; it opens weekly bump PRs. Two admin settings make it
compare those lock files with every new GitHub advisory and open a fix PR straight away. Independent of Phases 2 and 3.

**Tech Stack:** GitHub Dependabot, ecosystems `uv`, `npm`, `github-actions`.

**Spec:** issue #702

**Branch:** `ci/dependabot`, from `master`.

## Global Constraints

- Backend lock file: `backend/uv.lock` (uv). Frontend lock file: `frontend/package-lock.json` (npm).
- Branch names `<type>/<description>`, no issue number. No `Co-Authored-By` Claude line in commits.
- Settings under **Settings → Code security** need a repo admin (our access is `maintain`).
- Nothing deploys automatically: a merged bump PR ships only when someone runs the Deploy workflow.
- The PR runs `/code-review` and `/security-review`, says "no design-system change" in its body, and adds a line to `docs/CHANGELOG.md`.

## Review Focus

1. **Wrong `directory`.** Dependabot finds no lock file and says nothing; the Dependabot tab must show all three rows after merge.
2. **Dependabot PRs have no repo secrets.** A CI step that needs one fails on them; check CI passes on the first bump PR.
3. **Too many PRs at once.** Capped at 5 open per ecosystem; check the first run respects it.
4. **Settings not turned on.** Without the admin step, only weekly bumps happen and the main gap in #702 stays open.
5. **A bump breaks the app.** CI must pass and the PR gets a normal review before merge; nothing auto-merges.

---

### Task 1: Add `.github/dependabot.yml` and turn on security updates

**Files:**
- Create: `.github/dependabot.yml`
- Modify: `docs/CHANGELOG.md`

**Interfaces:** none.

- [ ] **Step 1: Write the config**

```yaml
version: 2
updates:
  - package-ecosystem: uv
    directory: /backend
    schedule: { interval: weekly }
    open-pull-requests-limit: 5
  - package-ecosystem: npm
    directory: /frontend
    schedule: { interval: weekly }
    open-pull-requests-limit: 5
  - package-ecosystem: github-actions
    directory: /
    schedule: { interval: weekly }
```

- [ ] **Step 2: Check it against the published schema**

Open the file in VS Code with the Red Hat YAML extension.
Expected: no red underlines.

- [ ] **Step 3: Add the CHANGELOG line, commit, open the PR**

```bash
git add .github/dependabot.yml docs/CHANGELOG.md
git commit -m "ci: weekly Dependabot updates for backend, frontend and actions"
```

Expected: CI and `dependency-review` pass (the PR changes no lock file).

- [ ] **Step 4: After merge, verify on GitHub**

Insights → Dependency graph → Dependabot tab.
Expected: three rows (`uv /backend`, `npm /frontend`, `github-actions /`), each "Last checked", no error.
Click **Check for updates**: bump PRs from `dependabot[bot]` appear, at most 5 per ecosystem, and CI passes on them.

- [ ] **Step 5: Ask an admin to turn on Dependabot alerts and Dependabot security updates**

Settings → Code security → **Dependabot alerts: Enable**, **Dependabot security updates: Enable**.
Expected: Security → Dependabot lists alerts for packages already in the repo, and every alert with a fixed version gets its own PR.
