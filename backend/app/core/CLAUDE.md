# Platform

Facts: `openwiki/architecture/platform.md` (settings, lifespan, tracing) and `openwiki/architecture/auth-roles-rls.md`. Rules and decisions: `docs/ARCHITECTURE.md` §8, §10, §11.
Agents are built on the first chat turn (`load_agents()`), so no REST module may import agent code at the top.

**The agents are built on the first chat turn, not at boot.** Most cold starts on Vercel serve a
REST call, and two-thirds of the import time was the agent stack. So `lifespan.py` opens the pool,
checks the catalog and opens the checkpointer, and `load_agents()` imports and builds both agents,
once, under a lock, when `/agent` or `/ingest` is first posted to. Those two routes are our own
(`_add_agent_route`) because `add_langgraph_fastapi_endpoint` needs a built agent to register. A
route that needs a graph calls `get_graph(app, "ask_graph" | "ingest_graph")`; a REST module that
imports agent code at the top undoes this, so `routes/` imports it inside the function that uses it.

## Models

**Models come in tiers, by how hard the work is** (`app/core/config.py`). `MODEL` (Opus 5.5)
reasons: Ask Sangam and the Import supervisor, where one wrong join or merge is the costliest
mistake and the model runs once per turn. `RESEARCH_MODEL` (Sonnet 5.5) runs the
`entity-researcher`s: they read long pages, up to `MAX_PARALLEL_RESEARCH` at once, so they are
most of an import's tokens, and judging evidence still needs a capable model. The `vault-reader`, which reads an org's own Doc Vault files with no web tools, runs on it too. `UTILITY_MODEL`
(Haiku 5.5, at low effort) does work with a fixed shape — article extraction, the `catalog-writer`, the
`workbook-reader` — and `SQL_AUDIT_MODEL` (Haiku 5.5, also at low effort) the post-answer audit.
`SOURCE_CHECK_JUDGE_MODEL` judges a change check's pages and follows `UTILITY_MODEL` when blank. A blank or unset
model variable means the default in `config.py`, the only place defaults are written; `SQL_AUDIT_MODEL=off`
disables the audit. `compat:<model>` puts a tier on any OpenAI-compatible endpoint (`COMPAT_BASE_URL`, `COMPAT_API_KEY`)
for a trial of an open model, and then every tier must be `compat:` or boot refuses. A deployed backend reads these from its
Vercel env, which beats the code defaults.

## Integrations and tracing

**Optional subsystems degrade, they do not crash.** The graph activates only when
`NEO4J_URI` and an OpenAI key are both set (`Settings.graph_enabled`); `graphiti_core` is
imported lazily inside `open_graph()` so the app boots without it, and `search_graph`
returns a message telling the agent to use the database tools instead. Langfuse follows
the same pattern. Preserve this when adding integrations.

**Tracing config lives in `app/integrations/tracing.py`** (Langfuse SDK v4), and several of its
settings are load-bearing in ways the Langfuse docs do not advertise:

- **FastAPI's own OTel spans are off** (`telemetry={"tracing": False}` in `main.py`). Langfuse drops
  them, but as parents they left `sangam_ask` a non-root, so the trace had no input or output.
- The trace's name, input and output come from the root chain: `langfuse_trace_name` in
  `trace_config`'s metadata, and `root_input`/`root_output` reduce the graph state to the question
  and the answer. (v3's `update_trace=True` no longer exists.)
- With LangSmith on, an LLM's parent run is a LangSmith-only middleware run Langfuse never sees;
  the handler maps it back through `langgraph_checkpoint_ns` to its graph node. SQL retriever spans
  and the `answer_audit` score find their parent with `current_observation()`, since v4 puts
  nothing on the OTel context.
- `export_span` drops the middleware hooks that record nothing; add a hook there only once a
  trace shows it empty.
- `SessionScopedAGUIAgent.run` flushes after every run: on Vercel the function freezes once it
  has answered, and unflushed spans are lost.
- The handler groups turns by `metadata.langfuse_session_id` and **ignores LangGraph's
  `thread_id` entirely**. `SessionScopedAGUIAgent` overrides `prepare_stream` — the one hook
  that sees both the per-request `RunAgentInput` and the graph's config — to map one onto
  the other. Without it a six-turn conversation is six unrelated traces.
  The same hook names the caller: `langfuse_user_id` is their email, and their organisations and roles go
  in LangChain `tags` (`org:<name>`, `role:<role>`), which Langfuse unions with the graph's `langfuse_tags`;
  a request-level `langfuse_tags` would replace them.
  That reaches only the root run; `run` also wraps it in `propagate_attributes` so every generation carries
  the user and tags too, which v4 dashboards need to sum cost per user or organisation. The caller's
  organisations also go in `version` (`org_label`): Langfuse groups a chart by version but not by one tag.

`LANGFUSE_TRACING_ENVIRONMENT` separates local traces from deployed ones; unset, it falls back to
`VERCEL_ENV`, and `release` to `VERCEL_GIT_COMMIT_SHA`.

## Auth

**Auth verifies Supabase tokens, and `SUPABASE_URL` turns it on.** `backend/app/core/security.py::get_principal`
checks the access token against the project's JWKS and finds or creates the `users` row for it;
no header is anonymous. With `SUPABASE_URL` empty every request is the seeded dev user, and
`DEV_AUTH=1` accepts `Bearer dev` locally — which `make smoke` sends, so it needs that set. Both need
`ALLOW_DEV_USER` (set by docker-compose and `make dev-backend`, never deployed): without it either one refuses
to boot, and a request that reaches `resolve_principal` anyway is anonymous, never the staff dev user.
`require_user`/`require_principal` (401) gate saving, editing, Funder Match, news and chat, and a chat someone else owns is 404 to post in, staff included (they read it over REST). Import (Scout) is for
staff and stewards only (`require_scout`, on the `/ingest` agent route and every `/api/ingest` route): its tools run on the owner pool, so they check `chat_scope` themselves
(`app/ingest/caller.py`), and its pipeline routes keep `require_staff` (403). The frontend sends the token from `lib/api/auth-headers.ts` (browser)
and `auth-headers.server.ts` (server components). REST routes already run as the caller under RLS
(`PoolDep` sets the role and JWT claims per transaction); agent tools, Import and the matching reader
still use the owner pool. The plan is `features-plans/access/auth-plan.md`; its Phase 2 (email-domain
matching, join requests) is not built.
