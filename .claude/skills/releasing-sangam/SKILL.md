---
name: releasing-sangam
description: Use when asked to cut, tag or publish a Sangam release ("do a release", "latest release", "release 0.x"), bump the app version, or ship what has merged to master since the last vN.N.N tag.
---

# Releasing Sangam

A release is three separate things, and only one of them puts code live:

| Step | What it does | Live? |
|---|---|---|
| Version-bump PR | `version` fields → `X.Y.Z` | no |
| Tag + GitHub release | marks a commit, writes notes | **no** |
| Actions → Deploy | builds both Vercel projects | **yes** |

Never tell the person a release is live because it is tagged. Say which of the three are done.

## 1. Where things stand

```bash
git fetch -q origin --tags && gh release list -L 3
LAST_TAG=$(git describe --tags --abbrev=0 origin/master)
git log --oneline $LAST_TAG..origin/master
# not --status success: it skips recent runs
DEPLOYED=$(gh run list --workflow=deploy.yml -L 20 --json headSha,conclusion \
  -q '[.[] | select(.conclusion=="success")][0].headSha')
git log --oneline -1 $DEPLOYED
```

- **Log since `$LAST_TAG` is empty:** there is nothing to release. Don't bump. Say so, and if `$DEPLOYED` is behind the tag, go to step 3 (the tag is not live yet).
- **Otherwise, pick the version:** any `feat` commit, or a commit that adds a `make` target (even one titled `chore`) → minor (0.2.0 → 0.3.0); anything else → patch. Name two or three PRs as the reason.

## 2. Version-bump PR (in a worktree; other sessions share the main checkout)

```bash
git worktree add -q ../sangam-release-X.Y.Z -b chore/release-X.Y.Z origin/master
```

Change exactly these, and nothing else:
- `backend/pyproject.toml`: `version = "X.Y.Z"` (line 3)
- `backend/uv.lock`: the `version` line under `name = "sangam-backend"` only
- `frontend/package.json`: line 3
- `frontend/package-lock.json`: lines 3 and 9 only. Other `"version": "<old>"` lines are unrelated packages (`forwarded`, `real-require`…) that happen to share the number; a global replace corrupts the lock.

Check: `git diff --stat` shows 4 files, 5 lines. Commit `chore(release): Sangam X.Y.Z`, open the PR. Body: what/why (version choice with examples), the post-merge steps below, and "Version fields only; no code changed, so code review, security review and design sync have nothing to cover." Wait for the person to merge it.

## 3. Before tagging: what the deploy needs

```bash
# set it again: shell variables do not carry over between commands
DEPLOYED=$(gh run list --workflow=deploy.yml -L 20 --json headSha,conclusion \
  -q '[.[] | select(.conclusion=="success")][0].headSha')
git diff --stat "${DEPLOYED:?no successful deploy found}" origin/master -- db/migrations
gh issue list --search "deploy in:title" --state open
```

Diff from the last **deployed** commit, not the last tag: a tag that was never deployed hides its migrations. A new migration must run on staging **before** the backend deploys (the new code reads its columns). List those migrations, and any open deploy issue, in your report.

## 4. Tag and publish (after merge)

```bash
gh release create vX.Y.Z --target master --title "Sangam X.Y.Z" --generate-notes --latest
gh release list -L 2   # vX.Y.Z shows "Latest"
```

Then remove the worktree and local branch.

## 5. Migrate and deploy: ask first, every time

Both write to shared production. The person may do them, or tell you to; approval for the tag is not approval for these.

1. Supabase backup, then `make migrate-status ENV=staging`, then `make migrate ENV=staging`. The runner applies every file
   in this checkout's `db/migrations`, so first check it holds the release and nothing else: `git status --porcelain db/migrations`
   and `git diff --stat vX.Y.Z -- db/migrations` both print nothing, and `migrate-status` lists as pending exactly the files from step 3.
2. `gh workflow run deploy.yml --ref master` (the only thing that deploys).
3. `curl -sI <backend>/health` shows `x-vercel-id: bom1::bom1`; one Ask question, one Scout run, one Pitch turn.

If the person skips straight to step 4, report the tag and say plainly what is still not live, with one example of a change users won't see yet. Comment the same on the open deploy issue.

## Common mistakes

| Mistake | Fix |
|---|---|
| `sed s/0.2.0/0.3.0/g` on `package-lock.json` | Lines 3 and 9 only |
| Calling the release "shipped" after tagging | Tag ≠ deploy; check `gh run list --workflow=deploy.yml -L 1` |
| Deploying before a new migration | Staging migrate first |
| Diffing migrations from the last tag | Diff from `$DEPLOYED` |
| Bumping when nothing merged since the tag | Stop; the job is the deploy, not a release |
| Branching in `~/Documents/sangam` | Worktree; HEAD there may be another session's |
| Treating a Dependabot alert in the push output as a blocker | Look it up; report it, fix it in its own PR |
