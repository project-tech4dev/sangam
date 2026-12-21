---
type: workflow
title: "One Import Turn: choose_sources to Undo"
description: End-to-end trace of a Sangam Import (Scout) turn. It runs from the choose_sources pause and the free change check through research, save_research, brief publish, the automatic save, the Review save transaction and promote, to staff undo. It lists the refusal points, the pauses, the fact end-states and the unfinished work.
tags: [import, scout, ingest, workflow, brief, promote, undo, auto-save, change-check, human-in-the-loop, doc-vault]
sources:
  - id: openwiki-source-ca736c25c2a1bb0e95531706
    resource: repo://backend/app/api/routes/documents.py
  - id: openwiki-source-11c734346bddf773fd80ed0e
    resource: repo://backend/app/api/routes/ingest.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-70be5aeaef490fac42ba29bb
    resource: repo://backend/app/core/extract.py
  - id: openwiki-source-62958d5b14b0717233a7ec0b
    resource: repo://backend/app/ingest/agent.py
  - id: openwiki-source-64e8d7f2a428f6a9db4ebf4b
    resource: repo://backend/app/ingest/brief_summary.py
  - id: openwiki-source-7808196f4aecdc53b9018ae9
    resource: repo://backend/app/ingest/brief.py
  - id: openwiki-source-23397c01122692b0ff662a58
    resource: repo://backend/app/ingest/caller.py
  - id: openwiki-source-6d3f929e07c0db621e62c112
    resource: repo://backend/app/ingest/catalog/autosave.py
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
  - id: openwiki-source-8435235ab2cb71b0a59e945a
    resource: repo://backend/app/ingest/ngo_pool/refresh.py
  - id: openwiki-source-3ff01b6e5aef20180dad167e
    resource: repo://backend/app/ingest/reading/fetch.py
  - id: openwiki-source-275d63cdc3d02cb975946728
    resource: repo://backend/app/ingest/reading/run_sources.py
  - id: openwiki-source-1de5a3e7ed2a11b942a4a84a
    resource: repo://backend/app/ingest/reading/vault.py
  - id: openwiki-source-ae8240491438531c1c77eff2
    resource: repo://backend/app/ingest/research/contract.py
  - id: openwiki-source-1e4e3a92ebdc288389e233ac
    resource: repo://backend/app/ingest/research/saved.py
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
  - id: openwiki-source-1c8e0021c144bc38f98a80d3
    resource: repo://backend/tests/test_autosave.py
  - id: openwiki-source-4228bb0738d8450a4bf98323
    resource: repo://backend/tests/test_check_changes.py
  - id: openwiki-source-5ff63cf3bcc0508701587aa2
    resource: repo://backend/tests/test_import_undo.py
  - id: openwiki-source-77a336ada304965e7aa89c22
    resource: repo://backend/tests/test_storage.py
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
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
  - id: openwiki-source-0a9a724df35ac868bb52081c
    resource: repo://frontend/features/ingest/lib/sourcePick.ts
  - id: openwiki-source-f664951b6aca64864b5843f3
    resource: repo://frontend/features/ingest/lib/staffActions.ts
  - id: openwiki-source-9e86dbac2cec46334e85282e
    resource: repo://frontend/features/ingest/ScoutChat.tsx
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# One Import Turn: choose_sources to Undo

Sangam Import (on screen: Scout) researches one funder or NGO per subagent, stores cited findings, merges them into a per-organisation **brief**, and only later moves the brief into catalog tables. This page follows one organisation through that path in order. It marks every place where the turn is refused or pauses for a person. For the agent roster, roles and RLS, see [Sangam Import / Scout](../architecture/sangam-import-scout.md), [Auth, roles and RLS](../architecture/auth-roles-rls.md) and [Frontend](../architecture/frontend.md). For the catalog tables that `promote()` writes, see [Data and migrations](../architecture/data-and-migrations.md).

The central idea is that **research and catalog are two separate steps**, and the **brief is the record that sits between them**. `save_research` writes findings (`entity_research` row plus the brief). Only `save_to_catalog` writes catalog rows, and it reads the brief, not one research run (`brief.promotable`). That function has three interactive callers: the Review screen route, the catalog-writer's `promote_research`, and, for a new organisation that needs no judgement, the **automatic save** that runs as the researcher returns (see [Automatic save](#automatic-save-after-the-researcher-returns)). The pool workers reuse it too: the funder pool job and its `resave` pass call `autosave`, and the NGO refresh job calls `save_to_catalog` directly for an NGO Sangam already holds (see [NGO pool](../architecture/ngo-pool.md)). The news and open-calls pulls are a separate branch of `run_import_now` that skips this path; see [Side branch: the open-calls pull](#side-branch-the-open-calls-pull-funder_calls). The same headless Scout also drives the funder pool worker; see [Funder pool](../architecture/funder-pool.md).

An organisation Sangam researched before usually starts with a staff-only **change check** (`check_changes`, [Source checks and refresh](../architecture/source-checks-and-refresh.md)). Its answer decides whether a researcher runs at all, and whether the run is a full research or a top-up.

## The turn at a glance

```mermaid
sequenceDiagram
    participant P as Person
    participant S as Supervisor
    participant R as entity-researcher
    participant SR as save_research
    participant B as Brief in source-archive
    participant AS as AutoSave
    participant RV as Review screen or catalog-writer
    participant SC as save_to_catalog
    participant DB as Postgres catalog

    P->>S: message plus ticked sources
    S->>P: choose_sources pause, only if nothing ticked
    P-->>S: answer is the run's sources
    S->>S: check_changes, staff, for research saved before
    S->>R: task per organisation, or a top-up
    R->>R: pulls only chosen sources
    R->>SR: record_findings, then save_research
    SR-->>R: REFUSED, fix and save again
    SR->>DB: upsert entity_research on slug and day
    SR->>B: merge and publish brief
    R-->>AS: summary with saved true
    AS->>SC: new organisation, floor 30 percent
    AS-->>S: saved automatically, or held for Review
    P->>RV: Review, answer questions, save
    RV->>SC: slug and decisions
    SC->>DB: undo.start opens promotion
    SC->>DB: promote reads brief.promotable
    SC->>DB: record_save on research row
    SC->>DB: undo.finish keeps or drops promotion
    SC->>B: write fact states back
    P->>DB: staff undo promotion
```

*Order of one turn: sources are chosen, staff run the change check, the researcher saves findings (with refusals), the brief is published, a new organisation may be saved automatically, otherwise the Review save transaction runs, and staff may undo.*

## 0. Opening the Import screen

Before any turn, `ImportView` loads its panels with a single `GET /api/ingest/overview`, because separate calls could each land on a cold backend instance. The route (open to staff and stewards through `require_scout`) returns the caller's memberships, their research list (25 rows), and their Doc Vault files. For staff it also returns the source registry, recent runs, the name queue and source proposals. Anyone else gets those four as empty lists.

- **Role decides what is shown.** `accessOf(o.me)` derives staff and steward access, and until the overview answers the screen uses `NO_ACCESS`, so nothing can be run. "Team tools" (sources, run history, proposals) render only for staff.
- **Research list scope.** Staff see every row. Anyone else sees what they saved plus research on NGOs they steward, with private sources dropped from `sources_read`, a summary written from private findings replaced by `PRIVATE_NOTE`, and `promotion_id` and `saved_by` blanked (`_public`).
- **Vault listing is best-effort.** `_vault` lists up to 100 documents per membership organisation and keeps only private ones (`is_public` false, with an org). If listing fails it logs a warning and returns an empty list, so Import still opens without Vault files. These files feed the sources card.
- **Spreadsheet card.** `GET /api/ingest/workbooks` (staff only) lists `.xlsx` files so the card can show them at the first pause. It accepts only the `staff-sources` bucket, the same rule `choose_sources` applies to a pick, and answers 422 for any other bucket.
- After an undo or delete, `ImportView` reloads only the research list (`/api/ingest/research?limit=25`), not the whole overview.

## 1. choose_sources: the first pause

- The supervisor must call `choose_sources` first and alone (`tools/pipeline_tools.py`). It takes `web`, `library`, `vault_org`, `vault_docs` and `staff_paths`. The result is an artifact that `Sources` (in `reading/run_sources.py`) turns into the run's allowed sources. The person's answer replaces the model's proposal.
- **When it pauses.** `INTERRUPT_ON["choose_sources"]` has a `when=ask_for_sources` condition. The sources ticked in the right rail go out as AG-UI context (`ScoutChat` sends it under the description "Sources the person ticked for this Import run", which `middleware.TICKED_SOURCES` matches). If any of web, library, vault documents or staff paths were ticked, `TickedSources` appends a note and rewrites the model's `choose_sources` arguments to exactly the ticks, so **no card shows**. With nothing ticked, the run pauses on `SourcesCard`, and the person can approve, edit or reject. In practice a new run starts with public websites and the library already ticked (`DEFAULT_SOURCES`), plus the team spreadsheets for staff once they are listed (`withSheets`); the Doc Vault is never pre-ticked, so the card appears only when the person unticks everything.
- **Refusals inside the tool:**
  - staff spreadsheets requested by a non-staff caller;
  - Doc Vault files the caller cannot read, or that are not in that org's vault;
  - nothing chosen at all.
  
  Each returns `REFUSED:` with no artifact, so the choice stays unanswered. Staff paths are validated and registered as `documents` rows.
- **Reject means web only.** `chosen()` in `reading/run_sources.py` reads the latest `choose_sources` ToolMessage. An artifact gives that `Sources`. An error status (the person rejected the card) gives `WEB_ONLY`. No answer yet gives `None`. The answer exists only in the checkpoint's messages.
- **Enforcement is two-sided.** `ChosenSources` (`ingest/middleware.py`) on the supervisor refuses every `task` call until the choice is answered, failing closed on unreadable state. It guards one supervisor tool besides `task`: `check_changes` (the only supervisor tool that reads the web) is refused until the choice is answered and refused again if public websites were not chosen. Around each subagent it sets the `CURRENT` context variable and opens that run's own findings draft and snapshot list. `RunSources` is in the middleware stack of the entity-researcher, workbook-reader and vault-reader (`build_ingest_agent`); the catalog-writer has none, because it holds no pulling tool. Each refuses any pulling tool outside the choice:
  - web tools when web is off;
  - library tools when library is off;
  - `read_source_rows` and `read_workbook` unless `documents=` is a subset of the picked spreadsheets;
  - vault tools outside the picked files (`list_vault_documents` with none picked, `read_vault_document` or `read_org_file` for any other id).
  
  Only `PULLING` tools are ever refused. A subagent outside a `task` has `CURRENT = None` and reads nothing.

## 2. Research

The supervisor plans (`write_todos`), reads `funder_dossier` to see what the catalog already holds, and launches one isolated `entity-researcher` per organisation, in waves bounded by `MAX_PARALLEL_RESEARCH`. If vault files were chosen, a `vault-reader` runs first. If workbooks were picked, a `workbook-reader` returns the names so that one researcher per name can follow. See [Sangam Import / Scout](../architecture/sangam-import-scout.md) for the roster. The supervisor itself does not hold `research_goals`: that tool needs an `entity_kind`, which only a subagent that has read a source can supply.

### The change check and top-ups

For staff, with public websites chosen, the supervisor calls `check_changes(name)` once per organisation **before** launching anything for it (`tools/catalog_tools.py`). It is free: no model is called. It finds the saved research by name or slug, runs the recorded change check from `refresh/service.py` (see [Source checks and refresh](../architecture/source-checks-and-refresh.md)), and returns the decision with a `NEXT:` line the supervisor follows:

- **Nothing changed and nothing a new run could fill is open:** launch no researcher; report that the research is current. A gap a source answered as not stated or blocked does not count as open, so it waits for a changed page. What alone sends a researcher back (`Saved.worth_a_run`) is a field no saved row answers (a new year among them), a full-disk gap, or a `not_reached` gap the researcher itself left. A gap the save wrote as "not recorded", a year loaded from MCA filings, a field no longer asked and a staff-file or scanned-page gap are listed as things a top-up could try but do not start one alone.
- **Open items remain:** launch one researcher whose task names the saved organisation and says it is a **top-up** with `top_up=<slug>`. The researcher passes that slug to `research_goals(top_up=)`, which lists only what the saved research left open and sets the draft's slug, so the save lands under the same research whatever spelling the run used and pages already read answer `ALREADY READ`. Earlier days' findings then count toward the save's contract, and their unfilled gaps carry forward to the new row.
- **Fields the person asked for:** `check_changes(name, asked=[...])` takes the fields the person named that the catalog lacks (a registration number, a year's income). Each one sends a top-up even when the last run tried it and found nothing, and the NEXT line names them as asked for. Blank entries are ignored.
- **A refresh decision:** the changed pages are named in the report with the `/import/check/<slug>` link, where the saved facts are updated from just those pages, not by a researcher; a top-up is added only if open items remain or fields were asked for.
- **Sources that could not be opened:** if none could be opened nothing was checked and the answer is a full research; if only some could not, the rest count as unchanged but not all of it is known current, so the answer is a top-up when something is open and "launch no researcher; report that" otherwise.
- **Most sources changed at once** (the site was rebuilt), or no saved research matches: research in full as usual. If the saved research records no versions to compare, or the check itself failed, the answer is a top-up of what is open. A check already running is reported, not repeated, and a match by name rather than slug is flagged so the supervisor can ignore it if it is another organisation.

It refuses non-staff callers. Without `top_up`, a run is a full research whatever was saved before.

### The researcher

- The researcher's tools are `research_goals`, `funder_dossier`, library, workbook-row, web and PDF readers, `record_findings` and `save_research` (`RESEARCHER_TOOLS`). It has no catalog-write tool.
- **Findings are recorded as it goes.** `record_findings` checks each item on its own into a per-run draft (`research/draft.py`): valid items are kept, the reply names only the refused ones, and a fact sent again from the same source replaces its earlier copy. `save_research` takes no findings; it saves the draft. `ChosenSources` opens one draft per launched subagent and then corrects the researcher's summary so its counts come from what was saved, not from what the model wrote; a run that recorded findings but never saved reports `saved: false`.
- Every web read passes `check_url` (source registry plus robots) before the fetch and again on every redirect (`_client` hook in `reading/fetch.py`). A `REFUSED:` there is final. The first URL is checked by the caller and skipped in the hook, and a read that starts on a path-scoped source may not be redirected off that source's allowed paths. A host that timed out twice in an hour is not asked again (in memory, shared by every run on the instance). A document download gives up after 30 s between bytes, when it runs slower than 20 KB/s after 90 s, or after 600 s in all, and is refused above the 100 MB archive limit. `search_public_sources` marks hits `READABLE` or `HELD`, and a held hit is a dead end.
- `read_page` and `fetch_document` archive what they read to the `source-archive` bucket and fingerprint each version (a page by its cleaned text; a PDF by its text, or by its bytes when it is scanned or over 100 pages; any other file by its bytes), so a later top-up can tell whether a page changed. In a top-up, a version the saved research already read answers `ALREADY READ` for a page, or a "version the saved research read" note for a document, instead of the text. Later, `promote()` turns each cited source into a `documents` row from that archive.
- The researcher's middleware stack (`build_ingest_agent`, classes in `ingest/middleware.py`) adds `RunSources`, the staff-last lock (`StaffLastLock`: once `read_source_rows` has run, only an allowlist, `OPEN_AFTER_STAFF`, of non-outbound tools stays open for the rest of the run and unreadable state fails closed, so an injected instruction cannot carry a staff row out in a URL), an optional `ReadingLimit` (researcher only) and model-call limit, model fallback, an escalation to the strong model after two saves refused for what they hold (`EscalateAfterFailedSave`, only when the research tier differs from the strong model), clearing of old tool results past 120k tokens (never `research_goals`), and, only with a judge model and Langfuse on, `ResearchJudge`, which only scores. `SaveRefusal` is also in the stack but its schema table covers only `save_vault_findings`, so it shortens refused vault saves and parses a payload sent as a JSON string. `research_page_limit` and `research_model_call_limit` are unset by default.

### Doc Vault files and Word/Excel text

An organisation's private files can enter a run only if the person picked them in `choose_sources`. They are read by the `vault-reader`, never the researcher, so vault text never shares a context with web tools (`backend/app/ingest/reading/vault.py`, whose module docstring states that vault text only sits in the vault-reader, which has no web tools, and that findings go to `vault_research` rather than the shared `entity_research` row).

- **Which files count.** A Vault document is a `documents` row with `NOT is_public` and a `storage_path` under the `org-vault` bucket. `vault.in_vault` (`reading/vault.py`) checks picked ids against that org. `list_vault_documents` and `read_vault_document` (`tools/vault_tools.py`) use the owner pool, so each checks `can_read_org` itself. A file the caller may not read and one that does not exist get the same answer. A run's picked org is the only vault it may list.
- **What can be read.** `vault.read` downloads through `storage.download`, which gives up on a file over the 100 MB archive limit (the reply is "could not be downloaded"), and handles `.pdf`, `.docx`, `.pptx`, `.xlsx`, `.md`, `.txt`, `.csv` and the images `.png`, `.jpg`, `.jpeg` and `.webp`. Anything else, or a document with no stored file, returns a plain explanation. Text reads are capped at `MAX_CHARS` (24,000), with a note on how to continue (a later `start_page`, which counts paragraphs in a Word file, slides in a PowerPoint file and lines in a text or CSV file; a later CSV window repeats the column names). An image comes back as the image itself for the model to look at, unless it is over about 3.75 MB, which is reported as too large.
- **Citation markers.** Every line is cited as `[vault:<id>#p<page>]`, `[vault:<id>#para<n>]`, `[vault:<id>#slide<n>]`, `[vault:<id>#line<n>]` or `[vault:<id>#<sheet>!<cell>]`, and an image as `[vault:<id>#image]`. A scanned PDF with no text range is reported as such rather than guessed at.
- **Office extraction.** The text helpers are in `app/core/extract.py` and are pure (bytes in, text out); the old `ingest/office.py` no longer exists. `docx_paragraphs` returns paragraphs and table rows as `a | b | c` in document order, keeping a merged cell once. `pptx_slides` returns each slide's text in presentation order, and `text_lines` splits a very long text line so one line cannot fill a read. `xlsx_markdown` renders each sheet as a heading plus its first `SHEET_ROWS` (200) rows. The same helpers produce `content_md` when a document is uploaded (`documents._extract` handles `.docx`, `.pptx`, `.xlsx` and `.pdf`; a damaged file gives `None` text but still a hash, and the row is kept). The vault reader pages `.docx` by paragraph through `docx_paragraphs`, `.pptx` by slide, and `.md`/`.txt`/`.csv` by line through `text_lines`, while `.xlsx` goes through `staff_sources`. The researcher's `read_document_pages` reuses the same module for downloaded Word files.
- **Saving.** `save_vault_findings` refuses the whole save, writing nothing, unless every finding has a vault `source_url` (`https://org-vault.<private domain>/<id>`), names a document in that org's vault, and quotes that document's `[vault:<id>#…]` marker (`vault.check_findings`). It also requires `can_read_org`, and NGO research needs `can_research_org`. Findings go to `vault_research`, one row per `(slug, researched_on, org_id)`, never into the shared `entity_research` row.
- **Promotion holds.** `research_rows` (`catalog/save.py`) strips vault URLs from `entity_research` findings. It adds an org's `vault_research` findings only for a writer or person (`vault=True`), and only for orgs the caller can read. At promote, `vault.hold_at_promote` keeps only the funder's general facts (`PROMOTABLE`: identity, CSR year, stated geography, eligibility guideline, RFP, programme). The org's own facts are shown on Review but held back, and an NGO's vault findings are never promoted.

## 3. save_research: where saves are refused

`save_research` is the only tool on this path that writes, and it writes findings, not catalog rows. It takes only the entity head (name, kind, status, summary, goals, years, sources read); the findings come from the run's draft. It should be called once, last. With no open draft it answers "no research run is open". It returns `REFUSED:` text, rather than raising, in these cases, in this order:

1. **A note in the name.** `canonical_name` carries a note such as "(CSR arm)" (`rows.note_in_name`). The name also sets the slug, and the refusal counts toward moving the run to the strong model.
2. **NGO by a non-steward.** `entity_kind == "org"` and the caller is neither staff nor a steward of any org. For a non-staff caller who does steward something, a second check inside the save (`_may_research`) requires that the NGO already be held, by slug or a mergeable name match, and that the caller can research every such org. Either way the researcher is told to report in its summary instead.
3. **Another person's row.** A non-staff caller would overwrite a same-day row saved by someone else. The reply tells the researcher to report `saved=true` with the existing slug. Before this test, a same-day row that is only an Ask quick scan (`stopped_reason` in `ALL_SCANS`) is treated as an unchecked draft and ignored, so a researcher's save replaces it whoever wrote it.
4. **Erasing right research.** A `wrong_entity` save over a same-day row that already holds findings on the right organisation, or a save as the other kind (funder against NGO) when this run recorded no findings to replace the stored ones. A save as the other kind that does carry findings is accepted and replaces the stored row, and the reply says so.
5. **Findings that fail the stored shape.** Each problem is listed, the offending items are taken out of the draft, and the researcher records them again fixed or leaves them out. This counts toward the strong-model escalation.

Two refusals that earlier versions had no longer exist. A field with neither a finding nor a gap is **no longer refused**: `unanswered()` (`research/contract.py`) still finds it, but the save writes it as a `not_reached` gap ("Not recorded by the researcher."), downgrades a `complete` status to `partial`, names the fields in its reply and scores their count as `research_unrecorded_fields`, so a later research or top-up asks again. Yearly concepts need one answer per asked fiscal year (default: the recent years), identity concepts also need `themes`, a described programme with no theme needs a themes gap, and earlier days' findings answer a field too; `not_found`, `wrong_entity` and kind `unknown` are exempt. And a **shorter save is no longer refused** with a `replace` switch: the draft is merged over the row already saved that day (`merge_findings`), so a second save adds to the first and never shrinks it.

On success, one transaction upserts `entity_research` keyed on `(slug, researched_on)`, recording `researched_by` and the snapshot ids of the versions the run read. The reply tells the researcher to report `slug` and `saved=true`. It also flags numbers that appear only inside quotes (`quoted_only`) so the researcher can add them as findings, and any cited page no tool read in this run (`snapshots.log_unfetched`, checked against the snapshot ids the tools collected). Failures from a save that cited staff sources return the exception type only, so no confidential cell text reaches logs or the model.

## 4. Brief publish

Right after the upsert, `save_research` calls `brief.publish()`. It does not wait for `make client-docs`.

- **The brief is the record.** It is a markdown file at `source-archive/entities/<slug>.md`. There is no brief table. Each fact line carries its typed finding in a hidden `<!-- fact {json} -->` block, and facts no column can hold go in `<!-- unplaced {json} -->` blocks (`save_research` passes the research's own `unplaced` list, empty for a `wrong_entity` save). Both are read back by `brief.record()`.
- **Merge rule.** `build()` reads the published brief and merges every `entity_research` row for the slug into it (`rows_for`, oldest first, the brief's own facts laid down before them). Findings are keyed by `fact_key`, which uses per-concept identity fields from `_SAME_FACT`. A later run replaces an earlier one unless the earlier source is stronger (`strength`, which compares evidence tier and then confidence); on a tie the later run wins. `wrong_entity` rows add nothing. A fact the latest run did not find is not dropped, unless a refresh row's `supersedes` list names it as removed: each entry carries the fact's key, source and, in newer entries, its sentence, and it ends only the copies from that source, so a copy from another source that was not rechecked stays or comes back. An "update" entry outranks the copies it was checked against. A private finding that a refresh row carries unchanged is marked `carried`: it hides the summary and reaches promotion but never displaces another copy. A weaker identity copy of the same page stays beside a winner while it adds a theme, population, lens or alias, because promotion unions those lists. Private (staff and vault) findings never enter the public brief, and a summary written from them is replaced by `PRIVATE_NOTE`; `promotable()` adds the newest row's own private findings back, for promotion only.
- **Opening summary.** The page opens with an executive summary written from a fact sheet of the public findings. `build()` makes one model call (`brief_summary_model`) only when the sheet changed since the published brief's hidden summary block and the caller allows it; the answer is checked against the sheet, and a refused answer, a failed call or no configured model gives sentences built in code instead (a refused answer is stored as that fallback so the same sheet is not paid for twice). A bulk `publish_brief` never calls the model and reuses cached summaries.
- **Gaps in the brief.** Open gaps print under their section; fields no researcher looked for (the `not_reached` gaps a save writes) are collapsed into one "Not looked for" line instead of one each.
- **Fail-safe.** If Storage cannot be read, `build()` raises, `save_research` logs a warning, and the brief is left as it was. The findings are saved either way. With Storage unconfigured, the upload is a no-op and the reply says the brief appears in `docs/entities/<slug>.md` after `make client-docs`. The text `brief is published` appears only when it actually was, and the Import UI's milestone strip matches that phrase (`test_storage.py` pins it).
- **Re-publish.** `publish_brief` (staff only, on the supervisor) re-renders one slug or all of them, for research saved before publishing existed or after a renderer change.
- Research older than the typed finding shape (`TYPED_SINCE`) renders in the brief but carries a note that it cannot be promoted. It has to be re-run.

## 5. Review and save: the save_to_catalog transaction

Saving happens three ways. All call the same function, so the same guards and the same undo apply:

- **Automatic:** a new organisation is saved as its researcher returns; see [Automatic save](#automatic-save-after-the-researcher-returns) below.
- **Review screen:** `POST /api/ingest/research/{slug}/save`. `ScreenReview` posts the person's `decisions`, and `GET /api/ingest/research/{slug}/review` fills the card.
- **Chat:** the `catalog-writer` subagent (tools `promote_research` and `funder_dossier`, utility model, capped at `WRITER_MODEL_CALL_LIMIT` = 12 model calls) calls `promote_research`. `SaveQuestions` (`ingest/middleware.py`, a `HumanInTheLoopMiddleware`) in its middleware pauses every call with the planned rows, coverage line and the funder's open questions, which it builds with `write_preview` from `catalog/save.py`. Only the person's `edit` can set `decisions`, and anything the model writes there is dropped. An empty slug is still approved, but its questions are held, not asked.

`save_to_catalog(slug, caller, decisions, floor=None, filed_lifts_floor=False)` (`catalog/save.py`; `promote_research` in `tools/catalog_tools.py` is a thin wrapper that turns its errors into `REFUSED:` or "No saved research" text) does the following:

1. **Role gate.** Staff skip it. A non-staff caller must pass one slug. For a funder, `can_save_funder()` is required. For an NGO, the org must already be held (resolved, or matched by a mergeable method), and the caller must be able to research it. Otherwise it raises `SaveRefused`. That is HTTP 403, or a `REFUSED:` reply in chat. No research rows raises `LookupError`, which is 404.
2. **Read the record.** `research_rows` takes the newest row per entity and swaps in the brief's facts via `brief.promotable()`. Non-staff callers do not get private findings, and vault findings are added only for a writer or person.
3. **One transaction per organisation**, with one retry if a concurrent save raises `UniqueViolation`:
   1. `undo.start` (`catalog/undo.py`) inserts a `promotions` row (research id, slug, `promoted_by`) and sets `sangam.promotion_id` locally, which turns on the write log for the rest of the transaction.
   2. `promote()` writes the catalog.
   3. `_link_filings` (funders only) points a waiting `funder_pool` row at the funder, then links the funder's MCA filings in a savepoint, so a failure there never fails the save. When the filings bring CSR spend lines and the caller passed `filed_lifts_floor` (the funder pool's callers do, a chat does not), the floor is skipped, because filed spend proves a pool funder where a chat's name match does not.
   4. If a `floor` was passed (the automatic save only), `_under_floor` counts the topics the entity now has rows for; below the floor it raises `SaveRefused` **inside the transaction**, so the whole save rolls back. A Storage move (document archiving) is never undone by a rollback, so its snapshots are still recorded (`snapshots.moved` in a `finally`).
   5. `_record_save` stores what the save wrote on the research row (`saved`, `saved_at`) with before/after counts. Afterwards a plan reads every row as `same`, so this is the only record of what the profile held before. A re-run whose save changed nothing still refreshes `saved_at`. The same step marks a waiting pool row (`ingest_status = 'not_saved'`, matched on `research_slug`) as `done` and links its id: a `funder_pool` row for a funder (see [Funder pool](../architecture/funder-pool.md)), an `ngo_pool` row for an NGO (see [NGO pool](../architecture/ngo-pool.md)).
   6. `undo.finish` clears the setting. If `catalog_writes` has no entry for the promotion, the promotion row is deleted and `promotion_id` is `None`. The route returns `promotion_id` to staff only.
4. After each organisation's commit, `_publish_states` writes each fact's end-state back into the brief. A failure there is only logged, because the catalog is already committed. If the funder's filings were linked, the save also starts a background task that themes the new spend lines under the same promotion (`undo.resume`), bounded by `THEME_SECONDS` (120); what is left waits for `make csr-funder-data`, and undo reverses the late writes first.

A same-day re-run rewrites the research row after its save, so `saved_since_research` reads it as unsaved again, and the new findings get their own save.

### Automatic save after the researcher returns

`AutoSave` (`ingest/middleware.py`) is on the supervisor when `SCOUT_AUTO_SAVE` is on (the default). It sits outside `ChosenSources`, so it reads the researcher's summary after its counts have been corrected to what was saved. When a `task` call to the `entity-researcher` returns a summary with a `slug` and `saved=true`, it calls `autosave()` (`catalog/autosave.py`), which does nothing without a signed-in caller, or when the research was already saved since it was written. Otherwise it plans the save with `Gate(plan=True)` and **holds for Review** (with the reason) when a person must judge:

- the research is neither a funder nor an NGO;
- Sangam already holds the funder or NGO (a funder pool row loaded to fill a placeholder passes `stub=`, which lets a save onto that placeholder through; another funder is still held);
- a funder's parent resembles a stored name (a parent Sangam simply lacks is saved without the link and noted). An NGO is never held for its parent;
- a name resembles a stored one: one model call (`catalog/identity.py`, `IDENTITY_MODEL`) sees only public findings, and only a `DIFFERENT` verdict against every candidate saves it as new; `SAME` or `UNSURE` holds it;
- the plan places no entity.

Anything left calls `save_to_catalog` with `floor=settings.auto_save_floor` (0.30 by default): a profile with rows in under 30% of its topics rolls back and is held. Only the funder pool's callers pass `filed_lifts_floor=True`, so a funder whose linked MCA filings bring spend lines saves under the floor there but not in chat. `autosave` is also called outside chat, by the funder pool job (`pool/job.py`) and its `resave` pass for rows held as too thin. A `SaveRefused` also becomes a hold. The outcome (`saved` or `held`, with the reason) is stored in `entity_research.auto_save`, added to the researcher's summary as `auto_save` so the supervisor's report says what happened, and shown on the Done screen. A person's later save replaces a hold. A failure in the automatic save is logged and leaves the summary alone; the research is already saved and Review still offers it. The automatic save writes under the same undo as any other, so staff can reverse it.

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
7. Write `document_links`, link the research row to the entity and sync the funder's sector tags (`sectors.sync`).

A plan (`Gate(plan=True)`) skips the document writes (archiving moves Storage objects, which no rollback undoes), the link and the sector sync, and marks `document` findings as planned.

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

- `POST /api/ingest/promotions/{id}/undo` (staff only) calls `undo.undo()` from `catalog/undo.py` and then `sectors.resync` in the same transaction. It locks the promotion and refuses if it is already undone. It then replays `catalog_writes` newest-first in one transaction, deleting what the save inserted and restoring `old_row` for what it updated. Table names are checked against `LOGGED`, which holds 19 tables.
- **All or nothing.** Each reversal requires that the row still equals the logged `new_row`. Otherwise `UndoRefused` rolls everything back ("a row has changed since this save"), and a row now referenced elsewhere is refused too. The route maps this to 409. `test_a_row_changed_since_refuses_the_whole_undo` pins it.
- After success, the promotion is stamped `undone_at`/`undone_by`. A reversed funder or org insert first unlinks `resolved_funder_id`/`resolved_org_id` on the research. The research reads as unsaved again (`saved = NULL`) once no live save of it remains. Undoing an insert of a funder also puts a `done` `funder_pool` row that pointed at it back to `not_saved`, and so does the end of the last live save of a slug (the pool row's `last_error` says the save was undone), so the pool worker's Review link offers a save again. The same holds for `ngo_pool`: undoing an org insert puts its `done` row back to `not_saved`, and rows that had been `skipped` because they were linked to that org go back to `pending` to be researched again.
- A save's late writes (the background theming of filed spend lines) are logged under the same promotion through `undo.resume`, which returns False once the promotion is undone, so an undone save takes no more writes. `test_a_line_a_save_replaced_comes_back_with_its_id_and_a_later_theme_is_undone_first` pins the order.
- `DELETE /api/ingest/research/{slug}` (`undo.delete_research`) removes research that was never saved, or whose saves were all undone. It returns 409 while any save stands. The UI offers undo and delete in `ResearchedRecently`.
- Undo reverses catalog rows only. It does not rewrite the brief's fact states.

## Pause points

| Pause | Where | Condition |
|---|---|---|
| `choose_sources` card | `INTERRUPT_ON` | Only when nothing was ticked before sending |
| `run_import_now` approval | `INTERRUPT_ON` | Every call, whatever `sources` holds: adapter writes, the news pull and the open-calls pull (`funder_calls`, with its own card). Not part of the per-organisation research path |
| `promote_research` approval | `SaveQuestions` on the catalog-writer | Every call, carrying open questions |
| Review card | `/import` screen | Saving straight from the screen with `POST .../save` |

The change check and the automatic save are not pauses: `check_changes` answers at once, and `AutoSave` decides by itself and reports a hold rather than asking. A hold leaves the research waiting for the Review card.

On the frontend, `useRunPause` records the tool a run stopped on from the interrupt event, and `StepBar` shows Start, Working, Review and Done.

## Side branch: the open-calls pull (`funder_calls`)

Not every Import turn researches an organisation. `run_import_now` is the supervisor's one bulk write, and besides the adapter import it has two fixed pulls: the news pull (`tavily_news`) and the open-calls pull (`funder_calls`) that feeds [RFP Watch](../architecture/rfp-watch.md). `run_import_now` is one of the supervisor's own `TOOLS` (the `pipeline_tools` adapter group), not a tool of any subagent, so the pull runs in the supervisor's turn without a `task` call. That is why `ChosenSources`, which guards only `task` and `check_changes`, and the subagents' `RunSources` never see it. Its only gates are the `INTERRUPT_ON` approval and `staff_only`. A pull skips the whole research path above: no `choose_sources`, no researcher, no `save_research`, no brief, no `promotions` row and so no undo. The instructions tell the supervisor to call `run_import_now(goal, funders=<names, or empty for every funder>, sources="funder_calls")` straight away when staff ask for open calls, RFPs or calls for proposals, to relay the totals and every "NEEDS A LOOK" line with its reason, and never to research a call by hand when the pull is what was asked (`instructions.md`, "The adapter path").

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
  - Ask's SQL and Import still run on the owner pool; the fix for Ask (branch `fix/ask-sql-runs-as-caller`) is unmerged;
  - the funder pool worker (#503) is unmerged and still owes an admin screen for its settings and status (SQL until then); Celery is #504. The changelog also marks entries for the automatic save (its close-name model call, the Done screen's hold line, the pool's placeholder fill and the filings-before-floor rule) and for the change check and top-ups as unmerged.
- `docs/INGEST.md` predates the brief-as-record work. Where it disagrees with `docs/ARCHITECTURE.md` section 4, section 4 is right.

## Where to change things

- The sources contract lives in `reading/run_sources.py`. A new pulling tool must be added to one of its `*_TOOLS` sets (feeding `PULLING`), or it is never refused.
- A new fact concept needs entries in the finding model (`research/finding_types.py`), `brief.headline`, `_SAME_FACT` and `ORDER`, and a writer branch under `catalog/` (`promote_facts.py` and the record maps in `promote_records.py`). Without a writer branch it is reported as `no column`.
- A new catalog table that `promote()` writes must be logged by a trigger and added to `LOGGED` in `catalog/undo.py`, or undo refuses it as "not a catalog table".
- A new tool that fetches pages must be gated like `check_changes`: add it to `ChosenSources` if the supervisor holds it, or to the `PULLING` sets if a subagent does.
- Tests to read: `test_autosave.py` (what is held, the floor, the model's close-name verdict, middleware order), `test_check_changes.py` (the NEXT lines and refusals), `test_cov_ingest_middleware.py` (`ChosenSources` and `check_changes`), `test_import_sources.py` (pauses and source enforcement), `test_import_undo.py` (start, finish and undo, including no-op saves and the screen path), `test_import_roles.py` (role gates on save), `test_import_vault.py` (Doc Vault reading and saving), `test_cov_pipeline_vault_office_docs.py` (docx extraction and vault paging), and `test_storage.py` (the published-brief message).
