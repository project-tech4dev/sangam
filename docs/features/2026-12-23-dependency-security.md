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
  and `dependency-review` required. These five run on every PR, Dependabot's included. An admin applies it once the team agrees.
- **Exit:** auto-merge switched on by hand on one PR waits for all five.

## M3. Merge small security fixes automatically

- **Example:** `pillow 12.1.0 → 12.1.1` merges itself once the checks pass; `langchain 1.6 → 1.7` waits for a person.
- **Change:** a workflow that turns on auto-merge for a Dependabot PR only when all of these hold:
  - the PR's author is Dependabot, and it is a patch-size update that fixes a security advisory;
  - the package is on a short approved list, which starts small and grows;
  - only manifests and lockfiles changed.
- **Always a person:** major updates, GitHub Actions, sign-in libraries, and the core ones (LangChain, LangGraph, deepagents,
  CopilotKit, Next.js, Supabase).
- **Needs:** M2, and agreement on #705, whose plan says nothing auto-merges.
- **To check first:** whether the workflow can tell a security update from an ordinary one without an extra token, and that
  a merge it makes still runs CI on `master`.
- **Exit:** one approved patch merges itself, and one update off the list does not.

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
