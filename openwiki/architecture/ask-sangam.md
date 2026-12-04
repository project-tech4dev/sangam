---
type: architecture
title: Ask Sangam
description: How the Ask agent is built in backend/app/ask/ on the shared backend/app/agentkit/. It has a fixed list of six tools plus read-only skill readers, four on-demand skills, an ordered middleware stack (error backstop, retry limiter, model-call cap, compare_fit budget, answered-turn and stepped tool-result clearing, fallback, cheap summarizer, Langfuse-only audit) and a four-layer SQL path (catalog, validator, executor, render) that runs as the signed-in caller under RLS. It also covers the SQL catalog's 39 allowlisted and 30 excluded tables, the Langfuse-scored answer audit and its review script, the free-question limit for people outside every organisation, prompt rules and citation markers.
tags: [ask, agent, deepagents, text-to-sql, sql-catalog, middleware, skills, citations, security, agentkit, answer-audit, free-questions]
sources:
  - id: openwiki-source-510f72ba91d3915e3fb10b24
    resource: repo://backend/app/agentkit/harness.py
  - id: openwiki-source-fe3601d35ecee292c4d2b24d
    resource: repo://backend/app/agentkit/middleware.py
  - id: openwiki-source-fa9073e39260b6bacfbd7051
    resource: repo://backend/app/api/routes/me.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-5c6af7e1ccac691a5b1e61f9
    resource: repo://backend/app/ask/audit.py
  - id: openwiki-source-370cd3ccfbb7741962accf45
    resource: repo://backend/app/ask/instructions.md
  - id: openwiki-source-f675a01c36b7a806924914b8
    resource: repo://backend/app/ask/middleware.py
  - id: openwiki-source-cbf2d06ce414c4b575976bab
    resource: repo://backend/app/ask/prompt.py
  - id: openwiki-source-4c1427c2f37a53fce3022d75
    resource: repo://backend/app/ask/skills/funder-matching/SKILL.md
  - id: openwiki-source-3c41464a828ebf2253a3f8f0
    resource: repo://backend/app/ask/skills/funder-shortlist-brief/SKILL.md
  - id: openwiki-source-e6d2faea886f355881a71d71
    resource: repo://backend/app/ask/skills/news-brief/SKILL.md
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
  - id: openwiki-source-10e08c1deca7d7728d8240c4
    resource: repo://backend/app/db/pool.py
  - id: openwiki-source-62958d5b14b0717233a7ec0b
    resource: repo://backend/app/ingest/agent.py
  - id: openwiki-source-7d480e75db10aae51a0f227b
    resource: repo://backend/app/ingest/middleware.py
  - id: openwiki-source-51e6adf4243b3601b40e5803
    resource: repo://backend/app/ingest/tools/research_tools.py
  - id: openwiki-source-0c2810df96342c5efec98a57
    resource: repo://backend/app/proposals/agent.py
  - id: openwiki-source-72e1eb609e10b8cb867999de
    resource: repo://backend/app/repositories/threads.py
  - id: openwiki-source-f6a714acb13b13de2a75257a
    resource: repo://backend/tests/test_access.py
  - id: openwiki-source-f298183777e9f6b64bb1b60f
    resource: repo://backend/tests/test_agent_middleware.py
  - id: openwiki-source-bc3c2ebc658cef90ceb7a159
    resource: repo://backend/tests/test_agent_rls.py
  - id: openwiki-source-311a51435d74a84e6fc0f63c
    resource: repo://backend/tests/test_architecture.py
  - id: openwiki-source-32973df7d69d78ccef1499ff
    resource: repo://backend/tests/test_ask_budgets.py
  - id: openwiki-source-44b1ad57efae8534fc2bb821
    resource: repo://backend/tests/test_audit_review.py
  - id: openwiki-source-40274805d4a1f0905120868d
    resource: repo://backend/tests/test_audit.py
  - id: openwiki-source-d642d26fca955a56c4af2c1a
    resource: repo://backend/tests/test_compare_fit.py
  - id: openwiki-source-d6652e71483f1d653d0f720d
    resource: repo://backend/tests/test_cov_agent_middleware.py
  - id: openwiki-source-62d4dd57642429b3aa7980e3
    resource: repo://backend/tests/test_harness.py
  - id: openwiki-source-fe6e4c3f43ca6fccc586454c
    resource: repo://backend/tests/test_prompt.py
  - id: openwiki-source-b9b33576e920a6ec443c1309
    resource: repo://backend/tests/test_sql_catalog.py
  - id: openwiki-source-15fedc74dfcdfee2ad718523
    resource: repo://backend/tests/test_tool_errors.py
  - id: openwiki-source-a2371d6362e5db4bc834ad03
    resource: repo://CLAUDE.md
  - id: openwiki-source-e8e61d605125cac4d909755e
    resource: repo://docs/ARCHITECTURE.md
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-eb2f453b45d8b28bd0b0cc3d
    resource: repo://docs/features/2026-11-20-ask-answer-audit.md
  - id: openwiki-source-24408c4513e55a7d3b655c58
    resource: repo://frontend/features/ask/AskWorkspace.tsx
  - id: openwiki-source-0950e76d611a7feed075f231
    resource: repo://frontend/features/ask/components/ChatPane.tsx
  - id: openwiki-source-a8cb8c6501d1ca2503e5bdb0
    resource: repo://frontend/features/ask/components/FreeQuestions.tsx
  - id: openwiki-source-2ace3232a14f5163db46085f
    resource: repo://frontend/features/ask/lib/toolLabels.ts
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-b050de8eb647422587ca7bdd
    resource: repo://scripts/audit_review.py
generated: { by: "openwiki/0.7.2", at: "2026-12-04T09:10:24.969Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-04T09:10:24.969Z
---

# Ask Sangam

Ask Sangam answers staff and cohort questions about organisations, funders and fit by writing its own SQL against a curated catalog of tables. Every fact in an answer must carry a citation marker. The agent is a single LangGraph deep agent assembled in `backend/app/ask/agent.py`. It has no subagents, no `task` tool and no write capability. For the request-level flow (streaming, threads, checkpoints) see [Ask turn](../workflows/ask-turn.md). For the funder-fit tool see [Funder Match](funder-match.md). What has shipped and what is still unmerged is tracked in [docs/CHANGELOG.md](../../docs/CHANGELOG.md) (its "Ask Sangam" section), not repeated here.

Ask is one of three agents the backend serves. `AGENT_NAMES` in `app/core/lifespan.py` registers `/agent` (Ask, `sangam_agent`), `/ingest` (Import / Scout, `sangam_ingest`) and `/proposal` (Sangam Pitch, the proposal copilot, `sangam_proposal`). The third agent, `/proposal`, is covered in [Proposal copilot](proposal-copilot.md). It reuses `install()` and `filesystem()` from the shared `app/agentkit/harness.py`, and the same `tool_errors`, `clear_old_tool_results`, `fallback` and `cheap_summarizer` helpers from `app/agentkit/middleware.py`, but has its own tools. The frontend's `toolLabels.ts` carries labels for its tools too (see "Adding an Ask tool").

## Code layout and boundaries

The old `backend/app/agent/` package no longer exists. Its code now lives in two places:

| Package | Holds |
|---|---|
| `app/ask/` | Ask only: `agent.py` (the builder), `middleware.py` (retry limiter, model-call cap, `CompareFitBudget`, audit hook), `audit.py`, `prompt.py` and `instructions.md`, `skills/`, `tools/` (`sql_tools.py`, `graph_tools.py`, `matching_tools.py`, and the SQL engine under `tools/sql/`) |
| `app/agentkit/` | What every deep agent shares: `harness.py`, `middleware.py` (`tool_errors`, `clear_old_tool_results`, `fallback`, `cheap_summarizer`, `AgUiState`) and `models.py` (`resolve_model`) |

`tests/test_architecture.py` enforces the boundaries. Only an agent's builder (`app/ask/agent.py`, `app/ingest/agent.py`, `app/proposals/agent.py`, `app/ingest/news/verify.py`) may import from `tools/`; Ask's SQL engine under `app/ask/tools/sql/` is exempt as "not a tool". One agent may import another only through a short list of shared pieces. For Ask that list is `app.ask.tools.sql.catalog`, which Import also reads. `catalog.py` is one of two files allowed to exceed the 800-line cap, since it is one entry per table.

## Responsibilities and shape

| Concern | Owner |
|---|---|
| Wiring: model, tools, backend, skills, middleware, prompt, tracing | `build_agent()` in `app/ask/agent.py` |
| Taking back what the deepagents preset adds | `app/agentkit/harness.py` |
| Retry budget, model-call cap, `compare_fit` budget, post-answer audit | `app/ask/middleware.py`, `app/ask/audit.py` |
| Free-question metering and the caller's database identity | `ask_access` in `app/core/security.py`, `claim_thread` in `app/repositories/threads.py` |
| Error backstop, context trimming, model fallback, summarizer | `app/agentkit/middleware.py` (shared with Import and the proposal copilot) |
| Schema discovery and SELECT execution | `app/ask/tools/sql_tools.py` plus `app/ask/tools/sql/` |
| System prompt | `app/ask/instructions.md`, loaded by `app/ask/prompt.py` |
| Procedures loaded on demand | `app/ask/skills/<name>/SKILL.md` |

`build_agent()` calls `install_harness()` first, because deepagents reads the harness profile while the graph is built. It then builds the middleware list, calls `create_deep_agent(...)` and wraps the result with `trace_config(name="sangam_ask")` and `recursion_limit` (default 200 graph steps). The limit counts graph steps rather than tool calls, because every middleware hook is its own node. `lifespan._build_agents` builds Ask lazily with the other agents on the first chat request, not at boot.

## The fixed tool list

`TOOLS` in `app/ask/agent.py` is the whole tool surface (six entries), and `tests/test_harness.py` pins it:

| Tool | Purpose |
|---|---|
| `db_list_tables`, `db_describe_table`, `db_profile_column`, `db_query` | Discover the catalog, then run one model-written SELECT (`tools/sql_tools.py`). `db_list_tables` prints the catalog's `TABLE_MAP`, which the system prompt already carries, so it only repeats it. `db_query` returns a content string plus an artifact holding the SQL that ran. |
| `search_graph` | Graphiti relationship search with `[graph:<uuid8>]` markers and validity dates. It returns a "not available, answer from the database tools" string when the graph is not configured. |
| `compare_fit` | Funder Match in one call: fixed queries, rules in code, the match-v3 rubric (`RUBRIC_VERSION`), replied as line-per-fact text (see "compare_fit's reply" below). It reads through the shared pool directly (the owner pool, not the caller-scoped SQL path), so it refuses callers who may not run a match for the organisation itself, using `chat_user_id` and `matching.may_run`. |
| `read_file`, `ls` | Skill reading only, supplied by `filesystem(backend, keep=SKILL_READING_TOOLS)` from `agentkit/harness.py`. |

The agent used to have hand-written lookup tools (`search_orgs`, `get_funder`, and others). They were removed, and `db_query` is now the only route to the database. `compare_fit` is the one deliberate exception, because matching is a fixed checklist and its queries are fixed too.

**Ask has no web tool.** `fetch_url` was removed in the Ask efficiency M4 work (#247), so Ask fetches no model-supplied URL and a page it read cannot steer query results out to a URL. `app/ask/tools/web.py` is gone; the Tavily `make_web_search` now lives in `app/ingest/tools/research_tools.py` and serves Sangam Import. The frontend still labels `fetch_url` so old chats render.

**Tools never raise.** Each tool body is wrapped in `try/except` and returns an error string (`"db_list_tables failed: ..."`, `"db_profile_column failed: ..."`, `"compare_fit failed: ..."`). A raised tool exception would abort the whole run, whereas a string lets the model see the failure and adapt. The failure and rejection prefixes in `sql/errors.py` (`db_query rejected:`, `db_query failed:`, `db_profile_column rejected:`, `db_profile_column failed:`) are a wire format. The retry limiter matches on them. Every database row a tool returns carries a citation marker. As a backstop for a tool that forgets, `tool_errors()` (a `ToolErrorMiddleware` from `agentkit/middleware.py`, on every agent and subagent) turns a raised exception into `"<tool> failed: <ExceptionType>. Try another way..."`, giving the exception type and never its message, which can carry SQL, paths or keys (`tests/test_tool_errors.py`).

### compare_fit's reply

`compare_fit` returns **text, one fact per line**, not JSON. An earlier version returned every scored funder at full detail as a single JSON line. For an organisation with 26 scored funders that reply passed deepagents' 20k-token eviction threshold, was moved to a file the model could not page, and led the model to call the tool again (the trace behind this is in `docs/features/2026-10-16-ask-efficiency.md`). `render()` in `matching_tools.py` now shapes the reply by mode (`compare_fit` itself is an async tool and returns `compare_fit failed: ...` on any error):

- **`compare_fit(org_id)` (shortlist).** A header names the rubric version and funders checked, then `scored N: <per-tier counts> · not scored N`, then an `unknown across the N scored:` line counting which criteria were unknown. The top strong and medium fits, up to `FULL_DETAIL_MAX = 10`, come in full (card lines, the six scored criteria with points, status, note and cites, a `checks (no points):` line for 12A, 80G, audits, FCRA and CSR-1, which never move the score, then `not judged:` and `to raise the score:` lines, with no `summary:`). Under match-v3 a strong score needs at least 65 of 100 points judged, otherwise the funder comes back as medium. Every other scored funder is one line: its score, tier and first `!` gap line. The funders not scored come last, split into "nothing in common recorded" and "the funder has nothing recorded (unknown, not a poor fit)".
- **`compare_fit(org_id, funder_ids)`.** Exactly those funders, each in full with a `summary:` line, in score order. A named funder with nothing shared stays in the list with a null score and counts as "not scored" in the header.

`tests/test_compare_fit.py` pins the shape: a worst case with 37 funders stays under 60,000 characters (a 15k-token budget under the 20k eviction limit) and spans more than 50 lines so it pages cleanly if evicted; only ten funders get full detail; named funders carry every criterion and `summary:`; "unknown" is never folded into "weak".

### Taking back the preset (`agentkit/harness.py`)

`create_deep_agent` brings two things Ask does not want:

- **Eight filesystem tools** (`ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob`, `grep`, `execute`). `filesystem()` returns a `FilesystemMiddleware` restricted to `keep`. It is passed in `middleware=`, so it replaces the stack's own by name. An excluded tool is never registered, not merely hidden. Ask keeps `read_file` and `ls`. `read_file` is the floor, since `FilesystemMiddleware` refuses to be built without it.
- **A `general-purpose` subagent** that would inherit the main tool list. `install()` registers a `HarnessProfile` that disables it for every provider in `PROVIDERS` (`anthropic`, `openai`, `google`, `google_genai`). It is global per provider and idempotent. A profile therefore cannot decide the tool surface, which is why the tool limit is per-agent middleware.

`test_ask_sangam_has_no_subagents` asserts there is no `task` tool. `test_ask_sangam_holds_its_six_tools_and_the_skill_readers` asserts the exact tool set (the six above plus `read_file` and `ls`). `test_neither_agent_can_write_a_file_or_run_a_command` asserts that no writing tool, `glob` or `grep` exists on Ask or Import.

## Skills

Four skills live in `app/ask/skills/`: `funder-matching`, `funder-comparison`, `funder-shortlist-brief` and `news-brief`. Their descriptions are advertised to the model on every request, and each begins with "Use when ...". The body is loaded only when the model chooses it, by calling `read_file` on the SKILL.md. There is no dedicated skill-loading tool, and `ls` is how the model recovers from a stale path.

- The backend is a `CompositeBackend`. Everything is virtual `StateBackend`, except `/skills/`, which routes to a `FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True)`. `virtual_mode` roots the route so `/skills/../../etc/passwd` cannot read the host. Ask has no write tool, so the real-disk route is read-only in practice.
- `instructions.md` rule 13 maps intents to skills. Funders for an org use `funder-matching`, named funders use `funder-comparison`, a write-up uses `funder-shortlist-brief`, and an org's or funder's news uses `news-brief`.
- `news-brief` is `db_query` only. It reads `news_story_entities` joined to `news_stories` (public visibility, `is_news`, the last 30 days by default), writes three to five lines each ending in `[news:N]`, and for a negative, `fcra` or `governance` story gives the main link (`news_links.url` where `id = main_link_id`) as it is beside the line. It does not fetch that page, because Ask has no `fetch_url`, so it never says what the article cites. Zero stories is reported as "Nothing on <name> in Sangam's news since <date>", never "no news".
- The skills are written against `compare_fit`'s text reply. `funder-matching` documents the shortlist layout (header counts, the `unknown across` line, numbered full entries, `- ` one-liners, the two not-scored lists) and tells the model to call `compare_fit` again only as `compare_fit(org_id, [id])` for one one-line funder. `funder-shortlist-brief` writes strong and medium fits in the reply's order and weak ones as one line each, past the first ten as one line too. `funder-comparison` calls `compare_fit(org_id, funder_ids)` once for the named funders and lays them out one by one or as a table. All three tell the model to relay `compare_fit failed` and `compare_fit refused` and never judge fit from `db_query`.
- Skills hold procedure only. The judging itself is `compare_fit`'s, in code (`app/matching/rules.py`), so none of the skills carries a matching rule. Constraints that must hold on every run stay in the prompt. See `docs/SKILLS.md` for the design rationale. That doc's header corrects its older body, which still lists three Ask skills.

## Middleware order

`build_agent()` passes, in order:

1. `filesystem_tools(backend, keep=SKILL_READING_TOOLS)` (`read_file`, `ls`). It only adds tools, so its position does not matter.
2. `tool_errors()`, the `ToolErrorMiddleware` backstop described under "Tools never raise".
3. `sql_retry_limiter`, a `before_model` hook with `can_jump_to=["end"]` (`app/ask/middleware.py`). `count_failed_sql_attempts` counts `ToolMessage`s since the latest `HumanMessage` whose content starts with a failure or rejection prefix: `db_query failed:` / `db_query rejected:` for `db_query`, and `db_profile_column failed:` / `db_profile_column rejected:` for `db_profile_column`, because a wrong column there is the same wasted attempt. At `MAX_SQL_ATTEMPTS = 5` it appends a fixed "couldn't get a working result, rephrase or tell me the table" `AIMessage` and jumps to the end.
4. `model_call_cap(settings.ask_model_call_limit)`, another `before_model` hook that can jump to the end. It counts `AIMessage`s since the latest human message and, at the limit (`ASK_MODEL_CALL_LIMIT`, default 25), appends a fixed "spent the steps I allow myself, ask a narrower question" message and ends the turn. A runaway question therefore stops here, well before `recursion_limit` (200 graph steps). The jump to the end leaves through the `after_agent` hooks (the audit, when enabled) or straight to the graph end, which `tests/test_ask_budgets.py` checks.
5. `CompareFitBudget`, a `wrap_tool_call` middleware that enforces rule 14 in code. Counting this turn's `compare_fit` calls from the message history, it refuses a repeat with the same `org_id` and the same set of `funder_ids` ("refused a repeat ... answer from that result") and any call past `MAX_COMPARE_FIT_CALLS = 3` per question, returning an error `ToolMessage` instead of running the tool. A shortlist call followed by `compare_fit(org_id, [ids])` for named funders is a different call and runs; a new human message starts the count again.
6. `clear_old_tool_results(answered_turns=True)`, a `ContextEditingMiddleware` (`agentkit/middleware.py`) holding two edits in order. First `ClearAnsweredTurnsEdit`, which only Ask asks for: every tool result from a question already answered is replaced by `ANSWERED_PLACEHOLDER` (its answer, with the rows it cited, stays in the transcript), except `compare_fit`. The boundary is the latest human message, so it is fixed for the whole turn and the turn's model calls share one cache prefix. The edit works on a copy of the messages, so checkpointed state keeps every row. Then a `SteppedClearToolUsesEdit`. Past `TOOL_RESULT_CLEAR_TRIGGER_TOKENS = 60_000` it clears old tool output but keeps the latest `TOOL_RESULTS_KEPT = 5` results, so follow-up questions can still refer back. It reclaims whole steps of `TOOL_RESULTS_CLEAR_STEP = 20_000` tokens (`ceil(over / step) * step`), so what is sent stays under the trigger and the cleared set, and with it the prompt-cache prefix, moves once per step rather than on every call. `compare_fit` is in `NEVER_CLEARED`: its reply is bounded and the write-up reads it, and clearing it made the model call it again. The earlier setting (trigger 40,000, no stepping) cleared a different oldest result on every call and broke the cache each time. Ask, Import and the proposal copilot all call this function, so the stepped edit is shared; only Ask passes `answered_turns=True`.
7. `*fallback(settings.model, settings.research_model)`, which yields one `ModelFallbackMiddleware` on `RESEARCH_MODEL` when a model call fails, or nothing when the two tiers are the same model.
8. `cheap_summarizer(resolve_model(settings.utility_model), backend)`, which replaces deepagents' own summarizer by name: the same fixed token thresholds for every model (trigger 170,000 tokens, keep 20,000), but the summary is written by the `UTILITY_MODEL` tier, and its prompt gains a `SOURCES` section so a fact still names its page after summarising. Both helpers live in `agentkit/middleware.py` and are shared with Import and the proposal copilot.
9. `answer_audit(settings.sql_audit_model)`, appended last and only when that setting is non-empty **and** Langfuse is configured (`settings.langfuse_enabled`), because the verdict is only a Langfuse score and would otherwise cost a model call for nothing.

`StaffLastLock` and `SaveQuestions` are not part of Ask or of `agentkit/`. Both are defined in `app/ingest/middleware.py` and wired only by Sangam Import's builder (`staff_last_lock()` on the entity-researcher and `save_questions()` on the catalog-writer in `ingest/agent.py`). See [Sangam Import / Scout](sangam-import-scout.md).

`tests/test_agent_middleware.py` pins the clearing: the cleared set changes at most once per 20k step as a turn grows, what is sent never exceeds the trigger however long the turn, nothing is cleared below the trigger, `compare_fit` output survives while the latest five results stay, the old 40,000/no-step setting is shown to break the cache on most calls, a new question clears the answered questions' results but not their answers, the answered-turn boundary is stable within a turn, and only an agent that asks for `answered_turns` gets that edit.

`tests/test_ask_budgets.py` pins the `compare_fit` budget (first call runs, same arguments refused, a different funder set allowed, a fourth call refused, a new question starts again), the model-call cap, and that the built stack contains the fallback (on `RESEARCH_MODEL`, absent when both tiers match), the summarizer (on `UTILITY_MODEL`) and `CompareFitBudget`. `tests/test_agent_middleware.py` also pins that failed `db_profile_column` calls count toward the five attempts like `db_query`'s do.

The prompt says "After 5 failed attempts" and the middleware enforces 5. `test_retry_budget_in_the_prompt_matches_the_middleware` pins the two together.

### Answer audit

`audit.py` is the judge and `answer_audit` in `app/ask/middleware.py` is the `after_agent` hook around it. It runs once on the finished answer, not after every model call. The default `sql_audit_model` is `anthropic:claude-haiku-5-5`, and the value `off` (any case) disables it (`Settings` turns it into an empty string). The hook is only wired when Langfuse keys are set, so a local run without Langfuse has no `answer_audit.after_agent` node at all. `docs/SQL_AGENT.md` section 5d still says "off by default". The code and `config.py` default say otherwise. `test_the_defaults_are_strong_mid_cheap` asserts the Haiku default, `test_off_disables_the_sql_audit` the switch, and `test_the_audit_runs_only_where_its_score_can_land` the Langfuse condition.

**The verdict is never shown to the person asking.** Since #402 the audit does not append a caveat to the chat. It scores the turn in Langfuse and logs a warning, and that is all. It cannot block or edit the answer. The reason is in the code comment: most production caveats turned out to be wrong, so a flag goes back into the answer only once the audit is shown to be right.

- **What it reads.** `collect_turn` walks the whole chat, not only this turn. It keeps this turn's question and its final answer (skipping any message starting with the legacy `CAVEAT_PREFIX` "⚠️", which older threads still hold), and builds an evidence block for every earlier or current result of `db_query`, `db_profile_column`, `search_graph` and `compare_fit`, plus a `read_file` that pages a `/large_tool_results/` file back. A result from an earlier question is headed `(earlier question: ...)`, because an answer may legitimately reuse a fact an earlier question found (#451). A `db_query` block carries the SQL that ran, read by `executed_sql` from the message's artifact (`{"sql": ...}`) and falling back to an `executed:` line in the text. A failure, rejection, refusal or empty graph reply is shown as `(no data)`, so an answer that says "could not be retrieved" is not called unsupported.
- **When it runs.** `audit_turn` returns `None` and spends no model call when no data came back this turn (`has_data`), when `compare_fit` refused the caller (the answer is about access, not data), or when there is no answer. Earlier turns' rows alone do not make a follow-up like "thanks" auditable. A `compare_fit` repeat refused by `CompareFitBudget` is not a caller refusal, so that turn is still audited. `answer_audit` also skips the canned give-up and model-cap messages, so runaway turns never mix into answer-quality scores. So the audit is no longer limited to turns that ran SQL: a `compare_fit`-only or graph-only answer is audited too, and the prompt says checks 1-3 are about SQL and are skipped when no `db_query` ran.
- **What it checks.** Four things: grain, filters, false zero and numbers, plus `unsupported` for a fact no result supports. The judge is called with `with_structured_output(Verdict, method="json_schema")` and returns `verdict` (`ok` or `warn`), `check` and a one-sentence `reason`. `MAX_TOKENS = 4096`, because 1,024 ran out while thinking and no verdict came (#452); a `max_tokens` stop is logged. `compare_fit`'s scores, tiers and statuses are labelled as computed in code, so the judge treats them as evidence rather than claims to re-judge. The prompt carries today's date (in IST) so a recent fetch date is not called "in the future".
- **Bounded evidence.** Each result is cut (4,000 characters, 16,000 for `compare_fit`), and `_newest` keeps whole blocks newest first up to 30,000 characters. From blocks the cap dropped it rescues only the rows the answer cites (up to 8,000 characters more), and says how many earlier results were not shown.
- **Scoring.** Both `ok` (1.0) and `warn` (0.0) go to Langfuse as `answer_audit` through `score_answer`, with the reason as the comment and `{"check": ...}` as metadata so flags can be split by kind. Scoring both lets a dashboard show the rate and not just the failures.
- **Fails open.** Any exception, unresolvable model, unparseable reply or disabled model returns `None` and the turn continues unaudited.

### Checking the audit against a person (`scripts/audit_review.py`)

`scripts/audit_review.py` measures whether the audit agrees with human labels. It is run as `make audit-review CMD=setup` or `make audit-review CMD=rerun SINCE=YYYY-MM-DD`, only with `ENV=local`, inside the backend container where the Langfuse keys and the local checkpoints are. `setup` creates, once, the boolean score config `answer_correct` and the annotation queue "Ask answer review" in Langfuse. `rerun` lists the `sangam_ask` traces since the given date, rebuilds each past turn from the checkpointed chat (`turns`), pairs each trace with the next unused turn asking the same question (`match`), runs the current `audit_turn` on that prefix, writes the result as the separate score `answer_audit_v2` (so the live `answer_audit` history is untouched) and queues the trace for a person to label. Score Analytics can then compare `answer_correct` with `answer_audit` and `answer_audit_v2`. `tests/test_audit_review.py` covers the turn rebuild and trace matching without Langfuse or a database. The design record is `docs/features/2026-11-20-ask-answer-audit.md`.

### Free-question limit

Ask is metered for people who sign in but belong to no organisation, so the cost of the strong model (up to `ASK_MODEL_CALL_LIMIT` calls a question) is bounded for casual visitors.

- **Who.** `free_question_limit(scope)` in `app/core/security.py` returns `FREE_QUESTIONS` (default 10, in `config.py`) only when the caller is not staff, has no `org_members` role and the setting is above 0. Everyone else, and a deployment with `FREE_QUESTIONS=0`, gets `None` and is unmetered.
- **Where it is enforced.** `ask_access`, the `/agent` dependency, calls `_own_thread(..., metered=True)`. Import's and the proposal agent's access dependencies pass no limit. `claim_thread` in `app/repositories/threads.py` runs in one transaction: for a metered caller it locks the person's `users` row (`FOR UPDATE`), sums `threads.questions` over all their threads and returns `None` at the limit, which `_own_thread` turns into HTTP 429 `You've used your N free questions. You can't ask new questions.` before any model call. Otherwise it upserts the thread and adds one to `questions`. The lock stops two tabs at question 9 both getting the tenth. A question counts when it starts, even if the run then fails, and only metered turns are ever counted. Once someone is added to an organisation the limit stops applying.
- **Where it shows.** `/api/me` (`app/api/routes/me.py`) returns `free_questions: {used, limit}` for a metered person and `null` otherwise, using `threads.asked`. The Ask composer (`features/ask/components/ChatPane.tsx`, `FreeQuestions.tsx`) shows "N of M free questions used", replaces the question box with the limit message once spent (past chats stay readable), and treats a 429 from a second tab the same way. Tests are in `tests/test_access.py`; the plan is `docs/features/2026-11-20-ask-free-question-limit.md`, and the CHANGELOG records its status.

## The four SQL layers

The full design record is [docs/SQL_AGENT.md](../../docs/SQL_AGENT.md). It predates several catalog changes, so its table counts are historical, and its "reader role" section is marked superseded by the caller's role (#114). This section gives only the architecture.

```mermaid
flowchart TD
    M["model SQL string"] --> V["validator.validate: parse, check, regenerate"]
    C["catalog.py: tables, columns, cites, defects"] --> V
    V -->|"SqlRejected"| E1["db_query rejected: message"]
    V --> X["executor: READ ONLY txn, timeouts, run as caller (RLS), prepare"]
    X -->|"psycopg error"| E2["db_query failed: message with next step"]
    X --> R["render: markers, caveats, sources block"]
    R --> O["tool result string"]
```

Caption: a `db_query` call either becomes a rejection, a failure explanation, or a cited result string. Only the regenerated SQL ever reaches Postgres.

1. **Catalog (`sql/catalog.py`).** An allowlist expressed as frozen dataclasses (`Table`, `Column`, `ForeignKey`). `catalog.py` is a security allowlist: `CATALOG` allowlists **39 tables** (39 `Table(...)` entries in `_TABLES`, `chunks` through `us_foundations`), and `db_list_tables` reports the live count. Older notes, `CLAUDE.md` and `docs/SQL_AGENT.md` still say 37, which predates the later additions such as `us_foundations`, so re-count from the file when you edit it. A table or column not listed does not exist for the agent, and an unlisted column fails as "unknown column" with the allowed list attached. The catalog derives `TABLE_NAMES`, `COLUMNS`, `SQLGLOT_SCHEMA`, `STAR_COLUMNS` (heavy columns are selectable by name but excluded from `*`), `CITE_COLUMNS`, `DEFECTS` and `PROVENANCE_COLUMNS`. `CITE_COLUMNS` maps a table and column to a citation kind. `TABLE_MAP` is one sorted line per table (name and description), printed by `db_list_tables` and substituted into the prompt. `DEFECTS` are data caveats attached to every result that touches the table. `PROVENANCE_COLUMNS` is derived, never hand-listed, from tables that carry a source link (`source_url`, or `url` on `news_links`), with `source_name` and `fetched_at` as optional companions. `KNOWN_EXCLUDED` (a `frozenset` below the catalog) names **30 live tables** deliberately kept out: the four checkpoint tables, `users`, `threads`, `org_members`, `proposals`, `funder_matches`, `funder_match_details` and `funder_match_hidden`, `vault_research`, `deleted_documents`, the media pipeline state (`news_link_scores`, `news_watch`), the import bookkeeping tables (`promotions`, `catalog_writes`, `ingest_runs`, `ingest_run_items`, `ingest_source_proposals`, `entity_research`, `resolution_queue`, `source_checks`, `source_check_runs`, `source_snapshots`), the funder pool tables (`funder_pool`, `funder_ingest_settings`, `funder_pool_status`) and the infrastructure tables (`schema_migrations`, `graph_ingest_log`). Earlier revisions of this page and other notes said 37 allowlisted and 22 (later 23) excluded; both numbers have since grown, and no table is in both sets. The counts are not pinned by tests, only the membership rules below. `_self_check()` runs at import and raises on a dangling foreign key or an unknown cite kind.
2. **Validator (`sql/validator.py`).** Pure, sqlglot only, no I/O. It enforces one statement of at most 8,000 characters that parses to a query, rejects write nodes anywhere in the tree (a DELETE inside a CTE included), rejects `INTO`, locking clauses and `WITH RECURSIVE`, and rejects cross-schema references and table functions in `FROM`. Every table must be in the catalog, and CTEs may not shadow real tables. Non-standard functions are an allowlist (`ALLOWED_FUNCTIONS`, for example `similarity`), and `Set`, `Transaction` and `Command` nodes are write nodes, so a query cannot change its own role or settings. Session-identity and row-generating functions, placeholders and catalog casts are denied. Columns are resolved with `qualify` and then re-checked by scope, and an `alias.*` left inside an expression is rejected because it would read hidden columns. `SELECT *` is expanded and trimmed of heavy columns, duplicate output names are aliased, and `LIMIT` is clamped (default `sql_max_rows` 50, hard cap 200, plus one row to detect truncation). The output namespaces `__prov__` and `__cite__` are reserved, and a model alias in them is rejected. For citations, `_add_cite_ids` appends the id of each table read whose id is not selected, as `__cite__<alias>__<column>` (the table's own id, or one citing foreign key per kind), so plain rows come back cited. It skips aggregates, `DISTINCT` and set operations. `_plan_provenance` appends `__prov__` source columns the same way and records why it could not (aggregate, `DISTINCT`, `UNION`, or rows through a CTE or subquery). The model's string never executes: `ValidatedQuery.sql` is the regenerated AST without comments.
3. **Executor (`sql/executor.py`).** `PsycopgExecutor` runs inside `conn.transaction()`, which is what emits `BEGIN` because the shared pool is autocommit. It issues `SET TRANSACTION READ ONLY` first (Postgres refuses it once a query has run), then `SET LOCAL statement_timeout` (`sql_timeout_ms`, default 5000), a `lock_timeout` of 1 s and an idle-in-transaction timeout of 10 s. Then it calls `set_caller` (`app/db/pool.py`), which runs `set_config('role', ...)` and `set_config('request.jwt.claims', ...)` transaction-locally, using the `(role, claims)` pair from the `agent_caller` context variable (`anon` with empty claims when unset). From that point the query runs as `authenticated` or `anon`, so row-level security applies exactly as it does for REST routes. The query goes through `traced_fetch(..., prepare=True)`, which forces the extended protocol so the server itself refuses multi-statement strings. A semaphore of `db_gate_slots` (`max(2, db_pool_max_size - 3)`) keeps tool concurrency under the pool size so the checkpointer can still write. All the settings are transaction-local, so the connection returns to the pool as the owner and nothing leaks onto the pooled connection that the checkpointer reuses.
4. **Render and errors (`sql/render.py`, `sql/errors.py`).** `render_rows` prefixes each row with markers such as `[org:12]`, built from the id columns the validator projected or added. It drops source columns from the body, caps cells at 200 characters and output at 6,000, and says plainly when rows were truncated or when the result carries no citation markers. A single-row result is shown with cells up to 2,000 characters, because that row is what the model asked to read in full. `render_sources` emits a deduplicated `sources:` block (at most 8 entries) from the `url`, `name` and `fetched` roles. Its grammar is a contract parsed by the frontend (`features/ask/lib/sources.ts`) and pinned by `tests/test_sql_render.py`. `explain_db_error` turns a Postgres SQLSTATE into the primary message, the executed SQL and a concrete "Next:" step (for a grouping error it tells the model to group by or `min()` the id the tool added). Connection errors are deliberately generic, because driver text can contain the DSN.

The `db_query` result header is: `N row(s). tables: ...`, a note when there are zero rows (only rows this user may read are returned), any `adjusted:` rewrites, `caveats:`, the `sources:` block, and finally the `columns:` body. The sources block sits above the `columns:` line on purpose, because tracing redaction cuts everything from `columns:` downward. The SQL that ran is not in that text: it is returned as the tool's artifact `{"sql": ...}`, which the evidence rail and the audit read. Failed queries still print `executed: <sql>` in the message and keep the artifact.

Caveats are given in full once per request. `_caveats_for` in `sql_tools.py` tracks the tables already announced in the `caveats_given` context variable (a fresh set per `/agent` request, set in `ask_access`) and afterwards prints a single line saying they were given earlier and that 0 rows is not "none exist". When the variable is unset, as in tests, every result gives them in full.

### The catalog and the caller's role are the security controls

Agent SQL runs **as the signed-in caller**, under row-level security. `ask_access`, the dependency declared for `/agent` in `AGENT_ACCESS` (`app/core/lifespan.py`, defined in `app/core/security.py`), claims the thread (applying the free-question limit below), then sets `agent_caller` to the caller's `(role, claims)` and a fresh `caveats_given` set. The executor applies it with `set_caller` inside the read-only transaction (see layer 3). RLS therefore hides other organisations' private documents, staff-only `funder_activity` lines and similar rows, and the server refuses `checkpoints` outright. Without a caller the query runs as `anon`. `/ingest` keeps the owner, because Import writes the catalog. The catalog and validator remain the first guard, and RLS is the second one underneath them. `tests/test_agent_rls.py` pins it against a real database: a member of org A reads its own private document but not org B's, a user with no organisation reads no private row, no caller means `anon`, and the connection goes back to the pool as the owner.

Two consequences follow for the model's answers. Counts and empty results cover only what this user can see, so the prompt (rule 10) says "none that you can see" rather than "none exist", and `db_query` and `db_profile_column` say so when they return zero rows. A user also needs `SELECT` on every catalogued column, or `SELECT *` fails with SQLSTATE 42501.

Not everything in Ask runs as the caller. Tools that go to the shared pool directly, like `compare_fit`, still use the owner connection and must check access themselves through `chat_user_id` or `chat_scope`. `compare_fit` does so first, before any query: `matching.may_run(get_pool(), chat_user_id.get(), org_id)` must pass (Sangam staff, or a steward or admin of the organisation), otherwise it returns `compare_fit refused: ...` and builds no output. See [Auth, roles and RLS](auth-roles-rls.md). Two docs lag the code: `docs/ARCHITECTURE.md` section 3 still says Ask's SQL runs on the owner pool and that running it as the caller is the unmerged branch `fix/ask-sql-runs-as-caller`, and the CHANGELOG "Not finished" row for `auth-plan.md` repeats that. Treat the executor and `docs/SQL_AGENT.md` (which marks the reader-role section superseded) as the truth. The stale `sql_reader_role` comment in `config.py` and the "superuser until the reader role lands" comment in `validator.py` describe the old design.

**Adding a table to the catalog is still a security decision.** In practice this means the following:

- A new table in `CATALOG` makes every listed column available to the agent. What a caller actually sees is bounded by RLS, but review it like a permission change: the table needs its RLS policies, and `SELECT` for `authenticated`. Per-column exclusions (for example `contacts.email` and `contacts.phone`) are expressed by omission.
- At boot, `lifespan._verify_sql_catalog` runs `verify_against_db`. It **raises** if the catalog names a table or column the database lacks (drift). It also raises if the `authenticated` role cannot `SELECT` a catalogued column, or if `anon` can read only part of a table, since that would break `SELECT *`. A live table in neither the catalog nor `KNOWN_EXCLUDED` is only logged at INFO (via `undeclared_tables`), so a new table stays invisible until someone decides. `KNOWN_EXCLUDED` is the explicit "decided no" list. Migrations that add tables should land with that decision. See [Data and migrations](data-and-migrations.md).
- `tests/test_sql_catalog.py` asserts what must **not** be present. Checkpoint and user tables must be absent and declared in `KNOWN_EXCLUDED`. Contact email and phone, embeddings and similar columns must be absent. `STAR_COLUMNS` must not leak them. Cite kinds must stay within `{org, funder, activity, score, news}`, which is the frontend union. The `_self_check` guard must fire on a dangling foreign key.

## Prompt rules and citations

`instructions.md` is the system prompt, with one substitution: `render_prompt` replaces `{{TABLE_MAP}}` (rule 6) with the catalog's table list, using `.replace` because the file is full of braces, and ignores settings. `prompt.py` fails at import if the file is empty. Its numbered rules fall into three groups.

- **Rules 1-5, answering.** Answer only from tool results. Cite every database fact inline with its marker. A sentence without a marker must not state a database fact, and the one exception is a figure computed from cited rows, which must be labelled as computed. Show freshness and say where a fact came from in words, without pasting URLs. Fit scores are single-rater rubric judgements. Keep answers short, with the direct answer first. Rule 2 also routes relationship questions (what connects an organisation to a funder) to `search_graph`, whose facts are time-bounded, and data questions to SQL.
- **Rules 6-11, SQL.** The table list is in the prompt, so the model describes only the tables it needs. Profile a text column before filtering on a literal. `db_query` adds a row's id (and its source columns) itself, so plain rows come back cited, but aggregates, `DISTINCT` and `UNION` cannot be cited and the model must query specific rows plainly when it names them. Read the error and fix the SQL, and stop after 5 failures (rule 9 says `db_profile_column`'s count too). Zero rows is an answer, a CAVEAT from a table is repeated, and because every query runs as the caller and row security hides what they may not read, an empty result is reported as "none that you can see". A registration is an `org_identifiers` row with a status.
- **Rules 12-16, matching.** `compare_fit` judges fit and the model never does. Call it once per question (rule 14; `CompareFitBudget` enforces it in code). Repeat its score, tier, points and cites exactly. "Not recorded" is never "poor fit", a `compare_fit refused` reply is relayed and the model stops, and the computed score is never merged with a stored `fit_scores` row.

**Citation markers** are `[org:N]`, `[funder:N]`, `[activity:N]`, `[score:N]`, `[news:N]` and `[graph:<uuid8>]`. SQL kinds come from `Column.cites` through the validator's `CitationPlan`. `[graph:...]` is written literally by `search_graph`, and `compare_fit` embeds `[org:N]`, `[funder:N]` and per-criterion cites in the text reply that `render()` produces (see above), not in JSON. The frontend turns markers into chips (`features/ask/lib/citations.ts`). `test_prompt_documents_every_marker_the_tools_emit` fails if a tool can emit a kind the prompt never mentions, because the model will not repeat markers it was not told about. `test_tools_emit_the_markers_we_think_they_do` guards that test against passing vacuously. `test_the_prompt_lists_every_table` checks that no `{{...}}` placeholder is left and every catalog table is in the prompt's map.

## Adding an Ask tool

Four edits, as documented in the repository-root `CLAUDE.md` (`docs/ARCHITECTURE.md` section 3 now holds only the rules behind them: the tool list is pinned by tests, and tools never raise and cite every row):

1. **The function** in `app/ask/tools/`, as a `@tool`. It must never raise and must return an error string on failure. Every database row it returns must carry a citation marker, and the marker kind must be one the prompt and frontend already know. Only `app/ask/agent.py` may import it (the R1 architecture rule).
2. **A line in `TOOLS`** in `app/ask/agent.py`.
3. **A mention in `instructions.md`**, naming the tool by its exact Python identifier. `test_prompt_names_every_registered_tool` iterates `TOOLS` and fails otherwise. A tool described only in a SKILL.md does not count, since skills load by choice and constraints must not sit behind a decision.
4. **A label** in `frontend/features/ask/lib/toolLabels.ts`, which the trace UI uses. The file holds one `TOOL_LABELS` map for every agent's tools: the Ask tools above, `read_file` and `ls`, and the proposal copilot's (`read_proposal`, `advance_step`, `write_section`, `ask_user` and others, see [Proposal copilot](proposal-copilot.md)). Each entry has a label and a `detail` function over the call's arguments (`db_query` shows its `purpose` rather than the raw SQL, because the rail shows the SQL that actually ran). It is the one edit nothing enforces, and skipping it is harmless: `humanizeTool` falls back to a humanised version of the tool name, so a label only improves the wording.

Because the tool set is pinned, also update the literal set in `test_ask_sangam_holds_its_six_tools_and_the_skill_readers` (`tests/test_harness.py`). Keep in mind that a tool taking a model-supplied URL must go through `guarded_client` (`app/core/egress.py`), and that Ask currently has none. If the tool emits a new citation kind, update the expectations in `tests/test_prompt.py` and `test_sql_catalog.py`, and update the frontend `citations.ts` link union.

## Failure semantics at a glance

- A bad query comes back as `db_query rejected:` (validator) or `db_query failed:` (database), each naming the problem and the next step. Only the regenerated SQL ever reaches Postgres. A failed or rejected `db_profile_column` is counted the same way, and five of these in one question end the turn with the fixed give-up message.
- A question that reaches 25 model calls ends with the fixed "ask a narrower question" message, and a repeated or fourth `compare_fit` in one question comes back as a refusal string.
- A failing model call falls back to `RESEARCH_MODEL` when it differs from `MODEL`.
- A database outage tells the model to stop and not retry. The message is generic and carries no DSN.
- A column or table the caller's role cannot read fails with SQLSTATE 42501, and the explanation sends the model back to `db_list_tables`.
- A missing graph, a refused match and a tool that raises anyway are all strings, never exceptions that end the run.
- The audit cannot block or alter the answer: it only writes a Langfuse score and a log line, fails open, and does nothing when no data tool returned data, when `compare_fit` refused the caller, or when Langfuse is not configured.
- A metered person at the free-question limit gets HTTP 429 from `/agent` with no model call.

## Unfinished plans

What shipped, and what is still tagged unmerged, is tracked in the "Ask Sangam" section and the "Not finished" table of [docs/CHANGELOG.md](../../docs/CHANGELOG.md). That record can lag the code: for example it still tags some Ask efficiency work `(unmerged)` that the code above already contains, and its `auth-plan.md` row still describes Ask's SQL as running on the owner pool. When they disagree, trust the code and the tests listed below. The design notes live in `docs/features/` (`2026-10-16-ask-efficiency.md`, `2026-11-20-ask-answer-audit.md`, `2026-11-20-ask-free-question-limit.md`). Changes to the streaming transport (dropping CopilotKit) belong to [Ask turn](../workflows/ask-turn.md), not to the agent.

## Key tests

| Test file | What it pins |
|---|---|
| `tests/test_compare_fit.py`, `tests/test_agent_middleware.py` | The `compare_fit` reply fits its budget, with ten full entries and one-liners for the rest; stepped, `compare_fit`-sparing tool-result clearing; `db_profile_column` failures counting toward the retry limit. |
| `tests/test_ask_budgets.py`, `tests/test_tool_errors.py` | The `compare_fit` repeat and three-call budget, the model-call cap, the fallback and summarizer in Ask's stack; a raising tool answers the model with its exception type only. |
| `tests/test_harness.py` | The exact Ask tool set, no `task` tool and no writing filesystem tools. The harness profile disables the general-purpose subagent. The `Settings` audit switch and Haiku default. |
| `tests/test_audit.py`, `tests/test_cov_agent_middleware.py`, `tests/test_audit_review.py` | What the audit reads (whole chat, earlier results marked, paged-back results), when it is skipped, fail-open behaviour, scores without a shown caveat, canned stops not audited, the audit wired only with Langfuse, and the review script's turn rebuild and trace matching. |
| `tests/test_access.py` | The free-question limit: metered versus staff and members, `FREE_QUESTIONS=0` lifting it, and `/api/me` reporting it only to someone outside every organisation. |
| `tests/test_prompt.py` | Every registered tool and every emitted marker kind is named in the prompt. The retry budget matches the middleware. |
| `tests/test_architecture.py` | Only builders import from `tools/` (R1), agents share code through `agentkit/` and `core/` (R3), and no file passes the 800-line cap except the two listed as long by design, the catalog among them (R4). |
| `tests/test_sql_catalog.py` | Withheld tables and columns, derived indexes, citation kinds, defect wording and the self-check. |
| `tests/test_sql_validator.py`, `test_sql_errors.py`, `test_sql_render.py` | Adversarial validation, error guidance and the `sources:` grammar contract. |
| `tests/test_sql_integration.py` | Execution against a real database. |
| `tests/test_agent_rls.py` | The executor runs as the caller: org A's member reads its own private row and not org B's, no caller means `anon`, the connection returns as the owner, and every catalogued column is readable by `authenticated`. |

See [Testing overview](../testing/overview.md) for how these suites are run.
