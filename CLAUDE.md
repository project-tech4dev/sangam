# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.
It holds what every session needs; each area's rules load from the `CLAUDE.md` in its folder.

## Read first

- **`openwiki/`** (start at `openwiki/quickstart.md`): the generated *what*: tools, routes, tables, settings, each claim
  pinned to source lines. Open the page for an unfamiliar area; don't preload it. `openwiki_search` / `openwiki_read` return just the section.
- **`docs/ARCHITECTURE.md`**: the hand-written *why*: invariants, decisions and known regressions, one section per area.
- **`docs/CHANGELOG.md`**: everything that shipped, by subsystem and PR, plus **"Not finished"**.

Source code and tests win over all three. **Read the folder's `CLAUDE.md` before changing code there**; it loads by
itself when you open a file in the folder:

| Folder | Its `CLAUDE.md` holds |
|---|---|
| `backend/` | the REST three-file set, `PoolDep`, `guarded_client`, code boundaries R1–R7 |
| `backend/app/ask/` | Ask's nine tools, web access, the SQL tools' four layers, adding a tool |
| `backend/app/ingest/` | Scout: choosing sources, researchers, parallel waves, skills |
| `backend/app/matching/` | Funder Match: the rubric, saved runs, described organisations |
| `backend/app/agentkit/` | deepagents, and holding an agent and its subagents to their tools |
| `backend/app/core/` | model tiers, tracing, auth, when agents are built |
| `backend/tests/` | test tiers, evals and what they cost, CI and coverage |
| `db/` | writing and running migrations |
| `frontend/` | how it calls the backend, tests, styles, icons, list pages, the design system |

A PR that changes a tool, table, route or flow runs `make wiki-update` (it can cost money); one that changes a rule edits
ARCHITECTURE.md or the folder's `CLAUDE.md`; one that ships adds a CHANGELOG line. **Never hand-edit `openwiki/`**:
correct it with `make wiki-fix MSG="..."`.

## Commands

First run, from a clean checkout (needs Docker, an `ANTHROPIC_API_KEY`, and a Supabase
project — see README.md, "Prerequisites"):

```bash
cp .env.example .env     # ANTHROPIC_API_KEY, and the two NEXT_PUBLIC_SUPABASE_* values
make up                  # build, start Postgres, migrate, then start everything
make seed                # migrate, then load the cohort data; the app is empty without it
make smoke               # check the stack end to end (SMOKE_SKIP_LLM=1 skips the one real agent call)
```

Then http://localhost:3000 for the app and http://localhost:8010/docs for the API. The Ask
workspace and Import (`/import`, with its own list of past imports; `/ask?view=import`
redirects there) are behind Supabase sign-in; signed out, `/ask` is a public preview. `OPENAI_API_KEY` and `make graph-seed` are optional —
the graph disables itself cleanly. One smoke check, `documents: 96+`, is expected to fail on a
fresh clone: `make seed` does not create those documents.

Everyday (`make help` lists all of them):

```bash
make down / make logs
make graph-seed          # build the Neo4j graph from Postgres (needs OPENAI_API_KEY)
make graph-catalog-seed  # write the catalog into the graph as typed nodes [GROUP=id] (no LLM extraction)
make match [ORG=slug]    # save a Funder Match run for every org, or one (no model, no cost)
make migrate             # apply db/migrations/*.sql   (make migrate-status to inspect)
make psql                # shell against whichever DB ENV selects
make frontend-reinstall  # force a frontend npm ci; `make up` installs only on a dep change
make checkpoint-sizes    # checkpoint bytes by table, thread and channel (THREAD=<id> for one)
make prune-checkpoints   # delete old subagent checkpoints; dry run unless APPLY=1
make wiki-preview        # view the wiki locally; a merge publishes it to https://wiki.asksangam.org
make evals TAG=canary    # COSTS MONEY, as do plain `make evals` and `make wiki` (~20 min)
```

Tests and lint; run what your change touches:

```bash
cd backend && pytest                    # all; -k "score" for a pattern, -m "not integration" without a database
cd backend && ruff check .              # line-length 110, target py312
cd frontend && npm run lint && npm test && npm run build   # the build is where type errors surface
```

Running a piece outside Docker:

```bash
make dev-backend         # uvicorn --reload against localhost:5433
make dev-frontend        # next dev with AGENT_URL pointed at localhost:8000
```

Ports: frontend `3000`, backend `8010` (published from the container's `8000`), Postgres
`5433` (from `5432`), Neo4j `7474`/`7687`. Outside Docker, `make dev-backend` serves uvicorn
on `8000` directly — which is why `dev-frontend` points there while `make smoke` defaults to
`8010`. The migration runner outside Docker needs `MIGRATIONS_DIR`.

## Environment selection

`ENV` picks the database for every DB-touching target: `ENV=local` (default) uses the
bundled Postgres container, `ENV=staging` uses the `STAGING_DB_*` block in `.env` via
`docker-compose.staging.yml`. Compose resolves the connection string so there is one
source of truth; `scripts/db-url.sh` surfaces its error when a staging variable is missing.

`ENV=staging` deploys nothing. It points local tooling at the managed database —
and, with `make up ENV=staging`, the local stack itself. The containers stay yours;
only the data is shared. Think before using that one: a research run from your
machine then writes straight into the database the deployed app serves.

`STAGING_DB_*` are for local tooling only; the backend reads `DATABASE_URL`. A local backend's files go to `-local`
Storage buckets (`STORAGE_BUCKET_SUFFIX`; ARCHITECTURE.md §7).

## Architecture

```
browser ── Next.js ── /api/copilotkit (CopilotKit v2 runtime)
              │             │ AG-UI (SSE)
              │ REST        ▼
              └────── FastAPI ── LangGraph deep agent
                          │          tools: db_list_tables · db_describe_table
                          │                 db_profile_column · db_query
                          │                 search_graph · compare_fit
                          ▼
              Postgres + pgvector        Neo4j (optional)
```

```
backend/app/
  main.py          create_app(), wiring only
  core/ db/ api/   settings, auth, lifespan · pools, migrate · routes
  repositories/    hand-written SQL, one module per resource      schemas/  Pydantic, one per resource
  agentkit/        what every deep agent shares
  ask/ ingest/ proposals/   the agents: Ask Sangam, Sangam Scout (Import), Sangam Pitch
  matching/        Funder Match, judged in code
  integrations/    Neo4j, Langfuse, Supabase Storage
frontend/
  app/             routes ONLY      features/   one folder per screen
  components/      ui/ and layout/  lib/        api client, supabase, agent chat
```

Two rules keep this from eroding: **nothing that is not a route goes under
`frontend/app/`** (a `_private` folder is the smell that something belongs in
`features/`), and **no new module goes flat at the top of `backend/app/`** — it belongs in
one of the groups above. Cross-folder frontend imports use the `@/` alias, not `../../..`.

**Names on screen.** Sangam Import is **Sangam Scout** (route `/import`, threads `import-<uuid>`, code says "ingest");
the proposal agent is **Sangam Pitch** (route `/proposal`, threads `proposal-<id>-<user>`, code says "proposal"), and
each editor has their own private chat with it.

## Rules that always hold

- **Postgres is the system of record.** The Neo4j graph stores relationship facts *extracted*
  from source text and is rebuildable from Postgres (`seed/graph_seed.py`). Keep that
  property — nothing should live only in the graph.
- **The agents reach the database through their tools, not the API.** Ask's `db_query` and the REST routes share
  `repositories/` but are separate paths; changing one does not change the other.
- **Schema changes go in `db/migrations/*.sql`, never in `db/init/02_schema.sql`**, with the new table's RLS policies.
  Migrations are not automatic: the backend refuses to boot when a catalogued table is missing.
- **Adding a table to Ask's SQL catalog is a security decision**, not bookkeeping.
- **Agent tools never raise, and every row they return is cited** (`[org:N]`, `[funder:N]`, …). An error is a return value.
- **Every fetch of a model-supplied URL goes through `guarded_client`** (`app/core/egress.py`); never `verify=False`.
- **Provenance on every scraped or extracted table**: `source_url`, `source_name`, `fetched_at`, `content_hash`, `extractor_version`.
- **Optional subsystems degrade, they do not crash**: the graph, Langfuse and web search may each be missing.
- **Code boundaries are tested** (`backend/tests/test_architecture.py`): no dead code, no file over 800 lines, only a
  builder imports from `tools/`, agents share code through `agentkit/` and `core/`, names are compared only in
  `ingest/catalog/matcher.py`, and a move is its own PR.
- **Design changes start in the design system** ("Sangam Design System v2"), and a PR that changes a component,
  `globals.css` or a screen its UI kit recreates updates it too (`docs/DESIGN_SYSTEM.md`). Styles go in classes, not
  `style={{…}}`; icons come from Lucide.

## Before opening a pull request

Run all four on the branch's diff before `gh pr create`, fix what they find, and say in the PR body
that they ran:

1. **Code review**: `/code-review`.
2. **Security review**: `/security-review`.
3. **Design system sync**: if the PR touches `frontend/components/`, `globals.css` or a screen the UI kit
   recreates, update "Sangam Design System v2" in the same PR (`docs/DESIGN_SYSTEM.md`). Otherwise
   say so in the PR body.
4. **Review page**: before pushing, open a local HTML page in the browser with the diff against `master`, the
   main changes, the architectural decisions, the key changes, the results of 1–3 and the tests, and the draft
   PR title and body. It also shows:
   - **Deploy order and rollback**: what must run before or after the Deploy workflow (a migration, a
     `make match`), and what breaks if a step is skipped.
   - **A public-repo check**: no CSV, funder list, Drive link, production data or real name in the diff.

   Push only after the author signs off on it.

## Deployment

`docker-compose.yml` is local only. **Nothing deploys automatically**: a merge to `master` ships nothing until someone runs
Actions → Deploy on `master`, which deploys both Vercel projects (frontend and backend, in `bom1` beside the Supabase
database). A new migration runs on the managed database first. The host table, limits and gotchas (session pooler,
`NEXT_PUBLIC_*`, Root Directory) are in ARCHITECTURE.md §11; the one-instance alternative is `docs/DEPLOY_AWS.md`.

## Working state

`.memory/STATE.md` is a gitignored scratch notebook: what is deployed right now, what is
half-finished, and gotchas already paid for. Read it at the start of a session and update
it as things change. It is not authoritative — anything that should outlive the current
work belongs in this file, `docs/`, or a commit message.

## Reading `.env`

`.claude/settings.json` denies reading `.env` through both the Read tool and common shell
commands. This is intentional. Read `.env.example` to learn which variables exist, and ask
the user for values rather than trying to work around the rule. Two hooks in `.claude/hooks/` back this up: one refuses commands that print a `.env`, the other refuses a commit
or PR whose diff holds a key.

<!-- OPENWIKI:START -->

## OpenWiki

@AGENTS.md

<!-- OPENWIKI:END -->
