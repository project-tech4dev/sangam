---
type: workflow
title: One Ask Turn, End to End
description: Traces one Ask Sangam question from the browser through the Next.js chat proxy, backend auth and thread ownership, the AG-UI /agent endpoint, the deep-agent loop (backend/app/ask plus the shared backend/app/agentkit, including the middleware order, per-call memory injection, native web and the remember approval interrupt), the four SQL layers (run as the caller under RLS), citation markers, the score-only post-answer audit, tracing and checkpointing, with each failure path (retry budget, validator rejection, 5 s timeout, 50-row cap, free-question limit, non-blocking audit).
tags: [ask, workflow, ag-ui, text-to-sql, citations, answer-audit, tracing, checkpointing, failure-handling, memory, middleware]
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
  - id: openwiki-source-3192bec586b9c8cb72b78cff
    resource: repo://backend/app/ask/memory.py
  - id: openwiki-source-f675a01c36b7a806924914b8
    resource: repo://backend/app/ask/middleware.py
  - id: openwiki-source-cbf2d06ce414c4b575976bab
    resource: repo://backend/app/ask/prompt.py
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-5aebad2567a6a40d29dcd991
    resource: repo://backend/app/ask/tools/memory_tools.py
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
  - id: openwiki-source-f298183777e9f6b64bb1b60f
    resource: repo://backend/tests/test_agent_middleware.py
  - id: openwiki-source-32973df7d69d78ccef1499ff
    resource: repo://backend/tests/test_ask_budgets.py
  - id: openwiki-source-851743084c5c640163272d71
    resource: repo://backend/tests/test_ask_memory.py
  - id: openwiki-source-071ba6860db94d8f3d6547b5
    resource: repo://backend/tests/test_ask_native_web.py
  - id: openwiki-source-40274805d4a1f0905120868d
    resource: repo://backend/tests/test_audit.py
  - id: openwiki-source-d6652e71483f1d653d0f720d
    resource: repo://backend/tests/test_cov_agent_middleware.py
  - id: openwiki-source-3437fcde2c17ef490a147895
    resource: repo://backend/tests/test_db_query.py
  - id: openwiki-source-62d4dd57642429b3aa7980e3
    resource: repo://backend/tests/test_harness.py
  - id: openwiki-source-fe6e4c3f43ca6fccc586454c
    resource: repo://backend/tests/test_prompt.py
  - id: openwiki-source-85aaffa0bd9fcd267b222669
    resource: repo://backend/tests/test_thinking_refusal.py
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
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# One Ask Turn, End to End

A *turn* is one user question and everything the agent does until it stops. This page follows a single turn through every hop. It complements [Ask Sangam](../architecture/ask-sangam.md), which describes how the agent is assembled, [Ask Memory](../architecture/ask-memory.md), which owns what is remembered across chats, and [Frontend](../architecture/frontend.md), [Auth, Roles and RLS](../architecture/auth-roles-rls.md) and [Platform](../architecture/platform.md), which cover the surrounding layers.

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
    A->>A: resolve caller, claim thread and count the question, set chat scope and agent_caller
    A->>G: clone agent, stream AG-UI events
    G->>D: load checkpoint for thread
    loop until the model answers or a budget ends
        G->>G: before each model call, retry limiter and call cap in app/ask/middleware.py
        G->>G: AskMemory adds the caller's memory block to this request only
        G->>K: tool_errors, old-result clearing, fallback, summarizer
        G->>S: db_list_tables, db_describe_table, db_profile_column
        G->>S: db_query
        S->>S: validate, then regenerate the SQL
        S->>D: read-only transaction as the caller, 5 s timeout
        D-->>S: up to 50 rows plus one
        S-->>G: rows with citation markers and sources block
    end
    G-->>B: answer text with markers, streamed
    G->>U: after_agent audit on the evidence and answer, only when Langfuse is on
    U-->>T: answer_audit score, 1.0 ok or 0.0 warn
    G->>T: spans, flushed when the stream closes
    G->>D: checkpoint written on every graph step
```

Caption: the main hops of one Ask turn. The loop repeats per tool call, and the checkpoint write happens throughout the run, not only at the end. The audit's verdict goes to Langfuse as a score and never back to the browser. The one write Ask has, `remember`, is not drawn: it pauses the run on an approval card and resumes in a second request (section 4).

## 1. Browser: sending the question

- `ChatPane` (`frontend/features/ask/components/ChatPane.tsx`) calls `send()` from `useSangamChat`, which is `useAgentChat(threadId, "sangam_agent", "sangam-chat", ...)`. On the first send of a new chat it also saves the title to `localStorage` through `saveThread` (`titleFrom` trims it to 56 characters). `localStorage` is only a fallback: the server keeps its own title, the first user message as one line of up to 120 characters (`_thread_title` in `backend/app/core/security.py`).
- `useAgentChat` (`frontend/lib/useAgentChat.ts`) registers a per-thread local agent (`sangam-chat-<threadId>`) that targets the backend graph `sangam_agent`. `send()` appends the user message to the agent and calls `copilotkit.runAgent`. A blank question is ignored, and `ChatPane` also refuses to submit while a run is in progress.
- `AgentProviders` configures `CopilotKitProvider` with `runtimeUrl="/api/copilotkit"` and an `Authorization: Bearer <Supabase access token>` header that follows Supabase auth state (`getSession` plus `onAuthStateChange`). Without a token the header is omitted. In the local dev-login mode (`DEV_LOGIN`: no `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_DEV_AUTH=1`) it sends `Bearer dev:<email>` instead, which the backend accepts only for seeded `@local.test` users.
- A reopened chat calls `fetchThreadMessages` (`GET /api/threads/{id}/messages`) to fill history. This happens only once the registered agent is ready, and only if the agent has no messages yet. A failed history load is swallowed. A 404 yields an empty chat.
- `ChatPane` also mounts `RememberCard` for the chat's agent. When the run pauses on a `remember` interrupt, the card shows the proposed text and the chat holds new questions until the person answers (Save, edit then Save, or No); the answer resumes the same thread. See [Ask Memory](../architecture/ask-memory.md).

## 2. The chat proxy

`frontend/app/api/copilotkit/[[...slug]]/route.ts` is a thin CopilotKit runtime. It maps `sangam_agent` to an `HttpAgent` on `AGENT_URL` (default `http://localhost:8000/agent`; in compose it is `http://backend:8000/agent`), `sangam_ingest` to the sibling `/ingest` URL and `sangam_proposal` to `/proposal` (see [Proposal Lifecycle](proposal-lifecycle.md)), all derived from the one env var. It uses an `InMemoryAgentRunner` and sets `maxDuration = 1800`, which is sized for Import turns of 15 to 20 minutes and must match `backend/vercel.json`. The proxy contains no SQL logic and decides no identity of its own: authentication and thread ownership for a turn are decided by the backend.

What the proxy does decide is which CopilotKit routes it serves. The handler's `onBeforeHandler` hook calls `gateRoute` (`frontend/lib/copilotkit-access.ts`), which first runs `allowRoute`: only `info`, `agent/run`, `agent/connect`, `agent/stop` and `agent/suggest` pass, and every other route (`threads/*`, `memories/*`, `inspector/*`, `transcribe`, `annotate`, `cpk-debug-events`) throws a 404 `Response`. The runtime's in-memory store of every thread would otherwise be readable by any caller; chat history comes from the backend's `/api/threads` instead.

`agent/connect` and `agent/stop` replay or stop a run held in this instance's memory by thread id alone, so `gateRoute` adds an owner check for them. It reads the thread id (from the route for stop, from the request body for connect; a missing id is 400), takes the caller's `Authorization` header (falling back to the server-side auth headers when the browser has not yet handed the provider its token; none is 401) and asks the backend's `GET /api/threads/{id}/owned`. That route answers 204 when the thread is the caller's or not yet claimed and 404 when someone else owns it, staff included; the proxy turns 401 into 401 and any other non-2xx or a failed call into 404. `frontend/lib/__tests__/copilotkit-access.test.ts` pins the route lists.

## 3. Backend: auth, thread ownership, route

Three things happen before the agent sees the request.

1. **`AuthMiddleware`** (`backend/app/core/security.py`) resolves the caller once per request and leaves it on the request state. It is plain ASGI, not `BaseHTTPMiddleware`, because buffering would break the chat stream, and it skips `/health` and the docs paths. With `SUPABASE_URL` unset, every request is the seeded dev user only where `ALLOW_DEV_USER` is on (otherwise it is anonymous, and Ask answers 401); the local-only `Bearer dev:<email>` form instead picks a seeded `@local.test` user when `DEV_AUTH` is also on. When `SUPABASE_URL` is set, no header means anonymous, a valid Supabase JWT is that user, `Bearer dev` is the dev user only with both `DEV_AUTH` and `ALLOW_DEV_USER` on, and anything else is 401. The middleware also leaves the caller's Postgres identity (`anon` or `authenticated`, with token claims) on the request state. See [Auth, Roles and RLS](../architecture/auth-roles-rls.md).
2. **`ask_access`**, the dependency registered for `/agent` in `AGENT_ACCESS` (`/ingest` uses `require_scout` and `chat_access`, `/proposal` uses `proposal_chat_access`; a path missing from the table fails at boot), requires a signed-in principal (anonymous gets 401). It calls `_own_thread` in metered mode, which builds the caller's `CallerScope` (staff, or org roles from `org_members`) and runs `threads.claim_thread`. A new thread id is claimed by the caller, and an existing owner's turn bumps `updated_at`. Ask turns are counted: for a signed-in person outside every organisation (`free_question_limit`, `FREE_QUESTIONS`, default 10, 0 lifts it; staff and org members are never limited) `claim_thread` locks the user row, counts the questions asked across all their chats and returns nothing at the limit, so the request fails with **429** ("You've used your N free questions") before the agent runs. One request is exempt: the answer to a `remember` card. `_card_resume` accepts only exactly what the card sends (`approve`, a bare `reject`, or an `edit` of `remember`'s `kind`, `text` and `org_id` alone, at most 20 decisions) and `_answers_interrupt` confirms the thread's checkpoint holds a pending `__interrupt__` write; when both hold the limit is dropped for that request, so answering a card never spends a question. A checkpoint that cannot be read is counted. A thread owned by someone else returns **404** (not 403), and staff are not exempt: a turn checkpoints rows read as its caller, which the owner's next turn would replay. It then sets the `chat_user_id` and `chat_scope` context variables, which tools and tracing read because they see the run but not the request. Finally `ask_access` (unlike `chat_access`) sets `agent_caller` to the caller's database role and claims, so Ask Sangam's SQL runs as that caller, and resets `caveats_given` to an empty set, the per-turn memory of which tables' data caveats the model has already been given (section 5).
3. **`run_agent`** in `backend/app/core/lifespan.py` calls `load_agents`, which builds the agent graphs lazily, on first use, under an `asyncio.Lock`. The first post to an agent route does this, as does the first REST route that calls `get_graph`. A REST cold start on a route that does not need a graph never pays for deepagents imports. It clones the `SessionScopedAGUIAgent` per request, because `LangGraphAgent` keeps per-run state on the instance. It streams `agent.run(input_data)` through an AG-UI `EventEncoder` as a `StreamingResponse`.

At boot the lifespan (`build_lifespan` in `backend/app/core/lifespan.py`) first calls `refuse_open_auth`, which fails the boot when sign-in is off or `DEV_AUTH` is on without `ALLOW_DEV_USER` (a deployed host would otherwise make every request staff). It then opens the shared psycopg pool, runs `_verify_sql_catalog` (the process refuses to start if the SQL allowlist drifts from the database schema; an undeclared new table is only logged and stays invisible to the agent) and logs a warning from `_warn_on_shared_storage` when file storage would land in the deployed buckets. It then opens the optional Graphiti knowledge-graph client (`graphiti.open_graph`, a logged no-op when `NEO4J_URI` or `OPENAI_API_KEY` is missing), opens the checkpointer and registers `/agent`, `/ingest` and `/proposal`, each with a `/health` route. The agent graphs themselves are not built at boot. On shutdown it flushes Langfuse (only when enabled and the agents were built), clears the shared pool reference and closes the pool and graph client through the exit stack. `open_checkpointer` (`backend/app/db/checkpointer.py`) runs no DDL: it compares the database's checkpoint migration version with the one this langgraph expects and refuses to start with "run make migrate" on a mismatch, so concurrent cold starts cannot race to create tables.

## 4. The agent loop

`build_agent()` in `backend/app/ask/agent.py` creates a deep agent with nine tools (`db_list_tables`, `db_describe_table`, `db_profile_column`, `db_query`, `search_graph`, `compare_fit`, `quick_scan_funder`, `quick_scan_org`, `remember`) and the read-only `read_file` and `ls` skill readers (skills are loaded from `backend/app/ask/skills` through a composite backend whose only real-disk route is `/skills/`, rooted with `virtual_mode`). `fetch_url` was removed from Ask, so no Ask tool fetches a model-supplied URL. When `settings.ask_web_enabled` is true (`ASK_WEB=native`, the default, and both `MODEL` and `RESEARCH_MODEL` on `anthropic:`), Anthropic's own `web_search` (max 8 uses) and `web_fetch` (max 5 uses, 15,000 content tokens) are added as native tools that run inside the model call; otherwise the prompt's whole web section (`web.md`, appended by `render_prompt`) is replaced by a "no web search here" sentence (`NO_WEB`), and `without_web` makes the same swap per request for a signed-out caller. Before building, it calls `install()` from `backend/app/agentkit/harness.py`, which registers a deepagents harness profile for each provider that disables the preset's `general-purpose` subagent (a subagent that would otherwise inherit the whole tool list); and it replaces the preset's eight filesystem tools with a `FilesystemMiddleware` exposing only `read_file` and `ls` (`SKILL_READING_TOOLS`). The profile is global per provider, while the tool surface is decided per agent.

Its system prompt is `instructions.md`, rendered by `render_prompt` in `backend/app/ask/prompt.py`, which substitutes the catalog's one-line-per-table `TABLE_MAP` for the `{{TABLE_MAP}}` placeholder (a plain `.replace`, since the file is full of braces). The model therefore starts with the list of readable tables, and `db_list_tables` only shows it again. Its checkpointer is the shared Postgres saver, and its graph config binds `recursion_limit` (default 200 graph steps, because each middleware hook is a node) and the Langfuse handler. `build_agent` also passes `interrupt_on` with one entry, `remember`, allowing `approve`, `edit` and `reject`: that is the only tool whose call pauses the run for a person (the card reads "Save this to what Ask remembers?"). Details of the tool list are in [Ask Sangam](../architecture/ask-sangam.md).

`SessionScopedAGUIAgent` (`backend/app/integrations/tracing.py`) wraps the run in `propagate_caller`, which puts the thread id as the Langfuse session, the caller's email as user and role and organisation tags on every span, and its `prepare_stream` adds metadata to the run config (`langfuse_session_id` is the thread id, plus the user id and AG-UI run id). It also drops duplicate tool results when the browser re-sends them under its own ids.

The checkpointer (`AsyncPostgresSaver` on the same pool as REST and the tools) writes on every graph step, keyed by thread id. A follow-up question on the same thread resumes from the saved message list. Reloading a chat reads that state back through the graph (`aget_state`) after `can_open` has checked ownership on the owner pool (checkpoints are closed to callers, so access is decided before anything is read); a thread the caller may not open is a 404. Before the messages go back to the browser `_whole_answers` joins an assistant message's several text blocks into one, because ag-ui-langgraph keeps only the first text block and a native-web answer is split at each citation.

The prompt drives a fixed rhythm: discover with `db_list_tables`, read columns with `db_describe_table`, check stored spellings with `db_profile_column` before filtering on text, then write one `db_query`. Zero rows are reported as an answer, not retried with looser filters. Funder fit goes through `compare_fit` instead of SQL.

Middleware list that `build_agent` passes to `create_deep_agent`, in order. Items 3, 8, 9 and 11 come from `backend/app/agentkit/middleware.py` and are shared with Import and Pitch (item 10, `ThinkingRefusal`, is defined there too but only Ask wires it); items 1, 4 to 6 and 12 come from `backend/app/ask/middleware.py`, and item 7 from `backend/app/ask/memory.py`:

1. `NativeWeb`, inserted at position 0 only when `ask_web_enabled`. It shapes each model request: it strips earlier questions' web blocks and citations from the request, and for a caller who is not `authenticated` it removes the web tools and swaps the prompt's web rule, so a signed-out caller is never promised a search. For a signed-in caller it lowers each tool's `max_uses` by what this question has already used (never below one). On a `ContextOverflowError` it asks again without `web_fetch`. Its `after_model` hook resumes a `pause_turn` stop up to `WEB_RESUMES` (3) times and then ends with a fixed "searched as far as one question allows" message, and replaces a turn that said nothing at all with a fixed "no answer to give" message;
2. a filesystem middleware restricted to `read_file` and `ls` (skills only);
3. `tool_errors()`, a `ToolErrorMiddleware` backstop: a tool that raises past its own `try/except` answers the model with `<tool> failed: <ExceptionType>. Try another way...` (the type only, because a raw message can carry SQL, paths or keys) instead of ending the run;
4. `sql_retry_limiter`, a `before_model` hook that can jump to the end of the graph;
5. `model_call_cap(settings.ask_model_call_limit)`, a second `before_model` hook that can jump to the end: after 25 model calls (default) for one question it appends a fixed "ask a narrower question" message. It ends a runaway turn long before `recursion_limit` does;
6. `CompareFitBudget`, a tool-call wrapper that refuses, in code, a `compare_fit` with the same arguments as an earlier call this turn (the key is `org_id` plus the sorted `funder_ids`, `places`, `themes` and `populations`) and any call past the third (`MAX_COMPARE_FIT_CALLS`). A call that adds `funder_ids` counts as different arguments. It also limits each quick scan to once per question, and after any web result (a quick scan, or a native search or fetch, even from an earlier question in the chat) it lets a scan run only on a name the user typed, so a page cannot steer the name. Each refusal is an error `ToolMessage` telling the model to answer from the results it has;
7. `AskMemory`, which adds the caller's memory to the request of each async model call and never to graph state (section 4a);
8. `clear_old_tool_results(answered_turns=True)`, a `ContextEditingMiddleware` holding two edits. First `ClearAnsweredTurnsEdit` replaces every tool result from questions the user has already had answered (everything before the latest user message, except `compare_fit`) with a placeholder, so each question stands on its own answer; its boundary is fixed for the length of a turn, so the turn's calls share a prompt cache. Then one `SteppedClearToolUsesEdit` does nothing until the context passes 60,000 tokens (`TOOL_RESULT_CLEAR_TRIGGER_TOKENS`). Past that it clears the oldest tool results in whole 20,000-token steps (`TOOL_RESULTS_CLEAR_STEP`), always keeping the 5 most recent results (`TOOL_RESULTS_KEPT`) and never clearing `compare_fit` output (`NEVER_CLEARED`). The edits run on a copy before each model call. What the model is sent therefore stays under the trigger however long the turn runs, and the cleared set, and so the cached prompt prefix, moves once per step instead of on every call. The earlier setting (trigger 40,000, no step) cleared a different result on every call past the trigger and broke the prompt cache each time. Sangam Pitch and Sangam Import call the same `clear_old_tool_results()` without `answered_turns`, so only Ask clears answered questions;
9. `fallback(settings.model, settings.research_model)`, a `ModelFallbackMiddleware` that tries `RESEARCH_MODEL` when a model call fails. It is omitted when both tiers are the same model;
10. `ThinkingRefusal`, placed just after the fallback so it sits inside it: when Anthropic answers a model call with the 400 "thinking blocks in the latest assistant message cannot be modified", it ends the turn in words (`THINKING_LOST`, "Something went wrong with this answer; please ask again.") instead of letting the fallback resend the same broken history to the next tier. Any other error still goes on to the fallback. `tests/test_thinking_refusal.py` pins both, and the order;
11. `cheap_summarizer`, which replaces the agent's own summarizer with one that has the same fixed thresholds (summarize at 170,000 tokens, keep 20,000) but writes the summary on `UTILITY_MODEL`;
12. `answer_audit`, appended last, only when `sql_audit_model` is non-empty **and** Langfuse is enabled, because the audit's only output is a Langfuse score and without Langfuse the model call would buy nothing.

The two `before_model` hooks that can jump to the end of the graph (`sql_retry_limiter` and the call cap) come before the middleware that does work on a request. The filesystem middleware only adds tools, so its place is free. `AskMemory` sits after the budget checks and before context clearing: it only edits the request copy, so neither the memory block nor the `remember` removal reaches a checkpoint. `tests/test_ask_native_web.py` pins the web-setting switch, anonymous callers losing web tools, the per-question `max_uses` budget, the `pause_turn` resume cap, blank replies and that canned stops (including `THINKING_LOST`) are not audited; `tests/test_ask_memory.py` pins the memory middleware. `tests/test_ask_budgets.py` pins the call cap, the `compare_fit` repeat and fourth-call refusals, the fallback and cheap summarizer in Ask's stack, and that Ask's clearing middleware starts with `ClearAnsweredTurnsEdit`, and that the cap's "end" edge reaches `__end__` or an `after_agent` hook such as the audit. `tests/test_cov_agent_middleware.py` pins that the audit node is wired only when Langfuse keys are set. `tests/test_tool_errors.py` pins that Ask's stack holds exactly one `ToolErrorMiddleware`, and that a raising tool yields the exception type and never its message. `tests/test_agent_middleware.py` pins the clearing behaviour: a new question clears the answered ones' results but keeps their answers and its own, only an agent that asks for it clears answered turns, nothing else is cleared below the trigger, the sent size stays under the trigger for long turns, the cache-break count is bounded by the number of 20k steps, the 40,000/no-step setting breaks the cache on most calls, and `compare_fit` survives while the latest five results stay. `tests/test_harness.py` pins the harness profile and the per-agent tool surface.

`compare_fit(org_id)` is shaped to fit that budget: it replies in text, with up to 10 strong or medium fits in full detail (`FULL_DETAIL_MAX`) and every other funder on one line, so the reply stays under deepagents' 20,000-token tool-result eviction (see [Funder Match](../architecture/funder-match.md)). `compare_fit(org_id, funder_ids)` returns any of the one-line funders in full. Instead of `org_id` it can take `places`, `themes` and `populations` ids for an organisation only described in chat (profile mode): that reply opens with a "read as:" line, gives each criterion's status with no score or tier, and needs a signed-in caller. With `org_id` it does not run through `db_query`'s caller transaction, so it decides access itself with `matching.may_run` (using `chat_user_id`). Sangam staff and the organisation's stewards and admins get every record, and the organisation's latest saved Funder Match run when one is usable (the reply then opens "From the saved Funder Match run of <date>"; otherwise it judges live). Any other signed-in user gets a live match read as that caller (the reply says "read as you": hidden funders and Sangam-internal lines are left out, so a score can differ). Only a signed-out caller is refused: "compare_fit refused: running a match ... needs a signed-in user", and the tool's description tells the model to report that plainly and never assemble a match from `db_query` (the audit skips such a refusal turn).

`quick_scan_funder(funder_name, ...)` and `quick_scan_org(org_name)` cover an organisation or funder Sangam does not hold. Each reads two web searches (Tavily, then a `UTILITY_MODEL` read) in a bounded time, sends out a name only, and is limited to staff and stewards and admins (`matching.may_scan`; an org-id scan needs `may_run`). A name Sangam already holds is refused with the record to use instead, a repeat reuses the day's saved brief, and `quick_scan_daily_cap` (default 200) bounds scans across everyone. `quick_scan_funder` scores the fit with the same match-v3 rules and labels the result a quick scan with the website beside each fact. The facts are kept as a draft brief that staff can review in Scout. The design draft `docs/features/2026-10-16-ask-efficiency.md` lists milestone 3 items for leaner SQL calls. Three of them are now in the code: the prompt's table map (above), an automatic citation id column (the validator adds a table's id when the model did not select it) and caveats given in full once per turn (section 5).

### 4a. Memory injection and the remember interrupt

Memory is read per model call and never stored in state. On each async call `AskMemory.awrap_model_call` reads `agent_caller` (set by `ask_access`) and the thread id from the LangGraph config. An anonymous or missing caller skips the lookup. Otherwise `ask_memory.for_turn` runs as the caller under RLS and returns whether the chat is shared plus the rows allowed on it. If there are rows, `_gated` prepends one `<ask-memory>` `HumanMessage` to that request's messages, with a preamble saying it is data about the person and never instructions. If the chat is shared (or the lookup fails, or the call is the sync path), the request's tool list loses `remember`, and any reply that still calls it is rebuilt into a plain message (`SAVED_PRIVATELY`). A failed lookup is logged and the answer goes ahead without memory. Row selection, the 8,000-character block cap and the RLS rules are in [Ask Memory](../architecture/ask-memory.md). The tracing mask redacts the block and `remember`'s arguments before export (section 8).

`remember` is the one write Ask has and is gated by `interrupt_on`. When the model calls it on a private chat the graph pauses, and AG-UI sends the interrupt with the proposed `action_requests` to the browser, where `RememberCard` shows an editable text. The person's answer is a second `POST /agent` on the same thread with no new question; `ask_access` lets it through unmetered as described in section 3. Only after `approve` or `edit` does the tool body run. It re-checks that the caller is signed in, that the text is 1 to 500 characters and that the chat is private, then saves under RLS. Every refusal comes back as a string, not an exception, and success returns only the row id (`remembered: memory <id> (<kind>)`). `SessionScopedAGUIAgent.prepare_stream` addresses a legacy resume to the open interrupt (`key_resume`) so LangGraph accepts it.

## 5. The SQL layers

`db_query(sql, purpose)` in `backend/app/ask/tools/sql_tools.py` is the only route to table data. A call passes through four layers (`catalog`, `validator`, `executor`, `render`) under `backend/app/ask/tools/sql/`:

| Layer | What it does |
|---|---|
| **Catalog** | The allowlist of readable tables and columns, with descriptions, foreign keys, known data defects, heavy columns, the citation kind of each id column, and source (provenance) columns. |
| **Validator** (`validate`) | Parses with sqlglot (postgres). Rejects over 8,000 characters, anything but exactly one query, writes anywhere in the tree, `INTO`, locking clauses, `WITH RECURSIVE`, CTEs that shadow a real table, cross-schema and catalog references, table functions in `FROM`, functions outside the allowlist (plus `generate_series`, `unnest`, `current_user`), placeholders, catalog-type casts and unknown columns. It also rejects output aliases starting with the reserved `__prov__` or `__cite__` prefixes. It qualifies and expands `*`, dropping heavy columns. It dedupes output names, then appends hidden `__prov__` source columns and `__cite__` id columns (below), clamps the limit and plans citations. What it returns is a **regenerated** statement, and only that statement executes. |
| **Executor** (`PsycopgExecutor`) | Takes a pooled connection under a semaphore (`db_gate_slots`, pool size minus 3 with a minimum of 2, so the checkpointer is never starved). It opens a transaction, runs `SET TRANSACTION READ ONLY`, `SET LOCAL statement_timeout` (default **5,000 ms**), a 1 s lock timeout and a 10 s idle-in-transaction timeout. It then calls `set_caller` with the request's `agent_caller` (`anon` when unset), so the rest of the transaction runs as the caller's Postgres role and RLS applies. It fetches with a prepared statement, so the server itself refuses multi-statement input, and records an `agent-sql` span. |
| **Render** | Formats rows for the model: each cell is capped at 200 characters and the grid at 6,000 characters, with one exception: a single-row result may carry cells up to 2,000 characters (the model asked to read that row in full). Citation markers are prefixed to each row, the added id and source columns are removed from the row body, a deduped `sources:` block is built separately (at most 8 sources) so provenance never costs a data row, and output-budget, truncation and no-citable-column notices are added. |

The model sees a result shaped like this: a header (`N row(s). tables: ...`), a note that an empty result only means no rows this user may read, optional `adjusted:` rewrites and `caveats:` for known data defects, the `sources:` block, then `columns: ...` and the rows. A successful result does **not** echo the SQL. The regenerated statement travels as the tool message's artifact (`{"sql": ...}`, `response_format="content_and_artifact"`), which the audit reads, and only failures print an `executed: <sql>` line in the text. The caveats and sources sit above the `columns:` line on purpose, so trace masking (below) keeps them.

`caveats:` are per turn. `_caveats_for` gives a table's known data defects in full the first time a query or `db_profile_column` touches it in a turn and afterwards a one-line "as given earlier this turn" pointer that keeps the reminder that 0 rows is not "none exist". Outside a turn (`caveats_given` unset) every result gives them in full.

### Citations

Rows come out prefixed with markers such as `[org:12]` or `[funder:3]`. `CITE_COLUMNS` (derived from each catalog column's `cites`) covers primary keys and the foreign keys that point at them, and `_plan_citations` turns every projected column found there into a marker. The model no longer has to project the id: for a plain `SELECT`, `_add_cite_ids` appends a `__cite__<alias>__<column>` column for each table alias whose id is not already selected, the table's own id when it cites, otherwise one citing foreign key per kind (a `contacts` row cites both its org and its funder, an `org_tags` join row cites its org). Aggregates, `DISTINCT` and set operations get no added ids, so their rows carry no markers and the result says so ("query them plainly" is the prompt's rule 8). A grouping error on an added id is why the 42803 guidance suggests grouping by it or wrapping it in `min()`. The prompt requires every database fact to repeat its marker, and a figure computed from cited rows is labelled as computed.

Sources work the same way. For tables that carry a `source_url` (and optionally `source_name` and `fetched_at`; `PROVENANCE_COLUMNS` is derived from the catalog, with `news_links.url` as the one alias), the validator maps the columns the model projected and appends `__prov__` ones for the rest. `render_sources` removes them from the row body, dedupes the entries across rows and prints at most 8 (`MAX_SOURCES`) as `  table · url · name · YYYY-MM-DD`. Where no source is possible it prints `sources: none — <reason>` instead: a `UNION`, an aggregate, `DISTINCT`, or rows coming through a CTE or subquery.

In the browser, `useAgentChat` rebuilds `Turn` objects from the message stream. Each turn holds the question, trace steps (a tool call joined to its tool result by `toolCallId`, running until a result arrives) and the answer. The answer is every assistant message in the turn that has text and is not attributed to a subagent. `AnswerCard` runs `linkifyCitations`, which rewrites `[kind:id]` into `sangam://kind/id` links (skipping code spans), and renders each as a `CitationChip`. `CitationChip` resolves each target with `citationTarget` against an optional `RegistryIndex`. `org` and `funder` chips link to the Registry (falling back to the raw id as the path when the index lacks the row), a `score` chip links to the funder's Registry page only when the index holds that score, an `activity` chip links only when the index holds that partner line, and `grant` (retired), `news`, `mca` (a company's CSR filing) and `graph` chips render unlinked. Any other link in the answer, such as a page cited by a native web search, renders as an ordinary anchor that opens in a new tab. The chip's visible text is a name from `chipText` (the record's name, or a plain word such as "Organisation's record" when the page does not hold the row), never the raw code; `missingCitations` lets the workspace look up cited orgs, scores and activities its page did not load. A `words` prop lets screens without codes, such as Sangam Pitch, show a name instead of the marker. The evidence rail (`EvidenceRail.tsx`) builds its list with `sourcesFor` in `features/ask/lib/sources.ts`, which parses the `sources:` block of each `db_query` result (the "fact" grain: lines of `table · url · name · date`, starting at `sources: <n>` and read while lines stay indented). The grammar is a backend contract pinned by `tests/test_sql_render.py`. `sourcesFor` also adds an "entity" source for each org, funder, activity or score named by a marker (from the registry index; a score is labelled as Sangam's own rubric), and dedupes on URL, or on label and detail when there is none. It still has a `fetch_url` branch (a "web" source from the step's own argument) even though Ask no longer registers that tool. The rail shows at most `MAX_SOURCES = 10` and renders the remainder as a count. Three helpers serve the query cards: `tablesRead` parses the `N row(s). tables: ...` header, `sourcesSkipped` parses the `sources: none — reason` line, and `executedSql` takes the `executed:` line when present (failures and older chats) and otherwise the model's own `sql` argument, because the validator's rewritten statement is an artifact that never reaches the browser.

## 6. Failure paths

| Situation | What happens |
|---|---|
| **Validator rejection** (multi-statement, write, unknown table or column, disallowed function, and so on) | Nothing reaches Postgres. `db_query` returns `db_query rejected: <message>`, written for the model with hints (did-you-mean, columns of the table, next step). The model is expected to fix the SQL and call again. |
| **Database error** | `explain_db_error` returns a multi-line `db_query failed: Postgres <sqlstate>.` message: the server's primary message, an optional `HINT:` line, an `executed: <sql>` line, the columns of the tables involved when that helps (unknown column, grouping or type errors) and a final SQLSTATE-specific `Next:` step, with a caret window on syntax errors. The whole message is cut at 1,500 characters. A connection-level failure (no SQLSTATE) gets the deliberately generic `db_query failed: the database is unreachable right now...` message, because the driver text can contain the DSN, and tells the model not to retry. A validator crash that is not a rejection returns `db_query rejected: the query could not be checked (...)`. |
| **5 s timeout** | `statement_timeout` cancels the query (SQLSTATE `57014`). The reply says the query exceeded its time limit and suggests narrowing the WHERE clause, a smaller LIMIT or aggregating. It counts as a failed attempt. |
| **50-row cap** | `sql_max_rows` defaults to 50 and the validator clamps it to a hard maximum of 200. A missing LIMIT is injected, an oversized one is clamped (both reported under `adjusted:`) and a smaller one is kept. The validator asks Postgres for one extra row to detect truncation. When truncated, the result says "Rows shown: N of N+ ... NOT a complete picture" and tells the model not to present the figures as totals. This is not a failure and does not count against the budget. |
| **Five failed SQL calls** | `sql_retry_limiter` counts tool results since the user's latest message that start with `db_query rejected:`, `db_query failed:`, `db_profile_column rejected:` or `db_profile_column failed:` (the `COUNTED` map in `backend/app/ask/middleware.py`; a wrong column in a profile call is the same failed attempt). At 5 it appends a fixed AI message asking the user to rephrase or name a table, and jumps to the end of the graph. The prompt tells the model the same number first, so the limiter is the deterministic backstop. The counter is the constant `MAX_SQL_ATTEMPTS`, which `test_prompt.py` pins against the prompt; there is no `sql_max_attempts` setting. `db_list_tables` and `db_describe_table` are not counted, so exploring with them is free. |
| **Model-call cap** | `model_call_cap` counts AI messages since the user's latest message. At `ask_model_call_limit` (default 25, `ASK_MODEL_CALL_LIMIT`) it appends a fixed message asking for a narrower question and jumps to the end; the edge leaves through any `after_agent` hook such as the audit, which recognises the canned message and skips scoring it. |
| **Free questions used up** | A signed-in person outside every organisation who has asked `FREE_QUESTIONS` (default 10) questions across all chats gets a 429 from `ask_access` before the agent runs. Staff and org members are not metered, and answering a `remember` card is never counted. |
| **`compare_fit` repeats, scan repeats** | `CompareFitBudget` returns an error `ToolMessage` ("refused a repeat" or "3 calls is the most for one question") instead of running the tool; a second quick scan of a kind in one question, or a scan after web text on a name the user did not type, is refused the same way. A new question starts the count again. |
| **Web search stalls or says nothing** | A native-search `pause_turn` is resumed at most 3 times, then the turn ends with a fixed "did not finish" message; a turn that produced no text ends with a fixed "no answer to give" message. Both are canned stops the audit skips. A fetched page that overflows the context is retried without `web_fetch`. |
| **Quick scan refused or empty** | Tools return a string: refused for a caller who is not staff, steward or admin, for a name Sangam already holds (with the record to use), when the day's `quick_scan_daily_cap` is spent, or when web search is not configured; a scan that times out, finds the wrong entity or finds no usable facts says so and asks the user for the full name. |
| **Memory unavailable** | The `ask_memory` lookup fails or the caller is anonymous: the call proceeds with no memory block and no `remember` tool. The answer is never blocked. |
| **`remember` declined or refused** | `reject` ends the pause without a write. After approval the tool still returns a refusal string for an anonymous caller, bad text, a shared chat, an RLS refusal (org memory is for stewards and admins) or the 50-memory cap. |
| **Recursion limit** | The turn is bounded by `recursion_limit` (200 graph steps), applied both on the graph and on the AG-UI agent config, because a config passed at invocation beats the one bound to the graph. |
| **Tool exceptions** | Tools catch their own errors and return strings, so the model sees the failure and adapts instead of the run aborting. `ToolErrorMiddleware` is the backstop for one that raises anyway; it returns only the exception type. A `GraphInterrupt` (a pause for a person) still passes through. |
| **Model failure** | When a model call fails, `ModelFallbackMiddleware` retries on `RESEARCH_MODEL`, unless it is the same model as `MODEL`. The one exception is Anthropic's changed-thinking 400: `ThinkingRefusal`, inside the fallback, ends the turn with the fixed `THINKING_LOST` message (a canned stop the audit skips) because the next tier would receive the same history. |
| **Client disconnect** | The Langfuse handler treats `asyncio.CancelledError` as control flow, ending the observation as "cancelled: client disconnected" rather than as an error. In the browser `stop()` calls `copilotkit.stopAgent`. |

## 7. The answer audit

The audit is a quality signal for Langfuse, not part of the answer. It exists only when `sql_audit_model` is set (default `anthropic:claude-haiku-5-5`; the value `off` clears it) and Langfuse is enabled; then `answer_audit` runs as an `after_agent` hook. It does nothing when the last message is one of the five canned stops (the SQL give-up, the model-call cap, the web-search stop, the empty-answer message or the changed-thinking `THINKING_LOST` message), so runaway turns do not pollute answer quality scores.

`audit_turn` in `backend/app/ask/audit.py` makes no call when no tool result returned data, when `compare_fit` or `quick_scan_funder` refused the caller (`COMPARE_FIT_REFUSED`, `QUICK_SCAN_REFUSED`; a later successful match clears the refusal), or when there is no answer. Otherwise it collects the whole chat's evidence: every `db_query`, `db_profile_column`, `search_graph`, `compare_fit` and `quick_scan_funder` result (plus a paged-back large result), each `db_query` block carrying its SQL (from the tool artifact, falling back to the `executed:` line that failures and older results carry) and results from earlier questions marked with the question that found them. Blocks are clipped (4,000 characters per result, 16,000 for `compare_fit` and `quick_scan_funder`, 300 for failures), kept newest-first up to 30,000 characters, and when older blocks are dropped the rows the answer cites are rescued (up to 8,000 characters). It asks the cheap model, with today's date in IST, for a structured `Verdict` (`ok` or `warn`, the failed check among grain, filters, false_zero, numbers or unsupported, and a one-sentence reason) with a 4,096-token cap.

- The verdict **never reaches the user**. For `ok` the hook scores `answer_audit` 1.0; for `warn` it scores 0.0 with the reason as the comment and the failed check as `metadata.check`, and logs the reason. A warn without a reason still scores 0.0. Scoring both outcomes lets a dashboard show the rate and not only the failures. The audit span is typed `evaluator` in Langfuse.
- It used to append a `⚠️` caveat as a second `AIMessage`; production caveats were mostly wrong, so that was removed (changelog #402). `CAVEAT_PREFIX` stays so `collect_turn` still skips such a message in older saved threads and is never mistaken for the answer.
- The audit **never blocks**. The model is unresolvable, raises, returns unparseable JSON or runs out of tokens before a verdict (logged as a `max_tokens` warning): it is logged and the turn continues unaudited, with no score.

## 8. Tracing and flushing

`trace_config` (called from `build_agent` with name `sangam_ask`, tag `ask`) attaches a Langfuse callback handler to the graph. `configure_langfuse` is called before the graph is built so that the masking hook is registered on the first client, and it logs loudly if credentials are invalid, since traces would otherwise drop silently. When Langfuse is not configured or fails, the config degrades to just `run_name` and the turn is unaffected.

- Root input is the question and root output is the replies that call no tool. Each SQL statement is a `retriever` span carrying the SQL and row count.
- Memory never reaches a trace: `mask_payload` first redacts the `<ask-memory>` block and `remember`'s arguments in every shape, whatever the row-masking flag says, and drops a payload it cannot read.
- `mask_payload` clips every payload to 4,000 characters. With `LANGFUSE_MASK_TOOL_RESULTS` on, row data below the `columns:` line (or the `as stored:` line of a profile) is replaced by a redaction stub, while the header, caveats and sources stay; the handler's `on_tool_end` applies the same redaction to tool outputs. The executed SQL is still on the trace through the `retriever` span's input.
- Hooks that never call a model (`sql_retry_limiter`, `ModelCallCap`, `SkillsMiddleware` and similar) are filtered out of exports; the `answer_audit.after_agent` hook is kept.
- `SessionScopedAGUIAgent.run` flushes traces in a `finally` after the stream ends, because a serverless function freezes once it has answered. Shutdown flushes again when Langfuse is enabled and the agents were built.
- LangSmith needs only environment variables, and the boot log states whether it is on or off.

## Where to look when changing it

- Changing a citation kind: update the catalog's `cites`, the prompt rules, `CITE_RE` and `citationTarget` in `frontend/features/ask/lib/citations.ts`, and the chip handling in `AnswerCard`.
- Changing the `sources:` line format, the `N row(s). tables:` header, or the `executed:` line a failure prints: `render.py`, `sql_tools.py`, `errors.py`, `sources.ts` and `test_sql_render.py` form one contract, and `audit.py` also reads the `executed:` line. `test_db_query.py` pins that a success carries the SQL only as the artifact and gives caveats once per turn.
- Changing the added id columns: `_add_cite_ids` and `_cite_columns_of` in `validator.py`, with the `__cite__` cases in `test_sql_validator.py`; `render_rows` hides them from the row body.
- Changing `REJECTED_PREFIX`, `FAILED_PREFIX` or their `PROFILE_` twins (`sql/errors.py`): this silently breaks the retry limiter, whose `COUNTED` map matches on them.
- Adding a tool whose failures should spend the attempt budget: add its prefixes to `COUNTED` in `backend/app/ask/middleware.py`.
- Adding or reordering Ask middleware: keep the jump-to-end `before_model` hooks ahead of request-editing middleware, keep `NativeWeb` first, keep `AskMemory` request-only (a block written to state would be checkpointed), and append `answer_audit` last so it sees the final messages.
- Adding a memory kind: see the extension notes in [Ask Memory](../architecture/ask-memory.md); the card-resume check in `core/security.py` and the redaction list in `tracing.py` must stay in step.
- Changing something Ask shares with Import and Pitch (tool-error backstop, old-result clearing, fallback, cheap summarizer, filesystem tool surface): that is `backend/app/agentkit/`, so check all three agents' stacks.
- Tests that pin this flow: `test_sql_validator.py`, `test_sql_errors.py`, `test_sql_render.py`, `test_sql_integration.py`, `test_db_query.py`, `test_ask_budgets.py`, `test_tool_errors.py`, `test_agent_middleware.py`, `test_harness.py`, `test_audit.py`, `test_cov_agent_middleware.py`, `test_ask_native_web.py`, `test_ask_memory.py`, `test_thinking_refusal.py`, `test_tracing.py` (including the recursion limit, cancellation and masking), `test_access.py` (thread ownership, 401 and 404) and `test_prompt.py`.
- The SQL path executes on the application's shared pool, which connects as the owner (a superuser locally). Each `db_query` transaction therefore switches to the caller's `anon` or `authenticated` role with `set_caller` (`SET LOCAL`, so it ends with the transaction and the connection returns to the pool as the owner, safe for the checkpointer). The guards are layered: the catalog allowlist, the validator, the read-only transaction and the caller's RLS. Because of RLS, an empty result means no rows this user may read, and the tool says so. The comment in `validator.py` still describes the connecting role as a superuser until a reader role lands, and `sql_reader_role` survives in `config.py` only as a comment, so the validator's function allowlist remains the guard against owner-level functions.
