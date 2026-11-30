---
type: workflow
title: One Ask Turn, End to End
description: Traces one Ask Sangam question from the browser through the Next.js chat proxy and its route gate, backend auth, thread ownership and the free-question meter, the AG-UI /agent endpoint, the deep-agent loop (backend/app/ask plus the shared backend/app/agentkit), the four SQL layers (run as the caller under RLS), citation markers, the score-only post-answer audit, tracing and checkpointing, with each failure path (retry budget, validator rejection, 5 s timeout, 50-row cap, model-call cap).
tags: [ask, workflow, ag-ui, text-to-sql, citations, answer-audit, tracing, checkpointing, failure-handling]
verified:
  - by: openwiki/0.7.2
    at: 2026-11-30T16:33:31.550Z
sources:
  - id: openwiki-source-510f72ba91d3915e3fb10b24
    resource: repo://backend/app/agentkit/harness.py
  - id: openwiki-source-fe3601d35ecee292c4d2b24d
    resource: repo://backend/app/agentkit/middleware.py
  - id: openwiki-source-424eb6e9128a678a28e6d5ca
    resource: repo://backend/app/api/routes/threads.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-5c6af7e1ccac691a5b1e61f9
    resource: repo://backend/app/ask/audit.py
  - id: openwiki-source-f675a01c36b7a806924914b8
    resource: repo://backend/app/ask/middleware.py
  - id: openwiki-source-cbf2d06ce414c4b575976bab
    resource: repo://backend/app/ask/prompt.py
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-ae97ea8be42d4cb7691d779d
    resource: repo://backend/app/ask/tools/sql_tools.py
  - id: openwiki-source-f87376c232395da9df1de706
    resource: repo://backend/app/ask/tools/sql/catalog.py
  - id: openwiki-source-8c0eb3a2f3680456f14eb884
    resource: repo://backend/app/ask/tools/sql/errors.py
  - id: openwiki-source-8022e4b3b752a8ae8a84ccf9
    resource: repo://backend/app/ask/tools/sql/executor.py
  - id: openwiki-source-6034bfb383b632c552ecc936
    resource: repo://backend/app/ask/tools/sql/render.py
  - id: openwiki-source-ac33fbd2932416f95f8dbbd6
    resource: repo://backend/app/ask/tools/sql/validator.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-51ead927cc43f35e220ea627
    resource: repo://backend/app/db/checkpointer.py
  - id: openwiki-source-10e08c1deca7d7728d8240c4
    resource: repo://backend/app/db/pool.py
  - id: openwiki-source-62958d5b14b0717233a7ec0b
    resource: repo://backend/app/ingest/agent.py
  - id: openwiki-source-465a2de3f088ab05c5629202
    resource: repo://backend/app/integrations/graphiti.py
  - id: openwiki-source-77f44179d2b1ede3192f7afe
    resource: repo://backend/app/integrations/tracing.py
  - id: openwiki-source-0c2810df96342c5efec98a57
    resource: repo://backend/app/proposals/agent.py
  - id: openwiki-source-72e1eb609e10b8cb867999de
    resource: repo://backend/app/repositories/threads.py
  - id: openwiki-source-f6a714acb13b13de2a75257a
    resource: repo://backend/tests/test_access.py
  - id: openwiki-source-f298183777e9f6b64bb1b60f
    resource: repo://backend/tests/test_agent_middleware.py
  - id: openwiki-source-32973df7d69d78ccef1499ff
    resource: repo://backend/tests/test_ask_budgets.py
  - id: openwiki-source-d6652e71483f1d653d0f720d
    resource: repo://backend/tests/test_cov_agent_middleware.py
  - id: openwiki-source-3437fcde2c17ef490a147895
    resource: repo://backend/tests/test_db_query.py
  - id: openwiki-source-62d4dd57642429b3aa7980e3
    resource: repo://backend/tests/test_harness.py
  - id: openwiki-source-fe6e4c3f43ca6fccc586454c
    resource: repo://backend/tests/test_prompt.py
  - id: openwiki-source-15fedc74dfcdfee2ad718523
    resource: repo://backend/tests/test_tool_errors.py
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-e2b923750735c644bf0f22f5
    resource: repo://frontend/app/api/copilotkit/%5B%5B...slug%5D%5D/route.ts
  - id: openwiki-source-dc12c9438de8bd128641b154
    resource: repo://frontend/features/ask/components/AnswerCard.tsx
  - id: openwiki-source-da7573027af58da625bc555f
    resource: repo://frontend/features/ask/components/EvidenceRail.tsx
  - id: openwiki-source-5be5f93fb875f4c0d789e8cd
    resource: repo://frontend/features/ask/lib/citations.ts
  - id: openwiki-source-a16dba5c681382ec4e6646a7
    resource: repo://frontend/features/ask/lib/sources.ts
  - id: openwiki-source-2b36bea836157065e381133d
    resource: repo://frontend/features/ask/lib/threads.ts
  - id: openwiki-source-0253ddf7b06c66385c0ba7fd
    resource: repo://frontend/features/ask/lib/useSangamChat.ts
  - id: openwiki-source-03d33fb20823ee4186633581
    resource: repo://frontend/lib/__tests__/copilotkit-access.test.ts
  - id: openwiki-source-29a6b6ddc50c3eb6e06ad5c0
    resource: repo://frontend/lib/AgentProviders.tsx
  - id: openwiki-source-4c6b88fce133b6d2e3039743
    resource: repo://frontend/lib/copilotkit-access.ts
  - id: openwiki-source-bd8e22234eeb56b120efd22c
    resource: repo://frontend/lib/useAgentChat.ts
generated: { by: "openwiki/0.7.2", at: "2026-11-30T16:33:31.550Z" }
---

# One Ask Turn, End to End

A *turn* is one user question and everything the agent does until it stops. This page follows a single turn through every hop. It complements [Ask Sangam](../architecture/ask-sangam.md), which describes how the agent is assembled, and [Frontend](../architecture/frontend.md), [Auth, Roles and RLS](../architecture/auth-roles-rls.md) and [Platform](../architecture/platform.md), which cover the surrounding layers.

Ask's backend code lives in `backend/app/ask/` (the agent, prompt, Ask-only middleware, audit and the `tools/` package with the SQL layers). Behaviour that Ask shares with Sangam Import and Sangam Pitch lives in `backend/app/agentkit/` (`harness.py`, `middleware.py`, `models.py`).

## The path at a glance

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Next proxy
    participant A as Backend auth in app/core/security.py
    participant G as Agent loop in app/ask/agent.py
    participant K as Shared middleware in app/agentkit
    participant S as SQL tools in app/ask/tools
    participant D as Postgres
    participant U as Audit in app/ask/audit.py
    participant T as Langfuse

    B->>P: runAgent with thread id and bearer token
    P->>P: allow only the chat routes
    P->>A: POST /agent
    A->>A: resolve caller, claim thread, meter free questions, set chat scope and agent_caller
    A->>G: clone agent, stream AG-UI events
    G->>D: load checkpoint for thread
    loop until the model answers or a budget ends
        G->>G: before each model call, retry limiter and call cap in app/ask/middleware.py
        G->>K: tool_errors, old-result clearing, fallback, summarizer
        G->>S: db_list_tables, db_describe_table, db_profile_column
        G->>S: db_query
        S->>S: validate, then regenerate the SQL
        S->>D: read-only transaction as the caller, 5 s timeout
        D-->>S: up to 50 rows plus one
        S-->>G: rows with citation markers and sources block
    end
    G-->>B: answer text with markers, streamed
    G->>U: after_agent audit on the evidence and answer
    U->>T: answer_audit score, 1.0 ok or 0.0 warn
    G->>T: spans, flushed when the stream closes
    G->>D: checkpoint written on every graph step
```

Caption: the main hops of one Ask turn. The loop repeats per tool call, the checkpoint write happens throughout the run, and the audit only scores the finished answer on the trace (it adds nothing to what the browser shows).

## 1. Browser: sending the question

- `ChatPane` (`frontend/features/ask/components/ChatPane.tsx`) calls `send()` from `useSangamChat`, which is `useAgentChat(threadId, "sangam_agent", "sangam-chat", ...)`. On the first send of a new chat it also saves the title to `localStorage` through `saveThread` (`titleFrom` trims it to 56 characters). `localStorage` is only a fallback: the server keeps its own title, the first user message as one line of up to 120 characters (`_thread_title` in `backend/app/core/security.py`).
- `useAgentChat` (`frontend/lib/useAgentChat.ts`) registers a per-thread local agent (`sangam-chat-<threadId>`) that targets the backend graph `sangam_agent`. `send()` appends the user message to the agent and calls `copilotkit.runAgent`. A blank question is ignored, and `ChatPane` also refuses to submit while a run is in progress.
- `AgentProviders` configures `CopilotKitProvider` with `runtimeUrl="/api/copilotkit"` and an `Authorization: Bearer <Supabase access token>` header that follows Supabase auth state (`getSession` plus `onAuthStateChange`). Without a token the header is omitted. In the local dev-login mode (`DEV_LOGIN`: no `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_DEV_AUTH=1`) it sends `Bearer dev:<email>` instead, which the backend accepts only for seeded `@local.test` users.
- A reopened chat calls `fetchThreadMessages` (`GET /api/threads/{id}/messages`) to fill history. This happens only once the registered agent is ready, and only if the agent has no messages yet. A failed history load is swallowed. A 404 yields an empty chat.

## 2. The chat proxy

`frontend/app/api/copilotkit/[[...slug]]/route.ts` is a thin CopilotKit runtime. It maps `sangam_agent` to an `HttpAgent` on `AGENT_URL` (default `http://localhost:8000/agent`; in compose it is `http://backend:8000/agent`), `sangam_ingest` to the sibling `/ingest` URL and `sangam_proposal` to `/proposal` (see [Proposal Lifecycle](proposal-lifecycle.md)), all derived from the one env var. It uses an `InMemoryAgentRunner` and sets `maxDuration = 1800`, which is sized for Import turns of 15 to 20 minutes and must match `backend/vercel.json`. The proxy contains no SQL logic, and the decision that a caller may run a turn is the backend's (section 3). It does decide two things, both in its `onBeforeHandler` hook, which calls `gateRoute` (`frontend/lib/copilotkit-access.ts`):

1. **Which routes exist.** `allowRoute` lets through only `info`, `agent/run`, `agent/connect`, `agent/stop` and `agent/suggest` and throws a 404 `Response` for everything else (`threads/*`, `memories/*`, `inspector/*`, `transcribe`, `annotate`, `cpk-debug-events`). The runtime's in-memory store of every thread would otherwise be readable by any caller; chat history comes from the backend's `/api/threads` instead.
2. **Who may connect to or stop a run.** `agent/connect` and `agent/stop` replay or stop a run held in this instance's memory by thread id alone, so the gate takes the caller's `Authorization` (the request header, else the server-side cookie auth) and asks the backend `GET /api/threads/{id}/owned` through `backendOwnerCheck`. The backend answers 204 when the thread is the caller's or not yet claimed and 404 otherwise (staff and team members included, the post rule rather than the read rule). The proxy turns that into 401 (no auth, or the backend says signed out), 404 (not the owner, or the check itself failed) or 400 (no thread id).

`frontend/lib/__tests__/copilotkit-access.test.ts` pins the route lists and `copilotkit-gate.test.ts` the owner check.

## 3. Backend: auth, thread ownership, route

Three things happen before the agent sees the request.

1. **`AuthMiddleware`** (`backend/app/core/security.py`) resolves the caller once per request and leaves it on the request state. It is plain ASGI, not `BaseHTTPMiddleware`, because buffering would break the chat stream. With `SUPABASE_URL` unset every request is the seeded dev user (the local-only `Bearer dev:<email>` form instead picks a seeded `@local.test` user when `DEV_AUTH` is on). When it is set, no header means anonymous, a valid Supabase JWT is that user, `Bearer dev` is the dev user only with `DEV_AUTH` on, and anything else is 401. The middleware also leaves the caller's Postgres identity (`anon` or `authenticated`, with token claims) on the request state. See [Auth, Roles and RLS](../architecture/auth-roles-rls.md).
2. **`ask_access`**, the dependency registered for `/agent` in `AGENT_ACCESS` (`/ingest` uses `require_scout` and `chat_access`, `/proposal` uses `proposal_chat_access`; a path missing from the table fails at boot), requires a signed-in principal (anonymous gets 401). It calls `_own_thread` in metered mode, which runs `threads.claim_thread`. A new thread id is claimed by the caller, and an existing owner's turn bumps `updated_at`. A thread owned by someone else returns **404** (not 403), and staff are not exempt: a turn checkpoints rows read as its caller, which the owner's next turn would replay. **Free-question meter:** for a signed-in person outside every organisation (`free_question_limit`, `FREE_QUESTIONS`, default 10, 0 lifts it; staff and members are never metered) `claim_thread` runs with a `limit`: under a row lock on the user it counts `threads.questions` across all their chats, returns nothing at the limit (so the route answers **429** "You've used your 10 free questions" before the agent runs) and otherwise adds one question to the thread. Import and Pitch chats are not metered. `_own_thread` then sets the `chat_user_id` and `chat_scope` context variables, which tools and tracing read because they see the run but not the request. Finally `ask_access` (unlike `chat_access`) sets `agent_caller` to the caller's database role and claims, so Ask Sangam's SQL runs as that caller, and resets `caveats_given` to an empty set, the per-turn memory of which tables' data caveats the model has already been given (section 5).
3. **`run_agent`** in `backend/app/core/lifespan.py` calls `load_agents`, which builds the agent graphs lazily, on first use, under an `asyncio.Lock`. The first post to an agent route does this, as does the first REST route that calls `get_graph`. A REST cold start on a route that does not need a graph never pays for deepagents imports. It clones the `SessionScopedAGUIAgent` per request, because `LangGraphAgent` keeps per-run state on the instance. It streams `agent.run(input_data)` through an AG-UI `EventEncoder` as a `StreamingResponse`.

At boot the lifespan (`build_lifespan` in `backend/app/core/lifespan.py`) opens the shared psycopg pool, runs `_verify_sql_catalog` (the process refuses to start if the SQL allowlist drifts from the database schema; an undeclared new table is only logged and stays invisible to the agent) and logs a warning from `_warn_on_shared_storage` when file storage would land in the deployed buckets. It then opens the optional Graphiti knowledge-graph client (`graphiti.open_graph`, a logged no-op when `NEO4J_URI` or `OPENAI_API_KEY` is missing), opens the checkpointer and registers `/agent`, `/ingest` and `/proposal`, each with a `/health` route. The agent graphs themselves are not built at boot. On shutdown it flushes Langfuse (only when enabled and the agents were built), clears the shared pool reference and closes the pool and graph client through the exit stack. `open_checkpointer` (`backend/app/db/checkpointer.py`) runs no DDL: it compares the database's checkpoint migration version (`checkpoint_version`, the max in `checkpoint_migrations`) with `CHECKPOINT_VERSION`, the last migration this langgraph expects, and refuses to start with "run make migrate" on a mismatch or when the tables are missing, so concurrent cold starts cannot race to create tables.

## 4. The agent loop

`build_agent()` in `backend/app/ask/agent.py` creates a deep agent with six tools (`db_list_tables`, `db_describe_table`, `db_profile_column`, `db_query`, `search_graph`, `compare_fit`) and the read-only `read_file` and `ls` skill readers (skills are loaded from `backend/app/ask/skills` through a composite backend whose only real-disk route is `/skills/`, rooted with `virtual_mode`). `fetch_url` was removed from Ask, so Ask fetches no model-supplied URL. Before building, it calls `install()` from `backend/app/agentkit/harness.py`, which registers a deepagents harness profile for each provider that disables the preset's `general-purpose` subagent (a subagent that would otherwise inherit the whole tool list); and it replaces the preset's eight filesystem tools with a `FilesystemMiddleware` exposing only `read_file` and `ls` (`SKILL_READING_TOOLS`). The profile is global per provider, while the tool surface is decided per agent.

Its system prompt is `instructions.md`, rendered by `render_prompt` in `backend/app/ask/prompt.py`, which substitutes the catalog's one-line-per-table `TABLE_MAP` for the `{{TABLE_MAP}}` placeholder (a plain `.replace`, since the file is full of braces). The model therefore starts with the list of readable tables, and `db_list_tables` only shows it again. Its checkpointer is the shared Postgres saver, and its graph config binds `recursion_limit` (default 200 graph steps, because each middleware hook is a node) and the Langfuse handler. Details of the tool list are in [Ask Sangam](../architecture/ask-sangam.md).

`SessionScopedAGUIAgent` (`backend/app/integrations/tracing.py`) wraps the run in `propagate_caller`, which puts the thread id as the Langfuse session, the caller's email as user and role and organisation tags on every span, and its `prepare_stream` adds metadata to the run config (`langfuse_session_id` is the thread id, plus the user id and AG-UI run id). It also drops duplicate tool results when the browser re-sends them under its own ids.

The checkpointer (`AsyncPostgresSaver` on the same pool as REST and the tools) writes on every graph step, keyed by thread id. A follow-up question on the same thread resumes from the saved message list. Reloading a chat reads that state back through the graph (`aget_state`) after `can_open` has checked ownership on the owner pool (checkpoints are closed to callers, so access is decided before anything is read); a thread the caller may not open is a 404.

The prompt drives a fixed rhythm: discover with `db_list_tables`, read columns with `db_describe_table`, check stored spellings with `db_profile_column` before filtering on text, then write one `db_query`. Zero rows are reported as an answer, not retried with looser filters. Funder fit goes through `compare_fit` instead of SQL.

Middleware list that `build_agent` passes to `create_deep_agent`, in order. Items 2 and 6 to 8 come from `backend/app/agentkit/middleware.py` and are shared with Import and Pitch; items 3 to 5 and 9 come from `backend/app/ask/middleware.py`:

1. a filesystem middleware restricted to `read_file` and `ls` (skills only);
2. `tool_errors()`, a `ToolErrorMiddleware` backstop: a tool that raises past its own `try/except` answers the model with `<tool> failed: <ExceptionType>. Try another way...` (the type only, because a raw message can carry SQL, paths or keys) instead of ending the run;
3. `sql_retry_limiter`, a `before_model` hook that can jump to the end of the graph;
4. `model_call_cap(settings.ask_model_call_limit)`, a second `before_model` hook that can jump to the end: after 25 model calls (default) for one question it appends a fixed "ask a narrower question" message. It ends a runaway turn long before `recursion_limit` does;
5. `CompareFitBudget`, a tool-call wrapper that refuses, in code, a `compare_fit` with the same arguments as an earlier call this turn and any call past the third (`MAX_COMPARE_FIT_CALLS`). A call that adds `funder_ids` counts as different arguments. The refusal is an error `ToolMessage` telling the model to answer from the results it has;
6. `clear_old_tool_results(answered_turns=True)`, a `ContextEditingMiddleware` holding two edits, in order. First `ClearAnsweredTurnsEdit` replaces every tool result (and its artifact) from questions before the user's latest one with a short placeholder ("this result's question was answered above... run the query again if you need more"), except `compare_fit`; the boundary is fixed for a turn, so all of one question's model calls share one cache prefix, and the answers themselves stay. Only Ask asks for it, since each Ask question stands on its own answer. Then `SteppedClearToolUsesEdit` does nothing until the context passes 60,000 tokens (`TOOL_RESULT_CLEAR_TRIGGER_TOKENS`). Past that it clears the oldest tool results in whole 20,000-token steps (`TOOL_RESULTS_CLEAR_STEP`), always keeping the 5 most recent results (`TOOL_RESULTS_KEPT`) so follow-ups can refer back, and never clears `compare_fit` output (`NEVER_CLEARED`). The edit runs on a copy before each model call. What the model is sent therefore stays under the trigger however long the turn runs, and the cleared set, and so the cached prompt prefix, moves once per step instead of on every call. The earlier setting (trigger 40,000, no step) cleared a different result on every call past the trigger and broke the prompt cache each time. Sangam Pitch and Sangam Import call the same `clear_old_tool_results()` without the answered-turns edit;
7. `fallback(settings.model, settings.research_model)`, a `ModelFallbackMiddleware` that tries `RESEARCH_MODEL` when a model call fails. It is omitted when both tiers are the same model;
8. `cheap_summarizer`, which replaces the agent's own summarizer with one that has the same thresholds (trigger 170,000 tokens, keep 20,000) but writes the summary on `UTILITY_MODEL`;
9. `answer_audit`, appended only when `sql_audit_model` is non-empty **and** Langfuse is enabled: its verdict is only a trace score, so without Langfuse the extra model call would buy nothing.

The two hooks that can jump to the end of the graph (`sql_retry_limiter` and the call cap) come before the hooks that do work. The filesystem middleware only adds tools, so its place is free. `tests/test_ask_budgets.py` pins the call cap, the `compare_fit` repeat and fourth-call refusals, the fallback, cheap summarizer and answered-turns clearing in Ask's stack, and that the cap's "end" edge reaches `__end__` or an `after_agent` hook such as the audit. `tests/test_tool_errors.py` pins that Ask's stack holds exactly one `ToolErrorMiddleware`, and that a raising tool yields the exception type and never its message. `tests/test_agent_middleware.py` pins the clearing behaviour: nothing is cleared below the trigger, the sent size stays under the trigger for long turns, the cache-break count is bounded by the number of 20k steps, the 40,000/no-step setting breaks the cache on most calls, `compare_fit` survives while the latest five results stay, and a new question clears the answered ones' results but keeps their answers and its own. `tests/test_harness.py` pins the harness profile and the per-agent tool surface.

`compare_fit(org_id)` is shaped to fit that budget: it replies in text, with up to 10 strong or medium fits in full detail (`FULL_DETAIL_MAX`) and every other funder on one line, so the reply stays under deepagents' 20,000-token tool-result eviction (see [Funder Match](../architecture/funder-match.md)). `compare_fit(org_id, funder_ids)` returns any of the one-line funders in full. It refuses (`compare_fit refused: running a match...`) for a caller who is not staff or a steward or admin of that organisation, and the tool's description tells the model to report that plainly rather than assemble a match from SQL. The design draft `docs/features/2026-10-16-ask-efficiency.md` lists milestone 3 items for leaner SQL calls. Three of them are now in the code: the prompt's table map (above), an automatic citation id column (the validator adds a table's id when the model did not select it) and caveats given in full once per turn (section 5).

## 5. The SQL layers

`db_query(sql, purpose)` in `backend/app/ask/tools/sql_tools.py` is the only route to table data. A call passes through four layers (`catalog`, `validator`, `executor`, `render`) under `backend/app/ask/tools/sql/`:

| Layer | What it does |
|---|---|
| **Catalog** | The allowlist of readable tables and columns, with descriptions, foreign keys, known data defects, heavy columns, the citation kind of each id column, and source (provenance) columns. |
| **Validator** (`validate`) | Parses with sqlglot (postgres). Rejects over 8,000 characters, anything but exactly one query, writes anywhere in the tree, `INTO`, locking clauses, `WITH RECURSIVE`, CTEs that shadow a real table, cross-schema and catalog references, table functions in `FROM`, functions outside the allowlist (plus `generate_series`, `unnest`, `current_user`), placeholders, catalog-type casts and unknown columns. It also rejects output aliases starting with the reserved `__prov__` or `__cite__` prefixes. It qualifies and expands `*`, dropping heavy columns. It dedupes output names, then appends hidden `__prov__` source columns and `__cite__` id columns (below), clamps the limit and plans citations. What it returns is a **regenerated** statement, and only that statement executes. |
| **Executor** (`PsycopgExecutor`) | Takes a pooled connection under a semaphore (`db_gate_slots`, pool size minus 3 with a minimum of 2, so the checkpointer is never starved). It opens a transaction, runs `SET TRANSACTION READ ONLY`, `SET LOCAL statement_timeout` (default **5,000 ms**), a 1 s lock timeout and a 10 s idle-in-transaction timeout. It then calls `set_caller` with the request's `agent_caller` (`anon` when unset), so the rest of the transaction runs as the caller's Postgres role and RLS applies. It fetches with a prepared statement, so the server itself refuses multi-statement input, and records an `agent-sql` span through `traced_fetch`. |
| **Render** | Formats rows for the model: each cell is capped at 200 characters and the grid at 6,000 characters, with one exception: a single-row result may carry cells up to 2,000 characters (the model asked to read that row in full). Citation markers are prefixed to each row, the added id and source columns are removed from the row body, a deduped `sources:` block is built separately (at most 8 sources) so provenance never costs a data row, and output-budget, truncation and no-citable-column notices are added. |

The model sees a result shaped like this: a header (`N row(s). tables: ...`), a note that an empty result only means no rows this user may read, optional `adjusted:` rewrites and `caveats:` for known data defects, the `sources:` block, then `columns: ...` and the rows. A successful result does **not** echo the SQL. The regenerated statement travels as the tool message's artifact (`{"sql": ...}`, `response_format="content_and_artifact"`), which the audit reads, and only failures print an `executed: <sql>` line in the text (a failed execution also carries the artifact). The caveats and sources sit above the `columns:` line on purpose, so trace masking (below) keeps them.

`caveats:` are per turn. `_caveats_for` gives a table's known data defects in full the first time a query or `db_profile_column` touches it in a turn and afterwards a one-line "as given earlier this turn" pointer that keeps the reminder that 0 rows is not "none exist". Outside a turn (`caveats_given` unset) every result gives them in full.

### Citations

Rows come out prefixed with markers such as `[org:12]` or `[funder:3]`. `CITE_COLUMNS` (derived from each catalog column's `cites`) covers primary keys and the foreign keys that point at them, and `_plan_citations` turns every projected column found there into a marker. The model no longer has to project the id: for a plain `SELECT`, `_add_cite_ids` appends a `__cite__<alias>__<column>` column for each table alias whose id is not already selected, the table's own id when it cites, otherwise one citing foreign key per kind (a `contacts` row cites both its org and its funder, an `org_tags` join row cites its org). Aggregates, `DISTINCT` and set operations get no added ids, so their rows carry no markers and the result says so ("query them plainly" is the prompt's rule 8). A grouping error on an added id is why the 42803 guidance suggests grouping by it or wrapping it in `min()`. The prompt requires every database fact to repeat its marker, and a figure computed from cited rows is labelled as computed.

Sources work the same way. For tables that carry a `source_url` (and optionally `source_name` and `fetched_at`; `PROVENANCE_COLUMNS` is derived from the catalog, with `news_links.url` as the one alias), the validator maps the columns the model projected and appends `__prov__` ones for the rest. `render_sources` removes them from the row body, dedupes the entries across rows and prints at most 8 (`MAX_SOURCES`) as `  table · url · name · YYYY-MM-DD`. Where no source is possible it prints `sources: none — <reason>` instead: a `UNION`, an aggregate, `DISTINCT`, or rows coming through a CTE or subquery.

In the browser, `useAgentChat` rebuilds `Turn` objects from the message stream. Each turn holds the question, trace steps (a tool call joined to its tool result by `toolCallId`, running until a result arrives) and the answer. The answer is every assistant message in the turn that has text and is not attributed to a subagent. `AnswerCard` runs `linkifyCitations`, which rewrites `[kind:id]` into `sangam://kind/id` links (skipping code spans), and renders each as a `CitationChip`. The chip's text is a name, never the marker: `chipText` uses the entity's name from an optional `RegistryIndex` (or a plain word such as "Funder's record" or "Funder Match" when the index lacks the row), and a `words` prop lets screens without codes, such as Sangam Pitch, supply their own wording. The chip's target comes from `citationTarget`: `org`, `funder` and `score` chips link to the Registry (an org or funder link falls back to the raw id when the index lacks the slug), an `activity` chip links only when the index holds that partner line, and `grant` (retired), `news` and `graph` chips render unlinked. Cited rows the page did not load are looked up by id (`missingCitations`; the lookup endpoints take `?ids=`) so the chip can still carry a name.

The evidence rail (`EvidenceRail.tsx`) builds its list with `sourcesFor` in `features/ask/lib/sources.ts`, which parses the `sources:` block of each `db_query` result (the "fact" grain: lines of `table · url · name · date`, starting at `sources: <n>` and read while lines stay indented). The grammar is a backend contract pinned by `tests/test_sql_render.py`. `sourcesFor` also adds an "entity" source for each org, funder, activity or score named by a marker (from the registry index; a score is labelled as Sangam's own rubric), and dedupes on URL, or on label and detail when there is none. It still has a `fetch_url` branch (a "web" source from the step's own argument) even though Ask no longer registers that tool. The rail shows at most `MAX_SOURCES = 10` and renders the remainder as a count. Three helpers serve the query cards: `tablesRead` parses the `N row(s). tables: ...` header, `sourcesSkipped` parses the `sources: none — reason` line, and `executedSql` takes the `executed:` line when present (failures and older chats) and otherwise the model's own `sql` argument, because the validator's rewritten statement is an artifact that never reaches the browser.

## 6. Failure paths

| Situation | What happens |
|---|---|
| **Free questions spent** | A metered caller at `FREE_QUESTIONS` gets **429** from `ask_access` before the agent runs; nothing is checkpointed. |
| **Validator rejection** (multi-statement, write, unknown table or column, disallowed function, and so on) | Nothing reaches Postgres. `db_query` returns `db_query rejected: <message>`, written for the model with hints (did-you-mean, columns of the table, next step). The model is expected to fix the SQL and call again. |
| **Database error** | `explain_db_error` returns a multi-line `db_query failed: Postgres <sqlstate>.` message: the server's primary message, an optional `HINT:` line, an `executed: <sql>` line, the columns of the tables involved when that helps (unknown column, grouping or type errors) and a final SQLSTATE-specific `Next:` step, with a caret window on syntax errors. The whole message is cut at 1,500 characters. A connection-level failure (no SQLSTATE) gets the deliberately generic `db_query failed: the database is unreachable right now...` message, because the driver text can contain the DSN, and tells the model not to retry. A validator crash that is not a rejection returns `db_query rejected: the query could not be checked (...)`. |
| **5 s timeout** | `statement_timeout` cancels the query (SQLSTATE `57014`). The reply says the query exceeded its time limit and suggests narrowing the WHERE clause, a smaller LIMIT or aggregating. It counts as a failed attempt. |
| **50-row cap** | `sql_max_rows` defaults to 50 and the validator clamps it to a hard maximum of 200. A missing LIMIT is injected, an oversized one is clamped (both reported under `adjusted:`) and a smaller one is kept. The validator asks Postgres for one extra row to detect truncation. When truncated, the result says "Rows shown: N of N+ ... NOT a complete picture" and tells the model not to present the figures as totals. This is not a failure and does not count against the budget. |
| **Five failed SQL calls** | `sql_retry_limiter` counts tool results since the user's latest message that start with `db_query rejected:`, `db_query failed:`, `db_profile_column rejected:` or `db_profile_column failed:` (the `COUNTED` map in `backend/app/ask/middleware.py`; a wrong column in a profile call is the same failed attempt). At 5 it appends a fixed AI message asking the user to rephrase or name a table, and jumps to the end of the graph. The prompt tells the model the same number first, so the limiter is the deterministic backstop. The counter is the constant `MAX_SQL_ATTEMPTS`, which `test_prompt.py` pins against the prompt; there is no `sql_max_attempts` setting. `db_list_tables` and `db_describe_table` are not counted, so exploring with them is free. |
| **Model-call cap** | `model_call_cap` counts AI messages since the user's latest message. At `ask_model_call_limit` (default 25, `ASK_MODEL_CALL_LIMIT`) it appends a fixed message asking for a narrower question and jumps to the end. The graph's end edge goes through any `after_agent` hook, so the audit hook is entered, but it recognises the canned stop and does not audit it. |
| **`compare_fit` repeats** | `CompareFitBudget` returns an error `ToolMessage` ("refused a repeat" or "3 calls is the most for one question") instead of running the tool. A new question starts the count again. |
| **Recursion limit** | The turn is bounded by `recursion_limit` (200 graph steps), applied both on the graph and on the AG-UI agent config, because a config passed at invocation beats the one bound to the graph. |
| **Tool exceptions** | Tools catch their own errors and return strings, so the model sees the failure and adapts instead of the run aborting. `ToolErrorMiddleware` is the backstop for one that raises anyway; it returns only the exception type. A `GraphInterrupt` (a pause for a person) still passes through. |
| **Model failure** | When a model call fails, `ModelFallbackMiddleware` retries on `RESEARCH_MODEL`, unless it is the same model as `MODEL`. |
| **Client disconnect** | The Langfuse handler treats `asyncio.CancelledError` as control flow, ending the observation as "cancelled: client disconnected" rather than as an error. In the browser `stop()` calls `copilotkit.stopAgent`, which the proxy gates on thread ownership (section 2). |

## 7. The answer audit

The audit is a second opinion that never reaches the person. It is wired only when `sql_audit_model` is set (default `anthropic:claude-haiku-5-5`; the value `off` clears it) and Langfuse is enabled; `answer_audit` then runs as an `after_agent` hook. A last message that is one of the canned stops (the retry limiter's give-up or the call cap's narrower-question text) is not an answer and is not audited. Otherwise `audit_turn` in `backend/app/ask/audit.py` collects the whole chat's evidence, not just the last query: every `db_query`, `db_profile_column`, `search_graph` and `compare_fit` result, a `read_file` that pages back an evicted result, and the SQL of each `db_query` (read from the artifact, falling back to the `executed:` line that failures and older results carry). Results from earlier questions are kept and marked with the question that found them, since the answer may reuse them. Failures and empty graph replies are shown as "(no data)". The judge gets today's date (India time) and is asked for a fixed JSON shape (`verdict` ok or warn, a `check` of grain, filters, false_zero, numbers or unsupported, and a `reason`) on four checks: grain (counting the right entity), filters, false zeros and numbers matching rows; the SQL checks are skipped when no `db_query` ran. Inputs are clipped (question 1,000 and answer 3,000 characters; each query result 4,000, a `compare_fit` result 16,000; all evidence 30,000, newest first, and a result dropped by that cap is cut to the rows the answer cites, up to 8,000 more) and the reply gets 4,096 tokens, because 1,024 ran out while the model was thinking.

- **No audit when there is nothing to check.** No result with data, an answer that is a `compare_fit` refusal, or no answer: no model call is made. A turn whose queries all failed is not audited either.
- **Score only.** An `ok` or `warn` verdict becomes an `answer_audit` score on the trace (1.0 ok, 0.0 warn, with the reason as the comment and the failed `check` as metadata), so a dashboard can show the rate and not only the failures. A `warn` is also logged at info level. Nothing is appended to the answer: the earlier `⚠️` second message was removed because most production caveats were wrong (CHANGELOG, 2026-11-12). The audit span is typed `evaluator` in Langfuse.
- **Never blocks.** The model is unresolvable, raises, or returns an unparseable or out-of-schema reply: it is logged and the turn continues unaudited. A `warn` without a caveat still scores 0.0. The audit runs after the answer has already streamed, so it cannot withhold or rewrite it.
- **Old threads.** `collect_turn` still skips an assistant message that starts with the `⚠️` prefix (`CAVEAT_PREFIX`), because threads saved before the change hold one as a second message and it must not be mistaken for the answer.

## 8. Tracing and flushing

`trace_config` (called from `build_agent` with name `sangam_ask`, tag `ask`) attaches a Langfuse callback handler to the graph. `configure_langfuse` is called before the graph is built so that the masking hook is registered on the first client, and it logs loudly if credentials are invalid, since traces would otherwise drop silently. When Langfuse is not configured or fails, the config degrades to just `run_name` and the turn is unaffected.

- Root input is the question and root output is the replies that call no tool. Each SQL statement is a `retriever` span (`sql_span`, via `traced_fetch`) carrying the SQL and, on completion, the row count.
- `mask_payload` clips every payload to 4,000 characters. With `LANGFUSE_MASK_TOOL_RESULTS` on, row data below the `columns:` line (or the `as stored:` line of a profile) is replaced by a stub that says how many rows were redacted, while the header, caveats and sources stay; the handler's `on_tool_end` does the same on tool output. The executed SQL is still on the trace through the `retriever` span's input.
- Hooks that never call a model (`sql_retry_limiter`, `ModelCallCap`, `SkillsMiddleware` and similar) are filtered out of exports, and the Anthropic SDK's own copy of each call is dropped because LangChain already records it.
- `SessionScopedAGUIAgent.run` flushes traces in a `finally` after the stream ends, because a serverless function freezes once it has answered. Shutdown flushes again when Langfuse is enabled and the agents were built.
- LangSmith needs only environment variables, and the boot log states whether it is on or off.

## Where to look when changing it

- Changing a citation kind: update the catalog's `cites`, the prompt rules, `CITE_RE`, `citationTarget` and `chipText` in `frontend/features/ask/lib/citations.ts`, and the chip handling in `AnswerCard`.
- Changing the `sources:` line format, the `N row(s). tables:` header, or the `executed:` line a failure prints: `render.py`, `sql_tools.py`, `errors.py`, `sources.ts` and `test_sql_render.py` form one contract, and `audit.py` also reads the `executed:` line. `test_db_query.py` pins that a success carries the SQL only as the artifact and gives caveats once per turn.
- Changing the added id columns: `_add_cite_ids` and `_cite_columns_of` in `validator.py`, with the `__cite__` cases in `test_sql_validator.py`; `render_rows` hides them from the row body.
- Changing `REJECTED_PREFIX`, `FAILED_PREFIX` or their `PROFILE_` twins (`sql/errors.py`): this silently breaks the retry limiter, whose `COUNTED` map matches on them.
- Adding a tool whose failures should spend the attempt budget: add its prefixes to `COUNTED` in `backend/app/ask/middleware.py`.
- Changing something Ask shares with Import and Pitch (tool-error backstop, old-result clearing, fallback, cheap summarizer, filesystem tool surface): that is `backend/app/agentkit/`, so check all three agents' stacks.
- Changing the canned stop messages (`_GIVE_UP`, `_CAPPED`): the audit hook compares against them to skip canned turns.
- Tests that pin this flow: `test_sql_validator.py`, `test_sql_errors.py`, `test_sql_render.py`, `test_sql_integration.py`, `test_db_query.py`, `test_ask_budgets.py`, `test_tool_errors.py`, `test_agent_middleware.py`, `test_harness.py`, `test_audit.py`, `test_cov_agent_middleware.py` (the score-only audit and its wiring), `test_tracing.py` and `test_cov_integrations_tracing.py` (the recursion limit, cancellation and masking), `test_access.py` (thread ownership, 401, 404 and the free-question meter) and `test_prompt.py`.
- The SQL path executes on the application's shared pool, which connects as the owner (a superuser locally). Each `db_query` transaction therefore switches to the caller's `anon` or `authenticated` role with `set_caller` (`SET LOCAL`, so it ends with the transaction and the connection returns to the pool as the owner, safe for the checkpointer). The guards are layered: the catalog allowlist, the validator, the read-only transaction and the caller's RLS. Because of RLS, an empty result means no rows this user may read, and the tool says so. The comment in `validator.py` still describes the connecting role as a superuser until a reader role lands, and `sql_reader_role` survives in `config.py` only as a comment, so the validator's function allowlist remains the guard against owner-level functions.
