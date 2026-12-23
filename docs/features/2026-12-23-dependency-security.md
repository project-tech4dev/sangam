# Dependency security: how a CVE gets from alert to deployed fix

Draft v1, 2026-12-23. Covers this repository only. Related: #702 and #705 (Dependabot version updates).

**Goal.** A known vulnerability in something we ship is noticed within a day, fixed by a small tested PR, and counted as
resolved only when the fix is **running in production**, not when the PR is merged.

```
new CVE ─▶ alert ─▶ fix PR ─▶ required checks ─▶ merge ─▶ deploy ─▶ deploy record + SBOM ─▶ resolved
          (exists)  (exists)      (M2)       (M3 or a person)            (M5)
```

Each milestone is one PR, or one settings change, and stops for review before the next.

## M1. Pin every GitHub Action to a commit

- **Problem:** `actions/checkout@v4` is a tag, and its owner can move it. If an action is taken over, our next run uses the new code.
- **Change:** every `uses:` names a 40-character commit, with the version in a comment. Each commit is the one the tag
  pointed to on 2026-12-23, so nothing is upgraded.
- **Exit:** no `uses:` without a commit SHA, and CI passes on the PR.

## M2. The checks auto-merge waits for

- **Why:** GitHub's auto-merge waits for the checks a branch rule marks as *required*, so the list has to be agreed first.
- **Change:** a rule for `master`: changes arrive by PR, with `backend-lint`, `backend-unit`, `backend-integration`, `frontend`
  and `dependency-review` required. These five run on every PR, Dependabot's included. The branch must also be up to date
  with `master`. Vinod and Apeksha are told before an admin turns it on.
- **Exit:** auto-merge switched on by hand on one PR waits for all five.

## M3. Merge small security fixes automatically

- **Example:** `pillow 12.1.0 → 12.1.1` merges itself once the checks pass; `langchain 1.6 → 1.7` waits for a person.
- **Change:** `.github/workflows/dependabot-auto-merge.yml` turns on auto-merge for a Dependabot PR only when all of these hold:
  - only lockfiles changed, and every commit is Dependabot's, signed by GitHub;
  - every lockfile entry that changed in any way is an approved package, from the public registry, with a patch-size update. Dependabot's own description
    is not enough: #380 and #387 each changed six packages it did not mention;
  - `master` requires the five checks of M2 and an up-to-date branch, since without them GitHub merges at once.
- **Approved list, to agree:** `dnspython`, `fast-uri`, `follow-redirects`, `lxml-html-clean`, `minimatch`, `pillow`, `pyasn1`, `semver`.
- **Always a person:** minor and major updates, GitHub Actions, sign-in libraries, and the core ones (LangChain, LangGraph,
  deepagents, CopilotKit, Next.js, Supabase).
- **Tried on the past:** of 27 Dependabot PRs, 5 would have merged themselves. Most fixes are minor updates or bring other packages along, so a
  person still merges them.
- **Switched off:** it only writes its decision to the run's summary. Turning it on takes M2 with this workflow's `decide` job added to the
  required checks (so an error in it blocks the merge), the repository's *Allow auto-merge*
  setting, and the repository variable `DEPENDABOT_AUTO_MERGE` set to `on`, after the policy is agreed. When turning it off again,
  also cancel auto-merge on any open Dependabot PR, since GitHub keeps an earlier yes until the workflow next runs on it.
- **Limits:**
  - It cannot tell a security fix from an ordinary update without an extra token. Only security fixes arrive today; if weekly
    updates are turned on (#705), ordinary patches on the list would merge too.
  - A PR that falls behind `master` waits. Comment `@dependabot rebase`; the *Update branch* button adds a person's commit, and
    then a person merges it.
  - GitHub does not run CI on `master` after a merge this workflow makes. The same code has already passed on the PR.
  - Merging does not deploy.
- **Exit:** while off, its decisions on real PRs match what we would have chosen. Once on, one approved patch merges itself and one
  update off the list does not.

## M4. Scan the Docker images on PRs

- **Problem:** Dependabot reads our lockfiles, not the Debian and Alpine packages inside the images.
- **Change:** Trivy scans both production images when a PR touches a Dockerfile or lockfile. Report-only at first, fixable
  issues only, with results in the Security tab. #705 could also watch the Dockerfiles' base images.
- **To check first:** Trivy's own security advisories, before choosing the version to pin.
- **Exit:** the findings are visible, and we have decided which severity should block.

## M5. Record what is running, and scan that every day

- **Problem:** a daily scan of a fresh build pulls new base images, so it can look clean while production still runs an old one.
- **Change:** after a healthy deploy, `deploy/aws/deploy.sh` stores the commit, the image IDs and an SBOM (the list of every
  package in the image). A daily job checks the stored SBOMs against new CVEs.
- **Rules:** a failed SBOM never fails a deploy, and SBOMs are not public. The script is read before it checks out the new
  code, so this takes effect from the second deploy after the merge.
- **Exit:** "is package X at version Y in production?" is answered from the record, without logging in to a container.

## M6. Timelines and an owner

| Severity | Deployed within |
|---|---|
| Actively exploited, any score | first, ahead of everything below |
| Critical | 24 hours |
| High | 3 days |
| Medium | 14 days |
| Low | 30 days |

- An alert we decide not to fix is dismissed with the reason, for example "the vulnerable function is never called".
- **Owner:** to be named by the team.
- **Exit:** the timelines are in the repo's security docs with a named owner.
