---
type: quickstart
title: Quickstart
description: First run of the Sangam stack, the make targets that matter (evals and the improve-ask gate, source-check, the funder and NGO pools, the bulk funder-data loads, calls-pull for RFP Watch and the Wiki group that regenerates openwiki/), a repo map, the ground rules, and a task-to-page routing table that reaches every architecture, workflow, operations and testing page, including the NGO pool, quick scan and evals.
tags: [quickstart, onboarding, make, repo-map, routing, agents, ask-memory, proposals, source-checks, funder-pool, ngo-pool, quick-scan, evals, funder-data]
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
sources:
  - id: openwiki-source-5f5b95b3d6a215fa02ceb945
    resource: repo://.env.example
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-6766b7a0c14857435d2077c9
    resource: repo://.github/workflows/deploy.yml
  - id: openwiki-source-6912362237957609fd3a098e
    resource: repo://.github/workflows/wiki.yml
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-510f72ba91d3915e3fb10b24
    resource: repo://backend/app/agentkit/harness.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-f87376c232395da9df1de706
    resource: repo://backend/app/ask/tools/sql/catalog.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-62958d5b14b0717233a7ec0b
    resource: repo://backend/app/ingest/agent.py
  - id: openwiki-source-0c2810df96342c5efec98a57
    resource: repo://backend/app/proposals/agent.py
  - id: openwiki-source-f3d6f52af409427e4d0e8a39
    resource: repo://backend/app/proposals/work.py
  - id: openwiki-source-1157f5d2ae5aa2bccc1057d0
    resource: repo://backend/app/repositories/proposals.py
  - id: openwiki-source-525d2a082ef8772e1fe91f69
    resource: repo://backend/tests/evals/conftest.py
  - id: openwiki-source-a2371d6362e5db4bc834ad03
    resource: repo://CLAUDE.md
  - id: openwiki-source-5f7022cb75865b779a5792a0
    resource: repo://codecov.yml
  - id: openwiki-source-3d121c1ca466c424ca2b4936
    resource: repo://db/migrations/0048_proposal_work.sql
  - id: openwiki-source-d2d39b77b74bd31e2a50555d
    resource: repo://db/migrations/0049_rfp_match_saved.sql
  - id: openwiki-source-f7343e7810aa811970783067
    resource: repo://db/migrations/0056_documents_path_in_org.sql
  - id: openwiki-source-db97f9ee6663bdce6218c828
    resource: repo://db/migrations/0058_source_snapshots.sql
  - id: openwiki-source-a7998d397ed82918f1362ebf
    resource: repo://db/migrations/0059_source_checks.sql
  - id: openwiki-source-28851a64ac73e4d767290380
    resource: repo://db/migrations/0062_source_check_runs.sql
  - id: openwiki-source-1cd15f53dc1d091e85e02209
    resource: repo://db/migrations/0064_funder_types.sql
  - id: openwiki-source-e76e6517b35f9f6f33646a49
    resource: repo://db/migrations/0065_funder_pool.sql
  - id: openwiki-source-3fcfa5ed1e1de827faefb3d9
    resource: repo://db/migrations/0067_funder_match_hidden.sql
  - id: openwiki-source-c461fc4a94e90bccec10fe02
    resource: repo://db/migrations/0067_funder_pool_max_parallel.sql
  - id: openwiki-source-f8a51de8528fc37cd40c5315
    resource: repo://db/migrations/0069_funder_pool_worker_user.sql
  - id: openwiki-source-8fbf94f8b29f0974f917b01c
    resource: repo://db/migrations/0070_india_csr.sql
  - id: openwiki-source-4126cf768824b7c54e37ba79
    resource: repo://db/migrations/0073_funder_filings.sql
  - id: openwiki-source-e55cc9f06626ee09176d91c3
    resource: repo://db/migrations/0074_funder_pool_not_saved.sql
  - id: openwiki-source-683193395a4db5dd10e06c15
    resource: repo://db/migrations/0075_source_class.sql
  - id: openwiki-source-b187d26088a4f6f346d2fd59
    resource: repo://db/migrations/0076_ask_memory.sql
  - id: openwiki-source-b32b0bdf7aa42a0d07736f26
    resource: repo://db/migrations/0079_mca_csr_lines.sql
  - id: openwiki-source-d55c5966968b70c4531d013e
    resource: repo://db/migrations/0082_ngo_pool.sql
  - id: openwiki-source-2d7160408a6a06a9089a6e9a
    resource: repo://db/migrations/0084_source_snapshots_ocr.sql
  - id: openwiki-source-0675e54c7321756cec1d0148
    resource: repo://db/migrations/0085_plain_source_names.sql
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
---

# Quickstart

Sangam is grant intelligence for Indian civil-society organisations and funders. Three LangGraph agents share one database, and the repo has no others:

| Agent | On screen | Backend chat route | What it does | Read |
|---|---|---|---|---|
| **Ask** | Ask Sangam | `/agent` | Answers questions about the registry with cited, read-only SQL, scans a funder or organisation Sangam lacks, and can remember a line about the caller once they approve it | [Ask Sangam](architecture/ask-sangam.md), [Quick scan](architecture/quick-scan.md), [Ask Memory](architecture/ask-memory.md), [One Ask turn](workflows/ask-turn.md) |
| **Import** | Scout (Sangam Import) | `/ingest` | Pulls new funder and NGO data in from public sources, with a human choosing the sources first | [Import / Scout](architecture/sangam-import-scout.md), [One Import turn](workflows/import-turn.md) |
| **Proposal Copilot** | Sangam Pitch | `/proposal` | Works with an NGO's team on one grant proposal, step by step, inside rules the code checks | [Proposal Copilot](architecture/proposal-copilot.md), [One proposal, end to end](workflows/proposal-lifecycle.md) |

Postgres is the system of record, and every fact an agent states carries a citation back to a row. The names differ on screen and in code: Scout keeps "ingest" and "Import" in routes and threads (the backend posts to `/ingest`, the screen is `/import`), and Sangam Pitch keeps "proposal".

This page covers the first run, the commands you will use, where things live, and which page to read next.

## Ground rules

These four hold across the repo. Break one and something fails in a non-obvious way.

1. **Migrations are not automatic.** `db/init/` is only the baseline for a new database. Every later change is a plain SQL file in `db/migrations/`, applied by `make migrate`. Locally, `make up` and `make seed` run it for you. Against a managed database you run `make migrate ENV=staging` yourself, after a backup. The backend refuses to boot against an unmigrated database (see ground rule 4).
2. **Nothing deploys automatically.** The Vercel deploy is a manual run of the Deploy workflow (Actions, Deploy, Run workflow, `workflow_dispatch` only). A merge or push builds nothing, and Vercel's Git integration is disabled. The self-hosted AWS instance is also by hand: `deploy/aws/deploy.sh`, with the `Deploy (AWS)` workflow a manual-only phase 2 that the workflow's own header says is not in use yet. (The one automatic publish is the wiki: `.github/workflows/wiki.yml` exports `openwiki/` to GitHub Pages when a merge to `master` changes it. It never touches the app.) The separate CI workflow runs on every PR and push to `master`, but it only checks (lint, tests, frontend build) and deploys nothing. `ENV=staging` does not deploy anything either. It points your local tooling, and with `make up ENV=staging` your local containers, at the shared managed database. See [Deploying by Hand](workflows/deploying-by-hand.md).
3. **Postgres is the system of record.** The Neo4j graph is derived from Postgres (`make graph-seed`) and can be wiped and rebuilt. Nothing should live only in the graph. If the two disagree, Postgres wins.
4. **`catalog.py` is a security allowlist.** `backend/app/ask/tools/sql/catalog.py` lists the tables and columns Ask's model-written SQL may read. It allowlists **40 tables**, and `KNOWN_EXCLUDED` names **35 more** that are deliberately kept out (for example `proposals`, `users`, the four checkpoint tables, `deleted_documents`, `ask_memory`, the funder-pool and NGO-pool tables, and the source-check tables `source_checks`, `source_check_runs` and `source_snapshots`). Re-count both when you edit the file: `catalog.py` is the source, and older notes (37 and 22, or 23) predate tables added since. A table missing from the catalog is invisible to Ask. At boot, `_verify_sql_catalog` in `core/lifespan.py` raises `RuntimeError` if the catalog and the database disagree: a catalogued table or column the database lacks (for example because migrations were not applied), or a catalogued column that the `authenticated` or `anon` role cannot `SELECT`. A table that is merely undeclared is only logged at info level, so it stays invisible until someone catalogues it or marks it excluded.

## First run

You need Docker Desktop and an `ANTHROPIC_API_KEY`. To sign in you also need a Supabase project. Without `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, the frontend does not fail: `lib/supabase/middleware.ts` passes every request through and gates nothing, so the public pages and the `/ask` preview still render. But nobody can sign in (the sign-in dialog says the Supabase keys are not set), so the full Ask workspace (which also holds Funder Match and Proposals) and Import are out of reach. Reaching them needs a sign-in method too, such as the Google provider enabled in Supabase.

```bash
cp .env.example .env     # set ANTHROPIC_API_KEY and the two NEXT_PUBLIC_SUPABASE_* values
make up                  # bring up Postgres, migrate, then build and start the whole stack
make seed                # load the cohort data: the app is empty without it
make smoke               # confirm backend, frontend and the chat wire
```

- **`make seed` is required.** Without it the registry, the Ask workspace and Funder Match have nothing to show, and there is nothing to start a proposal from. Locally it runs `migrate` first, because the taxonomy seeder needs migration `0002`. It loads the cohort, the LGD geography, and the taxonomy.
- **One smoke check is expected to fail on a fresh clone.** `documents: 96+ on file` fails because `make seed` does not create those documents. `SMOKE_SKIP_LLM=1 make smoke` skips the one real agent call.
- `COMPOSE_PROFILES=localdb` in `.env` starts the bundled Postgres. Dropping it means you are pointing `DATABASE_URL` at a managed database, and `make up` then deliberately does not migrate.
- `OPENAI_API_KEY` and `make graph-seed` are optional. Without a key the graph disables itself and the agent is told to use the database tools.
- `TAVILY_API_KEY` is needed for the web-backed pieces: Scout's search, the news pull, the quick scans and the Import evals.

Once the stack is up:

| URL | What |
|---|---|
| http://localhost:3000 | Home; `/registry` is the public registry |
| http://localhost:3000/ask | Ask Sangam (sign-in for the full workspace, where Funder Match and Proposals live as views) |
| http://localhost:3000/import | Sangam Import (sign-in required) |
| http://localhost:8010/docs | FastAPI OpenAPI |
| http://localhost:7474 | Neo4j browser |

Ports are fixed in `docker-compose.yml`: frontend 3000, backend 8010 (published from container port 8000), Postgres 5433 (from 5432), and Neo4j 7474/7687. The backend waits for Neo4j's healthcheck and, only when the bundled Postgres is enabled, for Postgres (`required: false`); the frontend waits for the backend's `/health` healthcheck. Outside Docker, `make dev-backend` serves uvicorn on 8000 directly, which is why `dev-frontend` points at 8000.

Compose also sets `STORAGE_BUCKET_SUFFIX` to `-local` by default (and `make dev-backend` does the same), so a local backend's Supabase Storage files go to separate `*-local` buckets instead of the deployed ones. A backend with storage enabled and no suffix, on a database outside the Storage project, logs a warning at boot.

## Make targets that matter

`make help` lists everything, grouped. Bare `make` runs `help` and starts nothing.

| Target | What it does | Notes |
|---|---|---|
| `make up` | Starts Postgres, runs `migrate`, then builds and starts Postgres, Neo4j, backend and frontend with `--wait` | The migrate step is local-only, and skipped when the bundled Postgres is off |
| `make seed` | Loads cohort data, then the taxonomy | Depends on `migrate` when `ENV=local` |
| `make migrate` / `migrate-status` | Applies, or lists, `db/migrations/*.sql` | Works on any `ENV` |
| `make smoke` | End-to-end check of backend, frontend and chat wire | Runs `scripts/smoke.sh` |
| `make match [ORG=slug]` | Saves a Funder Match run for every org, or one | In code, no model, no cost. A proposal can only start from a saved run |
| `make evals [TAG=… K=… ARM=…]` | Golden questions through the real agent | **Costs money**: about 10 cents a case, except the `cost` cases (about $0.90 a run), which a run with no `TAG` includes. `TAG=canary` is the cheap subset, `TAG=import` the Import canaries (needs `TAVILY_API_KEY`), `K=<name>` one case, and `TAG=analyst ARM=web,ask-web,ask-v2` the analyst eval, which runs the named arms and checks each claim against its evidence. Runs on the host venv `backend/.venv`, so create it first. See [Evals](testing/evals.md) |
| `make improve-ask-gate BRANCH=<ref> [LEVEL=l1\|l2\|l3 TARGETS= …]` | Runs an Ask fix branch against its base through the analyst eval | **Costs money** (CLAUDE.md puts L1 near $2, L2 at $6 to $10, L3 near $18); asks before spending. See [Evals](testing/evals.md) |
| `make source-check SLUG=<slug> [UNTIL=<stage>] [WRITE=1] [REFRESH=1]` | Re-checks a researched entity's sources for change | Prints up to a stage and saves nothing, unless `WRITE=1` records a run (`REFRESH=1`, which needs `WRITE=1`, also saves a delta). See [Source checks](architecture/source-checks-and-refresh.md) |
| `make pool-load FILE=<csv>` | Loads a funder-pool export into `funder_pool` | Safe to rerun: never resets a row's progress. See [Funder pool](architecture/funder-pool.md) |
| `make pool-worker` | Starts the `pool-worker` compose service (profile `pool`) | Claims nothing until a category is enabled in `funder_ingest_settings` |
| `make ngo-pool-load FILE=<csv>` | Loads the NGO package's CSV into `ngo_pool`, priorities 1 to 4 | Safe to rerun. See [NGO pool](architecture/ngo-pool.md) |
| `make ngo-pool-worker` | Starts the `ngo-pool-worker` compose service (profile `pool`, extends `pool-worker`) | Claims nothing until a wave (`ngo_p1` to `ngo_p4`) is enabled in `ngo_ingest_settings` |
| `make ngo-refresh [APPLY=1 LIMIT= SLUGS= JOBS=]` | Tops up NGOs Sangam holds that a scanned page had blocked | Lists only unless `APPLY=1` |
| `make csr-funder-data [STEPS=mca,themes,sectors,match]` | India CSR figures from the MCA workbook, activity and filed-sector themes, then Funder Match (`STEPS=load` reads a new workbook with `YEAR` and `FILE`) | Dry run unless `APPLY=1`. See [Funder data pipelines](architecture/funder-data-pipelines.md) |
| `make foreign-funder-data DATA=<folder> [STEPS=…]` | Foreign funders' India grants, yearly filings, IATI basis, themes, Match | `ENV=local` only; needs `DATA`; dry run unless `APPLY=1` |
| `make foreign-load IATI=<dir> IRS=<dir> MATCHES=<csv>` | Bulk IATI and IRS 990-PF files into funders, spend lines and `us_foundations` | Host venv, `ENV=local` only; without `APPLY=1` it only writes the match list to review |
| `make link-partners [ORG= RECHECK=1]` | Links funder partner and grant lines to the Registry org they name | Dry run unless `APPLY=1` |
| `make calls-pull FUNDER=<slug>` | Reads a funder's calls page (every funder with `CONFIRM=1`) and writes the open calls to RFP Watch | A fixed pull, no agent; the model only picks a page and extracts calls |
| `make calls-match` | Matches every open call to the orgs whose members share its domain | In code, no model, no cost |
| `make news-pull ORG=… / FUNDER=…` | Pulls news through Tavily | Prints the plan first; `CONFIRM=1` runs for everyone |
| `make graph-seed` | Builds the Neo4j graph from Postgres | Needs `OPENAI_API_KEY` |
| `make tool-labels` | Rewrites `frontend/lib/toolLabels.json` from each tool's `label()` | Run after adding or renaming an agent tool |
| `make psql` | Interactive shell against the database `ENV` selects | |
| `make dev-backend` | uvicorn `--reload` on the host against Postgres on 5433 | Needs host `uvicorn` |
| `make dev-frontend` | `next dev` on the host with `AGENT_URL` at `localhost:8000` | Needs Node 22 and npm |
| `make wiki` | Generates `openwiki/` from scratch | **Costs money.** Real model calls |
| `make wiki-update` | Refreshes only the `openwiki/` pages whose source changed | No model call when nothing changed |
| `make wiki-fix MSG="…"` | Asks OpenWiki to correct pages, given what is wrong and where | **Costs money.** Real model calls; fails with a usage message if `MSG` is empty |
| `make wiki-preview` | Opens the wiki site locally, as wiki.asksangam.org shows it | No model call |

Related targets: `down`, `logs`, `frontend-reinstall` (forces an `npm ci`), `locations-seed`, `taxonomy-seed`, `news-seed`, `news-visibility` (rewrites who sees each story after a bar or rule changes), `brief-refresh` (rebuilds published briefs from their facts; dry run unless `APPLY=1`), `bench-match` and `bench-registry` (read-only query timings), `db-url`, `client-docs`, `staff-source` (staging only), and the checkpoint tools `checkpoint-sizes`, `prune-checkpoints` (a dry run unless `APPLY=1`) and `audit-review` (local only). `db-clean`, `db-reset`, `db-backup` and `db-upgrade` are local-only. `db-reset` drops every volume, including Neo4j and any imported documents.

### The `Wiki` group

The `##@ Wiki` group in the Makefile drives the generated `openwiki/` code wiki, including this page. `wiki`, `wiki-update` and `wiki-fix` run the pinned `openwiki@0.7.2` through `npx`, source `.env` quietly, use Anthropic explicitly (otherwise OpenWiki would pick `OPENAI_API_KEY`, the graph's key, first), and delete `openwiki/.run.json` afterwards.

- `make wiki` regenerates the whole wiki from scratch. It calls a model and costs money.
- `make wiki-update` rewrites only pages whose cited source changed. When nothing changed it makes no model call.
- `make wiki-fix MSG="what is wrong, and where"` asks OpenWiki's agent to correct pages. It calls a model and costs money.
- `make wiki-preview` serves the generated pages locally with `openwiki visualize`, with no model call. Publishing is not a make target: `.github/workflows/wiki.yml` exports `openwiki/` to GitHub Pages (wiki.asksangam.org) on a merge to `master` that touches `openwiki/**`, or by manual dispatch. It is separate from the app's Deploy workflow, which never touches it.

The page text is generated, so do not hand-edit it. Steer generation through `openwiki/INSTRUCTIONS.md`, and correct a wrong page with `make wiki-fix`, so the page and its evidence claims are changed by the same tool. `wiki-update` reacts to code changes only: editing `INSTRUCTIONS.md` alone rewrites nothing.

### Agent instructions

`CLAUDE.md` remains the source of the repo's invariants and commands. Its "Read first" section names three layers: `openwiki/` (the generated facts, starting at this page), `docs/ARCHITECTURE.md` (rules and decisions) and `docs/CHANGELOG.md` (what shipped, plus "Not finished"). `AGENTS.md` is a thin pointer that sends agents to `CLAUDE.md` first and names the same three.

The wiki is optional, just-in-time context rather than startup reading. Agents should not preload or search it at task start. They use `openwiki_search` and `openwiki_read` only when an unfamiliar area materially affects the task, and fall back to this page and its links only when those retrieval tools are unavailable. Source code and tests stay authoritative over the wiki, and over `docs/`.

By `CLAUDE.md` convention, a PR that changes a tool, table, route or flow runs `make wiki-update`, one that changes a rule edits `docs/ARCHITECTURE.md`, and one that ships adds a `docs/CHANGELOG.md` line. Nested `CLAUDE.md` files in `backend/app/ask/`, `backend/app/ingest/`, `backend/app/matching/`, `backend/app/core/`, `db/` and `frontend/` load on their own and point at the matching wiki pages. `docs/README.md` indexes the deeper design docs (`SQL_AGENT.md`, `INGEST.md`, `SKILLS.md`, `DATA_PLATFORM.md`, `DESIGN_SYSTEM.md`).

### Choosing a database with `ENV`

`ENV=local` (the default) uses the bundled Postgres. `ENV=staging` uses the `STAGING_DB_*` block through `docker-compose.staging.yml`, and any other value stops `make` with an error. `ENV` is honoured by `up`, `down`, `logs`, `seed`, `migrate`, `psql`, `client-docs` and the remote targets (`db-init-remote`, `db-push-remote`). It is not honoured by the local-only maintenance group (`db-clean`, `db-reset`, `db-backup`, `db-upgrade`), which refuses to run with `ENV=staging`. `make up ENV=staging` runs your containers against the shared data, so a research run from your machine writes into the database the deployed app serves. `STAGING_DB_*` exist only for local tooling: the deployed backend reads `DATABASE_URL`, and setting them on a deployed host does nothing. Details are in [Environments and Env Vars](operations/environments.md).

## Repo map

```
backend/app/
  main.py         create_app() and the ASGI entrypoint (wiring only)
  core/           Settings, Supabase JWT security (incl. per-agent chat access), lifespan, logging, egress
  db/             pool, LangGraph checkpointer, migrate runner
  api/            one aggregate router plus routes/<resource>.py
  repositories/   hand-written SQL, one module per resource (no ORM)
  schemas/        Pydantic, one module per resource
  agentkit/       what every deep agent shares: models (tiers), harness, middleware, tool labels
  ask/            Ask Sangam: agent.py, prompt.py, instructions.md, skills/, audit, middleware, memory.py (AskMemory),
                  tools/ (incl. tools/sql/catalog.py, matching_tools.py, memory_tools.py)
  ingest/         Sangam Import: agent, tools/, research/, reading/ (incl. snapshots), catalog/ (save, promote,
                  writer, undo), plus runner, brief, news/, calls/, adapters/ and:
                  refresh/ (change check, delta refresh), pool/ (funder pool queue and worker),
                  ngo_pool/ (NGO pool: spec, load, request, job, worker, refresh),
                  funder_data/ (CSR and foreign loads), bulk/ (IATI and IRS bulk load)
  proposals/      Sangam Pitch: agent, steps, gates, work, facts, trace, readers, tools/
  matching/       Funder Match: rubric, rules, match, assessment, service, run; plus the quick scans (scan.py, scan_org.py)
  integrations/   Graphiti/Neo4j lifecycle, tracing, Supabase Storage
backend/tests/    unit, integration and evals tiers (evals/: harness, judge, claims, arms, gate)
frontend/
  app/            routes only
  features/       one folder per screen (the Ask workspace holds the Funder Match and Proposals views)
  components/ lib/  UI primitives, API client, auth headers, chat wiring
db/init/          baseline schema (runs once on a new database)
db/migrations/    every change after the baseline, 0001 to 0085 (see below)
seed/             idempotent loaders and their vendored data
scripts/          smoke.sh and the db-url resolver
docs/             longer human-written design docs
```

On migrations: 0048 added `proposals.work`, 0049 let an org save an RFP Watch call, 0051 to 0056 the delete policies, the `deleted_documents` log, the org-vault file types and the vault-path check; 0058 to 0063 the source snapshots and source-check tables; 0064 funder types; 0065 to 0069 the funder pool, its settings and its worker user; 0070 to 0073 India CSR, foreign money, US foundations and funder filings; 0074 the funder pool's not-saved state; 0075 `source_class`; 0076 `ask_memory`; 0079 `mca_csr_lines`; 0082 the NGO pool (`ngo_pool`, `ngo_ingest_settings`); 0084 OCR on source snapshots; 0085 plain source names, the latest. The numbers 0044 and 0067 are each used by two files.

Two structural rules: nothing that is not a route goes under `frontend/app/`, and no new module goes flat at the top of `backend/app/`. A REST resource is always a route, a repository and a schema file, plus one line in `api/router.py`.

Agents are built lazily, on first use. At boot `lifespan.py` refuses an open-auth configuration, opens the pool, runs `_verify_sql_catalog`, warns if storage is shared with the deployed buckets, opens the optional graph, opens the checkpointer, leaves `app.state.agents` empty and registers `/agent`, `/ingest` and `/proposal` as routes of our own (plus a `/health` per path). No model, deepagents or tracing import happens yet, so a REST cold start stays cheap. All three agents are built together by `load_agents`, once and under `agents_lock`, on the first post to any of those routes, or on the first REST route that calls `get_graph`. Each route declares who may post to it in `AGENT_ACCESS`, and a path with no entry fails at boot. `backend/app/ask/agent.py` builds Ask with exactly nine tools (`db_list_tables`, `db_describe_table`, `db_profile_column`, `db_query`, `search_graph`, `compare_fit`, `quick_scan_funder`, `quick_scan_org` and `remember`), plus Anthropic's native `web_search` and `web_fetch` when `ask_web_enabled` is on, and the read-only `read_file` and `ls` that loading a skill needs. `compare_fit` is the only SQL tool whose queries are fixed rather than model-written, and the two quick scans send out a name only (see [Quick scan](architecture/quick-scan.md)). `remember` is Ask's one write and its one interrupt (`INTERRUPT_ON`): the person approves, edits or rejects the line before a row reaches `ask_memory`. The `AskMemory` middleware adds the caller's memory to each model request, never to state, so no checkpoint holds it (see [Ask Memory](architecture/ask-memory.md)). All three builders call `agentkit/harness.py`, which switches off deepagents' `general-purpose` subagent for every agent and, per agent, replaces the preset's eight filesystem tools with just the ones that agent keeps (nothing that writes), so a new agent starts from `agentkit/` and not from another agent. Proposal Copilot has nine tools of its own plus `read_file` and no SQL tool: code in `backend/app/proposals/` owns the steps and checks, the agent only proposes, and `proposals.work` (migration 0048) is only changed through one write path, whether the change comes from REST or the agent: `work.apply` inside `repositories.proposals.save`, which locks the row with `SELECT ... FOR UPDATE`. See [Proposal Copilot](architecture/proposal-copilot.md) and [One proposal, end to end](workflows/proposal-lifecycle.md).

## Task routing

| I want to… | Read |
|---|---|
| Understand the backend app factory, settings, model tiers, lazy agent loading, tracing, deploy topology | [Platform](architecture/platform.md) |
| Change Ask's tools, prompt, middleware, SQL validation, citations or answer audit | [Ask Sangam](architecture/ask-sangam.md) |
| Change what Ask remembers about a caller: the `ask_memory` table and its RLS, the `remember` approval, the `AskMemory` middleware, the `/api/ask-memory` routes or the Settings card | [Ask Memory](architecture/ask-memory.md) |
| Change how Ask scans a funder or organisation Sangam does not hold: `quick_scan_funder`, `quick_scan_org`, the daily cap and the saved partial brief | [Quick scan](architecture/quick-scan.md) |
| Change Import (Scout): subagents, research, brief, promote, undo | [Sangam Import / Scout](architecture/sangam-import-scout.md) |
| Change the proposal agent, its steps and gates, the fact list, the trace check, polish or the Word file | [Proposal Copilot (Sangam Pitch)](architecture/proposal-copilot.md) |
| Follow one proposal from a Funder Match card to a Word download | [One proposal, end to end](workflows/proposal-lifecycle.md) |
| Add a table to the SQL catalog, or understand the schema, storage buckets, the Doc Vault file types or document soft delete | [Data and Migrations](architecture/data-and-migrations.md) |
| Understand roles, RLS (including the vault and `deleted_documents` rules), or which database pool code uses | [Auth, Roles and RLS](architecture/auth-roles-rls.md) |
| Change the fit rubric or saved match runs | [Funder Match](architecture/funder-match.md) |
| Re-check researched entities for change: snapshots and fingerprints, change check, delta refresh, `source_checks` routes, the ChangeCheck screen (`make source-check`) | [Source checks, snapshots and refresh](architecture/source-checks-and-refresh.md) |
| Research funders in the background from a ranked export: the queue, the worker, concurrency limits, failures (`make pool-load`, `make pool-worker`) | [Funder pool](architecture/funder-pool.md) |
| Research NGOs named in funders' partner lines in bulk: the `ngo_p1` to `ngo_p4` waves, link-or-research, the top-up (`make ngo-pool-load`, `make ngo-pool-worker`, `make ngo-refresh`) | [NGO pool](architecture/ngo-pool.md) |
| Bulk-load funder data outside Scout: India CSR (MCA), IATI and IRS 990-PF, themes, currency conversion, foreign money columns, funder types and FCRA (`make csr-funder-data`, `make foreign-funder-data`, `make foreign-load`) | [Funder data pipelines](architecture/funder-data-pipelines.md) |
| Work on the news pipeline or story visibility | [Media & Signals](architecture/media-and-signals.md) |
| Change how open calls are found, extracted, matched to orgs or shown in RFP Watch (`make calls-pull`, `/rfps`) | [RFP Watch](architecture/rfp-watch.md) |
| Change a screen, the chat proxy or the API client | [Frontend](architecture/frontend.md) |
| Trace a question through the whole system, including memory injection and the `remember` interrupt | [One Ask Turn, End to End](workflows/ask-turn.md) |
| Trace an import from source choice to undo, including auto-save and the follow-up change check | [One Import Turn](workflows/import-turn.md) |
| Add a schema change (the latest is `0085_plain_source_names.sql`; mind the SQL catalog allowlist, and note the number repeats at 0044 and 0067) | [Writing and Applying a Migration](workflows/writing-a-migration.md) |
| Ship to Vercel or the AWS instance | [Deploying by Hand](workflows/deploying-by-hand.md) |
| Find an env var, or understand `ENV=local\|staging` | [Environments and Env Vars](operations/environments.md) |
| Work on Vercel, Supabase pooler, Tavily, Langfuse or Aura specifics | [Vercel and Supabase Specifics](operations/deploy-and-vendors.md) |
| Run or write unit, integration or architecture tests, read the CI workflow or coverage rules | [Testing](testing/overview.md) |
| Run, add or read a golden or analyst eval, the claim checker, the gate or the improve-ask loop (all of which cost money) | [Evals](testing/evals.md) |

The folders are `architecture/` (how each subsystem is built), `workflows/` (end-to-end traces and step-by-step procedures), `operations/` (configuration and vendors) and `testing/`. Each folder also has an `index.md` that lists its pages: [Architecture index](architecture/index.md), [Workflows index](workflows/index.md), [Operations index](operations/index.md) and [Testing index](testing/index.md). The wiki-wide [index](index.md) sits above them.

## Testing at a glance

Backend tests have three tiers. Unit tests never touch a database: they build a router-only app with a sentinel pool that raises on any use, so monkeypatch the `repositories/` function instead. Integration tests carry the `integration` mark and need the compose Postgres on 5433. Evals carry the `eval` mark, run only with `--run-evals` (a conftest flag, so `pytest -m integration` can never start billing model calls), and make real model calls (about 10 cents a case; the `cost` cases about $0.90). With Langfuse keys set, a run is filed as a dataset experiment on `ask-golden` under the `eval` environment, so runs compare side by side. The harness itself, the analyst arms, the gate and the verdict maths are on [Evals](testing/evals.md). Locally, `cd backend && pytest -m "not integration"` is the quick loop and `ruff check .` the lint (line length 110).

CI (`.github/workflows/ci.yml`) runs on every PR and push to `master` with four jobs: `ruff check`, the unit tier with coverage, the integration tier against a fresh pgvector Postgres (baseline, `migrate`, then the seeders, with two preserved-dump tests deselected), and the frontend (`npm ci`, `npm run lint`, `npx tsc --noEmit`, the Vitest suite through `npm run coverage`, then `npm run build`). All three coverage reports go to Codecov. `codecov.yml` gates `backend` and `frontend` separately: on either side a PR fails if it takes coverage below 75%, lowers it by more than 1% against the base commit, or covers under 75% of the lines it changes. Evals are not in CI. Frontend tests run with `npm test`: `*.test.ts` in node, `*.test.tsx` in jsdom. The proposal rules are pure functions over a `work` dict, so their tests (`test_proposals_work.py`, `test_proposal_agent.py` and the `test_proposal_*` companions) need no database either. Before pushing frontend changes, run `npm run build`, because type errors surface there and never in `next dev`. The source-check refresh, funder-pool and foreign-funder-data suites are indexed in [Testing](testing/overview.md).
