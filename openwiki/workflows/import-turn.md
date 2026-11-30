---
type: workflow
title: "One Import Turn: choose_sources to Undo"
description: End-to-end trace of a Sangam Import (Scout) turn. It runs from the choose_sources pause through research, save_research refusals, brief publish, the Review save transaction and promote, to staff undo. It lists the refusal points, the pauses, the fact end-states and the unfinished work.
tags: [import, scout, ingest, workflow, brief, promote, undo, human-in-the-loop, doc-vault]
sources:
  - id: openwiki-source-ca736c25c2a1bb0e95531706
    resource: repo://backend/app/api/routes/documents.py
  - id: openwiki-source-11c734346bddf773fd80ed0e
    resource: repo://backend/app/api/routes/ingest.py
  - id: openwiki-source-70be5aeaef490fac42ba29bb
    resource: repo://backend/app/core/extract.py
  - id: openwiki-source-62958d5b14b0717233a7ec0b
    resource: repo://backend/app/ingest/agent.py
  - id: openwiki-source-7808196f4aecdc53b9018ae9
    resource: repo://backend/app/ingest/brief.py
  - id: openwiki-source-23397c01122692b0ff662a58
    resource: repo://backend/app/ingest/caller.py
  - id: openwiki-source-9a6e6a4e4a7cd8031491ea8d
    resource: repo://backend/app/ingest/catalog/promote_records.py
  - id: openwiki-source-da7e5350451b140c7b43eda3
    resource: repo://backend/app/ingest/catalog/promote.py
  - id: openwiki-source-538e8da8e6d92b2f24b1a6fa
    resource: repo://backend/app/ingest/catalog/save.py
  - id: openwiki-source-37b999e1f6fb5c4cc27629cd
    resource: repo://backend/app/ingest/catalog/undo.py
  - id: openwiki-source-d96fe024756d0266f03328b8
    resource: repo://backend/app/ingest/instructions.md
  - id: openwiki-source-7d480e75db10aae51a0f227b
    resource: repo://backend/app/ingest/middleware.py
  - id: openwiki-source-3ff01b6e5aef20180dad167e
    resource: repo://backend/app/ingest/reading/fetch.py
  - id: openwiki-source-275d63cdc3d02cb975946728
    resource: repo://backend/app/ingest/reading/run_sources.py
  - id: openwiki-source-1de5a3e7ed2a11b942a4a84a
    resource: repo://backend/app/ingest/reading/vault.py
  - id: openwiki-source-ae8240491438531c1c77eff2
    resource: repo://backend/app/ingest/research/contract.py
  - id: openwiki-source-789a5b7415ab1639df080158
    resource: repo://backend/app/ingest/research/draft.py
  - id: openwiki-source-8d058a807561f7beb9335f26
    resource: repo://backend/app/ingest/research/judge.py
  - id: openwiki-source-5ca431fb0f110b9a36d2d445
    resource: repo://backend/app/ingest/tools/catalog_tools.py
  - id: openwiki-source-2df755596e53353deddeb8d3
    resource: repo://backend/app/ingest/tools/pipeline_tools.py
  - id: openwiki-source-51e6adf4243b3601b40e5803
    resource: repo://backend/app/ingest/tools/research_tools.py
  - id: openwiki-source-01018d1868720c2e42fdafe4
    resource: repo://backend/app/ingest/tools/vault_tools.py
  - id: openwiki-source-5ff63cf3bcc0508701587aa2
    resource: repo://backend/tests/test_import_undo.py
  - id: openwiki-source-77a336ada304965e7aa89c22
    resource: repo://backend/tests/test_storage.py
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-0dfdf56fde3506372cfb1133
    resource: repo://docs/features/2026-11-26-researcher-saves-as-it-goes.md
  - id: openwiki-source-d6037beaa11ae38e613a17e5
    resource: repo://frontend/features/ingest/components/ImportApproval.tsx
  - id: openwiki-source-bf630aa6c5a52f454e55b12d
    resource: repo://frontend/features/ingest/components/ScreenReview.tsx
  - id: openwiki-source-bd46ad9eddc92ab8d716768e
    resource: repo://frontend/features/ingest/ImportView.tsx
  - id: openwiki-source-43adf5265fe8e731c1f8b3a1
    resource: repo://frontend/features/ingest/lib/access.ts
  - id: openwiki-source-90816ca6a54766af00a876ed
    resource: repo://frontend/features/ingest/lib/composePrompt.ts
  - id: openwiki-source-816413157b8843ac76fe4f8f
    resource: repo://frontend/features/ingest/lib/saveActions.ts
  - id: openwiki-source-f664951b6aca64864b5843f3
    resource: repo://frontend/features/ingest/lib/staffActions.ts
  - id: openwiki-source-9e86dbac2cec46334e85282e
    resource: repo://frontend/features/ingest/ScoutChat.tsx
generated: { by: "openwiki/0.7.2", at: "2026-11-30T16:33:31.550Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-11-30T16:33:31.550Z
---

# One Import Turn: choose_sources to Undo

Sangam Import (on screen: Scout) researches one funder or NGO per subagent, stores cited findings, merges them into a per-organisation **brief**, and only later moves the brief into catalog tables. This page follows one organisation through that path in order. It marks every place where the turn is refused or pauses for a person. For the agent roster, roles and RLS, see [Sangam Import / Scout](../architecture/sangam-import-scout.md), [Auth, roles and RLS](../architecture/auth-roles-rls.md) and [Frontend](../architecture/frontend.md). For the catalog tables that `promote()` writes, see [Data and migrations](../architecture/data-and-migrations.md).

The central idea is that **research and catalog are two separate steps**, and the **brief is the record that sits between them**. The researcher collects findings as it goes (`record_findings`) and `save_research` writes them once (`entity_research` row plus the brief). Only `save_to_catalog` writes catalog rows, and it reads the brief, not one research run (`brief.promotable`). That is why the published brief matters beyond display: it is the record promotion reads, so a fact that never reaches it is not what a save sees. The news and open-calls pulls are a separate branch of `run_import_now` that skips this path; see [Side branch: the open-calls pull](#side-branch-the-open-calls-pull-funder_calls).

## The turn at a glance

```mermaid
sequenceDiagram
    participant P as Person
    participant S as Supervisor
    participant R as entity-researcher
    participant SR as save_research
    participant B as Brief in source-archive
    participant RV as Review screen or catalog-writer
    participant SC as save_to_catalog
    participant DB as Postgres catalog

    P->>S: message plus ticked sources
    S->>P: choose_sources pause, only if nothing ticked
    P-->>S: answer is the run's sources
    S->>R: task per organisation
    R->>R: pulls only chosen sources
    R->>R: record_findings, a few at a time into the Draft
    R->>SR: save_research, no findings argument
    SR-->>R: REFUSED, record the missing items and save again
    SR->>DB: merge into today's row, upsert entity_research on slug and day
    SR->>B: merge and publish brief
    P->>RV: Review, answer questions, save
    RV->>SC: slug and decisions
    SC->>DB: undo.start opens promotion
    SC->>DB: promote reads brief.promotable
    SC->>DB: record_save on research row
    SC->>DB: undo.finish keeps or drops promotion
    SC->>B: write fact states back
    P->>DB: staff undo promotion
```

*Order of one turn: sources are chosen, the researcher saves findings (with refusals), the brief is published, the save transaction runs, and staff may undo.*

## 0. Opening the Import screen

Before any turn, `ImportView` loads its panels with a single `GET /api/ingest/overview`, because separate calls could each land on a cold backend instance. The route (open to staff and stewards through `require_scout`) returns the caller's memberships, their research list (25 rows), and their Doc Vault files. For staff it also returns the source registry, recent runs, the name queue and source proposals. Anyone else gets those four as empty lists.

- **Role decides what is shown.** `accessOf(o.me)` derives staff and steward access, and until the overview answers the screen uses `NO_ACCESS`, so nothing can be run. "Team tools" (sources, run history, proposals) render only for staff.
- **Research list scope.** Staff see every row. Anyone else sees what they saved plus research on NGOs they steward, with private sources dropped from `sources_read`, a summary written from private findings replaced by `PRIVATE_NOTE`, and `promotion_id` and `saved_by` blanked (`_public`).
- **Vault listing is best-effort.** `_vault` lists up to 100 documents per membership organisation and keeps only private ones (`is_public` false, with an org). If listing fails it logs a warning and returns an empty list, so Import still opens without Vault files. These files feed the sources card.
- **Spreadsheet card.** `GET /api/ingest/workbooks` (staff only) lists `.xlsx` files so the card can show them at the first pause. It accepts only the `staff-sources` bucket, the same rule `choose_sources` applies to a pick, and answers 422 for any other bucket.
- After an undo or delete, `ImportView` reloads only the research list (`/api/ingest/research?limit=25`), not the whole overview.

## 1. choose_sources: the first pause

- The supervisor must call `choose_sources` first and alone (`tools/pipeline_tools.py`). It takes `web`, `library`, `vault_org`, `vault_docs` and `staff_paths`. The result is an artifact that `Sources` (in `reading/run_sources.py`) turns into the run's allowed sources. The person's answer replaces the model's proposal.
- **When it pauses.** `INTERRUPT_ON["choose_sources"]` has a `when=ask_for_sources` condition. The sources ticked in the right rail go out as AG-UI context (`ScoutChat` sends it under the description "Sources the person ticked for this Import run", which `middleware.TICKED_SOURCES` matches). If any of web, library, vault documents or staff paths were ticked, `TickedSources` appends a note and rewrites the model's `choose_sources` arguments to exactly the ticks, so **no card shows**. With nothing ticked, the run pauses on `SourcesCard`, and the person can approve, edit or reject.
- **Refusals inside the tool:**
  - staff spreadsheets requested by a non-staff caller;
  - Doc Vault files the caller cannot read, or that are not in that org's vault;
  - nothing chosen at all.
  
  Each returns `REFUSED:` with no artifact, so the choice stays unanswered. Staff paths are validated and registered as `documents` rows.
- **Reject means web only.** `chosen()` in `reading/run_sources.py` reads the latest `choose_sources` ToolMessage. An artifact gives that `Sources`. An error status (the person rejected the card) gives `WEB_ONLY`. No answer yet gives `None`. The answer exists only in the checkpoint's messages.
- **Enforcement is two-sided.** `ChosenSources` (`ingest/middleware.py`) on the supervisor refuses every `task` call until the choice is answered, failing closed on unreadable state. It also refuses `check_changes`, the one supervisor tool that fetches the web, until the choice is answered and includes public websites. It sets the `CURRENT` context variable around each subagent, and opens that subagent's snapshot list and findings Draft (see [Research](#2-research)). `RunSources` is in the middleware stack of the entity-researcher, workbook-reader and vault-reader (`build_ingest_agent`); the catalog-writer has none, because it holds no pulling tool. Each refuses any pulling tool outside the choice:
  - web tools when web is off;
  - library tools when library is off;
  - `read_source_rows` and `read_workbook` unless `documents=` is a subset of the picked spreadsheets;
  - vault tools outside the picked files (`list_vault_documents` with none picked, `read_vault_document` or `read_org_file` for any other id).
  
  Only `PULLING` tools are ever refused. A subagent outside a `task` has `CURRENT = None` and reads nothing.

## 2. Research

The supervisor plans (`write_todos`), reads `funder_dossier` to see what the catalog already holds, and launches one isolated `entity-researcher` per organisation, in waves bounded by `MAX_PARALLEL_RESEARCH`. If vault files were chosen, a `vault-reader` runs first. If workbooks were picked, a `workbook-reader` returns the names so that one researcher per name can follow. See [Sangam Import / Scout](../architecture/sangam-import-scout.md) for the roster. The research-specific mechanics are:

- **Change check first (staff).** For an organisation Sangam researched before, the supervisor calls `check_changes(name)` before launching anything (`instructions.md`, step 2b). It is free, staff-only, and needs the web tick (see above). It ends in a `NEXT:` line: no researcher when nothing changed and nothing is open, one researcher told it is a **top-up** (`top_up=<slug>`, passed to `research_goals`) when fields or gaps remain, or a full research when the site was rebuilt or the match was the wrong organisation. A top-up builds on the saved research, and pages it already read answer `ALREADY READ`. The pipeline is in [Change Check](../architecture/change-check.md).
- The researcher's tools are `research_goals`, `funder_dossier`, library, workbook-row, web and PDF readers, `record_findings` and `save_research` (`RESEARCHER_TOOLS`). It has no catalog-write tool.
- **Every web read is gated.** `read_page` and `fetch_document` run through `reading/fetch.py`, where `check_url` (source registry plus robots) runs before the fetch and an httpx request hook (`_client`) runs it again on every redirect hop. A `REFUSED:` there is final. `search_public_sources` marks hits `READABLE` or `HELD` (a check per hit), and a held hit is a dead end.
- **Archiving.** `read_page` and `fetch_document` archive what they read to the `source-archive` bucket and record a snapshot. Later, `promote()` turns each cited source into a `documents` row from that archive.

### Saving as it goes: record_findings and the Draft

The researcher does not send one large payload at the end. It calls `record_findings(findings, gaps, unplaced)` a few items at a time, as it reads (design: `docs/features/2026-11-26-researcher-saves-as-it-goes.md`).

- **The Draft.** Accepted items go to a per-researcher `Draft` held in the `draft.CURRENT` context variable, not in the message history. A summary or a cleared tool result therefore cannot lose them. `ChosenSources` opens the Draft (beside the snapshot list) around each launched subagent. The Draft lives in memory for the run, so a crash loses what was recorded.
- **Each item is checked alone.** A valid item is kept, an unknown key is dropped and named (never refused), and the reply lists only the refused items, so only those are sent again. A fact sent again from the same source and key replaces its earlier copy, and the reply names a replacement that changed its values. A JSON string is parsed where it only has surplus closers or a split URL.
- **Gaps** are `not_stated`, `blocked` or `not_reached`, each with a reason. A gap the save's kind is not researched for is dropped.
- **The summary's counts come from code.** On the way out `ChosenSources` rewrites `fact_count`, `concepts_found`, `saved` and `entity_kind` in the researcher's `ResearchSummary` from what `save_research` actually stored. If findings were recorded but no save succeeded, the summary says `saved: false` and that the draft died with the run, so the supervisor never claims a row that does not exist.

### Researcher middleware

The researcher's middleware stack (`build_ingest_agent`, classes in `ingest/middleware.py`) holds:

- `RunSources` and the staff-last lock (`StaffLastLock`: once `read_source_rows` has run, only an allowlist, `OPEN_AFTER_STAFF`, of non-outbound tools stays open, so an injected instruction cannot carry a staff row out in a URL), failing closed on unreadable state.
- `SaveRefusal`, which now applies only to `save_vault_findings` (the `SAVE_SCHEMAS` table). It shortens a refused vault save to a list of fixes and parses a payload sent as a JSON string. `save_research` takes no findings, so it needs neither.
- An optional `ReadingLimit` (researcher only) and model-call limit, both unset by default (`research_page_limit`, `research_model_call_limit`), and model fallback.
- `EscalateAfterFailedSave`, which moves the rest of the run to the strong model after two **content** refusals counted in the Draft (`ESCALATE_AFTER = 2`). A format slip never escalates, and neither does the expected "record the missing fields" refusal.
- `ResearchJudge`, built only when `research_judge_model` is set and Langfuse is enabled. It scores the saved findings' quality (correctness, completeness, relevance, consistency, source quality) to Langfuse after the researcher ends and never sends it back. The old rubric grader that forced a revision is gone: code checks shape, and quality is a score, not a gate.
- `clear_old_tool_results` (keeping `research_goals`) and a cheap summariser. The findings live in the Draft, so clearing recorded pages is safe.

### Doc Vault files and Word/Excel text

An organisation's private files can enter a run only if the person picked them in `choose_sources`. They are read by the `vault-reader`, never the researcher, so vault text never shares a context with web tools (`backend/app/ingest/reading/vault.py`, whose module docstring states that vault text only sits in the vault-reader, which has no web tools, and that findings go to `vault_research` rather than the shared `entity_research` row).

- **Which files count.** A Vault document is a `documents` row with `NOT is_public` and a `storage_path` under the `org-vault` bucket. `vault.in_vault` (`reading/vault.py`) checks picked ids against that org. `list_vault_documents` and `read_vault_document` (`tools/vault_tools.py`) use the owner pool, so each checks `can_read_org` itself. A file the caller may not read and one that does not exist get the same answer. A run's picked org is the only vault it may list.
- **What can be read.** `vault.read` downloads at most 50 MB and handles `.pdf`, `.docx`, `.pptx`, `.xlsx`, `.md`, `.txt`, `.csv` and the images `.png`, `.jpg`, `.jpeg` and `.webp`. Anything else, or a document with no stored file, returns a plain explanation. Text reads are capped at `MAX_CHARS` (24,000), with a note on how to continue (a later `start_page`, which counts paragraphs in a Word file, slides in a PowerPoint file and lines in a text or CSV file; a later CSV window repeats the column names). An image comes back as the image itself for the model to look at, unless it is over about 3.75 MB, which is reported as too large.
- **Citation markers.** Every line is cited as `[vault:<id>#p<page>]`, `[vault:<id>#para<n>]`, `[vault:<id>#slide<n>]`, `[vault:<id>#line<n>]` or `[vault:<id>#<sheet>!<cell>]`, and an image as `[vault:<id>#image]`. A scanned PDF with no text range is reported as such rather than guessed at.
- **Office extraction.** The text helpers are in `app/core/extract.py` and are pure (bytes in, text out); the old `ingest/office.py` no longer exists. `docx_paragraphs` returns paragraphs and table rows as `a | b | c` in document order, keeping a merged cell once. `pptx_slides` returns each slide's text in presentation order, and `text_lines` splits a very long text line so one line cannot fill a read. `xlsx_markdown` renders each sheet as a heading plus its first `SHEET_ROWS` (200) rows. The same helpers produce `content_md` when a document is uploaded (`documents._extract` handles `.docx`, `.pptx`, `.xlsx` and `.pdf`; a damaged file gives `None` text but still a hash, and the row is kept). The vault reader pages `.docx` by paragraph through `docx_paragraphs`, `.pptx` by slide, and `.md`/`.txt`/`.csv` by line through `text_lines`, while `.xlsx` goes through `staff_sources`. The researcher's `read_document_pages` reuses the same module for downloaded Word files.
- **Saving.** `save_vault_findings` refuses the whole save, writing nothing, unless every finding has a vault `source_url` (`https://org-vault.<private domain>/<id>`), names a document in that org's vault, and quotes that document's `[vault:<id>#…]` marker (`vault.check_findings`). It also requires `can_read_org`, and NGO research needs `can_research_org`. Findings go to `vault_research`, one row per `(slug, researched_on, org_id)`, never into the shared `entity_research` row.
- **Promotion holds.** `research_rows` (`catalog/save.py`) strips vault URLs from `entity_research` findings. It adds an org's `vault_research` findings only for a writer or person (`vault=True`), and only for orgs the caller can read. At promote, `vault.hold_at_promote` keeps only the funder's general facts (`PROMOTABLE`: identity, CSR year, stated geography, eligibility guideline, RFP, programme). The org's own facts are shown on Review but held back, and an NGO's vault findings are never promoted.

## 3. save_research: where saves are refused

`save_research` is the only tool on this path that writes, and it writes findings, not catalog rows. It takes **no findings argument**: only the header (`entity_name`, `entity_kind`, `status`, `summary`, optional `canonical_name`, `website`, `stopped_reason`, `goals`, `years`, `sources_read`). The findings come from the Draft. It should be called once, last. With no run open it replies that no research run is open. Otherwise it returns `REFUSED:` text, rather than raising, in these cases:

1. **NGO by a non-steward.** `entity_kind == "org"` and the caller is neither staff nor a steward of any org. For a non-staff caller who does steward something, a second check inside the save (`_may_research`) requires that the NGO already be held, by slug or a mergeable name match, and that the caller can research every such org. Either way the researcher is told to report in its summary instead.
2. **Another person's row.** A non-staff caller would add to a same-day row saved by someone else. The reply tells the researcher to report `saved=true` with the existing slug.
3. **Erasing today's research.** A `wrong_entity` save when today's row already holds findings on the right organisation, or a save of the other kind that recorded nothing while today's row holds findings. If this run did record findings under the other kind, the save goes ahead and the reply says it replaced the earlier ones.
4. **A schema refusal.** The merged payload fails `EntityResearch` validation. The reply lists each problem by the finding it names. The save also counts toward escalation, and `drop_refused` takes the offending findings out of the Draft so recording them again, fixed, is not a second copy.
5. **Unanswered fields.** `unanswered()` in `research/contract.py` finds a field of the kind's contract with neither a finding nor a gap. Yearly concepts need one answer per asked fiscal year (default: the recent years), identity concepts also need `themes`, and a programme with a description but no theme needs a `themes` gap naming it. Statuses other than `complete` and `partial`, and kind `unknown`, are exempt. Findings from earlier days' research of the same kind count as answers (`held`). A gap must be `not_stated`, `blocked` or `not_reached`, with a reason. This is the expected way to finish the contract: the reply names only what is missing and nothing already recorded is sent again. It is not counted as a content refusal.

**It merges, it does not shrink.** If today's row for the slug already exists, `_merged` lays the Draft over it with `brief.merge_findings`, unions `snapshot_ids` and carries gaps forward, so a second save adds to the first. The old "fewer findings than the stored row" refusal and its `replace` flag are gone. On the first save of a day, a top-up starts from the open gaps of the last day, and private findings of the newest earlier row are carried with a `carried` mark so promotion still sees them.

On success, one transaction upserts `entity_research` keyed on `(slug, researched_on)`, recording `researched_by`, and reads back every row for the slug. The reply tells the researcher to report `slug` and `saved=true`. It also flags numbers that appear only inside quotes (`quoted_only`) so the researcher can add them as findings, and names cited public pages that no tool read in this run, as a warning rather than a refusal. Failures from a save that cited staff sources return the exception type only, so no confidential cell text reaches logs or the model.

## 4. Brief publish

Right after the upsert, `save_research` calls `brief.publish()`. It does not wait for `make client-docs`.

- **The brief is the record.** It is a markdown file at `source-archive/entities/<slug>.md`. There is no brief table. Each fact line carries its typed finding in a hidden `<!-- fact {json} -->` block, and facts no column can hold go in `<!-- unplaced {json} -->` blocks (`save_research` passes the research's own `unplaced` list, empty for a `wrong_entity` save). Both are read back by `brief.record()`. Promotion reads the brief, so what the brief holds is what a save can write.
- **Merge rule.** `build()` reads the published brief and `merge_findings` lays its own facts down first, then every `entity_research` row for the slug (`rows_for`), oldest first. Findings are keyed by `fact_key`, which uses per-concept identity fields from `_SAME_FACT`. A later run replaces an earlier one unless the earlier source is stronger, compared by evidence tier and then confidence. `wrong_entity` rows add nothing. A fact the latest run did not find is not dropped. A row's `supersedes` list is the exception: it names facts a refresh removed, by key and source, and neither an older row nor the brief brings them back. Private (staff and vault) findings never enter the public brief, and a summary written from them is replaced by `PRIVATE_NOTE`. `promotable()` is what promotion reads: the brief's facts merged with the rows, plus the newest row's own private findings.
- **Fail-safe.** If Storage cannot be read, `build()` raises, `save_research` logs a warning, and the brief is left as it was. The findings are saved either way. With Storage unconfigured, the upload is a no-op and the reply says the brief appears in `docs/entities/<slug>.md` after `make client-docs`. The text `brief is published` appears only when it actually was, and the Import UI's milestone strip matches that phrase (`test_storage.py` pins it).
- **Re-publish.** `publish_brief` (staff only, on the supervisor) re-renders one slug or all of them, for research saved before publishing existed or after a renderer change.
- Research older than the typed finding shape (`TYPED_SINCE`) renders in the brief but carries a note that it cannot be promoted. It has to be re-run.

## 5. Review and save: the save_to_catalog transaction

Saving happens two ways. Both call the same function, so the same guards and the same undo apply:

- **Review screen:** `POST /api/ingest/research/{slug}/save`. `ScreenReview` posts the person's `decisions`, and `GET /api/ingest/research/{slug}/review` fills the card.
- **Chat:** the `catalog-writer` subagent (tools `promote_research` and `funder_dossier`, utility model, capped at `WRITER_MODEL_CALL_LIMIT` = 12 model calls) calls `promote_research`. `SaveQuestions` (`ingest/middleware.py`, a `HumanInTheLoopMiddleware`) in its middleware pauses every call with the planned rows, coverage line and the funder's open questions, which it builds with `write_preview` from `catalog/save.py`. Only the person's `edit` can set `decisions`, and anything the model writes there is dropped. An empty slug is still approved, but its questions are held, not asked.

`save_to_catalog(slug, caller, decisions)` (`catalog/save.py`; `promote_research` in `tools/catalog_tools.py` is a thin wrapper that turns its errors into `REFUSED:` or "No saved research" text) does the following:

1. **Role gate.** A non-staff caller must pass one slug. For a funder, `can_save_funder()` is required. For an NGO, the org must already be held (resolved, or matched by a mergeable method), and the caller must be able to research it. Otherwise it raises `SaveRefused`. That is HTTP 403, or a `REFUSED:` reply in chat. No research rows raises `LookupError`, which is 404.
2. **Read the record.** `research_rows` takes the newest row per entity and swaps in the brief's facts via `brief.promotable()`. Non-staff callers do not get private findings, and vault findings are added only for a writer or person.
3. **One transaction per organisation**, with one retry if a concurrent save raises `UniqueViolation`:
   1. `undo.start` (`catalog/undo.py`) inserts a `promotions` row (research id, slug, `promoted_by`) and sets `sangam.promotion_id` locally, which turns on the write log for the rest of the transaction.
   2. `promote()` writes the catalog.
   3. `_record_save` stores what the save wrote on the research row (`saved`, `saved_at`) with before/after counts. Afterwards a plan reads every row as `same`, so this is the only record of what the profile held before.
   4. `undo.finish` clears the setting. If `catalog_writes` has no entry for the promotion, the promotion row is deleted and `promotion_id` is `None`. The route returns `promotion_id` to staff only.
4. After each organisation's commit, `_publish_states` writes each fact's end-state back into the brief. A failure there is only logged, because the catalog is already committed.

### What promote() does

`promote()` lives in `catalog/promote.py` and runs the kind's branch (`_promote_funder` or `_promote_org`). The record builders, write orders and fact-state helpers are in `catalog/promote_records.py`, document and programme writers in `catalog/promote_documents.py`, and the per-concept fact writers in `catalog/promote_facts.py`. The model never writes SQL. Fixed-SQL writers in `catalog/writer.py` (with `writer_funder.py` and `writer_org.py`) do. A funder's `Gate` sorts each fact into five cases: same value, newer source (update), older or undated source (ask), close name (ask update, new or skip), and new (insert). An NGO fills blanks and reports conflicts, and asks only about a trigram-close name. `Gate(plan=True)` writes nothing, and that is what `compare_with_catalog`, coverage and the Review card use.

Before the branch, the guards hold findings:

- research saved under a pre-typed shape is turned away with "re-run the research";
- unmarked or cell-mismatched staff figures are held;
- vault findings (`vault.hold_at_promote`) and private sources (`source_guards.hold_at_promote`) are held at promotion.

For a funder the order is:

1. Resolve the entity, preferring the one an earlier save linked.
2. Write the funder and its tags.
3. Write a `documents` row for every public source a fact cites.
4. Write CSR years.
5. Write programmes parents-first, with spend lines as `kind='component'` programmes.
6. Write the remaining facts in `WRITE_ORDER`.
7. Write `document_links` and link the research row to the entity.

Step 1 also resolves the parent company (`_parent`) before the funder is written. The NGO path has the same shape with three differences: it resolves a parent body (`_org_parent`) rather than a parent company, it writes in `ORG_WRITE_ORDER`, and it has no CSR-year step. In both, a parent that is not already in the catalog is reported as held and never created.

### Fact end-states

Every fact ends in exactly one state. `unsettled` in `promote_records.py` guarantees this: a fact no writer reached becomes `held` with the reason, or `no column` when Sangam has no table for its concept.

| State | Meaning in the brief |
|---|---|
| `written` | Saved in Sangam (covers writer statuses added, updated and planned) |
| `confirms` | Sangam already holds this value (matched) |
| `waiting` | A question is open for a person |
| `conflicts` | Sangam holds another value and a person decides |
| `kept` | A person kept Sangam's value |
| `skipped` | A person skipped it |
| `held` | Not saved, with a reason (guard, unmatched name, unanswered question) |
| `no column` | Sangam has no field for it yet |

`waiting`, `conflicts`, `held` and `no column` are listed under "Not in Sangam yet" in the brief. A fact keeps its last state until it is promoted again.

## 6. Undo (staff)

- `POST /api/ingest/promotions/{id}/undo` (staff only) calls `undo.undo()` from `catalog/undo.py`. It locks the promotion and refuses if it is already undone. It then replays `catalog_writes` newest-first in one transaction, deleting what the save inserted and restoring `old_row` for what it updated. Table names are checked against `LOGGED`, which holds 19 tables.
- **All or nothing.** Each reversal requires that the row still equals the logged `new_row`. Otherwise `UndoRefused` rolls everything back ("a row has changed since this save"), and a row now referenced elsewhere is refused too. The route maps this to 409. `test_a_row_changed_since_refuses_the_whole_undo` pins it.
- After success, the promotion is stamped `undone_at`/`undone_by`. A reversed funder or org insert first unlinks `resolved_funder_id`/`resolved_org_id` on the research. The research reads as unsaved again (`saved = NULL`) once no live save of it remains.
- `DELETE /api/ingest/research/{slug}` (`undo.delete_research`) removes research that was never saved, or whose saves were all undone. It returns 409 while any save stands. The UI offers undo and delete in `ResearchedRecently`.
- Undo reverses catalog rows only. It does not rewrite the brief's fact states.

## Pause points

| Pause | Where | Condition |
|---|---|---|
| `choose_sources` card | `INTERRUPT_ON` | Only when nothing was ticked before sending |
| `run_import_now` approval | `INTERRUPT_ON` | Every call, whatever `sources` holds: adapter writes, the news pull and the open-calls pull (`funder_calls`, with its own card). Not part of the per-organisation research path |
| `promote_research` approval | `SaveQuestions` on the catalog-writer | Every call, carrying open questions |
| Review card | `/import` screen | Saving straight from the screen with `POST .../save` |

On the frontend, `useRunPause` records the tool a run stopped on from the interrupt event, and `StepBar` shows Start, Working, Review and Done.

## Side branch: the open-calls pull (`funder_calls`)

Not every Import turn researches an organisation. `run_import_now` is the supervisor's one bulk write, and besides the adapter import it has two fixed pulls: the news pull (`tavily_news`) and the open-calls pull (`funder_calls`) that feeds [RFP Watch](../architecture/rfp-watch.md). `run_import_now` is one of the supervisor's own `TOOLS` (the `pipeline_tools` adapter group), not a tool of any subagent, so the pull runs in the supervisor's turn without a `task` call. That is why `ChosenSources`, which guards only `task`, and the subagents' `RunSources` never see it. A pull skips the whole research path above: no `choose_sources`, no researcher, no `save_research`, no brief, no `promotions` row and so no undo. The instructions tell the supervisor to call `run_import_now(goal, funders=<names, or empty for every funder>, sources="funder_calls")` straight away when staff ask for open calls, RFPs or calls for proposals, to relay the totals and every "NEEDS A LOOK" line with its reason, and never to research a call by hand when the pull is what was asked (`instructions.md`, "The adapter path").

1. **Start (frontend).** The staff-only "Check open calls" task card (`ScoutChat`, shown only when `access.ts` grants `calls`) fills the composer with `leadIn("calls")`. `isPull(task)` is true for `news` and `calls`, so `ScoutChat` and `ScoutRail` do not ask for sources first: a pull reads no chosen sources.
2. **Pause.** `INTERRUPT_ON["run_import_now"]` allows approve and reject, with no `when` condition, so every `sources` value pauses. `ImportApproval` reads the paused call's `goal`, `funders`, `years`, `sources` and `feeds` (`pausedImport`) and `Card` picks a variant from `sources`, testing `funder_calls` first, then `tavily_news`, then the generic card.
3. **The open-calls card.** It is titled "Check open calls?" and shows the funders named (or "Every funder in Sangam") with "about 1 search and 2 small model calls per funder". That line is built in the browser by `callsLine`; there is no plan endpoint for calls, unlike the news card, which calls `/api/ingest/news-runs/plan`. The buttons are "Check the calls" (approve) and "Don't check" (reject, nothing runs). Decisions are sent as `{ decisions: [{ type: "approve" | "reject" }] }`.
4. **Run (backend).** After approval `run_import_now` refuses non-staff (`staff_only`) and an empty goal. It tests `tavily_news` first and `funder_calls` second, before falling through to the adapter import. `_calls_pull` resolves the named funders case-insensitively by name or slug. Unknown names become report lines, and if none resolve it returns "nothing was read". Other source keys in the same call are reported as "not run, a calls pull runs alone". It then returns the report lines from `calls.pull.run`, which the supervisor relays. The pull never creates a funder.
5. **Failure.** The tool returns a `run_import_now failed: …` string rather than raising.

Rejecting any `run_import_now` card writes nothing. The per-funder pipeline, the matching of calls to NGOs, and the staging gates belong to [RFP Watch](../architecture/rfp-watch.md); the news pull and its card are covered in [Media and signals](../architecture/media-and-signals.md).

## Unfinished and caveats

- **Owner pool.** Import tools run on the owner pool, so RLS does not apply to them. `scope()` supplies the run's caller (nobody outside a chat request), and each gated tool checks it itself: `staff_only` on staff-only tools, `can_read_org` on Doc Vault tools, `can_research_org` in `save_research`, and `_may_save` on the save path. A new Import tool that reads or writes caller-specific data must make the same check.
- **Plan status.** `docs/CHANGELOG.md` ("Not finished") lists what the plans still owe:
  - researcher contract M5 (backfilling KABIL and Axis on staging) is not done, while M1 to M4 (#194 to #197) have shipped;
  - programme themes step 5, `write_funder_tags_from_programs` (PR #172), is unmerged, and no backend code defines it;
  - the "review follow-ups" of `2026-10-09-import-guided.md` are still open;
  - RFP Watch M1 to M4 have shipped, with only the staging exit gates left;
  - Ask's SQL and Import still run on the owner pool; the fix for Ask (branch `fix/ask-sql-runs-as-caller`) is unmerged.
- `docs/INGEST.md` predates the brief-as-record work. Where it disagrees with `docs/ARCHITECTURE.md` section 4, section 4 is right.

## Where to change things

- The sources contract lives in `reading/run_sources.py`. A new pulling tool must be added to one of its `*_TOOLS` sets (feeding `PULLING`), or it is never refused.
- A new fact concept needs entries in the finding model (`research/finding_types.py`), `brief.headline`, `_SAME_FACT` and `ORDER`, and a writer branch under `catalog/` (`promote_facts.py` and the record maps in `promote_records.py`). Without a writer branch it is reported as `no column`.
- A new catalog table that `promote()` writes must be logged by a trigger and added to `LOGGED` in `catalog/undo.py`, or undo refuses it as "not a catalog table".
- Tests to read: `test_import_sources.py` (pauses and source enforcement), `test_import_undo.py` (start, finish and undo, including no-op saves and the screen path), `test_import_roles.py` (role gates on save), `test_import_vault.py` (Doc Vault reading and saving), `test_cov_pipeline_vault_office_docs.py` (docx extraction and vault paging), `test_storage.py` and `test_cov_ingest_tools_research.py` (the published-brief message), and `test_save_research_payloads.py` (recording, merging and refusals of `save_research`).
