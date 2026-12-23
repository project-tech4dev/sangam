---
type: operations reference
title: Environments and Env Vars
description: How ENV=local and ENV=staging select a database for local Docker tooling, how the two docker-compose files and the Makefile fit together, a grouped reference of the env vars (model tiers, compat endpoint, pool workers, local-only dev user, tracing), and how blank values and defaults resolve in Settings.
tags: [operations, environments, env-vars, docker-compose, makefile, configuration, staging, funder-pool]
sources:
  - id: openwiki-source-5f5b95b3d6a215fa02ceb945
    resource: repo://.env.example
  - id: openwiki-source-fe3601d35ecee292c4d2b24d
    resource: repo://backend/app/agentkit/middleware.py
  - id: openwiki-source-cca12af1e5c1e67e98d95ef0
    resource: repo://backend/app/agentkit/models.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-f675a01c36b7a806924914b8
    resource: repo://backend/app/ask/middleware.py
  - id: openwiki-source-cbf2d06ce414c4b575976bab
    resource: repo://backend/app/ask/prompt.py
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-0ae4885bc7445ca44dab063d
    resource: repo://backend/app/core/fx.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-62958d5b14b0717233a7ec0b
    resource: repo://backend/app/ingest/agent.py
  - id: openwiki-source-2f211539470cf9057a8820e1
    resource: repo://backend/app/ingest/ngo_pool/worker.py
  - id: openwiki-source-743bfe424fe58517ff750c74
    resource: repo://backend/app/ingest/pool/worker.py
  - id: openwiki-source-77f44179d2b1ede3192f7afe
    resource: repo://backend/app/integrations/tracing.py
  - id: openwiki-source-55002f5b1d39cf35fd6d60e2
    resource: repo://backend/app/main.py
  - id: openwiki-source-a2371d6362e5db4bc834ad03
    resource: repo://CLAUDE.md
  - id: openwiki-source-0481f770819c385f3b507020
    resource: repo://docker-compose.staging.yml
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-a408dd3627b6426c7a1dd669
    resource: repo://features-plans/access/2026-12-21-dev-user-local-only.md
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-41397cbbfbde65db108b394c
    resource: repo://scripts/db-url.sh
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Environments and Env Vars

Sangam has two *tooling* environments, `local` and `staging`, and they differ in exactly one thing: **which Postgres the local Docker stack and the Make targets talk to**. Docker is for local development only. A deployed Sangam is two Vercel projects whose variables come from their own dashboards; `.env` is never shipped anywhere (see [Vercel and Supabase Specifics](./deploy-and-vendors.md)). Nothing in this page deploys anything.

## What `ENV` does

`ENV` is a Make variable, default `local`. The Makefile maps it to a compose command and rejects any other value with an error.

| `ENV` | Compose command | Database used |
|---|---|---|
| `local` (default) | `docker compose` | The bundled `pgvector/pgvector:pg17` container, built from the `LOCAL_DB_*` block |
| `staging` | `docker compose -f docker-compose.yml -f docker-compose.staging.yml` | The managed Postgres named by the `STAGING_DB_*` block |

```mermaid
flowchart TD
  M["make target ENV=x"] --> C{"ENV value"}
  C -- "local" --> L["docker compose"]
  C -- "staging" --> S["compose base + staging overlay"]
  C -- "other" --> E["make error"]
  L --> LU["DATABASE_URL from LOCAL_DATABASE_URL or LOCAL_DB_* parts"]
  S --> SU["DATABASE_URL from STAGING_DATABASE_URL or STAGING_DB_* parts"]
  LU --> B["backend and pool-worker containers, migrate, seed, psql"]
  SU --> B
```

*One variable, `ENV`, chooses the compose file set, which in turn decides the `DATABASE_URL` every DB-touching container sees.*

### The overlay mechanism

`docker-compose.yml` defines the backend's `DATABASE_URL` from the `LOCAL_DB_*` parts (host `postgres`, port `5432`, user/password/db `sangam`, `sslmode=prefer` by default) or, if set, a full `LOCAL_DATABASE_URL`. It uses libpq keyword/value form rather than a URL, so a password containing `@ : / ? #` needs no percent-encoding. The legacy `POSTGRES_PASSWORD` is still honoured as a fallback.

`docker-compose.staging.yml` is an overlay that redefines only `DATABASE_URL`, from `STAGING_DATABASE_URL` or the `STAGING_DB_*` parts. It sets it on two services through a shared YAML anchor: `backend` and `pool-worker`, because `extends` is resolved per file, so the worker needs the staging URL of its own. `STAGING_DB_HOST`, `STAGING_DB_USER` and `STAGING_DB_PASSWORD` use compose's `:?` guard, so an empty staging block fails fast with a readable message instead of silently connecting to localhost. Port defaults to `5432`, name to `postgres`, and `sslmode` to `require`. If you use a URL, percent-encode `@ : / ? #` in the password.

Compose is the single source of truth for the connection string. `scripts/db-url.sh` runs `<compose> config --format json`, extracts the backend's `DATABASE_URL`, and prints compose's own error if a guard failed. The Makefile's `DB_URL` variable (lazy, so only evaluated by targets that use it) calls it. `make db-url` prints the resolved string, **password included**.

### What `ENV=staging` is, and is not

- It **deploys nothing**. It points local tooling (migrations, seeding, `psql`, doc rendering) at the managed database. The deployed frontend and backend run on Vercel with their own variables.
- `make up ENV=staging` runs *your* containers against the *shared* database. A research run from your machine then writes straight into the database the deployed app serves, with no undo.
- `STAGING_DB_*` are **local-tooling variables only**. The backend reads `DATABASE_URL` (`Settings.database_url`). Setting `STAGING_DB_*` on a deployed host does nothing.
- The staging role needs `CREATE` on the `public` schema, because that database holds application data **and** the LangGraph chat checkpoints, whose tables are created at boot. The instance needs the `vector` and `pg_trgm` extensions.
- Supabase's session pooler (port 5432), not the direct host, is the right target for Docker; see [Vercel and Supabase Specifics](./deploy-and-vendors.md).

### Which targets honour `ENV`

`make help` states it: `ENV` is honoured by `up`, `down`, `logs`, `seed`, `migrate`, `psql`, `client-docs` and the remote targets. In practice every target that runs through `$(COMPOSE)` follows it, including `migrate-status`, the data-loading targets, the pool workers, `checkpoint-sizes` and `prune-checkpoints` (the last two resolve `$(DB_URL)`). The host-venv targets `brief-refresh` and `improve-ask-gate` also take `ENV=staging` and then use `$(DB_URL)`.

Several targets pin `ENV`:

- `db-clean`, `db-reset`, `db-backup` and `db-upgrade` call `require_local` and refuse any other `ENV`, because they shell into the bundled Postgres container.
- `db-init-remote` and `db-push-remote` do the opposite and refuse `ENV=local`; both also refuse to run if the target already has an `orgs` table.
- `foreign-funder-data`, `foreign-load` and `audit-review` run with `ENV=local` only (the first two "until the production plan is agreed"; `audit-review` reads local checkpoints).
- `staff-source` runs only with `ENV=staging`, because Storage is global (below).

`make client-docs`, `make brief-refresh` and `make evals` run on the host venv; for local they use the published port `5433` rather than `$(DB_URL)`, whose host `postgres` exists only on the compose network. Under `ENV=staging` they use `$(DB_URL)` instead, against the managed rows (`make evals` then runs on read-only connections).

## Pinned to local: `make up` and `make seed`

Migrations are not automatic, and the backend refuses to boot against an unmigrated database (`_verify_sql_catalog` raises when a catalogued table is missing). So the Makefile makes the local path safe and the staging path deliberate:

- `make up`: if `ENV=local` **and** the compose file defines a `postgres` service (that is, the `localdb` profile is active), it starts Postgres with `--wait`, runs `make migrate ENV=local`, then `docker compose up --build -d --wait`. Under `ENV=staging`, or with `COMPOSE_PROFILES` lacking `localdb`, it prints "not migrating" and skips the bootstrap step.
- `make seed`: `seed` depends on `migrate` only under `ENV=local` (a Makefile `ifeq`). Against staging, `make migrate ENV=staging` is a separate decision you take after a backup, because a managed instance can be many migrations behind. The seed itself runs `seed.seed` then `seed.taxonomy_seed` via `compose run --rm --no-deps backend`, using `run` rather than `exec` so `ENV=staging` is honoured.

For writing the migrations themselves see [Writing a Migration](../workflows/writing-a-migration.md); for first-run steps see [Quickstart](../quickstart.md).

## Storage is one project, so a local backend gets its own buckets

`SUPABASE_URL` and `SUPABASE_SERVICE_KEY` are not environment-scoped: there is a single Supabase Storage project. What keeps a local backend's files apart from the deployed ones is `STORAGE_BUCKET_SUFFIX`:

- The suffix is appended to every bucket name on the wire, so `-local` sends files to `org-vault-local`, `source-archive-local` and `staff-sources-local`. `documents` rows keep the plain bucket name. The `-local` buckets must exist in the Supabase project, private, with the same size limits as the plain ones.
- `docker-compose.yml` and `make dev-backend` both default it to `-local` using the `${NAME--local}` form (no colon): an *unset* variable becomes `-local`, but a variable set to an empty string means no suffix. `.env.example` ships `STORAGE_BUCKET_SUFFIX=-local`.
- `Settings.bucket_suffix` ignores the suffix when `DATABASE_URL` is the Storage project's own database (direct host `db.<ref>.supabase.co` or a pooler user ending `.<ref>`). So under `ENV=staging`, and on deployed hosts, rows and objects both name the plain buckets.
- A backend with Storage on, no suffix, and a database outside the Storage project logs a boot warning (`_warn_on_shared_storage`, run after the SQL catalog check) that files will land in the deployed buckets while rows stay local. It never blocks boot.

This is also why `staff-source` is staging-only: a local row would name a cloud object. Local development without `SUPABASE_URL`/`SUPABASE_SERVICE_KEY` simply skips archiving (see Optional integrations below).

## Compose services

| Service | Profile | Notes |
|---|---|---|
| `postgres` | `localdb` | `pgvector/pgvector:pg17`, host port `5433`, healthcheck on `pg_isready`, init scripts from `db/init` |
| `neo4j` | always | `neo4j:5-community`, ports `7474` and `7687`, fixed `neo4j/sangamneo4j` credentials |
| `backend` | always | `uvicorn app.main:app --reload` on container `8000`, host `8010`; mounts `backend/app`, `seed` and `db` |
| `pool-worker` | `pool` | The funder pool worker; off unless asked for |
| `ngo-pool-worker` | `pool` | The NGO pool worker; `extends: pool-worker` with `python -m app.ingest.ngo_pool.worker` |
| `frontend` | always | Next.js dev server on `3000`, waits for a healthy backend |

The backend's `depends_on` on Postgres is `required: false`, so it still starts when the bundled DB is switched off.

`pool-worker` `extends: backend`, so it has the backend's image, environment block and settings, but resets the published port and the healthcheck and runs `python -m app.ingest.pool.worker`. Start it with `make pool-worker` (which first prunes Docker build cache older than a week, because a full disk fails every PDF the worker downloads, then runs `docker compose --profile pool up -d pool-worker`); it claims nothing until a funder category is enabled. It restarts `unless-stopped`, has a 150 s `stop_grace_period` (the worker's own grace is 120 s, `POOL_SHUTDOWN_GRACE_SECONDS`), and `mem_limit` comes from `POOL_WORKER_MEM_LIMIT` (default `2g`, about 1 GB per concurrent job). See [Funder Pool](../architecture/funder-pool.md) for what it does.

`ngo-pool-worker` (`make ngo-pool-worker`) is the same image on the same profile and inherits the same environment, so `POOL_MAX_JOBS`, the disk guard and `POOL_WORKER_MEM_LIMIT` apply to it too, and the staging overlay points it at the managed database through the same anchor. It reuses the funder worker's `tick` and `MAX_JOBS`; see [NGO Pool](../architecture/ngo-pool.md).

## Env var reference

All variables live in `.env.example` (copy to `.env`; compose reads it automatically). Reading `.env` itself is denied to coding agents by design; read `.env.example` for the names.

### Database

| Variable | Purpose |
|---|---|
| `LOCAL_DB_HOST/PORT/USER/PASSWORD/NAME/SSLMODE` | The six parts of the local connection. Defaults `postgres`, `5432`, `sangam`, `sangam`, `sangam`, `prefer` |
| `LOCAL_DATABASE_URL` | Optional full string; overrides the six parts |
| `STAGING_DB_*`, `STAGING_DATABASE_URL` | Same shape for the managed database; used only through `ENV=staging` |
| `COMPOSE_PROFILES=localdb` | Starts the bundled Postgres. Remove it to run against a managed database; nothing else changes |
| `DATABASE_URL` | What the backend actually reads (`Settings.database_url`; default is `localhost:5433`, for running outside Docker). Compose computes it; deployed hosts set it directly |

### Models

The tier fields are declared (with their defaults) in `Settings` in `backend/app/core/config.py`; the spec string is turned into a chat model by `resolve_model` in `backend/app/agentkit/models.py`, which rejects a spec without a `:` or with a provider outside `anthropic`, `openai`, `google_genai` and `compat`.

- `MODEL` (default `anthropic:claude-opus-5-5`) reasons for Ask Sangam and the Import supervisor.
- `RESEARCH_MODEL` (`anthropic:claude-sonnet-5-5`) runs the entity-researchers (and the vault reader), which consume most of an import's tokens.
- `UTILITY_MODEL` (`anthropic:claude-haiku-5-5`) handles fixed-shape work: the catalog-writer, the workbook-reader and the cheap context summaries on the agents. Haiku 5.5 is resolved with low reasoning effort.
- `SQL_AUDIT_MODEL` (Haiku by default) runs a post-answer audit of each SQL answer and costs one extra model call per SQL turn; setting it to `off` (case-insensitive) disables it. It also needs Langfuse, since the verdict is only a Langfuse score.
- Follower tiers that default to another tier when blank: `SOURCE_CHECK_JUDGE_MODEL` and `SOURCE_CHECK_GAP_MODEL` (for `make source-check`) follow `UTILITY_MODEL`; `RESEARCH_JUDGE_MODEL` (Scout research quality scores in Langfuse) follows `UTILITY_MODEL` and `off` disables it; `IDENTITY_MODEL` (is a close name the same funder or NGO before an automatic save) follows `RESEARCH_MODEL`, and `off` holds every close name for a person; `BRIEF_SUMMARY_MODEL` (words a brief's executive summary from its fact sheet, only when the facts changed) follows `UTILITY_MODEL`, and `off` writes template sentences with no model call; `OCR_MODEL` (transcribes scanned PDF pages a researcher asks for) follows `RESEARCH_MODEL`, and `off`, or a `compat:` value, disables it. `OCR_MAX_PAGES` (default 30) caps newly transcribed pages per researcher run; pages kept from an earlier run are free.

Format is `provider:model_name`.

**The `compat` provider.** `compat:<model>` calls any OpenAI-compatible endpoint, named by `COMPAT_BASE_URL` and `COMPAT_API_KEY`, so `OPENAI_API_KEY` stays the graph's. `Settings` validates that it runs alone: if any tier is `compat:`, every tier must be (`SQL_AUDIT_MODEL` may be `off`; the other optional tiers are only checked when they are not `off`), and an all-compat setup needs both the base URL and the key, or boot refuses. `OCR_MODEL` is the exception: a `compat:` value is silently emptied (OCR off) rather than refusing boot. `resolve_model` also raises if a `compat:` spec has no base URL.

Tiers also act as a fallback chain through `fallback()` in `backend/app/agentkit/middleware.py`, which picks the first candidate that differs from the primary and retries a failed call on it. Ask's supervisor falls back from `MODEL` to `RESEARCH_MODEL`. On Import the researcher and vault reader fall back to `MODEL`, the writer and workbook reader fall back to `RESEARCH_MODEL` then `MODEL`, and the supervisor falls back to `RESEARCH_MODEL`. If `RESEARCH_MODEL` differs from `MODEL`, a researcher whose save is refused as malformed escalates to the strong model. Setting all three tiers to the same spec therefore also removes the fallback.

Provider keys: `ANTHROPIC_API_KEY` is the one required key and must match `MODEL`'s provider; `OPENAI_API_KEY` and `GOOGLE_API_KEY` are optional. `OPENAI_API_KEY` is needed separately for the graph because Anthropic has no embedding models.

### Import concurrency and limits

- `MAX_PARALLEL_RESEARCH` (default 8): organisations researched at once. It bounds a wave, not the list size; larger lists run in waves.
- `DB_POOL_MAX_SIZE` (default 10): connections this process may open. Raise it together with `MAX_PARALLEL_RESEARCH`, because each researcher holds a pooled connection while its tools run. The ceiling is the database's (Supabase allows 60 connections, 3 reserved, shared by every deployed instance).
- `RESEARCH_PAGE_LIMIT`, `RESEARCH_MODEL_CALL_LIMIT`: optional per-researcher hard stops. Blank means no limit.
- `SCOUT_AUTO_SAVE` (default on; `0` turns it off) and `AUTO_SAVE_FLOOR` (default `0.30`): Scout saves a new organisation itself once researched, unless fewer than that share of topics are filled, in which case it waits for Review.
- `ASK_MODEL_CALL_LIMIT` (default 25): model calls one Ask question may make before it stops and says so. It is a cap on a runaway turn, applied through `model_call_cap` in `build_agent()` (`backend/app/ask/agent.py`). Compose forwards it, and blank means 25.
- `FREE_QUESTIONS` (default 10): Ask questions a signed-in person outside every organisation may ask in all; `0` lifts the limit.
- `QUICK_SCAN_DAILY_CAP` (default 200): quick scans of unheld funders or organisations that Ask may run in a day, across everyone; each is one web search and one utility-tier read. Past the cap the tool replies that today's scans are used up (`_may_search` in `backend/app/ask/tools/matching_tools.py`); with no `TAVILY_API_KEY` it replies that web search is not configured.
- `ASK_WEB` (`native` or `off`, case-insensitive; blank means `native`): gives Ask Anthropic's own server-side `web_search` and `web_fetch` tools. See "Ask web tools" below.
- `DB_POOL_TIMEOUT_S` (10), `DB_CONNECT_TIMEOUT_S` (5) and `DB_STATEMENT_TIMEOUT_MS` (15000): how long a request waits for a pooled connection, how long a new connection may take to open, and the per-statement timeout for REST queries run as the caller. Compose forwards all three and blank means the default.

`Settings.db_gate_slots` is derived: `max(2, DB_POOL_MAX_SIZE - 3)`. The concurrency gates for SQL execution and ingest sit *under* the pool, because the LangGraph checkpointer writes on every graph step through the same pool and a gate equal to the pool size would starve it.

### Ask web tools

`Settings.ask_web_enabled` is derived, not a flag of its own: it is true only when `ASK_WEB=native` **and** both `MODEL` and `RESEARCH_MODEL` start with `anthropic:`. Anthropic's web tools exist only on its own API, so a `compat:` tier, or any tier off Anthropic, runs Ask without them even with `ASK_WEB` unset. When enabled, `build_agent()` appends the `web_search` (up to 8 uses) and `web_fetch` (up to 5 uses) tool definitions to Ask's tools and inserts the `NativeWeb` middleware first. `render_prompt` appends the web section (`web.md`) when enabled and a short "no web search here" section otherwise, so the model is not told about tools it lacks. Even when enabled, `NativeWeb` strips the web tools and the prompt section for a signed-out caller on each model call, and it counts uses across the turn so `max_uses` is spent once per question. The quick scans are separate: they use Tavily and the utility tier, and work whether or not `ASK_WEB` is on.

### Funder pool worker

- `POOL_MAX_JOBS`: jobs at once in one worker process, across all categories. It is **not** a `Settings` field: `app/ingest/pool/worker.py` reads it from the process environment with `int(os.environ.get("POOL_MAX_JOBS") or 2)`, so blank means 2. `.env.example` ships `5`. A category's own `max_parallel` (default 5) and daily cap live in the database table `funder_ingest_settings`, not in env.
- `POOL_WORKER_MEM_LIMIT`: the worker container's memory (compose `mem_limit`). One job peaked near 940 MiB, so give it about 1g per job; `.env.example` ships `6g`, the compose default is `2g`.
- `POOL_SHUTDOWN_GRACE_SECONDS` (default 120): how long running jobs get on SIGTERM before they are put back to pending. Like `POOL_MAX_JOBS` it is read from `os.environ`, and compose does not forward it, so in Docker it stays at 120.
- `POOL_MIN_FREE_DISK_MB` (default 2048) and `DOWNLOADS_MAX_AGE_MIN` (default 60, minimum 30 because a run is capped at 30 minutes): both are `Settings` fields, forwarded by compose, and blank means the default. On every tick (before the web-search health check and any claim) the worker first deletes downloads older than `DOWNLOADS_MAX_AGE_MIN`, then claims nothing (logging "heartbeat paused: low disk") while less than `POOL_MIN_FREE_DISK_MB` is free where downloads are written, since a full disk would read as a gap in every source. `DOWNLOADS_DIR` itself is not forwarded.
- Each job holds pooled connections too: with 5 jobs, raise `DB_POOL_MAX_SIZE` to about 15.

Compose forwards `POOL_MAX_JOBS`, `POOL_MIN_FREE_DISK_MB` and `DOWNLOADS_MAX_AGE_MIN` through the backend block, which the worker inherits; `POOL_WORKER_MEM_LIMIT` is read by compose itself at the service level.

### Foreign money and FX

There is no FX env var. Foreign amounts are converted to INR by `app/core/fx.py` from a fixed yearly table (RBI financial-year averages for USD, GBP, EUR and JPY), with other currencies converted through the euro using the generated `app/core/fx_ecb.py` table. A missing rate yields no conversion rather than a guess. Updating rates is a code change, not a configuration one; the money model is in [Funder Data Pipelines](../architecture/funder-data-pipelines.md).

### Auth and the Supabase project

- `SUPABASE_URL` is the project API URL (`https://<ref>.supabase.co`), not the database host. **Setting it turns auth on**: a request with no `Authorization` header is anonymous, a valid Supabase access token is that user, and anything else is 401. Empty means sign-in is off, and then every request is the seeded dev user only where `ALLOW_DEV_USER` is on (with `DEV_AUTH` also on, `Bearer dev:<email>@local.test` instead picks a seeded local test user); without `ALLOW_DEV_USER` such a backend refuses to boot (below). Compose forwards `SUPABASE_URL` defaulting to `NEXT_PUBLIC_SUPABASE_URL`.
- `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` serve the frontend's sign-in. Unset, public pages and the `/ask` preview still render but nobody can sign in. They are inlined at build time on Vercel.
- `DEV_AUTH` (default off; blank is off): a local-only switch that never belongs on a deployed backend. It does nothing without `ALLOW_DEV_USER`. With auth enabled it accepts `Authorization: Bearer dev` as the dev user. With auth disabled it accepts `Bearer dev:<email>`, which resolves a seeded `@local.test` user that already has an `auth_user_id` (other domains or unknown emails are 401), so each role can be tried without Supabase; any other header is still the dev user. `make smoke` sends `Bearer dev`, so it needs `DEV_AUTH` and `ALLOW_DEV_USER` when `SUPABASE_URL` is set. See [Auth, Roles and RLS](../architecture/auth-roles-rls.md).
- `ALLOW_DEV_USER` (default off; blank is off): the local-only switch that lets the staff dev user exist at all. The `docker-compose.yml` backend block sets `${ALLOW_DEV_USER-1}` and `make dev-backend` sets `"${ALLOW_DEV_USER-1}"`, using the no-colon form, so *unset* means on locally while an explicit `ALLOW_DEV_USER=0` or empty value boots the stack like a deployed host. This includes `make up ENV=staging`, which still runs locally. It is not set on Vercel or any other deployed host, and it must never be.

#### Fail-closed boot

`refuse_open_auth` runs first in the lifespan, before the pool opens. Unless `ALLOW_DEV_USER` is on, it raises `RuntimeError` when `SUPABASE_URL` is empty (sign-in off would make every request staff) or when `DEV_AUTH` is on (`Bearer dev` would sign in as staff). So a deployed host that loses `SUPABASE_URL` becomes a visible outage rather than an open staff site. As a backstop for a server that starts without running the lifespan, `resolve_principal` also checks the switch: with sign-in off and no `ALLOW_DEV_USER` the caller is anonymous, and `Bearer dev` is verified like any other token (401). The plan is in `features-plans/access/2026-12-21-dev-user-local-only.md`.

### Optional integrations (all degrade, none crash)

| Feature | Variables | When unset |
|---|---|---|
| Supabase Storage (document archive, org Doc Vault) | `SUPABASE_URL` + `SUPABASE_SERVICE_KEY` (plus `STORAGE_BUCKET_SUFFIX`, `-local` in compose) | Archiving is skipped and upload routes return 503; research and promotion run unchanged |
| Knowledge graph | `NEO4J_URI` + `OPENAI_API_KEY` (and `NEO4J_USER`, `NEO4J_PASSWORD`) | `graph_enabled` is false; `search_graph` tells the agent to use the DB tools |
| Web search | `TAVILY_API_KEY` | The agent's web-search tool is off, and Ask's quick scans refuse with "web search is not configured here" |
| Langfuse tracing | `LANGFUSE_PUBLIC_KEY` + `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`, `LANGFUSE_TRACING_ENVIRONMENT`, `LANGFUSE_RELEASE`, `LANGFUSE_MASK_TOOL_RESULTS` | Tracing is off unless **both** keys are set; the SQL audit, research judge and checkpoint-size score are skipped too |
| LangSmith tracing | `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT` | Off; the boot log says which of the two is missing |

`SUPABASE_SERVICE_KEY` is the service-role key and bypasses row-level security, so it stays server-side: never `NEXT_PUBLIC_`, never sent to the browser. The browser receives short-lived signed URLs minted by the backend.

Langfuse specifics: compose passes `LANGFUSE_TRACING_ENVIRONMENT` with the default `local`, which separates local traces from deployed ones. The backend itself falls back to `VERCEL_ENV` for the tracing environment and `VERCEL_GIT_COMMIT_SHA` for the release when `LANGFUSE_TRACING_ENVIRONMENT` / `LANGFUSE_RELEASE` are unset, so a Vercel deployment is filed under its environment and commit without extra variables. `make evals` forces `LANGFUSE_TRACING_ENVIRONMENT=eval` and stamps the git short sha as the release. The SDK validates credentials at start and `LANGFUSE_MASK_TOOL_RESULTS` redacts query results from the `db_query` span only (a reduction, not a guarantee). `.env.example` also documents `LANGFUSE_BASE_URL` (it wins over `LANGFUSE_HOST` when both are set) but that is read by the Langfuse SDK, not by `Settings`, and compose does not forward it.

LangSmith needs no wiring in code: the tracer is switched on by process environment variables alone (`LANGSMITH_TRACING` of `1`, `true` or `yes`, plus `LANGSMITH_API_KEY`, or the older `LANGCHAIN_API_KEY`), which is why they must be forwarded through compose. At boot `langsmith_status()` logs whether it is enabled, half-configured (tracing on but no key, so traces are dropped; or a key without tracing on) or disabled. The project defaults to `default` unless `LANGSMITH_PROJECT` is set (`.env.example` ships `sangam`).

Neo4j in the compose file is **pinned**: the backend service sets `NEO4J_URI=bolt://neo4j:7687` and the bundled credentials itself, and `EMBEDDING_DIM=768`. Changing the `NEO4J_*` lines in `.env` does not affect the local Docker backend; they matter for deployed hosts (Neo4j Aura).

### CORS

`ALLOWED_ORIGINS` (comma-separated exact origins, default `http://localhost:3000`) and `ALLOWED_ORIGIN_REGEX` (for Vercel hostnames an exact list cannot cover). Anchor the regex with `^` and `$`, or `https://sangam-x.vercel.app.attacker.com` would match. An empty regex is passed to the CORS middleware as `None`, because an empty pattern would match every origin.

### Frontend (compose-set)

`AGENT_URL` (`http://backend:8000/agent`, ends in `/agent`) is used by server components and the CopilotKit proxy; `NEXT_PUBLIC_API_URL` (`http://localhost:8010`) does not end in `/agent`. The asymmetry is deliberate. `make dev-frontend` instead points `AGENT_URL` at `http://localhost:8000/agent` and sources only the `NEXT_PUBLIC_SUPABASE_*` lines from `.env`.

### Settings with no compose forwarding

`Settings` also carries tunables that the compose `backend.environment` block does not forward: the `NEWS_*` bars, parallelism, verifier and cost figures for Media and Signals, `SQL_TIMEOUT_MS` (5000), `SQL_MAX_ROWS` (50), `RECURSION_LIMIT` (200, applied to both agents as the graph recursion limit) and `DOWNLOADS_DIR`. None has a `.env.example` entry. Pydantic matches env names case-insensitively, so each is the upper-cased field name. Inside Docker they stay at their code defaults unless you add them to the compose `environment:` block; on Vercel set them in the dashboard.

## How blank values and defaults work

The rule: **`config.py` is the only place defaults are written, and a blank value means "use the default".**

- Compose forwards optional variables as `${NAME:-}`, so an unset variable reaches the container as an empty string, not as a missing variable. A hand-edited `.env` line with nothing after `=` does the same.
- `Settings._blank_means_default` is a `mode="before"` validator on `model`, `research_model`, `utility_model`, `sql_audit_model`, `source_check_judge_model`, `source_check_gap_model`, `research_judge_model`, `brief_summary_model`, `identity_model`, `ocr_model`, `ocr_max_pages`, `max_parallel_research`, `research_page_limit`, `research_model_call_limit`, `ask_model_call_limit`, `ask_web`, `free_questions`, `quick_scan_daily_cap`, `scout_auto_save`, `auto_save_floor`, `db_pool_max_size`, `db_pool_timeout_s`, `db_connect_timeout_s`, `db_statement_timeout_ms`, `pool_min_free_disk_mb` and `downloads_max_age_min`. If the value is a blank string it returns the field's declared default. Without it, an empty integer made the container refuse to boot.
- For `research_page_limit` and `research_model_call_limit` the declared default is `None`, so blank means no limit.
- `dev_auth` and `allow_dev_user` share a validator: an empty string means `False`.
- Other string settings (for example `SUPABASE_URL`, `NEO4J_URI`, `COMPAT_BASE_URL`) default to `""`, which is itself the "disabled" state, so blank and unset are equivalent there too.
- After validation, `_judge_follows_the_utility_tier` fills the empty follower tiers (above) and turns `off` into an empty string for `RESEARCH_JUDGE_MODEL`, `BRIEF_SUMMARY_MODEL`, `IDENTITY_MODEL` and `OCR_MODEL`; `_compat_runs_alone` enforces the all-or-nothing compat rule.
- `SQL_AUDIT_MODEL=off` is converted to the empty string after validation, and `build_agent()` in `backend/app/ask/agent.py` only appends the `answer_audit` middleware when `settings.sql_audit_model` is truthy **and** `settings.langfuse_enabled`, so the audit is disabled. Note the order: a *blank* value gets the Haiku default (audit on, given Langfuse); only the literal `off` turns it off.
- `Settings` reads `.env` (`env_file=".env"`, `extra="ignore"`, so unknown keys are harmless) and `get_settings()` is `lru_cache`d, so values are fixed per process.

Feature switches are derived properties, not separate flags: `auth_enabled` (`SUPABASE_URL`), `graph_enabled` (`NEO4J_URI` and `OPENAI_API_KEY`), `langfuse_enabled` (both Langfuse keys), `storage_enabled` (`SUPABASE_URL` and `SUPABASE_SERVICE_KEY`) and `ask_web_enabled` (`ASK_WEB=native` with `MODEL` and `RESEARCH_MODEL` both on Anthropic). The dev-user switch is the one flag that is a plain setting, `allow_dev_user`, defaulting to off.

### The forwarding trap

A variable absent from the compose `backend.environment` block never reaches the container, however it is set in `.env`, because `.env` is not mounted into the backend container (only `backend/app`, `seed` and `db` are). This is how LangSmith tracing once stayed silently dead. When adding a variable that must work in Docker, add it to the block as `${NAME:-}` and, if it is an integer or model name, include it in the blank-means-default validator.

## Local ports and running outside Docker

| Service | Host port |
|---|---|
| Frontend | `3000` |
| Backend (container `8000`) | `8010` |
| Postgres (container `5432`) | `5433` |
| Neo4j | `7474` (browser), `7687` (bolt) |

`make dev-backend` runs `uvicorn` on the host against `localhost:5433` with inline credentials (and `STORAGE_BUCKET_SUFFIX` defaulting to `-local` and `ALLOW_DEV_USER` to `1`, like compose) and serves on `8000`; that is why `make dev-frontend` targets `8000` while `make smoke` defaults to `8010`. The migration runner needs `MIGRATIONS_DIR` outside Docker, since it defaults to the container path `/srv/db/migrations`. `make evals` sources `.env` quietly on the host venv and, for local, points `TEST_DATABASE_URL` at the local Postgres on `5433`.

## Safe-change checklist

- New backend setting: add the field with its default in `config.py`, add it to the compose `backend.environment` block as `${NAME:-}`, document it in `.env.example`, and add it to the blank validator if it is not a plain optional string. A value read straight from `os.environ` (like `POOL_MAX_JOBS`) needs its own blank handling.
- New per-environment database behaviour: change the `:?`-guarded overlay (and keep `pool-worker` on the same anchor), not the Makefile, since `scripts/db-url.sh` and every `$(COMPOSE)` target read from compose.
- Anything destructive or schema-changing against a managed database must stay an explicit `ENV=staging` command, never a side effect of `up` or `seed`.
- Never default `ALLOW_DEV_USER` on in `config.py` or in anything a deployed host reads; the local opt-in belongs in compose and `make dev-backend` only.

See also [Platform](../architecture/platform.md) for how settings feed the lifespan and app assembly, and [Deploying by hand](../workflows/deploying-by-hand.md) for the deployed side.
