---
type: workflow
title: Deploying by Hand
description: How to deploy Sangam by hand, either through the manual Deploy GitHub Actions workflow (Vercel) or with deploy/aws/deploy.sh on the self-hosted EC2 instance. Covers what each path does, how to order a deploy with migrations, the staging overlay, checkpoint pruning, the 1800 s function limits, and the checks to run afterwards.
tags: [deploy, vercel, aws, ec2, caddy, github-actions, migrations, checkpoints, operations, workflow]
sources:
  - id: openwiki-source-5f5b95b3d6a215fa02ceb945
    resource: repo://.env.example
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-f76316a8c6c7a938c0585cd4
    resource: repo://.github/workflows/deploy-aws.yml
  - id: openwiki-source-6766b7a0c14857435d2077c9
    resource: repo://.github/workflows/deploy.yml
  - id: openwiki-source-6912362237957609fd3a098e
    resource: repo://.github/workflows/wiki.yml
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
  - id: openwiki-source-f02e5a0f02377dc73a92b67a
    resource: repo://deploy/aws/caddy/Caddyfile
  - id: openwiki-source-574f4616da8d6afc781535a5
    resource: repo://deploy/aws/compose.yaml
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
  - id: openwiki-source-3389819aa0f2ff0939e53590
    resource: repo://scripts/sql/prune_subagent_checkpoints.sql
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Deploying by Hand

**Nothing deploys the app automatically.** A merge to `master` builds nothing, a push to any branch builds nothing, and there are no preview deployments. There are two ways to ship, and both are run by a person:

- **Vercel (the main deploy).** `.github/workflows/deploy.yml` is the only workflow that deploys to Vercel, and its only trigger is `workflow_dispatch`. `frontend/vercel.json` and `backend/vercel.json` both set `"git": { "deploymentEnabled": false }`, which turns off Vercel's Git integration for each project.
- **A self-hosted EC2 instance (an alternative).** Someone with the server key runs `deploy/aws/deploy.sh` on the instance. See [Deploying to the AWS instance](#deploying-to-the-aws-instance).

Before the Git integration was turned off, every push to any of twenty branches built both projects: 40 deployments in one day ([CLAUDE.md](../../CLAUDE.md)). Deploys were first moved into a workflow and git deploys disabled in #71, #72 and #76, and the workflow was made manual-only in #106 ([CHANGELOG](../../docs/CHANGELOG.md)).

The one thing that does publish on its own is the documentation wiki, which is not the app. See [The wiki is published separately](#the-wiki-is-published-separately).

For vendor-level facts (regions, Supabase, Storage) see [Vercel and Supabase Specifics](../operations/deploy-and-vendors.md). For the topology see [Platform](../architecture/platform.md), and for variables see [Environments](../operations/environments.md).

## Running a Vercel deploy

1. Make sure the code you want shipped is on the branch you will dispatch from. The repo's guidance is to run it on `master`.
2. If the change includes a migration, apply it first. See [Order with migrations](#order-with-migrations).
3. In GitHub go to **Actions → Deploy → Run workflow** and pick the ref. The job checks out that ref, so what is deployed is whatever that ref contains, not necessarily `master`.
4. Watch both jobs finish, then run the [post-deploy checks](#post-deploy-checks).

The workflow needs one secret, `VERCEL_TOKEN`. `VERCEL_ORG_ID` (the Vercel team) is hard-coded in the workflow's `env` block because it is an identifier, not a credential. Each job names its project with `--project` instead of an opaque project id. The workflow has `contents: read` permission only.

### CI does not gate or trigger a deploy

`.github/workflows/ci.yml` is a separate workflow that runs on every pull request and every push to `master`. Its header says it deploys nothing ("that stays deploy.yml, by hand"). It runs backend lint (`ruff`), backend unit tests (`pytest -m "not integration"`), backend integration tests against a `pgvector/pgvector:pg17` service, and the frontend lint, `tsc --noEmit`, `npm run coverage` and `npm run build`. The unit, integration and frontend jobs also upload coverage to Codecov. The integration job builds its database the way a local stack does: it applies `db/init/*.sql`, then `python -m app.db.migrate`, then the seeds.

Nothing links CI to Deploy. `deploy.yml` does not wait for CI and does not check that it passed, so a dispatch on a red or unchecked ref deploys anyway. Before dispatching, look at the CI result for the commit you are shipping.

## What the Deploy workflow does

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

## Deploying to the AWS instance

`docs/DEPLOY_AWS.md` is a self-hosted alternative to the Vercel deploy: one EC2 instance (Ubuntu, `ap-south-1`) holds a checkout of the repo under `/opt/sangam`, builds both images itself, migrates and restarts them. Postgres, Storage and sign-in stay on Supabase. The doc is the setup guide (instance, DNS, Supabase redirect URLs, the instance's `deploy/aws/.env`); this section is only the deploy procedure.

### How it relates to the workflows

`deploy/aws/deploy.sh` run on the instance is the path **in use**. `.github/workflows/deploy-aws.yml` ("Deploy (AWS)") is a separate, **Phase 2 workflow that is not in use yet**: its header says the instance deploys itself with `deploy.sh`, and lists review points to apply first (master only, actions pinned by SHA, `packages: read` on the deploy job). It is unrelated to `deploy.yml`, which only ever targets Vercel. Neither workflow triggers the other, and both are `workflow_dispatch` only. If it were switched on, it would build both images on GitHub, push them to GHCR tagged with the commit SHA and `latest`, copy `compose.yaml`, the Caddyfile and `db/migrations` to the instance over SSH, then pull, optionally migrate (a `migrate` input, default true), restart and wait for the backend to report healthy, in an `aws-production` environment. The frontend's `NEXT_PUBLIC_*` build args would come from `AWS_NEXT_PUBLIC_*` repository secrets.

### Running `deploy.sh`

On the instance: `deploy/aws/deploy.sh [ref]`. The ref defaults to `origin/master` and can be a branch, tag or SHA. `MIGRATE=0` skips migrations. In order, the script:

1. Takes an exclusive `flock` on `deploy/aws/.deploy.lock`, so a second deploy stops instead of building from a moving checkout.
2. Requires `deploy/aws/.env` to exist and the checkout to have no local changes.
3. Runs `git fetch`, then checks out the ref detached, and tags images with the short SHA.
4. Runs `docker compose build --pull`. The old containers keep serving during the build, so the only downtime is the restart.
5. Unless `MIGRATE=0`, runs `docker compose run --rm --no-deps backend python -m app.db.migrate`, which applies `db/migrations/*.sql` and then the checkpointer tables, against whatever `DATABASE_URL` the instance's `.env` names.
6. Runs `docker compose up -d --remove-orphans`. The NGO pool worker sits behind the `ngo-pool` compose profile, so a plain `up` leaves it out. If it was already running before the deploy, the script restarts it on the new image with `docker compose --profile ngo-pool up -d ngo-pool-worker`, and a failure there exits non-zero. Then it reloads Caddy.
7. Polls up to 30 times at 5 s (150 s) until both the backend and the frontend containers report `healthy`. Only then does it retag both images as `:latest`, append `<sha> <timestamp> <ref>` to `deployed.txt`, and prune images and build cache older than 168 h (a week of commit images stay for rollback, and the build-cache prune stops layers from filling the disk).

If the restart fails or the stack is not healthy in time, it prints the last 100 log lines and exits non-zero. `:latest` still names the last good deploy, so a later bare `docker compose up -d` never runs the half-deployed build. The script is wrapped in one `main` function so that bash has read the whole file before the checkout replaces it.

### The stack it runs

`deploy/aws/compose.yaml` defines four services that a plain `up` starts, plus an optional fifth, reading secrets and domains from `.env` beside it:

- `backend`: image `ghcr.io/project-tech4dev/sangam-backend:${TAG:-latest}`, built from `backend/`, with `db/` mounted read-only at `/srv/db` for the migration runner, a 30 s stop grace and a `/health` healthcheck.
- `pool-worker`: the same backend image running `python -m app.ingest.pool.worker`, no port, `mem_limit` from `POOL_WORKER_MEM_LIMIT` (default 2g) and a 150 s stop grace. It claims nothing until a category is enabled. `deploy.sh` does not wait on it.
- `ngo-pool-worker` (optional): extends `pool-worker` but runs `python -m app.ingest.ngo_pool.worker`, under the `ngo-pool` profile. It is started by hand with `--profile ngo-pool`, so a deploy does not add its memory unless it was already running.
- `frontend`: built from `frontend/`, where `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` are build args guarded with `:?`, since they are compiled into the bundle. It reaches the backend at `http://backend:8000/agent` and starts only once the backend is healthy. `NEXT_OUTPUT=standalone` is set only in `frontend/Dockerfile`, so Vercel and local builds are unchanged.
- `caddy`: publishes 80 and 443 and mounts the `deploy/aws/caddy` folder (a folder, not the file, because git and tar replace files and a single-file mount would keep the old one). The Caddyfile has two site blocks taken from `APP_DOMAIN` and `API_DOMAIN`, proxying to `frontend:3000` and `backend:8000`, and Caddy fetches the certificates. No domain is written in the public repo.

### Things that differ from Vercel

- A deploy restarts the backend with only 30 s of grace, so it interrupts running Imports and chats. An Import takes 15–20 minutes, so check nobody is mid-Import first.
- There is no 1800 s ceiling, no cold start and no keep-warm cron: one instance, one container each.
- A changed `NEXT_PUBLIC_*` value or domain needs `./deploy.sh` (it rebuilds the frontend). A backend-only setting needs an edit of `.env` and `docker compose up -d`.
- Rollback is deploying the older SHA (`./deploy.sh <older-sha>`, listed in `deployed.txt`). Migrations are additive and not rolled back, so use `MIGRATE=0` when the older commit has fewer of them.
- Checks: `curl -s https://api.<domain>/health`, then the frontend and a sign-in. Use the session pooler on port 5432 for `DATABASE_URL`, never `DEV_AUTH`, and never `STAGING_DB_*` or `LOCAL_DB_*` on the instance.

## Order with migrations

**The Vercel deploy does not migrate.** Migrations are never applied by a deploy, a build or `make up` against a managed database. They are an explicit separate step: `make migrate ENV=staging` (see [Writing a Migration](./writing-a-migration.md)). `ENV=staging` here only points your local tooling at the managed database. It deploys nothing, and it is the same database the deployed app serves. (`deploy/aws/deploy.sh` does run the migrator by default; see above.)

`ENV=staging` selects the `docker-compose.staging.yml` overlay, which sets `DATABASE_URL` for both the `backend` and `pool-worker` services from the `STAGING_DB_*` block in `.env` (host, port, user, password, name, `sslmode` defaulting to `require`), or from `STAGING_DATABASE_URL` if you set that instead. The overlay uses `:?` guards, so an empty block fails with a readable message rather than quietly connecting to localhost. The role needs `CREATE` on the `public` schema and the `vector` and `pg_trgm` extensions ([.env.example](../../.env.example)). Avoid `make up ENV=staging` as a deploy step: it runs your own containers against the shared data. `make up` only runs its automatic migrate for `ENV=local` with the bundled `postgres` service enabled, so it skips it for any other ENV and when `COMPOSE_PROFILES` no longer includes `localdb`.

Run migrations **before** dispatching the deploy:

1. `make migrate-status ENV=staging` to see what is pending, then back up if it is a destructive change. Migrations are forward-only and run in filename order, each in one transaction. The status output also reports the LangGraph checkpointer's version (`checkpointer vN of vM`).
2. `make migrate ENV=staging`. This applies `db/migrations/*.sql` and then, only if those succeed, LangGraph's own checkpoint tables (`app/db/migrate.py` calls `PostgresSaver.setup()`).
3. Dispatch the Deploy workflow.

Why this order:

- The lifespan also refuses to boot a misconfigured host before it touches the database. `refuse_open_auth` raises `RuntimeError` when `SUPABASE_URL` is empty (sign-in off) or `DEV_AUTH` is on, unless `ALLOW_DEV_USER` is set, which is for local development only.
- The backend refuses to boot against a schema it does not match, in two ways. The lifespan runs `_verify_sql_catalog`, which raises `RuntimeError` when the SQL tool's allowlist (`catalog.py`) disagrees with the database. It then opens the checkpointer with `open_checkpointer`, which raises `RuntimeError` ("run make migrate") when the database's `checkpoint_migrations` version is not the one the installed langgraph expects. Deploying code that expects a table or column before migrating gives a backend that fails on cold start.
- **A langgraph upgrade needs a migrate too, with no `.sql` file involved.** The checkpoint DDL no longer runs at boot, because concurrent cold starts would race. So a deploy that bumps `langgraph-checkpoint-postgres` in the backend's dependencies must be preceded by `make migrate ENV=staging`, even when `db/migrations/` has nothing new. `make migrate-status` shows it as `pending`.
- Migrations are additive by default, so an already-running older backend keeps working on a migrated schema. That is what makes migrate-then-deploy safe. A destructive migration breaks that assumption, so plan it as a two-step change.
- The one rollout order the repo spells out (for the auth plan) is migrations, then backend, then frontend. The workflow does not enforce backend-before-frontend, because it starts both jobs together. If a frontend change depends on a new backend endpoint, deploy backend alone first (see below) or expect a short window where they disagree.

### Pruning checkpoints

Checkpoint tables grow with every graph step. Two make targets, both honouring `ENV`, help keep them in check:

- `make checkpoint-sizes` reports checkpoint bytes by table, thread and channel (`THREAD=<id>` for one thread).
- `make prune-checkpoints` deletes the subagent checkpoint namespaces (`checkpoint_ns <> ''`) of threads whose latest top-level checkpoint is more than 6 hours old. It is a **dry run unless `APPLY=1`**, and `THREAD=<id>` limits it to one thread. A thread is skipped when its latest checkpoint has any pending write (a paused `__interrupt__` or a run that died mid-step, both of which resume from it), and, when applying, when it moved on since it was picked. Top-level chains are never cut, because messages and files are delta channels and cutting them would empty a chat. The disk shrinks only after `pg_repack` or `VACUUM FULL` on the three tables.

### The wiki is published separately

The `make wiki-deploy` target no longer exists. The documentation wiki under `openwiki/` is published by `.github/workflows/wiki.yml`, which runs `openwiki visualize openwiki --export` and deploys the result to GitHub Pages (`wiki.asksangam.org`). It triggers on a push to `master` that changes `openwiki/**`, and can also be dispatched by hand. It is not part of `deploy.yml`, never touches Vercel, and dispatching the Deploy workflow does not republish it. Refreshing the pages themselves is `make wiki-update`, which costs money; `make wiki-preview` shows the site locally.

### Deploying only one project

The Deploy workflow's dispatch form has no inputs, so there is no switch for one project. The `changes` job has no way to produce a single-project result for a manual run. To ship just one, you would have to run the Vercel CLI yourself with the same `vercel deploy --prod --project ...` command, and that needs the token and a linked checkout. The documented, supported path is the workflow, which deploys both.

## Function limits to keep in mind

These apply to Vercel.

- **`maxDuration` is 1800 s on both sides.** `backend/vercel.json` sets `functions["app/main.py"].maxDuration` to `1800`. The frontend sets the same value in code, in `frontend/app/api/copilotkit/[[...slug]]/route.ts` (`export const maxDuration = 1800`), because every Import turn streams through that proxy and a large Import takes 15–20 minutes. Keep the two equal. A lower proxy limit cuts the stream while the backend still works, and a lower backend limit kills the run behind a healthy proxy. 1800 s needs Vercel Pro's extended-duration setting.
- **Region `bom1`** on both projects, next to the Supabase database in Mumbai.
- **Python bundle limit is 500 MB.** The backend's dependencies are about 256 MB, so adding a heavy dependency is a deploy risk. This is why Storage is called over plain `httpx`.
- **Request bodies are capped at a few MB** on Vercel Functions, which is why large uploads go straight from the browser to Supabase Storage on signed URLs.
- **`NEXT_PUBLIC_*` is inlined at build time.** Changing one in the Vercel dashboard has no effect until the frontend is redeployed. Dispatch the workflow again. It deploys both projects regardless.
- **Frontend dependencies are installed by Vercel at build.** `frontend/package.json` (including its `overrides` block for security pins) and its lockfile are what the remote build uses. CI runs `npm run lint`, `npx tsc --noEmit`, `npm run coverage` and `npm run build`, so a green CI is the nearest thing to a pre-deploy check of the frontend manifest.
- **Backend env changes apply on the next deploy.** The backend reads its Vercel environment, which overrides the code defaults, so set or clear variables (model tiers, `DATABASE_URL`) before you dispatch. Blank values are treated as the default (`Settings` maps an empty string to the field default for its model, numeric, `ASK_WEB` and `SCOUT_AUTO_SAVE` fields, and an empty `DEV_AUTH` means off), so clearing a variable is safe. `STAGING_DB_*` is for local tooling only and does nothing on Vercel, because the backend reads `DATABASE_URL`.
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

The Deploy workflow has no rollback step. Vercel keeps earlier deployments, and the dashboard can promote one, but a promoted backend is still running against whatever schema you migrated. Migrations are forward-only, so a code rollback after a destructive migration is not safe. This is the reason to keep schema changes additive. On the AWS instance, rollback is redeploying an older SHA (see above).

## Failure modes

| Symptom | Likely cause |
|---|---|
| Backend returns 500 or fails on cold start right after a deploy | Migrations were not applied first, so the SQL catalog check or the checkpointer version check fails. Run `make migrate ENV=staging`. Redeploy only if the code also needs it. |
| Cold start fails with "checkpoint schema vN, this langgraph expects vM: run make migrate" | A langgraph upgrade shipped without `make migrate`. Run it, with no new `.sql` file needed. |
| Backend dies at boot with "SUPABASE_URL is empty" or "DEV_AUTH is on" | `refuse_open_auth` blocked the boot. Set `SUPABASE_URL` and unset `DEV_AUTH` on that host. |
| A changed `NEXT_PUBLIC_*` value is not visible | Env edited without a fresh frontend deploy. |
| Long Import runs cut off at a fixed time | The two `maxDuration` values differ, or extended duration is not enabled on the Vercel plan. |
| Run is waiting and nothing happens | An earlier dispatch on the same ref is still running. Deploys queue and are not cancelled. |
| `deploy.sh` prints "another deploy is running" or "the checkout has local changes" | The lock is held, or someone edited files in `/opt/sangam`. |
| `deploy.sh` ends "not healthy after 150 s" | Check the printed backend and frontend logs; usually unmigrated database (run without `MIGRATE=0`), a wrong `DATABASE_URL` host or port, or a set `NEO4J_URI` the instance cannot reach. `:latest` still names the last good deploy. |
| Pushing or merging did not deploy | By design. Dispatch the workflow (or run `deploy.sh`). |
