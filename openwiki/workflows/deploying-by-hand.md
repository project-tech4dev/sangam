---
type: workflow
title: Deploying by Hand
description: How to deploy Sangam, which only happens when someone runs a deploy by hand, either the Deploy GitHub Actions workflow (Vercel) or deploy/aws/deploy.sh on the EC2 instance. Covers what each does, how to order a deploy with migrations (including the LangGraph checkpointer), the staging compose overlay, the 1800 s function limits, and the checks to run afterwards.
tags: [deploy, vercel, github-actions, migrations, operations, workflow]
sources:
  - id: openwiki-source-5f5b95b3d6a215fa02ceb945
    resource: repo://.env.example
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-f76316a8c6c7a938c0585cd4
    resource: repo://.github/workflows/deploy-aws.yml
  - id: openwiki-source-6766b7a0c14857435d2077c9
    resource: repo://.github/workflows/deploy.yml
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-933c62fa2383d76225c96eb5
    resource: repo://backend/app/core/egress.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-51ead927cc43f35e220ea627
    resource: repo://backend/app/db/checkpointer.py
  - id: openwiki-source-48da13ff10650a1cb4ac7718
    resource: repo://backend/app/db/migrate.py
  - id: openwiki-source-26b852c215c1dc4649cbde36
    resource: repo://backend/vercel.json
  - id: openwiki-source-a2371d6362e5db4bc834ad03
    resource: repo://CLAUDE.md
  - id: openwiki-source-82b4a7ca109f9768db60ccbf
    resource: repo://db/migrations/README.md
  - id: openwiki-source-ea52170285fb95e5ee02fc40
    resource: repo://deploy/aws/deploy.sh
  - id: openwiki-source-0481f770819c385f3b507020
    resource: repo://docker-compose.staging.yml
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-58800f91b2c5ba1fd510c413
    resource: repo://docs/DEPLOY_AWS.md
  - id: openwiki-source-e2b923750735c644bf0f22f5
    resource: repo://frontend/app/api/copilotkit/%5B%5B...slug%5D%5D/route.ts
  - id: openwiki-source-a0ebc66d448ae6aa5723800b
    resource: repo://frontend/vercel.json
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-0908473e2445de9a37b6928f
    resource: repo://scripts/smoke.sh
generated: { by: "openwiki/0.7.2", at: "2026-11-30T16:33:31.550Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-11-30T16:33:31.550Z
---

# Deploying by Hand

**Nothing deploys automatically.** A merge to `master` builds nothing, a push to any branch builds nothing, and there are no preview deployments. Two things enforce this:

- `frontend/vercel.json` and `backend/vercel.json` both set `"git": { "deploymentEnabled": false }`, which turns off Vercel's Git integration for each project.
- `.github/workflows/deploy.yml` is the only path to production, and its only trigger is `workflow_dispatch`.

Before the Git integration was turned off, every push to any of twenty branches built both projects: 40 deployments in one day ([CLAUDE.md](../../CLAUDE.md)). Deploys were first moved into a workflow and git deploys disabled in #71, #72 and #76, and the workflow was made manual-only in #106 ([CHANGELOG](../../docs/CHANGELOG.md)).

There are two hand-run paths, and neither is triggered by git:

- **Vercel (production today):** the `Deploy` workflow (`deploy.yml`), described below.
- **AWS (self-hosted alternative):** `deploy/aws/deploy.sh`, run over SSH on a single EC2 instance. A second workflow, `deploy-aws.yml`, is also `workflow_dispatch`-only but is marked "Phase 2, not in use yet". See [The AWS alternative](#the-aws-alternative).

For vendor-level facts (regions, Supabase, Storage) see [Vercel and Supabase Specifics](../operations/deploy-and-vendors.md). For the topology see [Platform](../architecture/platform.md), and for variables see [Environments](../operations/environments.md).

## Running a deploy

1. Make sure the code you want shipped is on the branch you will dispatch from. The repo's guidance is to run it on `master`.
2. If the change includes a migration, apply it first. See [Order with migrations](#order-with-migrations).
3. In GitHub go to **Actions → Deploy → Run workflow** and pick the ref. The job checks out that ref, so what is deployed is whatever that ref contains, not necessarily `master`.
4. Watch both jobs finish, then run the [post-deploy checks](#post-deploy-checks).

The workflow needs one secret, `VERCEL_TOKEN`. `VERCEL_ORG_ID` (the Vercel team) is hard-coded in the workflow's `env` block because it is an identifier, not a credential. Each job names its project with `--project` instead of an opaque project id. The workflow has `contents: read` permission only.

### CI does not gate or trigger a deploy

`.github/workflows/ci.yml` is a separate workflow that runs on every pull request and every push to `master`. Its header says it deploys nothing ("that stays deploy.yml, by hand"). It runs backend lint (`ruff`), backend unit tests (`pytest -m "not integration"`), backend integration tests against a `pgvector/pgvector:pg17` service, and the frontend lint, `tsc --noEmit`, `npm run coverage` and `npm run build`. The unit, integration and frontend jobs also upload coverage to Codecov. The integration job builds its database the way a local stack does: it applies `db/init/*.sql`, then `python -m app.db.migrate`, then the seeds.

Nothing links CI to Deploy. `deploy.yml` does not wait for CI and does not check that it passed, so a dispatch on a red or unchecked ref deploys anyway. Before dispatching, look at the CI result for the commit you are shipping.

## What the workflow does

```mermaid
flowchart TD
  D["workflow_dispatch"] --> C["changes job: diff frontend/ and backend/"]
  C -->|"frontend=true"| F["frontend job: vercel deploy --prod --project sangam"]
  C -->|"backend=true"| B["backend job: vercel deploy --prod --project sangam-backend"]
  F --> PF["production: sangam-six-beta.vercel.app"]
  B --> PB["production: sangam-backend-one.vercel.app"]
```

The diagram shows the three jobs. The `frontend` and `backend` jobs each depend only on `changes`, so they run in parallel and nothing orders one before the other.

### The `changes` job and what it diffs

The `changes` job checks out with `fetch-depth: 0` and decides, per directory, whether to deploy. It compares `github.event.before` to `github.sha` using `git diff --quiet` over `frontend/` and over `backend/`, and writes `frontend=true|false` and `backend=true|false` as job outputs.

**A manual run never has a base to diff against.** `workflow_dispatch` events carry no `before`, and the script treats an empty value, an all-zero SHA, or a SHA that is not a known commit as "no usable base ref". It then sets both outputs to `true`. So when run by hand, **both projects always deploy**. This matches the repo's own instructions ("it deploys both projects"). The per-directory diff only matters for an event that does supply `before`, which this workflow no longer has. Changes outside `frontend/` and `backend/` (for example `db/` or `docs/`) would not trigger a deploy even under the diff.

### The deploy jobs

- Each runs `npm i -g vercel@latest`, then `vercel deploy --prod --yes --project <name> --token="$VERCEL_TOKEN"`.
- Both are bound to the GitHub `production` environment, with a URL shown on the run: `https://sangam-six-beta.vercel.app` (frontend, project `sangam`) and `https://sangam-backend-one.vercel.app` (backend, project `sangam-backend`).
- There is no `--prebuilt`, so **Vercel builds the code remotely** with the build environment configured on the Vercel project. The workflow's runner never builds anything.
- The CLI runs from the repo root. Each Vercel project's own **Root Directory** setting (`frontend` or `backend`) picks the subdirectory, and that is also where Vercel reads `vercel.json` from. A `vercel.json` at the repo root would do nothing.
- Project environment variables come from the Vercel dashboards, not from GitHub or `.env`. See [Environments](../operations/environments.md).

### Concurrency

The workflow uses `concurrency: group: deploy-${{ github.ref }}` with `cancel-in-progress: false`. A second dispatch on the same ref queues behind the running one, and a production deploy is never cancelled mid-flight. Dispatches on different refs are in different groups and can run at the same time.

## Order with migrations

**The workflow does not migrate.** Migrations are never applied by a deploy, a build or `make up` against a managed database. They are an explicit separate step: `make migrate ENV=staging` (see [Writing a Migration](./writing-a-migration.md)). `ENV=staging` here only points your local tooling at the managed database. It deploys nothing, and it is the same database the deployed app serves.

`ENV=staging` selects the `docker-compose.staging.yml` overlay, which sets `DATABASE_URL` from the `STAGING_DB_*` block in `.env` (host, port, user, password, name, `sslmode` defaulting to `require`), or from `STAGING_DATABASE_URL` if you set that instead. It sets it on both the `backend` and `pool-worker` services through a shared YAML anchor, because `extends` is resolved per file and the worker would otherwise keep the local URL. The overlay uses `:?` guards (on host, user and password), so an empty block fails with a readable message rather than quietly connecting to localhost. The role needs `CREATE` on the `public` schema and the `vector` and `pg_trgm` extensions ([.env.example](../../.env.example)). Avoid `make up ENV=staging` as a deploy step: it runs your own containers against the shared data. `make up` only runs its automatic migrate for `ENV=local` with the bundled `postgres` service enabled, so it skips it for any other ENV and when `COMPOSE_PROFILES` no longer includes `localdb`.

Run migrations **before** dispatching the deploy:

1. `make migrate-status ENV=staging` to see what is pending, then back up if it is a destructive change. Migrations are forward-only and run in filename order, each in one transaction. The status output also reports the LangGraph checkpointer's version (`checkpointer vN of vM`).
2. `make migrate ENV=staging`. This applies `db/migrations/*.sql` and then, only if those succeed, LangGraph's own checkpoint tables (`app/db/migrate.py` calls `PostgresSaver.setup()`).
3. Dispatch the Deploy workflow.

Why this order:

- The backend refuses to boot against a schema it does not match, in two ways. The lifespan runs `_verify_sql_catalog`, which raises `RuntimeError` when the SQL tool's allowlist (`catalog.py`) disagrees with the database. It then opens the checkpointer with `open_checkpointer`, which raises `RuntimeError` ("run make migrate") when the database's `checkpoint_migrations` version is not the one the installed langgraph expects. Deploying code that expects a table or column before migrating gives a backend that fails on cold start.
- **A langgraph upgrade needs a migrate too, with no `.sql` file involved.** The checkpoint DDL no longer runs at boot, because concurrent cold starts would race (the comment in `.env.example` that says the tables are "created at boot" is out of date). `open_checkpointer` only reads `checkpoint_migrations` and compares it with `CHECKPOINT_VERSION`, which is derived from the installed `AsyncPostgresSaver.MIGRATIONS`. So a deploy that bumps `langgraph-checkpoint-postgres` in the backend's dependencies must be preceded by `make migrate ENV=staging`, even when `db/migrations/` has nothing new. `make migrate-status` shows it as `pending`.
- Migrations are additive by default, so an already-running older backend keeps working on a migrated schema. That is what makes migrate-then-deploy safe. A destructive migration breaks that assumption, so plan it as a two-step change.
- The one rollout order the repo spells out (for the auth plan) is migrations, then backend, then frontend. The workflow does not enforce backend-before-frontend, because it starts both jobs together. If a frontend change depends on a new backend endpoint, deploy backend alone first (see below) or expect a short window where they disagree.

### The wiki is deployed separately

`make wiki-deploy` is a third, unrelated manual deploy. It is not part of `deploy.yml`. It exports `openwiki/` as a static site with `openwiki visualize --export` into a temp directory named `sangam-wiki`, then runs `vercel deploy --prod --yes --scope team-t4d-projects` on it, so the directory name becomes the Vercel project `sangam-wiki`. It runs from your machine and needs a one-time `npx vercel login`. The Deploy workflow never touches it, and dispatching the workflow does not republish the wiki ([CLAUDE.md](../../CLAUDE.md) lists the published URL).

### Deploying only one project

The dispatch form has no inputs, so there is no switch for one project. The `changes` job has no way to produce a single-project result for a manual run. To ship just one, you would have to run the Vercel CLI yourself with the same `vercel deploy --prod --project ...` command, and that needs the token and a linked checkout. The documented, supported path is the workflow, which deploys both.

## The AWS alternative

`docs/DEPLOY_AWS.md` describes a self-hosted deploy on one EC2 instance. Postgres, Storage and sign-in stay on Supabase, and Caddy on the instance serves HTTPS. Nothing deploys on a push: someone with the server key runs the script.

**`deploy/aws/deploy.sh [ref]`** runs on the instance, with `ref` defaulting to `origin/master`:

1. It takes an exclusive `flock` on `deploy/aws/.deploy.lock`, so a second concurrent deploy stops instead of building from a moving checkout. It also refuses to run without `deploy/aws/.env` or with local changes in the checkout.
2. It fetches and checks out the ref detached, tags images with the short SHA, and runs `docker compose build --pull` while the old containers keep serving.
3. **It migrates by default**, before the restart: `docker compose run --rm --no-deps backend python -m app.db.migrate`. `MIGRATE=0` skips it. That is the same runner as `make migrate`, so it also does the LangGraph checkpointer step. Use `MIGRATE=0` when you would rather back up and run `make migrate ENV=staging` yourself, for example when the Vercel deploy shares the same database.
4. It runs `docker compose up -d --remove-orphans` and reloads Caddy, then waits up to 30 × 5 s for both backend and frontend to report healthy.
5. Only when both are healthy does it retag the images `:latest` and append a line to `deployed.txt`. After a failure `:latest` still names the last good deploy. It prunes images older than a week to keep rollback candidates.

`NEXT_PUBLIC_*` values and domains come from `deploy/aws/.env` and are compiled into the frontend image, so changing one needs another `./deploy.sh`. Backend-only settings need just `docker compose up -d`.

**A deploy interrupts running Imports and chats**: the backend gets 30 s to finish on restart, and an Import takes 15–20 minutes, so check nobody is mid-Import first. Rolling back means `./deploy.sh <older-sha>`, which rebuilds mostly from cached layers. Migrations are not rolled back, so use `MIGRATE=0` when the older commit has fewer of them. There is no 1800 s ceiling here, and no keep-warm cron is needed.

Post-deploy checks are `curl -s https://api.<domain>/health` and the app host returning 200, then sign-in and an Ask turn.

**`deploy-aws.yml`** (`Deploy (AWS)`) is the same flow driven from GitHub Actions and is not in use. Its header lists open review points to apply first (master only, actions pinned by SHA, `packages: read` on deploy). It has a `migrate` boolean input defaulting to true, builds both images to GHCR, copies a bundle to the instance over SSH, pulls, optionally migrates, brings the stack up and waits for health. Its `concurrency` group is a single `deploy-aws` with no cancellation, and the deploy job is bound to the `aws-production` environment. Domains and hosts are kept in secrets because the repo and its Actions logs are public.

## Function limits to keep in mind

- **`maxDuration` is 1800 s on both sides.** `backend/vercel.json` sets `functions["app/main.py"].maxDuration` to `1800`. The frontend sets the same value in code, in `frontend/app/api/copilotkit/[[...slug]]/route.ts` (`export const maxDuration = 1800`), because every Import turn streams through that proxy and a large Import takes 15–20 minutes. Keep the two equal. A lower proxy limit cuts the stream while the backend still works, and a lower backend limit kills the run behind a healthy proxy. 1800 s needs Vercel Pro's extended-duration setting.
- **Region `bom1`** on both projects, next to the Supabase database in Mumbai.
- **Python bundle limit is 500 MB.** The backend's dependencies are about 256 MB, so adding a heavy dependency is a deploy risk. This is why Storage is called over plain `httpx`.
- **Request bodies are capped at a few MB** on Vercel Functions, which is why large uploads go straight from the browser to Supabase Storage on signed URLs.
- **`NEXT_PUBLIC_*` is inlined at build time.** Changing one in the Vercel dashboard has no effect until the frontend is redeployed. Dispatch the workflow again. It deploys both projects regardless.
- **Frontend dependencies are installed by Vercel at build.** `frontend/package.json` (including its `overrides` block for security pins) and its lockfile are what the remote build uses. CI runs `npm run lint`, `npx tsc --noEmit`, `npm run coverage` and `npm run build`, so a green CI is the nearest thing to a pre-deploy check of the frontend manifest.
- **Backend env changes apply on the next deploy.** The backend reads its Vercel environment, which overrides the code defaults, so set or clear variables (model tiers, `DATABASE_URL`) before you dispatch. Blank values are treated as the default (`Settings` maps an empty string to the field default), so clearing a variable is safe. `STAGING_DB_*` is for local tooling only and does nothing on Vercel, because the backend reads `DATABASE_URL`.
- **Outbound fetches are guarded.** The backend's research and news fetches go through `app/core/egress.py`, which refuses private, loopback, link-local and internal addresses before and after DNS, on every redirect hop. TLS verification stays on, using certifi plus the bundled `app/core/certs/intermediates.pem`. Nothing here needs deploy configuration, but a site that fails to resolve to a public address, or whose chain is not trusted, is refused on the deployed backend exactly as locally.
- **Keep-warm cron.** `backend/vercel.json` also defines a cron that calls `GET /health` every five minutes (`*/5 * * * *`) to keep roughly one backend instance warm.

## Post-deploy checks

Both jobs reporting green only means Vercel accepted the build. Then check:

1. `curl -sI https://sangam-backend-one.vercel.app/health` returns 200 with an `x-vercel-id` that starts `bom1::`. `/health` is an open path, so no token is needed, and its body carries the connection pool's counts. It also proves the lifespan got through its checks, including the SQL catalog verification and the checkpointer version check, because a cold instance runs the lifespan before answering.
2. The backend's boot log has one line, `Sangam backend ready`, reporting process age, connect+catalog time, boot time, model, research-at-once, db-pool and gate slots. Look for `SQL catalog drift` errors or a `run make migrate` checkpoint error if the backend does not come up, since those are the migrations-not-applied signatures. A `Storage is Supabase project ... deployed buckets` warning means the backend's database is not the Storage project's own and no `STORAGE_BUCKET_SUFFIX` is set. The Langfuse and LangSmith tracing lines are **not** in the boot log: agents are built on the first request that needs one (log line `Agents built on first use`), so tracing state appears only after the first Ask, Import or Pitch call.
3. Open the frontend (`https://sangam-six-beta.vercel.app`) signed out. Public pages should render, and `/import` should redirect to sign in.
4. Sign in and load a data-backed page (the registry). This exercises the frontend-to-backend path and the database.
5. For a change that touches chat or Import, run one short Ask turn. This is also the first thing that builds the agents on a cold instance, so it is where a model, tracing or graph configuration problem first shows up, and the proxy to the backend has the 1800 s ceiling, so that path is the one a limit mismatch breaks.
6. Confirm the backend env still has `DATABASE_URL` (session pooler), `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` and `ALLOWED_ORIGINS`, and that `DEV_AUTH` is unset.

`make smoke` is not a production check. It defaults to `localhost` URLs and authenticates with `Bearer dev`, which only works when `DEV_AUTH` is on, and that must never be set on a deployed backend. See [Vercel and Supabase Specifics](../operations/deploy-and-vendors.md#checking-a-deployment) for the full checklist.

## Rolling back

The workflow has no rollback step. Vercel keeps earlier deployments, and the dashboard can promote one, but a promoted backend is still running against whatever schema you migrated. Migrations are forward-only, so a code rollback after a destructive migration is not safe. This is the reason to keep schema changes additive.

## Failure modes

| Symptom | Likely cause |
|---|---|
| Backend returns 500 or fails on cold start right after a deploy | Migrations were not applied first, so the SQL catalog check or the checkpointer version check fails. Run `make migrate ENV=staging`. Redeploy only if the code also needs it. |
| Cold start fails with "checkpoint schema vN, this langgraph expects vM: run make migrate" | A langgraph upgrade shipped without `make migrate`. Run it, with no new `.sql` file needed. |
| A changed `NEXT_PUBLIC_*` value is not visible | Env edited without a fresh frontend deploy. |
| Long Import runs cut off at a fixed time | The two `maxDuration` values differ, or extended duration is not enabled on the Vercel plan. |
| Run is waiting and nothing happens | An earlier dispatch on the same ref is still running. Deploys queue and are not cancelled. |
| Pushing or merging did not deploy | By design. Dispatch the workflow. |
