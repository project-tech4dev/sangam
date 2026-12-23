# Backend

Rules for everything under `backend/`; each area adds its own in the `CLAUDE.md` of its folder.
Facts: `openwiki/architecture/platform.md`. Rules and decisions: `docs/ARCHITECTURE.md` §2.

## Shape

```
backend/app/
  main.py          create_app() + `app = create_app()` — the ASGI entrypoint, wiring only
  core/            config.py (Settings) · security.py (Supabase JWT) · lifespan.py · logging.py · egress.py
  db/              pool.py (PoolDep) · checkpointer.py (LangGraph) · migrate.py (runner)
  api/             router.py (the one aggregate router) · deps.py · routes/<resource>.py
  repositories/    hand-written SQL, one module per resource
  schemas/         Pydantic, one module per resource
  agentkit/        what every deep agent shares: models.py · harness.py · middleware.py
  ask/             agent.py (builds Ask Sangam) · tools/
                   instructions.md (the system prompt) · prompt.py (loads it)
  ingest/          agent.py (builds Sangam Import) · instructions.md · skills/
                   tools/ every tool it has, and nothing else in ingest/ is one
                   research/ what a researcher must find and the shape it saves (findings, contract)
                   reading/ where a run may read (access, registry, run and staff sources, vault)
                   catalog/ from the brief to Sangam's tables (save, promote*, writer*, matcher, undo)
                   runner · brief · news/ · calls/ · adapters/ stay at the top
  matching/        Funder Match: rubric · rules · match (pure) · service (a saved run) · run (make match)
  integrations/    graphiti.py (Neo4j client lifecycle) · tracing.py (Langfuse) · storage.py (Supabase Storage)
```

**REST resources come in a three-file set**: `app/api/routes/<r>.py` (router) →
`app/repositories/<r>.py` (hand-written SQL over raw psycopg) → `app/schemas/<r>.py`
(Pydantic). There is no ORM, which is also why there is no Alembic — `app/db/migrate.py`
explains the reasoning. Adding a resource means all three, plus one line in
`app/api/router.py`. (Registry profiles read one typed result per page from
`repositories/profile_facts.py`, which shares its public-read SQL pieces with the Registry list in
`repositories/public_sql.py`: private links are dropped there, in SQL.) Nothing else: `main.py` includes that one aggregate router, and the
tests' pool override is dependency-based, so neither needs editing.

Routers take the pool as `pool: PoolDep` (from `app/db/pool.py`) rather than calling
`get_pool()` in the body — that is what makes it overridable per-app. Agent tools, which run
outside any request, still call `get_pool()` directly; Ask Sangam's SQL executor then sets the
caller itself (`app/ask/CLAUDE.md`).

**Only one file is called `graph`**: `app/ask/tools/graph_tools.py`, the `search_graph` agent
tool. The deep agent is built in `app/ask/agent.py`, and the Graphiti/Neo4j client lifecycle
(`open_graph`, `graph_status`, `client`) lives in `app/integrations/graphiti.py`. Both used to
be called `graph.py` too, which made tracebacks ambiguous.

**Every fetch of a model-supplied URL goes through `guarded_client` (`app/core/egress.py`)**, which refuses
private, loopback and metadata addresses on every redirect hop. TLS is always verified,
against certifi plus `app/core/certs/intermediates.pem`: a site that omits its intermediate gets that one certificate
added there (its root must be in certifi), never `verify=False`; an expired or mismatched certificate (nrlm.gov.in, rchiips.org)
stays refused, and so does a site under a CA certifi dropped (censusindia.gov.in, emSign).

## Code boundaries

The backend refactor (`docs/features/2026-11-05-backend-refactor-plan.md`) adds one rule per PR, each with a check
in `tests/test_architecture.py`.

- **No dead code (R6).** A function or class defined at the top of a module in `app/` has a caller in `app/`,
  `seed/` or `scripts/`; a test is not one. Delete it with its tests rather than keeping it "in case". A decorated
  definition (a route, a `@tool`) and a script's `main()` are exempt, since something else calls them.
- **Only a builder imports from `tools/` (R1).** `ask/agent.py`, `ingest/agent.py`, `proposals/agent.py` and
  `ingest/news/verify.py` build agents and may import tools; a route, a middleware or another module imports the
  shared helper from where it lives instead (`ingest/catalog/save.py`, `core/extract.py`, `proposals/records.py`).
  Ask's SQL engine under `ask/tools/sql/` is not a tool and is exempt.
- **An import inside a function needs a reason (R2).** Routes, `lifespan`, `migrate`, `integrations/` and the
  news and calls crons import lazily to keep a cold start light. Anywhere else the import goes at the top; a
  circular import is fixed, not hidden, and the four left are listed in `CYCLES`, which may only shrink.
- **The agents share code through `agentkit/` and `core/`, not each other (R3).** `agentkit/` holds model tiers,
  the harness and the middleware every deep agent uses (`tool_errors`, `fallback`, `cheap_summarizer`, `AgUiState`).
  Pitch may use Import's public reading pieces (brief, vault, geography, source rules, reading tools); the list is
  `SHARED_ACROSS_AGENTS`. Each agent's entry point is its `agent.py`, and `import app.main` must not load
  `deepagents` or `langchain`.
- **No file over 800 lines (R4).** Split at a line the file already draws (funder/org, records/facts), never into
  layers; aim for 300–500. `LONG_BY_DESIGN` exempts the two files that are one entry per table or concept. A
  name a sibling module imports is public: no leading underscore.
- **Names are compared only in `ingest/catalog/matcher.py` (R7).** Elsewhere a name is matched through its entry
  points (`same_name`, `name_key`, `by_name`/`pick`, `link_names`, `resolve_funder`/`resolve_org`), never its word-level pieces;
  a new rule about names goes into the matcher, so every caller gets it.
- **A move is its own PR (R5).** `git mv` and import edits only, no behaviour change and no re-export shim, then
  `make wiki-update`.
