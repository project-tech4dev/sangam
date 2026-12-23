---
type: architecture
title: Sangam Import (Scout)
description: How the Import agent (Scout on screen) is built. A supervisor and four isolated subagents research funders and NGOs. A researcher records findings as it goes and saves once, findings merge into one published brief per organisation, new organisations are saved automatically, and catalog/promote moves the brief into the catalog through fixed-SQL writers with undo and human-in-the-loop pauses.
tags: [import, scout, ingest, deep-agent, brief, auto-save, promote, writer, matcher, geography, undo, hitl, access]
sources:
  - id: openwiki-source-510f72ba91d3915e3fb10b24
    resource: repo://backend/app/agentkit/harness.py
  - id: openwiki-source-fe3601d35ecee292c4d2b24d
    resource: repo://backend/app/agentkit/middleware.py
  - id: openwiki-source-ca736c25c2a1bb0e95531706
    resource: repo://backend/app/api/routes/documents.py
  - id: openwiki-source-11c734346bddf773fd80ed0e
    resource: repo://backend/app/api/routes/ingest.py
  - id: openwiki-source-91785d98839df33f9eae6ec6
    resource: repo://backend/app/api/routes/news_runs.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-638a0bffedcd85c3cb74d544
    resource: repo://backend/app/ask/skills/funder-comparison/SKILL.md
  - id: openwiki-source-4c1427c2f37a53fce3022d75
    resource: repo://backend/app/ask/skills/funder-matching/SKILL.md
  - id: openwiki-source-3c41464a828ebf2253a3f8f0
    resource: repo://backend/app/ask/skills/funder-shortlist-brief/SKILL.md
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-933c62fa2383d76225c96eb5
    resource: repo://backend/app/core/egress.py
  - id: openwiki-source-70be5aeaef490fac42ba29bb
    resource: repo://backend/app/core/extract.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-62958d5b14b0717233a7ec0b
    resource: repo://backend/app/ingest/agent.py
  - id: openwiki-source-7c2bdf22f6d8c134729b7abf
    resource: repo://backend/app/ingest/brief_format.py
  - id: openwiki-source-7808196f4aecdc53b9018ae9
    resource: repo://backend/app/ingest/brief.py
  - id: openwiki-source-23397c01122692b0ff662a58
    resource: repo://backend/app/ingest/caller.py
  - id: openwiki-source-6d3f929e07c0db621e62c112
    resource: repo://backend/app/ingest/catalog/autosave.py
  - id: openwiki-source-2eada54180282613e1f83f95
    resource: repo://backend/app/ingest/catalog/identity.py
  - id: openwiki-source-ad5981c88af1d87e4b3e6e70
    resource: repo://backend/app/ingest/catalog/matcher.py
  - id: openwiki-source-9a6e6a4e4a7cd8031491ea8d
    resource: repo://backend/app/ingest/catalog/promote_records.py
  - id: openwiki-source-da7e5350451b140c7b43eda3
    resource: repo://backend/app/ingest/catalog/promote.py
  - id: openwiki-source-538e8da8e6d92b2f24b1a6fa
    resource: repo://backend/app/ingest/catalog/save.py
  - id: openwiki-source-37b999e1f6fb5c4cc27629cd
    resource: repo://backend/app/ingest/catalog/undo.py
  - id: openwiki-source-b5f27a4e0b6c698c597d50c4
    resource: repo://backend/app/ingest/catalog/writer.py
  - id: openwiki-source-431ec8bbb35cd73df1e189b1
    resource: repo://backend/app/ingest/CLAUDE.md
  - id: openwiki-source-11c962d0a5a5a9bcbeea6cf5
    resource: repo://backend/app/ingest/geography.py
  - id: openwiki-source-117a8e2fc7d4a6bfc7ffb0b5
    resource: repo://backend/app/ingest/live_status.py
  - id: openwiki-source-7d480e75db10aae51a0f227b
    resource: repo://backend/app/ingest/middleware.py
  - id: openwiki-source-d1c2c2d698ef77e881e1ff17
    resource: repo://backend/app/ingest/news/verify.py
  - id: openwiki-source-602238f4e5bb2de7ed53155c
    resource: repo://backend/app/ingest/reading/access.py
  - id: openwiki-source-3ff01b6e5aef20180dad167e
    resource: repo://backend/app/ingest/reading/fetch.py
  - id: openwiki-source-6f72dc9fc2c243528a213552
    resource: repo://backend/app/ingest/reading/ocr.py
  - id: openwiki-source-275d63cdc3d02cb975946728
    resource: repo://backend/app/ingest/reading/run_sources.py
  - id: openwiki-source-87b5e94e59fb8fae2eeca5ee
    resource: repo://backend/app/ingest/reading/snapshots.py
  - id: openwiki-source-1de5a3e7ed2a11b942a4a84a
    resource: repo://backend/app/ingest/reading/vault.py
  - id: openwiki-source-ae8240491438531c1c77eff2
    resource: repo://backend/app/ingest/research/contract.py
  - id: openwiki-source-789a5b7415ab1639df080158
    resource: repo://backend/app/ingest/research/draft.py
  - id: openwiki-source-c925f927c5834f60b881dffa
    resource: repo://backend/app/ingest/research/findings.py
  - id: openwiki-source-8d058a807561f7beb9335f26
    resource: repo://backend/app/ingest/research/judge.py
  - id: openwiki-source-1e4e3a92ebdc288389e233ac
    resource: repo://backend/app/ingest/research/saved.py
  - id: openwiki-source-1de94266318c1fc284ca8020
    resource: repo://backend/app/ingest/research/source_class.py
  - id: openwiki-source-7c81dc34ef98ea2bb422d08d
    resource: repo://backend/app/ingest/research/source_guards.py
  - id: openwiki-source-ef3ef9e2c9c396a73a96c4b8
    resource: repo://backend/app/ingest/reshelve.py
  - id: openwiki-source-5ca431fb0f110b9a36d2d445
    resource: repo://backend/app/ingest/tools/catalog_tools.py
  - id: openwiki-source-2df755596e53353deddeb8d3
    resource: repo://backend/app/ingest/tools/pipeline_tools.py
  - id: openwiki-source-51e6adf4243b3601b40e5803
    resource: repo://backend/app/ingest/tools/research_tools.py
  - id: openwiki-source-01018d1868720c2e42fdafe4
    resource: repo://backend/app/ingest/tools/vault_tools.py
  - id: openwiki-source-bbb88a9dc2dd928de209ddbb
    resource: repo://backend/app/integrations/storage.py
  - id: openwiki-source-0c2810df96342c5efec98a57
    resource: repo://backend/app/proposals/agent.py
  - id: openwiki-source-697868bd3a418ce8115944eb
    resource: repo://backend/app/repositories/documents.py
  - id: openwiki-source-f298183777e9f6b64bb1b60f
    resource: repo://backend/tests/test_agent_middleware.py
  - id: openwiki-source-1c8e0021c144bc38f98a80d3
    resource: repo://backend/tests/test_autosave.py
  - id: openwiki-source-62d4dd57642429b3aa7980e3
    resource: repo://backend/tests/test_harness.py
  - id: openwiki-source-5ff63cf3bcc0508701587aa2
    resource: repo://backend/tests/test_import_undo.py
  - id: openwiki-source-92d175544a8e6396abecbd87
    resource: repo://backend/tests/test_ingest.py
  - id: openwiki-source-c9ec0e3b8ff5c20601084273
    resource: repo://backend/tests/test_vault.py
  - id: openwiki-source-7c5ca400210fa7689e91010a
    resource: repo://db/migrations/0066_entity_research_auto_save.sql
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-a44fe58bbddbee96fe925ba2
    resource: repo://docs/INGEST.md
  - id: openwiki-source-68343c164ffd0ec31796e83b
    resource: repo://frontend/features/ingest/components/__tests__/ImportApproval.test.tsx
  - id: openwiki-source-d6037beaa11ae38e613a17e5
    resource: repo://frontend/features/ingest/components/ImportApproval.tsx
  - id: openwiki-source-9e86dbac2cec46334e85282e
    resource: repo://frontend/features/ingest/ScoutChat.tsx
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Sangam Import (Scout)

Sangam Import is a second LangGraph deep agent, separate from [Ask Sangam](ask-sangam.md). Ask reads the catalog. Import builds it. Users see it as **Scout** at `/import`. The backend and prompts call it "ingest", threads are named `import-<uuid>`, and the graph is built by `build_ingest_agent()` in `backend/app/ingest/agent.py`. Its Langfuse trace name is `sangam_import`.

The agent never writes SQL. It proposes typed findings, and fixed-SQL code under `app/ingest/catalog/` does every write. A test asserts that no supervisor tool name contains `query` or `sql`.

The default path for a new organisation needs no chat command: a researcher records findings as it goes and saves them once, Scout's [auto-save](#auto-save) then moves a new organisation into the catalog when the researcher returns, and anything a person must judge waits on the Review screen. A chat request such as "save X" still goes through the `catalog-writer`.

> **Source of truth.** `docs/INGEST.md` predates PRs #192–#197 and its header (lines 9–27) lists what is wrong in it. Trust the code, this page and `docs/ARCHITECTURE.md` §4. `backend/app/ingest/CLAUDE.md` says the same: facts about agents, tools, middleware and skills live in this page, rules and decisions live in `ARCHITECTURE.md` §4 and §6, and where `INGEST.md` disagrees, source and the wiki are right. A changed tool or flow means regenerating the wiki (`make wiki-update`). A changed rule means editing §4. `INGEST.md` also still names the pre-split module paths.

## Where the code lives

The ingest package was split by what a module does (CHANGELOG #372–#374). Use these paths, not the older flat ones:

| Package | Holds | Role |
|---|---|---|
| `app/agentkit/` | `harness.py`, `middleware.py`, `models.py` | Pieces every deep agent shares: the harness profile and filesystem restriction, `tool_errors`, `clear_old_tool_results`, `fallback`, `cheap_summarizer`, and `resolve_model`. Ask, Import and Sangam Pitch all use it. It was `app/agent/` before the split, and Ask's own code is now `app/ask/`. |
| `app/ingest/` (top level) | `agent.py`, `middleware.py`, `brief.py`, `brief_format.py`, `brief_summary.py`, `brief_refresh.py`, `caller.py`, `geography.py`, `live_status.py`, `render_docs.py`, `reshelve.py`, `runner.py`, `taxonomy.py`, `instructions.md`, `prompts/`, `skills/` | The graph, Import's own middleware (including `StaffLastLock`, `AutoSave` and `SaveQuestions`), the brief and its format helpers, the caller scope, the geography resolver and the adapter runner. Sibling subpackages (`adapters`, `bulk`, `calls`, `funder_data`, `news`, `ngo_pool`, `pool`) belong to the bulk pulls and pools described on other pages. |
| `app/ingest/tools/` | `catalog_tools`, `library_tools`, `pipeline_tools`, `research_tools`, `vault_tools` | Every tool the model can call, and nothing else. |
| `app/ingest/research/` | `contract`, `coverage`, `draft`, `expectations`, `finding_types`, `findings`, `judge`, `saved`, `source_class`, `source_guards` | What a researcher must answer, the per-run findings draft, how a source is classed, how a save is judged and scored, and what earlier research left open. |
| `app/ingest/reading/` | `access`, `fetch`, `fingerprint`, `links`, `ocr`, `registry`, `run_sources`, `search_health`, `seen`, `snapshots`, `staff_sources`, `vault` | Where a run may read from: URL checks, page and document fetching, scanned-page OCR, the source registry, the person's source choice, the versions of each source read, staff workbooks and the Doc Vault. |
| `app/ingest/catalog/` | `save`, `autosave`, `identity`, `link`, `promote`, `promote_records`, `promote_documents`, `promote_facts`, `writer`, `writer_funder`, `writer_org`, `matcher`, `undo`, `review`, `rows`, `manual_checks` | From the brief to Sangam's tables, including the automatic save. |
| `app/ingest/refresh/` | `service`, `change_check`, `compare`, `decision`, and others | The free change check and refresh of saved research. See [Source checks and refresh](source-checks-and-refresh.md). |

`test_architecture.py` caps a source file at 800 lines, which is why `promote` and `writer` were divided.

## The agents

One supervisor delegates to four subagents. Every subagent is `mode="isolated"` with its own context window. The reason is context, not speed: one broad research turn once read three PDFs across about twenty calls and never reached its report. An isolated subagent returns a conclusion, not its reading.

| Agent | Model tier | Tools | Role |
|---|---|---|---|
| supervisor | `MODEL` (strong) | `list_import_sources`, `plan_import`, `run_import_now`, `import_run_summary`, `pending_resolutions`, `choose_sources`, `funder_dossier`, `check_changes`, `compare_with_catalog`, `coverage_report`, `record_registry_check`, `publish_brief`, plus `read_file`, `ls`, `task`, `write_todos` | Plans in waves of `MAX_PARALLEL_RESEARCH`. Has no search or reading tools and researches nothing. Its one tool that touches the web is the staff-only `check_changes`, which refetches the pages saved research read without calling a model. |
| `entity-researcher` | `RESEARCH_MODEL` | `research_goals`, `funder_dossier`, `list_library_documents`, `read_library_document`, `read_source_rows`, `search_public_sources`, `read_page`, `fetch_document`, `read_document_pages`, `record_findings`, `save_research`, plus `read_file` | One per organisation. Reads its pull skill, researches, records findings as it goes, then saves once. Returns a thin `ResearchSummary`. |
| `vault-reader` | `RESEARCH_MODEL` | `list_vault_documents`, `read_vault_document`, `research_goals`, `save_vault_findings`, plus `read_file` | Reads one organisation's private Doc Vault files before the web. Has no web tools. |
| `catalog-writer` | `UTILITY_MODEL` | `promote_research`, `funder_dossier`, plus `read_file` | Promotes one saved organisation, reads the catalog back, reports a `PromotionReport`. Cannot research. |
| `workbook-reader` | `UTILITY_MODEL` | `read_workbook`, plus `read_file` | Lists the organisations named in picked staff spreadsheets so the supervisor can launch one researcher per name. |

Key design points:

- **Tool lists are fixed and pinned by tests.** `test_ingest.py` checks that the instructions name every supervisor tool and that each subagent prompt names every tool its spec declares. It also checks that every `@tool` in `app/ingest/tools/` is registered somewhere, and that registered tools live only in that package. `test_harness.py` compiles the graph, asserts the four compiled subagents by name, and compares the real tool sets of the entity-researcher, the vault-reader and the catalog-writer to exact literals (the workbook-reader has no literal there). Separately, `test_import_advertises_exactly_its_two_subagents` (despite its name) only asserts that `entity-researcher` and `catalog-writer` appear in the `task` tool's advertised list and `general-purpose` does not. It does not check an exact set; the exact four are asserted by `test_both_subagents_are_compiled_and_found`.
- **Only the writer is checkpointed.** The researcher, workbook-reader and vault-reader are built by `_unsaved()` with `checkpointer=False`, because their steps were most of the checkpoint bytes and a dead one simply restarts. The catalog-writer keeps the parent's checkpointer, since its approval card is an interrupt and resuming one needs it. Every subagent runs `DropFilesOnExit`, so nothing it evicted to a file reaches Scout's saved state or the next subagent.
- **Every subagent carries its own `filesystem(...)` middleware.** An isolated subagent builds its own middleware stack, so the parent's restricted filesystem never reaches it. Left to the library, each subagent would get all eight filesystem tools, including writes against a backend whose `/skills/` route is real disk. `app/agentkit/harness.py` therefore exposes only `read_file` on subagents. The supervisor also keeps `ls`, which is how it recovers a stale skill path. `install()` also disables deepagents' `general-purpose` subagent, registered per provider. That subagent would otherwise carry the supervisor's whole tool list, including `run_import_now` and `promote_research`.
- **The supervisor writes almost nothing.** Its only writes are `record_registry_check` (a staff member's manual registry check) and `run_import_now` (the bulk pull). `run_import_now` branches on `sources`: `tavily_news` runs a news pull for named Registry records or topic feeds and never creates a funder or organisation, `funder_calls` runs the open-calls pull for [RFP Watch](rfp-watch.md), and each of those runs alone (any other source named in the same call is refused out loud). Anything else goes through the generic adapter runner (`runner.py`). All of it is staff-only and behind an approval card. `research_goals` is deliberately left to researchers, because it requires an `entity_kind` and refuses `unknown`.
- **Prompts are markdown beside the code.** `instructions.md` is the supervisor prompt and `prompts/*.md` are the subagent prompts. The only substitution is `{{MAX_PARALLEL_RESEARCH}}`. It is rendered from the `Settings` the graph was built with, so raising the setting changes what the model is told, and a test pins this.
- **Tools never raise.** Failures come back as strings (`REFUSED: …`, `<tool> failed: <ExceptionType>: <message>`). Most tools in `pipeline_tools.py`, `catalog_tools.py` and `research_tools.py` include the message. Where a failure could quote a confidential cell or file, only the exception type is returned: `read_source_rows`, `read_workbook`, the three vault tools, `choose_sources`, `record_findings`, and `save_research` when the save carries a staff-spreadsheet finding.

## Middleware

Import's own middleware is in `app/ingest/middleware.py`, including `StaffLastLock` and `SaveQuestions` (they used to sit beside Ask's middleware, and only Import ever used them). The shared pieces come from `app/agentkit/middleware.py`.

| Middleware | On | What it does |
|---|---|---|
| `tool_errors` | supervisor and all four subagents | `ToolErrorMiddleware` backstop for the "tools never raise" convention: a tool that raises past its own try/except answers the model with `<tool> failed: <ExceptionType>` instead of ending the run. |
| `CallerNote` | supervisor | Appends one line saying who the run works for and what they may do. Tools still enforce it. |
| `TickedSources` | supervisor | Reads the sources the person ticked from AG-UI context, tells the model, and overwrites the arguments of its `choose_sources` call with them. |
| `AutoSave` | supervisor | Added only when `SCOUT_AUTO_SAVE` is on (it is by default). When an `entity-researcher` task returns a summary with `saved: true`, it runs the [auto-save](#auto-save) for that slug and adds an `auto_save` outcome to the summary. It sits outside `ChosenSources`, so it reads counts already corrected to what was really saved. |
| `ChosenSources` | supervisor | Refuses every `task` launch until `choose_sources` has been answered, then publishes that answer to the subagent through the `run_sources.CURRENT` context variable. It also gates `check_changes` the same way and on the web tick. Around each launched subagent (`_open_run`) it opens a fresh snapshot list (`snapshots.collecting()`), the run's OCR page budget (`ocr.budget()`) and a findings `Draft`, and afterwards rewrites the researcher's summary counts from what was saved (`with_saved_counts`). Unreadable state fails closed. |
| `RunSources` | researcher, vault-reader, workbook-reader | Refuses any pulling tool outside what the person chose. A subagent running outside a `task` reads nothing. |
| `SaveRefusal` | researcher, vault-reader | Turns a pydantic error on `save_vault_findings` into a short list of fixes, and accepts a payload sent as a JSON string. Only the vault save is in its schema table now. `save_research` takes no findings, so it explains its own refusals. |
| `StaffLastLock` | researcher | Once `read_source_rows` has been requested, including in the current turn, every tool outside the `OPEN_AFTER_STAFF` allowlist gets an error reply ("web tools are closed for this run: staff rows have been read. Save what you have."). The allowlist is `read_source_rows`, `record_findings`, `save_research`, `read_document_pages`, `research_goals`, `funder_dossier` and `read_file`. An outbound tool added to the researcher later is therefore closed by default, and unreadable state fails closed. The aim is that an injected instruction on a web page cannot carry a staff row out in a URL or query. |
| `ReadingLimit` | researcher only | Caps page reads. Added only when `RESEARCH_PAGE_LIMIT` is set (it is not by default). It does not count `read_document_pages` calls that use `find`; the OCR pages such a search transcribes count against the OCR cap instead. The vault-reader, the catalog-writer and the workbook-reader have no reading limit. The class is defined in `app/ingest/middleware.py`, and the separate news-verification agent (`app/ingest/news/verify.py`) reuses it with its own limit. That agent is not part of Import's graph. |
| `clear_old_tool_results` | supervisor, researcher | Shared with Ask and Sangam Pitch (defined in `app/agentkit/middleware.py`). The supervisor uses the defaults. The researcher clears once, at 120,000 tokens (`RESEARCHER_CLEAR_AT`), and never clears `research_goals`. See below. |
| `call_limit` | researcher, vault-reader, writer | Caps model calls. On the researcher and vault-reader it is added only when `RESEARCH_MODEL_CALL_LIMIT` is set (not by default). The writer always has a limit of 12 calls (`WRITER_MODEL_CALL_LIMIT`). The workbook-reader has neither limit. |
| `EscalateAfterFailedSave` | researcher | After two saves refused for what they hold (`ESCALATE_AFTER`, counted in the run's draft), the rest of the run uses the strong model. A format slip never escalates. Added only when the research model differs from `MODEL`. |
| `fallback` | all | On a failed call, switches to the next tier's model. |
| `ResearchJudge` | researcher | Added only when a judge model is configured (`RESEARCH_JUDGE_MODEL`, blank follows the utility model, `off` disables) and Langfuse is enabled. After a successful save it scores the saved row's public findings and open gaps on five dimensions, in the background, as Langfuse scores. It never sends the researcher back, and staff and vault quotes never reach it. |
| `cheap_summarizer` | supervisor, researcher | Same thresholds as the agent's own model, but summaries are written by the utility model. |
| `CheckpointSize` | supervisor | Added only with Langfuse. Scores the thread's checkpoint size in MB as a turn finishes. |
| `DropFilesOnExit` | vault-reader | Deletes every file in the subagent's state as it ends, so offloaded vault text cannot flow back to the parent and on to a researcher. |
| `SaveQuestions` | catalog-writer | Pauses every `promote_research` (see below). |
| `run_plan` | supervisor | `TodoListMiddleware` with a short custom `write_todos` prompt. The plan survives summarisation. |

The vault-reader's filesystem is built with eviction off (`evict=False`), for the same reason `DropFilesOnExit` exists. The researcher's lowers the eviction threshold to 8,000 tokens (`RESEARCHER_EVICT_AT`) so long pages go to a file it pages back with `read_file`.

### Shared tool-result clearing

The supervisor's stack includes `clear_old_tool_results()`, the same `ContextEditingMiddleware` factory Ask and Sangam Pitch use (Ask also turns on `answered_turns`). The entity-researcher uses it too, with `trigger=RESEARCHER_CLEAR_AT` (120,000) and `keep_tools=("research_goals",)`: pages already recorded are dead weight because the findings live in the draft, not the messages, while the goals are the contract each `record_findings` is checked against. The other subagents do not use it. Its constants live in `app/agentkit/middleware.py`:

- `TOOL_RESULT_CLEAR_TRIGGER_TOKENS` = 60,000: below this nothing is cleared (the default trigger; the researcher raises it).
- `TOOL_RESULTS_KEPT` = 5: the most recent results always stay, because a follow-up refers back to them.
- `TOOL_RESULTS_CLEAR_STEP` = 20,000: `SteppedClearToolUsesEdit` reclaims whole steps beyond the trigger. A fixed amount would clear the same few results forever, and the request would keep growing. With steps, what is sent stays under the trigger and the cleared set, and so the cached prompt prefix, moves only once per step.
- `NEVER_CLEARED` = `compare_fit`: an Ask tool the Import supervisor does not have, so it matters here only through the shared edit.

`test_agent_middleware.py` pins this behaviour: under the trigger nothing is cleared, sent tokens stay under the trigger however long the turn, cache breaks are bounded by the number of steps, and the latest results and `compare_fit` survive.

The funder-matching, funder-comparison and funder-shortlist-brief skills (`app/ask/skills/`) and `compare_fit` (`app/ask/tools/matching_tools.py`, registered in `app/ask/agent.py`) belong to Ask's runtime, not Import's. The Import supervisor's own dry-run comparison is `compare_with_catalog`. See [Ask Sangam](ask-sangam.md) and [Funder Match](funder-match.md).

### Change check before research

For an organisation Sangam researched before, a staff supervisor calls `check_changes(name)` before launching anything (and only when public websites were chosen). It refetches each page and report the saved research read, compares it with the version read then, and ends in a `NEXT:` line: research in full, launch no researcher, or launch one researcher as a top-up (`research_goals(top_up=<slug>)`, so pages already read come back as `ALREADY READ` and the save lands under the same slug). `check_changes` also takes an `asked` list of fields the person named: each asked field forces a top-up even when the last run found nothing, and `_changes_next` writes the `NEXT:` variants (sources unread, full pull, refresh, top-up). The mechanics and the change-check screen are described in [Source checks and refresh](source-checks-and-refresh.md).

## Human-in-the-loop pauses

There are three pauses.

1. **`choose_sources`** is in `INTERRUPT_ON` with approve, edit and reject. Its `when` predicate, `ask_for_sources`, shows the card only if nothing was ticked before sending, because a tick is already the person's answer. Rejecting the card means public websites only (`WEB_ONLY`).
2. **`run_import_now`** is in `INTERRUPT_ON` with approve and reject. It is the supervisor's one bulk write.
3. **`promote_research`**, through `SaveQuestions` on the catalog-writer. The pause carries a preview of the funder's open questions, planned rows and a coverage line (built by `catalog/save.write_preview`). The person's answers arrive as an `edit` whose args hold `decisions`. Any `decisions` the model wrote itself are overwritten, so only a person can set them.

The run resumes with `Command(resume={"decisions": [...]})` from the Import screen. The frontend side is described in [Frontend](frontend.md).

### The `ImportApproval` card

`frontend/features/ingest/components/ImportApproval.tsx` is the card for pause 2. `ScoutChat.tsx` mounts it with the thread's agent id (`sangam-import-<threadId>`). It calls `useInterrupt` with `renderInChat: false`, and its `enabled` predicate (`pausedImport`) is true only when the interrupt holds a `run_import_now` action, so a `choose_sources` pause renders nothing here. The card has three variants, picked from the `sources` argument of the paused call:

| `sources` contains | Card | Extra detail |
|---|---|---|
| `funder_calls` | "Check open calls?" | Who is read (named funders or every funder) and a rough per-funder cost line. No plan endpoint is called. |
| `tavily_news` | "Pull the latest news?" | One plan line fetched from the staff-only `GET /api/ingest/news-runs/plan?names=&feeds=` (searches, checks, estimated cost, unmatched names). A failed fetch shows "Could not work out the plan; approving still runs the pull." |
| anything else | "Write this import to the catalog?" | The goal, funders, years and sources (empty values read as "whatever was published most recently", "the most recent", "every registered source"). |

Each button resolves the pause once, with `{decisions: [{type: "approve"}]}` or `{type: "reject"}`, then both buttons disable. `PauseSignal` reports the paused state to the screen via `onPaused`. The card has no edit path, which matches `run_import_now` allowing only approve and reject.

## One turn

```mermaid
sequenceDiagram
    participant P as Person
    participant S as Supervisor
    participant R as entity-researcher
    participant B as Brief in Storage
    participant AS as AutoSave
    participant W as catalog-writer
    participant C as Catalog
    P->>S: message plus ticked sources
    S->>P: choose_sources pause if nothing ticked
    P-->>S: sources answer
    S->>R: task per organisation, in waves
    R->>R: research_goals, read pages, record_findings
    R->>B: save_research then brief.publish
    R-->>S: ResearchSummary
    AS->>C: save a new organisation in one undoable transaction
    AS-->>S: summary gains auto_save saved or held
    P->>S: asks in chat to save a held organisation
    S->>W: task for that organisation
    W->>P: promote_research pause with questions
    P-->>W: approve with decisions
    W->>C: promote inside one undoable transaction
    W->>B: write fact states back into the brief
    W-->>S: PromotionReport
```

Caption: the main path of an Import turn from sources to catalog. The vault-reader and workbook-reader steps, which run before the researcher, are omitted, and the writer path runs only when a person asks for it in chat (the Review screen saves through `POST /api/ingest/research/{slug}/save` without a subagent). See [Import turn](../workflows/import-turn.md) for the step-by-step flow.

Ordering rules that hold across a turn:

- `choose_sources` comes first and alone, except for a news pull or a `publish_brief` republish. The answer lives only in the checkpoint, as the tool message's artifact (`run_sources.chosen`). Both `task` and `check_changes` are refused until it is answered.
- When the Doc Vault was picked, a `vault-reader` runs before the researcher. It hands back only concept names and ids, never file text, and the researcher is told which concepts are still missing.
  - `app/ingest/reading/vault.py` reads an organisation's private `org-vault` uploads of several types: PDF, Word (`.docx`), PowerPoint (`.pptx`), `.xlsx`, CSV, Markdown/text (`.md`, `.txt`) and PNG, JPEG or WebP images. Each line is cited by a marker: `[vault:<id>#p<page>]` for a PDF page, `[vault:<id>#para<n>]` for a Word paragraph, `[vault:<id>#slide<n>]` for a slide, `[vault:<id>#line<n>]` for a text or CSV line, `[vault:<id>#<sheet>!<cell>]` for a workbook cell and `[vault:<id>#image]` for an image. Any other file type returns a "cannot be read here" message.
  - A text read is capped at 24,000 characters (`MAX_CHARS`), so the text never needs evicting to a file. Continuation uses `start_page`, which counts paragraphs in a Word file, slides in a PowerPoint file and lines in a text or CSV file (a later CSV window repeats the column names). A PDF with no extractable text is reported as probably scanned, never guessed at. An image comes back to the model as the picture itself (a base64 image block, capped at about 3.75 MB), not as text.
  - `save_vault_findings` refuses the whole save unless every finding cites a document in that organisation's vault, by `https://org-vault.sangam.invalid/<id>` URL and its `[vault:<id>#…]` marker. Findings go to `vault_research`, one row per slug, org and day (`ON CONFLICT (slug, researched_on, org_id)`), never to `entity_research`. An NGO save also needs `can_research_org`.
- When the request is about everyone in a staff file, a `workbook-reader` returns the names, and one researcher per name follows.

## The research contract

The researcher's contract is enforced in code, not only in prose. A researcher records as it goes and saves once.

1. **Record as you go.** `record_findings` adds `findings`, `gaps` and `unplaced` items, a few at a time, to a per-run `Draft` (`research/draft.py`) held in a context variable that `ChosenSources` opens for each launched subagent. Each item is validated alone against its concept's model: valid ones are kept, only the refused ones are named in the reply, and a key that is not a field is dropped rather than refusing the item. A fact sent again from the same source replaces its earlier copy (the reply names a replacement that changed values), so nothing recorded is ever sent twice. The draft lives outside the messages, so a summarisation or clearing cannot lose it. It dies with the run: a researcher that recorded but never saved gets `saved: false` in its summary.
2. **Typed findings.** `EntityResearch` (`research/findings.py`, with the per-concept models in `research/finding_types.py`) forbids extra fields. It rejects `complete` with no findings, `partial` or `wrong_entity` with no `stopped_reason`, `complete` or `partial` with an `unknown` kind, and gaps for concepts the kind is not researched for. It requires an NGO's programmes, metrics, contacts and partners to carry `source_type` and `evidence_tier`.
3. **Honest source labels.** `research/source_guards.py` requires a value from an aggregator or from the team's earlier research to be saved as `claimed`. `EntityResearch` runs that check as a validator, so a mislabelled save never reaches the database. The same check re-runs at promotion, and the fact is held if its table cannot mark a value claimed.
   - **Source classes are set by code, never by the model.** `research/source_class.py` classes each finding from its URL: 1 official (`.gov.in`, `.nic.in` or a registry entry), 2 the organisation's own site (a site the research itself vouches for from the site or a trusted source, or the catalog's website for that name and its parent's), 3 a third party. An unknown host is class 3, the weakest registry class on a shared host wins, and a URL the run never opened is class 3. A partner or grant line on an unknown host counts as the recipient's own report (class 2). `draft.restamp` re-stamps the class over whatever the model sent, and `record_findings` refuses a claim only a third party can state with a "Only a third party states these…" reply. Wikipedia never supports a money concept, and identity read from it may give only the name, `founded_year`, `parent_name` and aliases.
   - **What class 3 means at promotion.** Classes gate funders only (only a funder looks up the catalog's own sites). A funder's identity field that only a third party gave is written but recorded in `funders.claimed_fields` with the source's host, so a later record from a stronger source replaces it (`_replaces_claim`). A finding labelled aggregator or prior research that its table cannot mark claimed is held: for an NGO only the `TIERED_ORG_CONCEPTS` carry the mark, so any other concept stays research until a primary source states it. A catalog website that was itself only claimed does not vouch for a domain as the funder's own.
4. **Unanswered fields become gaps.** `contract.unanswered()` (`research/contract.py`) lists each field of the kind's concept list that has neither a finding nor a gap (a hole). Yearly concepts need one per asked fiscal year, defaulting to the most recent three. Identity fields need a value or a gap, a programme with a description and no theme needs a themes gap, and `themes` is required. A save no longer refuses on holes: it writes each as a `not_reached` gap ("Not recorded by the researcher."), downgrades `complete` to `partial`, names them in its reply, and a later top-up asks for them again. A gap whose detail says the figures are "loaded from MCA data separately" is left alone by top-ups (`loaded_from_mca`), and a hole the save itself wrote (`written_by_save`) does not by itself justify a change-check top-up (`Saved.worth_a_run`), though it still counts in `to_try`.
5. **Pull skills.** The researcher reads `/skills/research/<kind>/SKILL.md` for the field list it must answer. Only the researcher sees them. Constraints never live in a skill, because loading a skill is the model's choice.

```mermaid
flowchart TD
    A["save_research called"] --> R{"a research run is open"}
    R -- no --> X0["failed: no research run is open"]
    R -- yes --> K{"NGO and caller neither staff nor steward"}
    K -- yes --> X2["REFUSED: NGO research"]
    K -- no --> M{"NGO and non-staff caller does not steward the matched NGO"}
    M -- yes --> X2
    M -- no --> D{"slug already saved today by someone else"}
    D -- "yes and not staff" --> X4["REFUSED: today's research is on file"]
    D -- no --> W{"wrong_entity or a kind change would erase saved findings"}
    W -- yes --> X5["REFUSED: nothing saved"]
    W -- no --> G["merge the draft over today's row and earlier days' open gaps"]
    G --> V{"EntityResearch validates"}
    V -- no --> X1["REFUSED with problems, refused findings leave the draft"]
    V -- yes --> U["write holes as not_reached gaps"]
    U --> O["upsert entity_research on slug and day"]
    O --> P["brief.publish merges every run into the brief"]
```

Caption: the checks a save passes before it lands. The NGO check runs twice: first on the caller's roles alone (staff or a steward of some organisation), then, once the database is open, against the specific NGO the save resolves to (`_may_research`, which needs `can_research_org` for every organisation row it matches). A `canonical_name` that holds a note is refused first. When a save carries staff-spreadsheet findings, a failure returns only the exception type. A successful reply also lists numbers found only inside quotes, so the researcher can record them as findings and save again, and names cited pages that no tool fetched in this run.

A save upserts `entity_research` on `(slug, researched_on)`. The one row per entity per day is shared, so only staff add to what someone else saved today. `save_research` takes no findings and no `replace` flag: it merges the run's draft into today's row with `brief.merge_findings`, so a second save adds to the first and can never shrink it. That replaces the old rule that refused a shorter re-run unless `replace=true`. A top-up (`research_goals(top_up=<slug>)`) saves under the slug of the research it builds on, starts from the last day's open gaps, and carries earlier private findings forward unchecked. A save also records the snapshot ids of every page and document the run fetched (`source_snapshots`), which is what the change check later compares against.

## Scanned documents (OCR)

`read_document_pages` (and the researcher's PDF reads generally) cannot read a scanned page as text, so `reading/ocr.py` transcribes it with a vision model.

- **Model and switch.** `OCR_MODEL` follows `RESEARCH_MODEL` when blank, `off` disables OCR, and a `compat:` prefixed model is treated as off (it cannot take an image). A page that cannot be transcribed stays unread.
- **Budgets.** Each launched run gets `OCR_MAX_PAGES` (30) pages, opened by `ChosenSources` through `ocr.budget()`. A single `read_document_pages` call sends at most `OCR_PAGES_PER_READ` (10) scanned pages, rendered `AT_ONCE` (5) at a time with a per-page time limit, so a slow file times out a batch rather than the read. Past the cap the reply says the OCR limit is reached.
- **Cache.** Transcriptions are stored on `source_snapshots.ocr` (jsonb) under the file's sha256, one record per page (text, prompt version, time, tokens), so the same scan is never paid for twice. Transcribed pages are labelled "(transcribed by OCR)" in the reply.
- **Search.** `read_document_pages(find=...)` also searches transcribed pages (`_scan_note`), so a lookup over a scanned report spends OCR budget rather than the page-read limit.
- **Failure and top-up.** A page that cannot be read becomes a `blocked` gap. On a top-up, `contract.rescannable` (with the `SCANNED` and `TRANSCRIBED` patterns) decides which of these gaps are worth retrying, alongside gaps the team's own earlier research left.

## The brief is the record

The durable record for an organisation is its **published brief**, a markdown file at `source-archive/entities/<slug>.md` in Supabase Storage. **There is no brief table.** `entity_research` rows are per-run inputs. The brief is what promotion reads.

How `brief.py` works:

- **Hidden fact blocks.** Each fact line carries its typed finding in an HTML comment, `<!-- fact {json} -->`. `--` is escaped so a value cannot close the comment. `record()` reads facts and unplaced facts back from these blocks.
- **Merge by `fact_key`.** `build()` reads the published brief, then merges every research row for the slug on top. A later run replaces an earlier one for the same key unless the earlier source is strictly stronger. Strength (`brief_format.strength`) compares a source that is not a third party (class 3) first, then evidence tier, then confidence. Ties go to the later run. A `wrong_entity` row adds nothing.
- **Unplaced facts.** A fact no field can hold goes in an `<!-- unplaced -->` block under "Stated, but Sangam has no field for it". It exists only in the brief.
- **Fact states.** After a save, `promote()` reports a state per fact. Each state is written back into the fact's block and shown as an "In Sangam:" line. The states are written, confirms, conflicts, waiting, kept, skipped, held and no column. A fact keeps its last state until it is promoted again.
- **Failure behaviour.** If Storage cannot be read, `build()` raises and the existing brief is left untouched. `save_research` still succeeds and reports the brief as unpublished. When Storage is not configured, `publish_markdown` is a no-op. Writing states back after a catalog commit is best-effort, and failure is only logged.
- **Private findings never enter the brief.** Findings whose `source_url` is on the reserved `sangam.invalid` domain (staff datasets and the Doc Vault, recognised by `source_guards.is_private_source`) are filtered out of the brief, and the summary is replaced by a fixed private note.
- **`promotable()`** returns the newest row with every fact the brief holds, or would hold once all runs are merged. It also adds that row's own private findings, which the brief never holds. Findings without a `concept` (the pre-typed shape) are dropped, because nothing could write them.

## Saving and `promote()`

Saving has two entry points. The Review screen calls `POST /api/ingest/research/{slug}/save`. A chat request such as "save X" goes through the catalog-writer and `promote_research`. Both call `save_to_catalog()` in `catalog/save.py`; the tool and route modules only wrap it.

For each organisation, `save_to_catalog()` opens one transaction:

`undo.start` → `promote()` → `_record_save` → `undo.finish`

It retries once on a `UniqueViolation`, which happens when a concurrent save inserted the same row between a look-up and its insert. Storage moves made while the promotion runs (documents renamed to their catalog key) are recorded and their `source_snapshots` keys follow them afterwards, even when the promotion rolls back, because a Storage move is never undone. After commit it writes fact states back into the brief. Without a slug only staff may promote everything. Others must name one organisation. For a non-staff caller `_may_save` also checks the role: any signed-in user may save a funder, but an NGO must already be one Sangam holds (the Sangam team adds new NGOs) and the caller must steward it.

An optional `floor` (used only by auto-save) is checked inside the transaction: if the profile after the write has too small a share of topics with any rows, `SaveRefused` rolls the whole promotion back before it is recorded. MCA filings are linked first (`_link_filings`), so the floor counts them, and a pool save sets `filed_lifts_floor` so filed spend alone may lift it. After the commit a background `_theme_filed` task (limited to `THEME_SECONDS`, 120, with a retag as fallback) themes the linked MCA lines, and `funder_data.sectors.sync` writes the funder's filed-sector clause tags. `_record_save` also finishes a waiting `ngo_pool` row for a saved NGO, as it does a `funder_pool` row for a funder. `autosave()` also takes a `stub` for a placeholder funder from the pool.

`promote()` in `catalog/promote.py` runs in this order:

1. **Source guards** hold findings before any branch runs:
   - Research saved under an older finding shape (below `TYPED_SINCE`) is not promoted at all. Re-running the research is the remedy.
   - Staff-dataset findings need a `[source:…]` cell marker for their own dataset. A figure must also match the cited cell in its unit (`staff_sources.hold_unmarked`, `hold_mismatched`).
   - Vault findings are checked by `vault.hold_at_promote`. For a funder only general facts pass, and for an NGO none do.
   - `source_guards.hold_at_promote` re-checks aggregator labelling.
2. **Kind branch.** `_promote_funder` or `_promote_org`, which reach different tables through different resolvers.
3. **Funder path**, in this order:
   - Resolve the entity, preferring the one an earlier save wrote to. A trigram-only match becomes a question the person answers.
   - Reconcile the record with what the `funders` row's constraints would refuse (a CIN that names a company rather than a foundation, a CIN already held elsewhere, an inverted grant band). Each is reported as held.
   - Resolve the parent company (`_parent`). A parent that is not in the catalog is reported as held, never created.
   - Write the funder, then its tags.
   - Write a `documents` row for every public source a fact cites. A dry run skips this, because archiving moves storage objects that no rollback undoes.
   - Write the CSR years.
   - Write programmes parents-first.
   - Write the facts in `WRITE_ORDER` (`csr_spend`, `footprint`, `stated_geography`, `partner`, `programme_spend`, `metric`, `contact`, `rfp`, `eligibility_guideline`).
   - Write `document_links` and link the research row to the funder (both skipped in a dry run).
4. **NGO path** (`_promote_org`). Same shape, with differences:
   - It has no parent step: an NGO carries no parent link (`_promote_org`'s docstring says so), so unlike a funder it is never held for a missing or look-alike parent. The researcher is not asked for `parent_name` of an NGO (`contract._NOT_ASKED_OF["org"]` is `lenses` and `parent_name`).
   - It reconciles aliases so a spelling another organisation already answers to is held rather than shared.
   - After writing the org it links funder partner lines that already named it.
   - It writes tags, documents and programmes, then facts in `ORG_WRITE_ORDER` (`org_identifier`, `org_financials`, `org_location`, `metric`, `contact`, `partner`), then `document_links`. There is no CSR-year step, and every finding carries a tier.
   - `gate` is set to `None` for orgs. They keep fill-blanks with evidence-tier ranking and report conflicts, and a name resembling a stored NGO becomes a Review question.
5. **Settling.** Every fact ends in exactly one state. `unsettled` assigns "no column" or "held" with a reason to any fact no writer reached. Nothing is dropped silently.

## Auto-save

Scout saves a new organisation by itself as its researcher returns. The pieces are the `AutoSave` middleware on the supervisor (`app/ingest/middleware.py`), `autosave()` in `catalog/autosave.py`, and the `entity_research.auto_save` column added by migration 0066 (`{outcome: saved | held, reason, at}`, NULL when it never ran).

- **When it runs.** Only if `SCOUT_AUTO_SAVE` is on (default) and the caller is a signed-in user, for a `task` call to the `entity-researcher` whose summary says `saved: true`. `autosave()` returns nothing, and the summary is left alone, when there is no research row or the newest row was already saved since it was researched (`saved_since_research`), whether by a person or an earlier pass. Any exception is logged and swallowed: the research is already saved and Review still offers it.
- **What it decides.** A dry run (`Gate(plan=True)`) first. A new funder or NGO is saved. An organisation Sangam already holds (a funder with an entity id, or an NGO whose match is `MERGEABLE`), research of an unknown kind, or a funder whose parent only resembles a stored name is *held* with a reason. A funder whose parent Sangam does not hold at all is saved without the parent link, and the outcome says so.
- **Close names.** If the plan stops on a close-but-not-exact name (a case 4 question), one identity-model call (`catalog/identity.py`, `IDENTITY_MODEL`, blank follows `RESEARCH_MODEL`, `off` holds every close name) compares the research with each candidate row, using public findings only. `DIFFERENT` from every candidate answers the question "new" and the save proceeds. `SAME`, `UNSURE`, a failed call or an off setting holds it for a person, so a close name is only ever saved as new on a positive judgement. `identity.py` also has name-only prompts (`NAME_PROMPT`, `NGO_NAME_PROMPT`: same, related, different or unsure, with `NAME_ONLY_REJECT` = 0.9) and `against_all` for checking several candidates at once; `decide` scores each verdict as `identity_verdict` in Langfuse.
- **The floor.** The save runs through `save_to_catalog(..., floor=AUTO_SAVE_FLOOR)` (default 0.30). If fewer than that share of the entity's topics hold anything after the write, the transaction rolls back and the outcome is held with a "N% complete" reason.
- **The result.** The outcome is stored on the research row and added to the researcher's summary as `auto_save` (`outcome`, `reason`, `note`), which the supervisor reports ("Saved to Sangam automatically." or "Held for Review: <reason>"). The coverage view and the [funder pool](funder-pool.md) job read the stored outcome. A saved organisation is an ordinary promotion, so staff can undo it like any other save.

`test_autosave.py` covers the floor, each held case, the model's three verdicts, private findings never reaching the model, and the middleware wiring (it sits before `ChosenSources` and is absent when the setting is off).

## The writer and its Gate

`catalog/writer.py` (with `writer_funder.py` and `writer_org.py`) is the only place Import writes, always with fixed SQL. It never overwrites a stored value with `NULL`. A funder's updatable columns are an explicit list, so hand-vetted columns are left alone.

When a `Gate` is set, every funder write falls into one of five cases:

| Case | Situation | Outcome |
|---|---|---|
| 1 | Same value | Counted as `same`, nothing to do. |
| 2 | Same row, source as recent or newer | Updates without asking. |
| 3 | Same row, older or undated source | Asks the person: update or keep. |
| 4 | Close but not exact name (checked by `close_names` against `CLOSE_MATCH` tables) | Asks the person: update, new or skip. |
| 5 | Nothing close | Inserts without asking. |

A change confined to provenance columns (`NOT_FACTS`) is the same fact re-read and never a question. Question ids are hashes of the case, table and named key, leaving out the `funder_id` and `program_id` that a plan has not written yet. An answer therefore survives between the plan and the apply, even when a programme only has a real id at apply time. `Gate(plan=True)` writes nothing. `compare_with_catalog`, `coverage_report` and the review card use it for dry runs. Unanswered questions are held, not saved.

## The matcher

`catalog/matcher.resolve_funder` tries, in order: foreign registry ids (`external_ids`, for example an EIN), CIN, exact name, alias, name variants, website domain, and finally a fuzzy name step. A CIN or registry-id hit counts only if the names also look like the same organisation, because filings attach to a parent (CIN blocking also applies to the fuzzy step through `other_company`). The website step has the same requirement, since a company and its foundation can share a site. A name or alias that two funders share resolves neither and falls through to the fuzzy step.

Boilerplate and trigram are not separate lookups: both come from one scored pick over candidate names (`pick(by_name(...))`). The score weights rare words, so words common to many names count for little. A leader that reaches `LINK_SCORE` (0.85) and leads the runner-up by `LINK_LEAD` (0.08) is reported as `boilerplate` and merges. Anything weaker that reaches `HOLD_SCORE` (0.4) is a `trigram` proposal, which only becomes a Review question. No step after the ids resolves to a funder already registered under a different number in a one-number registry (`ONE_NUMBER_KEYS`: `ein`, `uk_charity_no`, `oscr_no`, `rsin`); such a funder is only proposed, so a person decides.

Five match methods resolve and merge: `MERGEABLE` in `promote_records.py` lists `identifier`, `exact`, `alias`, `boilerplate` and `website`. Name variants such as a parenthetical abbreviation report as `alias`. A trigram match only proposes, and a person accepts it as a Review question. `resolve_org` follows a similar ladder (identifier, exact, alias, variants, website, then a normalised name-or-alias step before the same scored boilerplate and trigram pick). Its identifier step skips `reg_no` because state-society registration numbers repeat across registrars, and its website step does not repeat the same-organisation check. Names compare on their distinctive core after dropping words such as "Limited" and "Trust". A single-token core is not enough to treat two foundations as the same, so a company-versus-foundation difference is respected.

## Geography

`geography.py` resolves state and district names against a closed list: 28 states and 8 union territories, and the LGD districts seeded in `locations`. It is never allowed to invent a district.

- An unknown state is refused with a reason.
- A district with no state is refused.
- A district matches by normalised name, then alias.
- A near match is taken only when it clears `NEAR_FLOOR` (0.4), leads the runner-up by `NEAR_MARGIN` (0.15) and agrees on direction and size qualifiers such as north, rural and urban. Otherwise it is held for a person, and the reason names the alias CSV to extend.
- The only rows it may create are the country and a canonical state, and only under a real write. A preview returns `-1` instead.

## Undo and delete

`catalog/undo.py` is staff-only, and the routes enforce that.

- `start` inserts a `promotions` row and sets `sangam.promotion_id` for the transaction, which turns on the write log. Database triggers record `catalog_writes` only while it is set. `finish` stops logging and deletes the promotion if nothing was written.
- `undo()` replays `catalog_writes` newest first, in one transaction. It deletes inserted rows and restores updated rows from their logged `old_row`.
- It **refuses the whole undo**, returning HTTP 409 and changing nothing, if any row differs from how the save left it, is now referenced elsewhere, or sits in a table outside `LOGGED`. `LOGGED` lists 19 tables. Rows are compared as `jsonb` in SQL because a round trip through Python would turn numerics into floats.
- Undoing a creation unlinks `entity_research.resolved_funder_id` or `resolved_org_id` first, and clears `saved` once no live save of that research remains.
- A save also finishes a waiting [funder pool](funder-pool.md) row: `_record_save` in `catalog/save.py` sets a `funder_pool` row with `ingest_status = 'not_saved'` and the matching `research_slug` to `done` and links its `funder_id`. Undo reverses this. Undoing the insert of a funder sets a `done` pool row for that `funder_id` back to `not_saved`, and undoing any promotion resets a `done` row for the slug once no live save of that slug remains (this covers a save that only merged into an existing funder). The pool row's `last_error` then reads "the save that made its funder was undone".
- An undo of an `orgs` insert sets a `done` `ngo_pool` row back to `not_saved` and a skipped one back to `pending`, the NGO counterpart of the funder-pool reset. After a successful undo the route calls `sectors.resync`. `undo.resume` lets later writes of the same save (for example the background MCA theming) be logged under an already committed promotion, so they are undone with it.
- `delete_research` removes the `entity_research` and `vault_research` rows for a slug, but returns `None` while a save of it stands, so a save must be undone before the research is deleted.

`test_import_undo.py` (an integration test against the database) covers this: a logged save then its undo, the funder-pool row going `done` on a save and back to `not_saved` on undo (also for a save that merged into an existing funder), refusal when a row changed since, restoring an update, a replaced line coming back with its id, a research tag the retag marked "stated", amounts too precise for a float, writes outside a save not being logged, a save that wrote nothing leaving no promotion, and a save from the screen being logged and undone.

## Access

Import is for Sangam staff and for stewards of an organisation. Within that group, some routes and tools are staff-only. For wider context see [Auth, roles and RLS](auth-roles-rls.md).

- **The Scout gate.** `require_scout` (`app/core/security.py`) returns 403 ("Scout is for stewards and Sangam staff") unless the caller is staff or steward of at least one organisation. It is a router-level dependency on every `/api/ingest` route, and `AGENT_ACCESS` in `app/core/lifespan.py` pairs it with `chat_access` for the `/ingest` agent endpoint. A signed-in member or admin who is not a steward therefore cannot reach Import at all. Ask uses `ask_access` instead, and its SQL runs as the caller.
- **Owner pool and `chat_scope`.** Agent tools run on the owner pool, so Postgres RLS does not apply. `chat_access` sets a `chat_scope` context variable holding a `CallerScope` (staff flag, org roles, steward list). `ingest/caller.py` reads it, and outside a chat request it yields a caller with no access. Each tool checks the scope itself:
  - `staff_only(tool)` returns a `REFUSED` string for `run_import_now`, `plan_import`, `import_run_summary`, `pending_resolutions`, `read_source_rows`, `read_workbook`, `publish_brief`, `check_changes` and `record_registry_check`.
  - `can_read_org` gates Doc Vault tools. A file the caller cannot read gets the same answer as a file that does not exist.
  - `can_research_org` gates NGO research and saves to stewards and staff. Other roles research funders only.
  - `can_save_funder` needs a signed-in user.
- **Private findings are stripped for non-staff.** Staff-spreadsheet and vault findings are removed from research rows by `without_private` and are never rendered into the brief, which replaces the summary with a fixed private note when a run read private sources. `save_to_catalog` and the review, coverage and save routes read rows through the same caller-scoped `research_rows` filter, and a vault finding is visible only to a caller who can read that organisation.
- **Staff spreadsheets and Doc Vault.** Staff picks are refused for non-staff in `choose_sources`. Vault picks must belong to an organisation the caller can read and must exist in that organisation's vault. `RunSources` further limits reads to the picked ids.
- **Egress.** `reading/access.check_url` runs before every research read and is never raising. In order:
  1. http(s) scheme only.
  2. No URL credentials.
  3. `private_address_refusal`, which blocks private, loopback, link-local and metadata addresses before and after DNS.
  4. The source registry's access rule. A held source is a dead end, and the message tells the agent not to look for another route.
  5. `robots.txt`. A 4xx response means no restrictions, and a 5xx response or failed load is unreadable, which reads as no rules (the URL is allowed), except that a path-scoped source is refused and an unclassified host is recorded in `ingest_source_proposals` with `robots_result='unreadable'` for a person to classify. A fetch the egress guard refused yields a parser that disallows everything. An unreadable result is retried after 600 seconds, and a load is attempted twice (the second time with a 5-second timeout).
  
  `robots.txt` itself is fetched with `guarded_client`. Page and document downloads (`reading/fetch.py`, shared with the change check) use a client whose request hook runs `check_url` on every redirect hop before it is followed, and a read that starts on a path-scoped source must stay on that source's allowed paths. Hosts that are readable but unclassified are recorded in `ingest_source_proposals`, best-effort. Newly read pages and documents are archived to the `source-archive` bucket and recorded as versions in `source_snapshots`, so a later change check can tell what changed; private staff and vault sources are never snapshotted.

  `fetch.py` also protects a run from slow hosts. A host that times out twice within an hour (`SLOW_AFTER` = 2, `SLOW_FOR` = 3600 seconds) is skipped for the rest of that hour. A document download is limited to 90 seconds without progress, a 20 KB/s trickle floor and 600 seconds overall. A 404 or 410 reply includes the site's home-page links so the researcher can find the moved page. In a top-up, pages already read return `ALREADY READ`. A PDF is fingerprinted by its text, or by its bytes for scans and files over 100 pages.
- **Routes.** Behind the Scout gate, `overview`, `research` list, review, coverage and save use `request_scope` and are scoped to the caller. A non-staff list sees only what the caller saved plus research on NGOs they steward, with private summaries replaced and `promotion_id` and `saved_by` blanked. `overview` returns the whole Import page in one request and gives non-staff empty sources, runs, queue and proposals. The source registry (`/sources`, `/proposals`), runs, queue, workbooks list, undo and research delete are `require_staff`. Only staff receive a `promotion_id` from a save. A refused save is HTTP 403. `POST /queue/{id}` lets staff answer one name waiting for review (same or different). The chat side also has `GET /threads` and `GET /threads/{id}/messages`, which answers 404 unless the id starts with `import-`.

## Mid-run status questions and housekeeping

- **`POST /api/ingest/threads/{thread_id}/ask-live`** answers a question asked while a run is still going. `live_status.answer` reads the run's checkpoint (the request, ticked sources, launched researchers, their returns and the todo plan), the caller's research saved since the run began, and the Working board's per-researcher counts, then asks the utility model for a `status` or `instruction` reply using `prompts/live_status.md`. It never touches the running graph, and it is limited to the caller's own `import-` threads (the route checks `can_open` and answers 503 when the graph is not loaded).
- **`python -m app.ingest.reshelve`** (dry run by default, `--yes` to move) renames archived documents from their fetch-time key to the catalog name `funders/<slug>/<year>-<filename>`, reusing `catalog/promote_documents._shelve`. It catches objects archived before promotion learned to rename them, only touches objects the catalog's `documents` rows cite (skipping keys already under `funders/`), and with `--yes` updates `documents.storage_path` and the matching `source_snapshots.archive_key` in one commit so the change check can still load the old text.

## Doc Vault uploads

What the `vault-reader` reads is put there through `backend/app/api/routes/documents.py`, which is not part of the agent graph. An upload is three calls, none of which carries the file through the API:

1. `POST /api/documents/uploads` checks the extension against `storage.VAULT_TYPES` (415 otherwise), then that the caller may act on the organisation (`repo.org_id_for_member(..., write=False)`: a member, a steward or staff). "No such org" and "not your org" give the same 403. It returns a signed upload URL into the `org-vault` bucket, valid two hours.
2. The browser uploads straight to Storage.
3. `POST /api/documents` records it. The `storage_path` must be a vault key inside the caller's own org folder, must not already be recorded (409) and must exist in Storage (404). The route downloads the object (up to the 50 MB bucket ceiling) to hash it, and `_bytes_match` checks the leading bytes against the extension. On a mismatch it deletes the object and answers 415. Text is extracted by `_extract` (see below) and NUL bytes are stripped before `repo.insert_upload` writes a private `documents` row with `status='received'`.

`GET /api/documents/{id}/file` mints a 10-minute signed link only for a document the caller can read, and only if the stored path lies in the row's own org folder. Otherwise one 404 covers "missing" and "not yours". `DELETE /api/documents/{id}` is staff-only. `repo.delete_vault_upload` deletes the row first so foreign keys are checked, refuses with 409 when chunks, extraction logs, `document_links` or a proposal draft still reference it, then removes the file inside the same transaction. A failed file delete rolls the row back (502). A commit that fails after the file is gone is a 500, and deleting again finishes it.

`backend/tests/test_vault.py` covers these: signed URLs and membership, the byte-signature check, files already recorded never being removed, the delete-ordering failure cases, and steward-read versus member-write.

## Office text extraction

`app/ingest/office.py` no longer exists. The text helpers now live in `app/core/extract.py` (pure bytes to text: PDF, Word, Excel, PowerPoint and text files) and are shared by several callers:

- **Document upload.** `_extract` in `app/api/routes/documents.py` uses `extract.docx_paragraphs` (paragraphs, with each table row as `a | b | c`, in document order), `extract.pptx_slides` (each slide under a `## Slide n` heading), `extract.xlsx_markdown` (each sheet as a heading plus its first `SHEET_ROWS` = 200 rows) or `extract_pdf_text` to fill `content_md` for a new upload. CSV, text and image uploads get no `content_md`. A damaged file leaves the text empty and the upload is still stored with its hash. Before extracting, the route checks that the file's leading bytes match its extension (`_bytes_match`) and refuses a mismatch with 415.
- **Vault reading.** `vault.docx_text` and `vault.pptx_text` number `docx_paragraphs` and `pptx_slides` for citation, and `vault.plain_text` numbers a text or CSV file's lines (`extract.text_lines` splits any line over 2,000 characters). Workbooks go through `staff_sources` rendering with a `vault` marker, so the vault-reader can page past the 200 rows an upload keeps. `vault.pdf_text` uses `extract_pdf_text`.
- **Researcher downloads.** `read_document_pages` uses `extract.docx_range` for a downloaded Word file and `extract_pdf_text` for a PDF. Its `find` argument (`extract.find_in_docx` and `find_in_pdf`) lists only the page or paragraph numbers that name any of the `|`-separated terms, and spends none of the reading limit.

## Skills

Skills live in `app/ingest/skills/` and ship with the code. The backend is a `CompositeBackend`: virtual state for everything, real disk for `/skills/` alone, in `virtual_mode` so path traversal cannot read the host.

- **What to pull** is `research/funder-intake-research` and `research/ngo-credential-research`. Only the researcher sees them, and a test pins the set.
- **What to produce** is `entity-record`, `funder-scan-for-fundraisers` and `ngo-brief-for-funders`.
- **What the catalog did** is `catalog-mapping` and `catalog-write-report`.

The supervisor indexes five skills. The subfolder keeps the pull skills out of its listing.

## Unfinished and stale

The shipped history is in [the changelog](../../docs/CHANGELOG.md); its "Not finished" table (rechecked against the current file) lists what is left. The Import-related rows, all still open:

- The researcher-contract plan (`2026-10-13-import-researcher-contract.md`) shipped M1–M4. **M5**, a backfill of two organisations on staging, is not done.
- The programme-themes plan shipped steps 1–4. Step 5, `write_funder_tags_from_programs` (PR #172), is unmerged.
- `2026-10-09-import-guided.md` shipped in #130, but its review follow-ups list is still open.
- The RFP Watch plan's staging exit gates are unfinished (see [RFP Watch](rfp-watch.md)).
- The access plan shipped Phase 1; Phase 2 is not done. **The changelog row is stale on one point.** It says Ask's SQL and Import still run on the owner pool, but `ask_access` now sets `agent_caller`, so Ask's SQL runs as the caller. Import deliberately keeps the owner pool, because it writes the catalog. This is why every Import tool checks scope itself.
- `docs/INGEST.md` is out of date on the record (brief, not one row), the pauses, the tool modules (five), `StaffLastLock`, who may use Import (staff and stewards, via `require_scout`, not any signed-in user), the researcher's order, the matcher order, districts, the NGO path, undo's table count, the `/ingest` endpoint wiring, the source count (80, not 79) and the known gaps (the registry-check tool and `csr_sector_id` now exist). It also predates the module split described at the top of this page, and its header line that `contract.py` refuses a field with neither finding nor gap is itself behind the code: a save now writes such a field as a `not_reached` gap. It does not mention `record_findings`, auto-save, `check_changes` or the identity check.

## Where to change things

- **A supervisor or subagent tool.** Add the function in `app/ingest/tools/`, register it in `TOOLS` or a subagent's tool list, and name it in `instructions.md` or the subagent prompt. Update the literal tool-set tests in `test_ingest.py` and `test_harness.py`.
- **A new concept or field.** Edit `research/finding_types.py` and `research/expectations.py`, then add a branch in `brief.headline`, a record type in `CONCEPT_RECORDS` (`catalog/promote_records.py`) and a writer in `catalog/writer*.py` and `catalog/promote_facts.py`.
- **A new logged table.** Add it to `catalog/undo.LOGGED` together with the migration's trigger.
- **Auto-save behaviour.** The held-or-saved decision is `catalog/autosave._plan`; its knobs are `SCOUT_AUTO_SAVE`, `AUTO_SAVE_FLOOR` and `IDENTITY_MODEL` in `app/core/config.py`. Anything a person must judge should be held there, never saved.
- **What a researcher records.** A new concept needs a model in `research/finding_types.py`; `record_findings` and `save_research` pick it up through `FINDING_MODELS`.
- **Middleware every agent shares.** Change `app/agentkit/`, and remember Ask and Sangam Pitch pick it up too.

Related: [Source checks and refresh](source-checks-and-refresh.md), [Funder pool](funder-pool.md), [Funder data pipelines](funder-data-pipelines.md), [Data and migrations](data-and-migrations.md), [Media and signals](media-and-signals.md), [Testing overview](../testing/overview.md).
