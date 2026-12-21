---
type: operations reference
title: Deploy and vendors
description: Operating facts for Sangam's delivery and vendors - the CI workflow, Dependency review check, Codecov and Dependabot-driven bumps (none of which deploy), versus the hand-run Deploy workflow, plus the two Vercel projects, the self-hosted single-EC2 AWS alternative, Supabase, model providers, Tavily, Langfuse and Neo4j Aura and what each does when unconfigured or down.
tags: [operations, vercel, aws, ec2, caddy, supabase, deployment, ci, codecov, dependabot, dependency-review, tavily, langfuse, neo4j, storage, model-providers]
sources:
  - id: openwiki-source-5f5b95b3d6a215fa02ceb945
    resource: repo://.env.example
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-cffc175ad16f1cf0f4a9e43f
    resource: repo://.github/workflows/dependency-review.yml
  - id: openwiki-source-f76316a8c6c7a938c0585cd4
    resource: repo://.github/workflows/deploy-aws.yml
  - id: openwiki-source-6766b7a0c14857435d2077c9
    resource: repo://.github/workflows/deploy.yml
  - id: openwiki-source-6912362237957609fd3a098e
    resource: repo://.github/workflows/wiki.yml
  - id: openwiki-source-cca12af1e5c1e67e98d95ef0
    resource: repo://backend/app/agentkit/models.py
  - id: openwiki-source-ca736c25c2a1bb0e95531706
    resource: repo://backend/app/api/routes/documents.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-933c62fa2383d76225c96eb5
    resource: repo://backend/app/core/egress.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-51ead927cc43f35e220ea627
    resource: repo://backend/app/db/checkpointer.py
  - id: openwiki-source-8c4d96626089e75f0817872b
    resource: repo://backend/app/ingest/adapters/tavily_news.py
  - id: openwiki-source-d6ae1b935f35d5f42105acc8
    resource: repo://backend/app/ingest/calls/pull.py
  - id: openwiki-source-005aaff315c996a45f8735d6
    resource: repo://backend/app/ingest/calls/run.py
  - id: openwiki-source-9a78159bc32f1e4e6ca68b3f
    resource: repo://backend/app/ingest/news/run.py
  - id: openwiki-source-8435235ab2cb71b0a59e945a
    resource: repo://backend/app/ingest/ngo_pool/refresh.py
  - id: openwiki-source-743bfe424fe58517ff750c74
    resource: repo://backend/app/ingest/pool/worker.py
  - id: openwiki-source-602238f4e5bb2de7ed53155c
    resource: repo://backend/app/ingest/reading/access.py
  - id: openwiki-source-3ff01b6e5aef20180dad167e
    resource: repo://backend/app/ingest/reading/fetch.py
  - id: openwiki-source-6f72dc9fc2c243528a213552
    resource: repo://backend/app/ingest/reading/ocr.py
  - id: openwiki-source-8f34ddc736c8447b4a9f10e6
    resource: repo://backend/app/ingest/refresh/change_check.py
  - id: openwiki-source-51e6adf4243b3601b40e5803
    resource: repo://backend/app/ingest/tools/research_tools.py
  - id: openwiki-source-465a2de3f088ab05c5629202
    resource: repo://backend/app/integrations/graphiti.py
  - id: openwiki-source-bbb88a9dc2dd928de209ddbb
    resource: repo://backend/app/integrations/storage.py
  - id: openwiki-source-77f44179d2b1ede3192f7afe
    resource: repo://backend/app/integrations/tracing.py
  - id: openwiki-source-55002f5b1d39cf35fd6d60e2
    resource: repo://backend/app/main.py
  - id: openwiki-source-2cb600e0a4ffc003c561ea67
    resource: repo://backend/app/matching/scan.py
  - id: openwiki-source-45de68599f194f0dd835b3ab
    resource: repo://backend/app/proposals/brief.py
  - id: openwiki-source-070c6307b3860e1806baf566
    resource: repo://backend/pyproject.toml
  - id: openwiki-source-26b852c215c1dc4649cbde36
    resource: repo://backend/vercel.json
  - id: openwiki-source-a2371d6362e5db4bc834ad03
    resource: repo://CLAUDE.md
  - id: openwiki-source-5f7022cb75865b779a5792a0
    resource: repo://codecov.yml
  - id: openwiki-source-f317ee207e1653d2033c81a4
    resource: repo://CONTRIBUTING.md
  - id: openwiki-source-d30055a5d1805fa7fbb732a7
    resource: repo://db/migrations/0083_storage_buckets_100mb.sql
  - id: openwiki-source-f02e5a0f02377dc73a92b67a
    resource: repo://deploy/aws/caddy/Caddyfile
  - id: openwiki-source-574f4616da8d6afc781535a5
    resource: repo://deploy/aws/compose.yaml
  - id: openwiki-source-ea52170285fb95e5ee02fc40
    resource: repo://deploy/aws/deploy.sh
  - id: openwiki-source-e8e61d605125cac4d909755e
    resource: repo://docs/ARCHITECTURE.md
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-58800f91b2c5ba1fd510c413
    resource: repo://docs/DEPLOY_AWS.md
  - id: openwiki-source-e2b923750735c644bf0f22f5
    resource: repo://frontend/app/api/copilotkit/%5B%5B...slug%5D%5D/route.ts
  - id: openwiki-source-a67a61b15a799417aa411956
    resource: repo://frontend/next.config.ts
  - id: openwiki-source-1047363cf615000e4c9bb694
    resource: repo://frontend/package.json
  - id: openwiki-source-a0ebc66d448ae6aa5723800b
    resource: repo://frontend/vercel.json
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Deploy and Vendors

Docker compose at the repository root is for local development. A deployed Sangam is either two Vercel projects (the primary path) or one self-hosted EC2 instance (the AWS alternative, which has its own compose file), in both cases backed by managed services, and each vendor has a few non-obvious constraints. This page collects them, and separates the GitHub automation that only *checks* code (CI, Dependency review, Codecov, Dependabot bumps) from the one workflow that *deploys* it. For environment variables and per-environment differences see [Environments](./environments.md); for the manual deploy procedure see [Deploying by Hand](../workflows/deploying-by-hand.md); for how the backend is assembled see [Platform](../architecture/platform.md).

## Checks versus deploys

The application is never deployed automatically, and nothing that runs on a push deploys it. (The one automatic publisher, `wiki.yml`, only exports the `openwiki/` pages to GitHub Pages.)

| Workflow / service | Trigger | What it does | Deploys? |
|---|---|---|---|
| `ci.yml` (**CI**) | every pull request and every push to `master` | lint, tests with coverage, frontend build | No |
| `dependency-review.yml` (**Dependency review**) | every pull request | fails a PR whose lockfile changes add a package with a high or critical advisory | No |
| Codecov | uploads from the two backend CI test jobs and the frontend job | merges coverage and sets PR status checks | No |
| `deploy.yml` (**Deploy**) | `workflow_dispatch` only (Actions → Deploy → Run workflow) | `vercel deploy --prod` per project | Yes, by hand |
| `wiki.yml` (**Wiki**) | push to `master` that changes `openwiki/**`, or `workflow_dispatch` | static export of the wiki to GitHub Pages (refreshing the pages is `make wiki-update`, not this workflow) | No (not the app) |
| `deploy-aws.yml` (**Deploy (AWS)**) | `workflow_dispatch` only | builds images, pushes to GHCR, has the instance pull them | Not in use ("Phase 2"); the AWS path today is `deploy/aws/deploy.sh` run on the instance |

Migrations are not part of any of these: they are run by hand with `make migrate`.

### CI

`.github/workflows/ci.yml` opens with a comment that it deploys nothing. It has `contents: read` permission and a concurrency group `ci-<ref>` with `cancel-in-progress: true`, so a newer push to the same ref cancels the older run. Four jobs run in parallel:

- **`backend-lint`**: `uv sync --frozen` on Python 3.12, then `ruff check . --output-format=github` (ruff is pinned to `0.16.8` in `backend/pyproject.toml`).
- **`backend-unit`**: `pytest -m "not integration" --cov --cov-report=xml`, uploaded to Codecov with flag `backend-unit`.
- **`backend-integration`**: runs against a `pgvector/pgvector:pg17` service container on port 5433. It applies `db/init/*.sql`, then `app.db.migrate`, `seed.seed` and `seed.taxonomy_seed` (what compose init plus `make migrate` and `make seed` give locally), then `pytest -m integration -rs`, uploaded with flag `backend-integration`. `-rs` lists skips because a test skipping for "Postgres not reachable" would mean a broken job, not a pass. Two tests in `tests/test_migration_integrity.py` (`test_preserved_row_counts`, `test_documents_sequence_advanced`) are deselected: they check a restore of the original dump, which the seeder never creates.
- **`frontend`**: Node 22, `npm ci`, `npm run lint`, `npx tsc --noEmit`, `npm run coverage` (`vitest run --coverage`, `frontend/coverage/lcov.info` uploaded with flag `frontend`), then `npm run build`.

Evals (the `eval` marker, which calls real models) are not run in CI. See [Testing overview](../testing/overview.md) for the tiers.

### Dependency review

`.github/workflows/dependency-review.yml` runs `actions/dependency-review-action@v4` on pull requests with `fail-on-severity: high` and `comment-summary-in-pr: on-failure`. It judges only what the PR's lockfile changes add; advisories already open stay in GitHub's Security → Dependabot alerts.

### Codecov

All three coverage uploads (the two backend jobs and the frontend job) authenticate with GitHub OIDC (`id-token: write`; `use_oidc` is off for fork PRs, which fall back to a tokenless upload), so no Codecov token is stored. Backend uploads carry flags `backend` plus `backend-unit` or `backend-integration`; the frontend carries `frontend`. `codecov.yml` merges uploads into one report per commit (flags carry forward) and turns the global project and patch statuses off, gating per component instead so one side's figure cannot sink the other's. Each of the `backend` (`backend/**`) and `frontend` (`frontend/**`) components has three statuses: a `floor-` project status at 75%, a project status that may not fall more than 1% below the base commit (`target: auto`, `threshold: 1%`), and a **patch** status (lines a PR adds or changes) of at least 75%. `fixes` rules map the relative paths in `coverage.xml` and `lcov.info` (`app/`, `lib/`, `features/`, `components/`) back to `backend/` and `frontend/`.

### Dependabot-driven bumps

`docs/CHANGELOG.md` records version bumps made in response to Dependabot alerts (2026-10-16): `next` 16.3.8, CopilotKit `~1.75.2`, `undici` and `katex` forced through npm `overrides` in `frontend/package.json`, and PyJWT 2.15.1. Later work has moved on from some of those figures: `frontend/package.json` now asks for `next` `^16.4.6`, still pins CopilotKit at `~1.75.2` (with `@ag-ui/client` at exactly `0.0.59`), and its `overrides` also carry `@hono/node-server`, `graphql-scalars` and a `minimatch` pin under `@typescript-eslint/typescript-estree`, alongside `undici` and `katex`. The backend declares PyJWT only as the floor `pyjwt[crypto]>=2.9` in `backend/pyproject.toml`; the exact version is whatever the lockfile resolves. Those bumps land as ordinary pull requests, so they pass through CI and Dependency review like any other change, and are deployed only when someone runs Deploy. There is no `.github/dependabot.yml` in the repository (the plan in `docs/features/2026-10-16-ci.md` proposes one), so scheduling and grouping of Dependabot PRs is configured outside the repo, if at all. See [Platform](../architecture/platform.md) for the plan-versus-code discussion.

```mermaid
flowchart LR
  B[Browser] --> F["Vercel project sangam (frontend/, bom1)"]
  F -- "/api/copilotkit proxy, 1800 s" --> API["Vercel project sangam-backend (backend/, bom1)"]
  B -- "REST + signed Storage URLs" --> API
  API --> PG[("Supabase Postgres, ap-south-1, session pooler :5432")]
  API --> ST["Supabase Storage (REST, service key)"]
  B -- "sign-in" --> AU["Supabase Auth"]
  API -- "JWKS verify" --> AU
  API --> TV["Tavily"]
  API --> LF["Langfuse"]
  API -.-> N4[("Neo4j Aura (optional)")]
```

## Vercel

### Two projects, no automatic deploys

| Project | Root directory | Notes |
|---|---|---|
| `sangam` | `frontend` | Next.js app |
| `sangam-backend` | `backend` | FastAPI, framework preset `fastapi`, entrypoint `app/main.py` |

- Each project's `vercel.json` sets `"git": { "deploymentEnabled": false }`, so a push or merge never builds anything and there are no preview deployments. Production changes only when someone runs the manual **Deploy** workflow (`workflow_dispatch` only), which runs `vercel deploy --prod` against each project using the `VERCEL_TOKEN` secret. Each job is skipped when its directory is unchanged, except a manual run has no usable base ref and so deploys both. Runs are serialised per ref (`concurrency` group `deploy-<ref>`, `cancel-in-progress: false`), so a second run queues behind a deploy in flight rather than cancelling it.
- A `vercel.json` only works inside its project's **Root Directory** (`frontend/` or `backend/`); a copy at the repo root does nothing.
- `NEXT_PUBLIC_*` variables are inlined at build time, so changing one needs a fresh deploy, not just an environment edit.
- The Python bundle limit is 500 MB; the backend's dependency tree is roughly 256 MB. This is also why Supabase Storage is called over plain `httpx` rather than the `supabase` SDK, which would pull in extra client libraries.

### Region: `bom1`

Both `vercel.json` files pin `"regions": ["bom1"]` (Mumbai), next to the Supabase project in ap-south-1. At Vercel's default `iad1` every Postgres round trip crossed continents (~200 ms), so a 2 ms query cost over a second once `BEGIN`, `set_config` and `COMMIT` were counted. `curl -sI <backend>/health` should show `x-vercel-id: bom1::bom1`.

### Duration: 1800 s, and the two limits must match

`backend/vercel.json` sets `functions["app/main.py"].maxDuration` to `1800`. The frontend's `vercel.json` has no `functions` block; its long-running function is the CopilotKit proxy route `frontend/app/api/copilotkit/[[...slug]]/route.ts`, which declares `export const maxDuration = 1800`. Every Import turn streams through that route, and an 8-organisation Import takes 15-20 minutes, so:

- **Keep the two values equal.** If the proxy's limit were lower, Vercel would cut the stream while the backend was still working; if the backend's were lower, the run would be killed under a healthy proxy.
- 1800 s requires Vercel Pro's extended-duration setting.
- Long jobs also budget themselves under this ceiling: for example the news verifier's `news_verify_seconds` (600) exists so a pull still ends inside the 1800 s function limit.

If the CopilotKit proxy is ever removed (see [Frontend](../architecture/frontend.md)), the backend's `maxDuration` stays, because the browser would then stream straight from the backend.

### Keep-warm cron

`backend/vercel.json` defines a cron that calls `GET /health` every five minutes (`*/5 * * * *`). `/health` returns `{"status": "ok"}` plus, once the pool is open, a `pool` block of counts only (`pool_max`, `pool_size`, `pool_available`, `requests_waiting`, `requests_errors`, `connections_errors`) so you can see whether requests are queuing for a connection; it is one of the open paths that skip authentication. A request to a cold instance runs the lifespan (opens the Postgres pool, verifies the SQL catalog, opens the checkpointer and optional graph), so the cron keeps roughly one instance warm. It does nothing for concurrent bursts, which still start new instances. Agents themselves are built lazily on the first request that needs one, so a REST cold start does not pay for the agent stack.

## AWS: one self-hosted EC2 instance

`docs/DEPLOY_AWS.md` describes a self-hosted alternative to the Vercel deploy. Postgres, Storage and sign-in stay on Supabase; the instance (Ubuntu 24.04, `t3.large`, 30 GiB, in ap-south-1 beside Supabase) runs a Docker compose stack from `deploy/aws/compose.yaml`. Nothing deploys on a push here either: someone with the server key runs the script on the instance.

```mermaid
flowchart LR
  B[Browser] --> CF["Cloudflare DNS (DNS only)"]
  CF --> CA["Caddy :80/:443 (Let's Encrypt)"]
  CA -- "APP_DOMAIN" --> FE["frontend :3000"]
  CA -- "API_DOMAIN" --> BE["backend :8000"]
  FE -- "AGENT_URL http://backend:8000/agent" --> BE
  BE --> SB[("Supabase: Postgres, Storage, Auth")]
  PW["pool-worker (same backend image)"] --> SB
```

- **Services.** `backend` and `pool-worker` share one image (`ghcr.io/project-tech4dev/sangam-backend`); the worker runs `python -m app.ingest.pool.worker`, has no port, and claims nothing until a funder category is enabled. Its memory is capped by `POOL_WORKER_MEM_LIMIT` (2g default, about 1 GB per `POOL_MAX_JOBS`) and it gets a 150 s stop grace (the worker's own is 120 s). An `ngo-pool-worker` (`python -m app.ingest.ngo_pool.worker`, extending `pool-worker`) sits behind the `ngo-pool` compose profile, so it is started by hand and a plain deploy does not add its memory; `deploy.sh` restarts it on the new image only if it was already running. `frontend` is the standalone Next.js build (`NEXT_OUTPUT=standalone` is set only in `frontend/Dockerfile`, so Vercel and local builds are unchanged) and reaches the backend through `AGENT_URL`. `caddy` terminates TLS and reverse-proxies the two hosts, read from `APP_DOMAIN` and `API_DOMAIN` so no domain is written in the public repo. Backend and frontend have health checks, and the frontend waits for a healthy backend.
- **Secrets and build args.** Everything lives in the instance's git-ignored `deploy/aws/.env`: the backend gets every variable, the frontend build gets the three `NEXT_PUBLIC_*` values as build args (compose refuses to build if one is missing; a change needs a rebuild), and Caddy gets the domains. Do not put `DEV_AUTH`, `STAGING_DB_*`/`LOCAL_DB_*`, or a `NEO4J_URI` the instance cannot reach in it (an unreachable configured graph fails startup). On the same Supabase project `STORAGE_BUCKET_SUFFIX` stays empty so the deploy uses the deployed buckets. Compose expands `$` in values, so quote or double any `$`.
- **`deploy/aws/deploy.sh [ref]`** (default `origin/master`; `MIGRATE=0` skips migrations):
  1. takes a non-blocking `flock` so only one deploy runs, and refuses a checkout with local changes or a missing `.env`;
  2. fetches and checks out the ref detached, and tags images with the short commit sha (`TAG`);
  3. `docker compose build --pull` while the old containers keep serving, then runs `python -m app.db.migrate` in a one-off backend container (the compose file mounts `db/` read-only for the runner); it never seeds;
  4. `docker compose up -d --remove-orphans` (plus the NGO-pool worker if it was running), reloads Caddy, then polls both health checks for up to 150 s;
  5. only when both are healthy does it retag the commit images `:latest`, append to `deployed.txt` and prune images older than a week; otherwise it prints the last 100 log lines, fails, and `:latest` still names the last good deploy.
- **Rollback** is deploying an older sha (`./deploy.sh <sha>`); migrations are additive and are not rolled back, so use `MIGRATE=0` when the older commit has fewer.
- **Differences from Vercel.** No 1800 s ceiling (a long Import runs to the end unless a deploy restarts the backend, which gets a 30 s stop grace against a 15-20 minute Import), no cold starts, no autoscaling and no keep-warm cron. The Cloudflare records must be **DNS only**: Caddy answers Let's Encrypt itself and Cloudflare's proxy cuts responses at about 100 s, which would end a long Import stream. Sign-in needs the new origin in Supabase's redirect URLs (`https://app.<domain>/**`); Google's own redirect URI stays Supabase's `/auth/v1/callback`. If Vercel stays up on the same database, keep both deploys' `DB_POOL_MAX_SIZE` together under the 60-connection limit.
- **Phase 2.** `.github/workflows/deploy-aws.yml` would build both images on GitHub, push them to GHCR and have the instance pull them over SSH, but its header says it is not in use pending review points (master only, pinned actions, `packages: read`).

For the step-by-step setup (security group, Elastic IP, swap, DNS, `.env` contents) follow `docs/DEPLOY_AWS.md`; [Deploying by Hand](../workflows/deploying-by-hand.md) covers the Vercel procedure.

## Supabase

One Supabase project supplies Postgres, Storage and Auth, in ap-south-1 (Mumbai).

### Postgres: use the session pooler on port 5432

- **Do not use the direct host.** `db.<ref>.supabase.co` resolves to IPv6 only, which Docker containers cannot reach, so connections hang rather than fail. The pooler has IPv4.
- **Use session mode (5432), not the transaction pooler (6543).** The transaction pooler breaks `pg_restore`. The backend's pool is also built with `prepare_threshold=0`, `autocommit=True`, so it does not depend on server-side prepared statements.
- **Pool hygiene for frozen instances.** `make_pool` (`db/checkpointer.py`) checks each connection on checkout (`check_connection`, about one round trip) because a thawed Vercel instance may hold sockets the pooler closed; idle connections are dropped after 300 s. A request waits at most `DB_POOL_TIMEOUT_S` (10 s) for a free connection and a new connection must open within `DB_CONNECT_TIMEOUT_S` (5 s), so a stuck database surfaces as a failure rather than a hang. `DB_STATEMENT_TIMEOUT_MS` (15 s) caps each REST query run as the caller.
- The `STAGING_DB_*` block in `.env` is what `make migrate|seed|psql ENV=staging` uses to reach this database; use `sslmode=require` and percent-encode special characters in a URL password.
- The database holds application data **and** LangGraph checkpoints, so the role needs `CREATE` on `public`, and the `vector` and `pg_trgm` extensions must be available.
- **Connection budget.** The project allows 60 connections with 3 reserved. One process opens at most `DB_POOL_MAX_SIZE` (default 10), shared by REST, agent tools and the checkpointer; ten leaves room for about four backend instances plus the dashboard. Concurrency gates derive from it (`max(2, pool - 3)`), and raising `MAX_PARALLEL_RESEARCH` means raising the pool with it. See [Data and Migrations](../architecture/data-and-migrations.md).

### Auth

- The frontend signs in with Supabase using `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. Without them the public pages render but nobody can sign in.
- The backend verifies the access token against the project's JWKS (`<SUPABASE_URL>/auth/v1/.well-known/jwks.json`), accepting `ES256`/`RS256`, audience `authenticated` and issuer `<SUPABASE_URL>/auth/v1`.
- **`SUPABASE_URL` is also the auth switch.** Set, a request with no `Authorization` header is anonymous (no identity), a valid token is that user, and a malformed header or invalid token is a 401; a valid token whose email is already linked to a different auth user is a 409. Empty, sign-in is off and (only where `ALLOW_DEV_USER` is on) every request is the seeded dev user, with `DEV_AUTH` also letting `Bearer dev:<email>` pick a seeded `@local.test` user so each role can be tried locally; without `ALLOW_DEV_USER` such requests are anonymous. With `SUPABASE_URL` set, `DEV_AUTH` plus `ALLOW_DEV_USER` additionally accept `Bearer dev` as the dev user.
- **A deployed host refuses to boot open.** `refuse_open_auth` in the lifespan raises at startup when `ALLOW_DEV_USER` is off and either `SUPABASE_URL` is empty or `DEV_AUTH` is on. `ALLOW_DEV_USER` is the local-development opt-in (the `.env.example` notes say docker-compose and `make dev-backend` turn it on when it is left out); setting it on a deployed host would make every request staff, so it must never be set there. `SUPABASE_URL` is the project API URL (`https://<ref>.supabase.co`), not the database host. Roles and RLS are described in [Auth, Roles and RLS](../architecture/auth-roles-rls.md).
- Browser calls to the backend need CORS: `ALLOWED_ORIGINS` for exact origins, and optionally an anchored `ALLOWED_ORIGIN_REGEX`. An unanchored pattern would also match look-alike hosts.

### Storage

`backend/app/integrations/storage.py` is the only module that talks to Storage, using the REST API at `<SUPABASE_URL>/storage/v1` with the **service-role key** (`SUPABASE_SERVICE_KEY`). That key bypasses row-level security, so it stays server-side; browsers only ever receive signed URLs.

Buckets (private, created by `db/migrations/0020_storage_buckets.sql`; the staff bucket by a later migration, and `0083_storage_buckets_100mb.sql` sets the size limit of all three to 100 MB):

| Bucket | Holds | Key shape |
|---|---|---|
| `source-archive` | documents research downloaded, kept so a fact survives its source URL dying; also rendered briefs at `entities/<slug>.md` (rewritten in place with `replace=True`) | at fetch `<sha256(url)[:12]>/<sha256(bytes)>-<name>`; after promotion `<funders\|orgs>/<slug>/<year>-<name>` (`catalog_key`, with a suffix to break a same-year, same-name collision) |
| `org-vault` | what an organisation uploads about itself | `<org_id>/<uuid4>-<name>`; the leading `org_id` is what the RLS policy reads |
| `staff-sources` | staff-only workbooks | uploaded by `scripts/upload_staff_source.py` or the dashboard |

Rows store `documents.storage_path` as `<bucket>/<key>` (`qualify`), using the plain bucket names. When `STORAGE_BUCKET_SUFFIX` is set (for example `-local`), the suffix is appended only when talking to Storage, so a backend on a different database can use separate buckets; it is ignored when `DATABASE_URL` is the Storage project's own database. If Storage is on, no suffix is set and the database is a different project, the lifespan logs a warning that files will land in the deployed buckets while rows stay local. `owned_split` additionally refuses a vault path whose leading folder is not the row's org id, and a staff-sources path on an org's or public row.

Behaviour worth knowing:

- **Optional by design.** With `SUPABASE_URL` or `SUPABASE_SERVICE_KEY` unset, every call is a no-op that logs once; archived documents get a null `storage_path`, and the document upload routes answer 503. Nothing in research, promotion or the rest of the API changes.
- **Storage does not raise into a run.** Failures log a warning and return `None`/empty/`False`; a Storage outage must not abort research or promotion. The exceptions are `read`, used where an object is a record (reading back a prior rendered brief), which returns `None` only when the object is missing and raises when Storage itself failed, and `brief_link`, which raises `BriefUnreachable` so a caller can tell "Storage failed" from "no brief is published". A duplicate upload counts as success because keys are content-addressed. Supabase reports a duplicate as HTTP 400 with `statusCode: "409"` in the body, so the code inspects the body, not only the status. Likewise a missing object can be 404 or 400 `not_found`.
- **Size and time limits.** Uploads over 100 MB (`MAX_ARCHIVE_BYTES`, the bucket ceiling) are refused before sending, and `download` returns nothing for a larger body; requests time out at 120 s. Signed download URLs last 10 minutes by default (briefs 1 hour); signed upload URLs are fixed by Supabase at 2 hours.
- **Why signed upload URLs.** Vercel Functions cap request bodies at a few MB, and annual reports are larger, so the backend authorises the caller and mints a URL; the browser sends the bytes directly to Storage. Because the backend never sees the bytes at that moment, vault keys use a uuid, not a content hash; `content_hash` is computed afterwards from bytes read back. `stat` confirms an upload landed before a `documents` row claims it did.
- **Trash instead of delete.** Deleting a vault document moves its object under `trash/` (`trash`), which no org's folder covers so nothing serves it; a key already gone counts, and on any other failure the keys already moved are moved back. `remove` is the hard delete.
- **Path safety.** `split` returns `None` for any path not in a known bucket or containing empty/`.`/`..` segments (the HTTP client would normalise dot segments away and so cross buckets), so only objects the app wrote can be turned into URLs. `owned_split` is the stricter variant used where a row's owner is known.
- **Content-addressed names.** The fetch-time key carries the full content sha256, which promotion reads back (`hash_from_key`) into `documents.content_hash` before `catalog_key` renames the object. Anything still under a hash folder was fetched and never cited by a finding. The Doc Vault accepts only the extensions in `VAULT_TYPES` (pdf, docx, xlsx, pptx, csv, md, txt, png, jpg, jpeg, webp).
- `docs/features/2026-09-30-supabase-storage.md` still says "planned, nothing built"; it is a design record. The code and migrations exist.

## Outbound fetch guard (egress)

`backend/app/core/egress.py` holds the address check, `private_address_refusal`, and `guarded_client()`, an `httpx` client whose request hook runs that check on **every hop including redirects**. It refuses non-http(s) URLs, `localhost`, single-label hosts, and any literal or resolved address that is not globally routable. It handles inet_aton forms (`2130706433`, `0x7f.1`), IPv4-mapped, 6to4, Teredo and NAT64 addresses, and resolves DNS before deciding. A check that cannot decide refuses. This matters on Vercel because the function can otherwise be steered at internal endpoints. The module also owns `TRUST`, an SSL context of certifi's roots plus bundled intermediates that some government sites fail to send (verification stays on); every outbound reading client uses it.

Where it is applied:

- `guarded_client` is used directly by the robots.txt fetch in `ingest/reading/access.py` and the grant-calls pull's `read_page` in `ingest/calls/pull.py` (which first calls `check_url` on the canonical URL, then fetches through `guarded_client`). A hop it refuses raises `EgressRefused`, whose `REFUSED: ...` reply is returned to the caller.
- Import's tools `read_page` and `fetch_document` are declared in `ingest/tools/research_tools.py` but are thin wrappers over `read_page_text` and `fetch_document_file` in `ingest/reading/fetch.py`; neither uses `guarded_client`. Both first call `check_url` (`ingest/reading/access.py`), which rejects non-http(s) URLs and URLs carrying credentials, runs `private_address_refusal`, and then applies the source registry and robots.txt rules (it never raises: a URL it cannot check is not read). robots.txt is fetched through `guarded_client` once per host and cached: an unreadable file (network error or 5xx) is read as no rules and asked again after 10 minutes, a 4xx means no restrictions, and a fetch the egress guard refused closes the host (everything disallowed) until asked again; a path-scoped source (read only on the paths robots.txt leaves open) is not read at all while its robots.txt is unreadable. Hosts that are read but not yet in the registry are noted in `ingest_source_proposals`, best-effort. Their own client (`fetch._client`) uses the `TRUST` context and re-runs `check_url` on every redirect hop, and a read that began on a path-scoped source may not be redirected off that source's allowed paths. A downloaded document is capped at 100 MB (`MAX_DOWNLOAD_MB`, derived from the Storage archive limit so whatever is read can be archived), a stalled stream gives up after 30 s between bytes, a download slower than 20 KB/s after its first 90 s gives up, and the whole download is cut at 600 s; a document is archived to Storage best-effort so a fact outlives its URL; a read page's cleaned text is archived the same way. Files are written to `DOWNLOADS_DIR` (default `/tmp/sangam-downloads`), aside as a `.part` file and renamed into place; a full disk comes back as an "ran out of disk space" error that says not to blame the source. The funder pool worker claims nothing while `POOL_MIN_FREE_DISK_MB` (2048) is not free there, and each tick deletes downloads older than `DOWNLOADS_MAX_AGE_MIN` (60, minimum 30).
- **Slow hosts are skipped.** `read_page_text` and `fetch_document_file` keep an in-memory tally of timeouts per host: after two in an hour the host is not requested again and the tool replies with an `ERROR` telling the agent to find the fact elsewhere. The tally is per instance and a restart forgets it. A 404/410 reply also lists the site's home-page links (cached for an hour) so the agent stops guessing paths, and a page whose fingerprint matches saved research for the same subject comes back as `ALREADY READ` rather than as text (a matching document is still saved, with a reply saying its facts are already in that research). A host that only timed out on a large but steady download is not tallied as slow.
- `search_public_sources` in `research_tools.py` fetches nothing itself: it asks Tavily, then labels each result `READABLE` or `HELD` by running `check_url` on the hits concurrently.
- Ask Sangam has no Sangam-side page-fetch tool: its tools are SQL, graph, matching, two quick scans and `remember`. The quick scans (`quick_scan_funder`, `quick_scan_org`) send only a name to Tavily through `app/matching/scan.py` (two searches, then one utility-model read of the results) and read no page themselves; they are capped by `QUICK_SCAN_DAILY_CAP` across everyone and answer "web search is not configured here" without a Tavily key. When `ASK_WEB` is `native` (the default) and `MODEL` and `RESEARCH_MODEL` are both `anthropic:` specs, it adds Anthropic's server-side `web_search` (8 uses) and `web_fetch` (5 uses) to the model call; `ASK_WEB=off` or a `compat:`/other-provider tier removes them. These run inside Anthropic's call, so they do not pass through `check_url` or the egress guard. The Tavily factory `make_web_search` lives in `ingest/tools/research_tools.py` and does no URL guarding itself.
- Proposal secondary research (`app/proposals/brief.py`) is the other case that fetches nothing itself: one model call uses Anthropic's server-side `web_search` and `web_fetch` tools (15 searches and 5 fetches at most), which run outside `check_url`; the brief only cites and never reaches the proposal text.

Refusals are final answers to the agent (`REFUSED: ...`), not obstacles to retry around.

## Model providers

`ANTHROPIC_API_KEY` is the one required key: the defaults are all Anthropic (`claude-opus-5-5`, `claude-sonnet-5-5` and `claude-haiku-5-5` for the three tiers). Models are chosen per tier as `provider:model_name` specs in `MODEL` (Ask Sangam and the Import supervisor), `RESEARCH_MODEL` (entity-researchers, most of an import's tokens) and `UTILITY_MODEL` (fixed-shape work such as article extraction), plus optional single-purpose specs (`SQL_AUDIT_MODEL`, `SOURCE_CHECK_JUDGE_MODEL`, `SOURCE_CHECK_GAP_MODEL`, `RESEARCH_JUDGE_MODEL`, `BRIEF_SUMMARY_MODEL`, `IDENTITY_MODEL`, `OCR_MODEL`). `resolve_model` in `backend/app/agentkit/models.py` accepts the providers `anthropic`, `openai`, `google_genai` and `compat`, and raises on a spec without a colon or with another provider.

- `compat:<model>` calls any OpenAI-compatible endpoint through `COMPAT_BASE_URL` and `COMPAT_API_KEY`, kept separate so `OPENAI_API_KEY` stays the graph's. It runs alone: `Settings` refuses to boot unless every tier (including the audit, judge, brief-summary and identity tiers that are set) is on `compat:`, and it also refuses `compat:` tiers without both the URL and key. `SQL_AUDIT_MODEL` may be `off`.
- Blank judge/gap/identity settings follow a tier rather than needing their own: `SOURCE_CHECK_*`, `RESEARCH_JUDGE_MODEL` and `BRIEF_SUMMARY_MODEL` follow `UTILITY_MODEL`, `IDENTITY_MODEL` and `OCR_MODEL` follow `RESEARCH_MODEL`; `off` disables the judge, summary, identity and OCR steps (the brief summary then writes template sentences and identity holds every close name for a person).
- **OCR.** `OCR_MODEL` transcribes the scanned PDF pages a researcher asks for with a vision call (`ingest/reading/ocr.py`), at most `OCR_MAX_PAGES` (30) newly transcribed pages per researcher run and 5 pages at once, each timing out at 90 s. A `compat:` tier does not fail boot here: it silently disables OCR. Transcriptions are kept on the file's `source_snapshots` row, so a page is never transcribed twice; failures (render, model or timeout) cost the page, not the read.
- `OPENAI_API_KEY` is only for Graphiti's extraction and embeddings (Anthropic has no embedding models) and gates the graph; `GOOGLE_API_KEY` serves `google_genai`.
- The SQL audit is a real extra model call per SQL turn, and its verdict is a Langfuse score, so it only does anything when Langfuse is on.

## Tavily

`TAVILY_API_KEY` is optional and used in three places (the third is Ask Sangam's quick scans, described under the egress guard above):

- Import's `search_public_sources` (via `langchain_tavily`'s `TavilySearch`, built per call by `make_web_search` in `ingest/tools/research_tools.py`, with `max_results` clamped to 3-10 as a constructor argument). With no key it returns `SEARCH UNAVAILABLE` and tells the agent to ask the user for a URL. A failed or malformed search (including Tavily answering with a bare string) returns a text error rather than ending the run, and each result is labelled `READABLE` or `HELD` by `check_url`, the same source-access check (see above).
- The Media & Signals collector (`adapters/tavily_news.py`) posts to `https://api.tavily.com/search` with `topic: news`, `search_depth: advanced`, up to 20 results, retrying three times 3 s apart. Total failure raises `SearchFailed` so the subject's watermark does not advance; Facebook URLs are dropped. Cost is budgeted per search (`news_search_cost_usd`). See [Media and Signals](../architecture/media-and-signals.md).

## Langfuse

Tracing (`backend/app/integrations/tracing.py`) turns on only when both `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set; the host defaults to `https://cloud.langfuse.com`.

- **Deployed traces are labelled automatically.** The environment falls back from `LANGFUSE_TRACING_ENVIRONMENT` to Vercel's `VERCEL_ENV`, and the release from `LANGFUSE_RELEASE` to `VERCEL_GIT_COMMIT_SHA`.
- **Masking and clipping.** Payloads are clipped to 4000 characters; `LANGFUSE_MASK_TOOL_RESULTS=1` redacts query result rows (SQL and counts stay). The mask must be attached when the first client is built, so `configure_langfuse()` runs before agents are built; if a client already exists without the mask, tracing is refused rather than leaking rows. A span filter also drops hooks that record nothing and the Anthropic SDK's duplicate copy of each call.
- **Configured on first agent use, not at process boot.** `configure_langfuse()` is called from `_build_agents` in `backend/app/core/lifespan.py`, which runs lazily on the first request that needs an agent (and the CLI-style jobs configure it for themselves, since they have no lifespan: the news and grant-calls runs, the funder pool worker, the NGO-pool refresh, and the source-check and refresh jobs), so a cold REST-only instance never touches Langfuse. The result is cached per public key and host, because building the client costs a blocking `auth_check` round trip. The "Langfuse tracing enabled/disabled/NOT tracing" log lines and the LangSmith status line therefore appear when agents are first built, not in the "Sangam backend ready" line.
- **Fails loudly but never fatally.** When it configures, it calls `auth_check()`; wrong keys or host would otherwise be dropped silently with a background 401, so it logs an error and disables tracing. Any other failure continues untraced.
- **Serverless flush.** A Vercel function freezes after answering, so each agent run and each news, grant-calls, pool-worker, source-check and refresh run flushes traces (`SessionScopedAGUIAgent.run`, `flush_traces`), the CLI-style jobs in a `finally`. On shutdown the lifespan also does a best-effort client `shutdown()`, but only if Langfuse is enabled and agents were built.
- AG-UI thread ids map to Langfuse sessions so a multi-turn chat is one session. FastAPI's own spans are off.
- LangSmith is independent and switched on by environment variables alone (`LANGSMITH_TRACING`, `LANGSMITH_API_KEY`); the boot log states which is missing.

## Neo4j Aura

The Graphiti knowledge graph is optional. It activates only when `NEO4J_URI` **and** `OPENAI_API_KEY` are set (Graphiti's extraction and embeddings use OpenAI). Locally that is the bundled `neo4j:5-community` container (`bolt://neo4j:7687`); deployed it is a hosted Neo4j Aura instance, or the graph is omitted. `open_graph` imports `graphiti_core` lazily, builds indices at startup and logs a reason when disabled, so the app boots without it. The exception is a graph that is configured but unreachable: `build_indices_and_constraints` is not guarded, so startup fails (the AWS guide's troubleshooting names a stray `NEO4J_URI` as a cause of "not healthy"). Nothing may live only in the graph: it is rebuilt from Postgres by `make graph-seed`.

## Checking a deployment

- `GET /health` on the backend returns 200 with a `pool` block of connection counts, and on Vercel `x-vercel-id` starts `bom1`. On AWS, `curl -sI https://app.<domain>/` should be 200 and `deploy.sh` ends with `healthy at <sha>`; `tail deployed.txt` shows what is running.
- The boot log line ("Sangam backend ready") reports process age, connect time, model, research concurrency, pool size and gate slots. Whether Langfuse/LangSmith are on is logged later, when agents are first built ("Agents built on first use"); the graph's state is logged by `open_graph`.
- Frontend and backend `maxDuration` are both 1800.
- Backend env has `DATABASE_URL` (session pooler), `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `ALLOWED_ORIGINS`; `DEV_AUTH` and `ALLOW_DEV_USER` are unset (with `ALLOW_DEV_USER` off, the backend refuses to boot on an empty `SUPABASE_URL` or `DEV_AUTH` on).
