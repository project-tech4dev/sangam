---
type: architecture
title: Change Check and Source Snapshots
description: How Scout decides whether saved research is still current - source snapshots, the baseline, the free and full change-check pipelines, the recorded runs, the partial update, the staff routes, make source-check and the /import/check screen.
tags: [scout, change-check, source-snapshots, refresh, ingest, source-check]
verified:
  - by: openwiki/0.7.2
    at: 2026-11-30T16:33:31.550Z
sources:
  - id: openwiki-source-1da3337d024735e7251b8486
    resource: repo://backend/app/api/routes/source_checks.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-3ff01b6e5aef20180dad167e
    resource: repo://backend/app/ingest/reading/fetch.py
  - id: openwiki-source-ef39d40aab9ef0e1552acea5
    resource: repo://backend/app/ingest/reading/fingerprint.py
  - id: openwiki-source-87b5e94e59fb8fae2eeca5ee
    resource: repo://backend/app/ingest/reading/snapshots.py
  - id: openwiki-source-9faea1ab47fc38a615a6eb8e
    resource: repo://backend/app/ingest/refresh/baseline.py
  - id: openwiki-source-8f34ddc736c8447b4a9f10e6
    resource: repo://backend/app/ingest/refresh/change_check.py
  - id: openwiki-source-f476bd09b8f098ab3dbe116e
    resource: repo://backend/app/ingest/refresh/compare.py
  - id: openwiki-source-eb94cfdd80962939c73db8c6
    resource: repo://backend/app/ingest/refresh/decision.py
  - id: openwiki-source-481e941f1dc1aef7805cf0ab
    resource: repo://backend/app/ingest/refresh/delta.py
  - id: openwiki-source-10a1798ece492c3f1cf85fae
    resource: repo://backend/app/ingest/refresh/diff.py
  - id: openwiki-source-c24d61807dc7e1b79af7a427
    resource: repo://backend/app/ingest/refresh/discover.py
  - id: openwiki-source-4e839f17e9cff83d67a8d708
    resource: repo://backend/app/ingest/refresh/evidence.py
  - id: openwiki-source-1804f18195d7188cf695a522
    resource: repo://backend/app/ingest/refresh/fetch_status.py
  - id: openwiki-source-d799d6f46cab312ab3f5d975
    resource: repo://backend/app/ingest/refresh/gap_search.py
  - id: openwiki-source-1cc6459b0af0333ccdb6cccb
    resource: repo://backend/app/ingest/refresh/judge.py
  - id: openwiki-source-294450018f64cf78f4a02c96
    resource: repo://backend/app/ingest/refresh/save.py
  - id: openwiki-source-af043db8d96ae8860a308bbc
    resource: repo://backend/app/ingest/refresh/service.py
  - id: openwiki-source-5ca431fb0f110b9a36d2d445
    resource: repo://backend/app/ingest/tools/catalog_tools.py
  - id: openwiki-source-26e0ad89322338ab2225fe88
    resource: repo://backend/app/repositories/source_checks.py
  - id: openwiki-source-51ae848282113e7f8ee19864
    resource: repo://backend/app/schemas/source_checks.py
  - id: openwiki-source-775939b0d62ba4f896b268fa
    resource: repo://backend/tests/test_source_check_service.py
  - id: openwiki-source-db97f9ee6663bdce6218c828
    resource: repo://db/migrations/0058_source_snapshots.sql
  - id: openwiki-source-a7998d397ed82918f1362ebf
    resource: repo://db/migrations/0059_source_checks.sql
  - id: openwiki-source-28851a64ac73e4d767290380
    resource: repo://db/migrations/0062_source_check_runs.sql
  - id: openwiki-source-482ba02108336c7d3254345c
    resource: repo://db/migrations/0063_source_checks_gap.sql
  - id: openwiki-source-6ff4467947fe927166d7dd36
    resource: repo://frontend/app/(agent)/import/check/%5Bslug%5D/page.tsx
  - id: openwiki-source-511bcb4aefda41c3ea30ea46
    resource: repo://frontend/features/ingest/components/ChangeCheck.tsx
  - id: openwiki-source-4f6489eed13203fcc0433e06
    resource: repo://frontend/features/ingest/lib/changeCheck.ts
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-11-30T16:33:31.550Z" }
---

# Change Check and Source Snapshots

The change check answers one question about an organisation Scout has already researched: **did anything Sangam holds about it change on the web since the research read it?** It re-fetches every page and report the saved research cited, compares each with the version read then, and ends in one decision. When something changed it can also write a *partial update*: a new `entity_research` row built only from what changed, waiting in Review & save like any other research (see [Sangam Import (Scout)](sangam-import-scout.md) and [Import turn](../workflows/import-turn.md)).

The code lives in `backend/app/ingest/refresh/` (the pipeline), `backend/app/ingest/reading/` (snapshot recording), `backend/app/api/routes/source_checks.py` with `backend/app/repositories/source_checks.py` (HTTP), and `frontend/features/ingest/` (the screen).

## Source snapshots: what makes a check possible

A snapshot is one row of `source_snapshots` per distinct *version* of a URL: `UNIQUE (url, text_hash)`, with `kind` (`page` or `document`), the `archive_key` of the copy kept in Storage, and `first_seen_at` / `last_seen_at` (migration `0058`). Re-reading an unchanged source bumps `last_seen_at` and keeps the first archived copy (`RECORD_SQL` in `reading/snapshots.py`).

- **Fingerprint.** `reading/fingerprint.py` hashes `sha256` of text after `normalise` (Unicode NFC, invisible characters dropped, whitespace collapsed, case kept), so a re-spaced copy hashes the same. Documents use `document_hash`, which follows the tools' own rule so a long report matches its baseline.
- **Who records.** The reading tools do, not the model: `read_page` and `fetch_document_file` in `reading/fetch.py` call `remember()` after archiving the file (file first, then row). `remember` records nothing without an archived copy, and nothing for staff spreadsheets or Doc Vault URLs. Each researcher collects its own snapshot ids through the `COLLECTED` context variable, and the research save stores them as `entity_research.snapshot_ids`.
- **Incremental reading.** In a top-up, `saved_reading()` looks for the same `(url, text_hash)` in the slug's saved research rows. If the saved research already read this exact version, `read_page` returns an "already read" notice instead of the page text, and `fetch_document_file` says the file is the version already read. Outside a collecting run, or on any lookup failure, the page is sent as usual (the lookup never raises).
- **Reading back.** `read_key()` returns the archived copy a research run actually read, not a newer one a change check archived since; `moved()` follows archived files to new keys when promotion moves them, so the check can still load old text.

## Baseline

`refresh/baseline.py` builds the comparison set per slug. For each URL, `BASELINE_SQL` takes the snapshot from the **newest** non-`wrong_entity` research row that read it (`DISTINCT ON (s.url)`), so a narrow later re-run keeps older URLs at their own versions. Research rows saved before snapshots existed (`snapshot_ids IS NULL`) cannot be checked; they are only counted as `unrecorded`. With no baseline, `service.run` raises `NoBaseline` before anything is recorded or paid for.

Gap pages (see below) deliberately stay out of the baseline.

## The pipeline

```mermaid
flowchart TD
    B["baseline: newest snapshot per URL"] --> F["fetch_status: ok, unverified or dead"]
    F --> C["compare: fingerprint equal gives unchanged, else differs"]
    C --> D["diff: paragraphs removed and added"]
    D --> E["evidence: each fact intact, broken or unanchored"]
    E --> R{"redesign?"}
    R -- "yes" --> FP["decision: full pull"]
    R -- "no, free depth" --> FD["free_decision"]
    R -- "no, full depth" --> J["judge: meaningful or minor"]
    J --> DS["discover: new pages on the funder's site"]
    DS --> G["gap_search: off-site pages for open gaps"]
    G --> DE["decision.decide"]
    FD --> S["save: archive, snapshots, source_checks rows"]
    DE --> S
    FP --> S
    S --> U{"refresh requested, full depth, decision refresh?"}
    U -- "yes" --> DL["delta: partial update row"]
    U -- "no" --> END1["finish run"]
    DL --> END1
```

Caption: stages of `service.stages` and the save and optional update that `service._check` adds. Each stage's output feeds the next; most sources stop at the compare stage.

1. **fetch_status** (`fetch_status.py`) fetches every baseline source, three at a time (`FETCH_AT_ONCE`), with the same fetch code the researcher uses. A failed fetch is never a change: refusals, timeouts, oversize files, non-2xx answers and "now a different kind of file" are `unverified`. Only 404/410 and a redirect to the site's home page (a soft 404, unless the baseline itself already landed there) are `dead`.
2. **compare** (`compare.py`) pairs each baseline with today's fetch: equal fingerprint is `unchanged`, otherwise `differs`; failed fetches keep their own status.
3. **diff** (`diff.py`) reads the baseline text back from the archive and diffs by normalised paragraph, so a moved paragraph is neither added nor removed. No archived copy means `changed` ("assumed changed"); only reordering or spacing means `minor`.
4. **evidence** (`evidence.py`) loads every saved finding's evidence sentence per URL and checks it against old and new text using fuzzy matching (`MATCH = 95`) that also requires every word and number to be present, because a changed figure barely moves a fuzzy score. A sentence not on the old page is `unanchored`; on old but not new is `broken`; any `broken` fact turns the page `changed` with no model call.
5. **Redesign test** (`decision.redesigned`, run after the diff): with at least four sources, more than half "rebuilt" (most of their old paragraphs gone) means a new site, not news, so the answer is a full pull.
6. **judge** (`judge.py`, full only): for pages still `differs`, a cheap model (`SOURCE_CHECK_JUDGE_MODEL`, defaulting to the utility model) sees only the removed and added lines (capped at 12,000 characters a side), the page's facts and the open gaps, and returns `meaningful` plus affected fact numbers, new facts and gaps it may fill. Meaningful gives `changed`, otherwise `minor`. A model failure makes the page `changed` rather than crashing the check, and new-fact quotes are kept only if they really appear in the added lines. Diff text is passed as data, not instructions.
7. **discover** (`discover.py`, full only): three Tavily searches restricted to the funder's own domain look for a report, programme or open call at an unread URL; a model picks which results matter and each pick is fetched once. Skipped with a stated reason when there is no `TAVILY_API_KEY`, no recorded website, or the site is a shared host (social media, `wordpress.com`, etc.). A page whose text hash is already known is dropped. Survivors are `new`.
8. **gap_search** (`gap_search.py`, full only): for up to five open gaps whose reason is `not_stated` or `blocked` (not `not_reached`, which a full research handles), one search per gap runs *excluding* the funder's own site. A model may pick up to `MAX_PICKS = 5` primary sources (filings, the organisation's own documents on another domain, partners' reports); social media, aggregators and media are never cited. Survivors are `gap` rows naming the gap they fill. Unlike discovery, a failed picker keeps nothing.
9. **decision** (`decision.py`) only decides: `nothing to do`, `refresh` (any `changed` or `dead` source, any new source, or any readable gap page) or `full pull` (redesign).
10. **save** (`save.py`) archives and records, then writes rows (below).
11. **delta** (`delta.py`, via `service._refresh`) builds the partial update.

## Free versus full

| | free | full |
|---|---|---|
| Stages | fetch, compare, diff, evidence | all of them, plus judge, discover and gap search |
| Models | none (a test asserts `resolve_model` is never called) | judge and page pickers, and with `refresh` the update model and its grader |
| New sources | never searched ("a free check does not search") | discover and gap search |
| Decision | `service.free_decision` | `decision.decide` |
| Update | not allowed (route returns 422) | only if `refresh` and the decision is `refresh` |

`free_decision` is where the extra state **`NEEDS_JUDGE`** ("needs the judge") comes from. Without the judge, a page whose text differs but whose facts all still hold (`differs`) cannot be called minor or changed. The order is: redesign gives `full pull`; any `changed` or `dead` gives `refresh`; any remaining `differs` gives `needs the judge`; otherwise `nothing to do`. `NEEDS_JUDGE` is allowed by the `decision` check constraint in migration `0062` and surfaces on the screen as "Some text changed, every fact is still there" with an "Ask the judge" button that starts a full run. A full run never ends in it, because the judge turns every `differs` into `changed` or `minor`; a redesign skips the judge and `decision.settle` turns remaining `differs` pages into `changed`.

An important operational nuance: `nothing to do` can still hide `unverified` sources. Both the screen (`verdictOf`) and the supervisor tool (`_changes_next`) distinguish "nothing changed" from "nothing could be opened" and never call research current when some sources could not be read.

## Runs: what is recorded

Every check through `service.run` is recorded, whether it came from the screen, the supervisor, or `make source-check ... WRITE=1`.

**`source_check_runs`** (migration `0062`): one row per run with `run_id`, `slug`, `depth` (`free` or `full`), `requested_by`, `started_at`, `finished_at`, the `decision`, an `error` when it failed, and `refresh_row_id` / `refresh_summary` for the partial update it saved or the reason it saved none.

**`source_checks`** (`0059`, extended by `0062` and `0063`): one row per source per run, sharing `run_id`. It stores the source's `status` (`unchanged`, `differs`, `minor`, `changed`, `unverified`, `dead`, `new`, `gap`), the `baseline_snapshot_id` it was compared with (null for new and gap pages), the `new_snapshot_id` of today's version, the intact / broken / unanchored fact counts, the judge's JSON answer, a `detail` string of stage reasons, the `removed_text` and `added_text` paragraphs and an `evidence` list of each fact sentence with its verdict. RLS makes these tables staff-readable only; the check writes as the owner pool.

**What gets archived.** `save.archive_all` uploads today's version only for sources whose fingerprint differs from the baseline, plus each new and gap page, and does so *before* any row is written, so a snapshot row never names a missing file. An archive failure leaves `new_snapshot_id` null and appends "archive failed" to `detail`. `save.write` then writes snapshots and all rows in **one transaction**: a run is saved whole or not at all. Unchanged sources add no snapshot. NUL characters in extracted text are stripped before insert because Postgres rejects them.

**Locking and the stale window.** A run starts by taking `pg_advisory_xact_lock(4105, hashtext(slug))` and, under that lock, checking `BUSY_SQL`: another run of the same slug with `finished_at IS NULL` that started within the last `STALE_MINUTES = 30` raises `Busy`; otherwise the run row is inserted. So two presses of the button cannot both start a paid run, and a run that died with its request stops blocking after 30 minutes. Lock key 4105 is distinct from Funder Match's 4104. Cancellation (a stopped chat turn) is recorded as `error = 'cancelled'` through a shielded write, so it does not block checks for the window; any other exception is recorded as `error` (type and message, truncated to 500 characters) and the run still returns its id. The frontend mirrors the window: a run unfinished after 30 minutes shows as "stopped", before that as "running".

**Tracing.** Each run is one Langfuse trace named `sangam_source_check` (session `source-check-<run_id>`, tags `source-check` and the depth); the judge, pickers, update and grader nest under it, named `source-check/<step>`. The Langfuse client is configured off the event loop before the job, and traces are flushed afterwards.

## The partial update

Only a **full** run with `refresh` set and decision `refresh` runs `service._refresh`. It is conservative by design:

- `update_refused` is asked by the route *before* anything is paid for: no research on file, the newest research found nothing (`not_found`) or has `entity_kind = 'unknown'`, or the slug was already researched today (a day holds one research row) each refuse with a message (HTTP 409).
- The changed, dead, new and gap sources are packed into one question (`delta.fit`, at most 150,000 characters; dead pages take only leftover room). If only dead pages changed, no model is called: a person decides whether their facts still hold.
- The research model (`RESEARCH_MODEL`) answers keep / update / remove / add per numbered fact; a utility-tier grader checks it against a rubric once, and a failing grade triggers one revision. A failed grader is no veto, and an unusable reply saves nothing.
- **`delta.apply` is the safety net.** An update or add must quote a sentence that is actually on today's page (on the *added* lines for a changed page); findings must pass the same guards as research saves; a removal of a fact whose sentence is still on its page, or whose page is merely gone, is refused. A gap page can only `add` a fact for the gap it was read for, and never one the record already holds.
- Sources whose broken facts were not settled, or whose diff or text was cut for the question, are `stale`: their baseline does not move, so the next check flags them again. Pages read whole move the baseline.
- A delta that changes nothing saves no row but records today's versions on the newest row (`note_reread`), so the next check does not pay again. Otherwise `save_row` inserts a new `entity_research` row carrying forward the frame of the newest row, private findings, unreread snapshots, `supersedes` entries and gaps that no saved finding fills. It is a draft: it reaches the catalog only when a person saves it in Review & save.
- Gap pages are marked in `source_checks.detail` as "the update read it"; a later check does not offer a gap page again unless its text changed, and only pages cited by a saved research row count as read.

## Entry points

**HTTP** (`routes/source_checks.py`, all staff-only via `require_staff`, under `/api/ingest`):

| Route | Purpose |
|---|---|
| `GET /tracked` | every organisation a check can run on, with source count and last successful check (used by the Registry client) |
| `GET /research/{slug}/baseline` | the sources a check would compare and how many facts cite each |
| `GET /research/{slug}/checks` | recent runs of one slug, newest first (limit 20) |
| `GET /checks/{run_id}` | one run with a row per source, ordered changed, dead, new, differs, minor, unverified, other |
| `POST /research/{slug}/checks` | body `{depth, refresh}`; runs synchronously and returns the run detail |

`POST` returns 422 when `refresh` is set without `depth = "full"`, 409 when the update would be refused or there is nothing to compare or a check is already running, and 404 on an unknown run id.

**Supervisor tool.** `check_changes` in `ingest/tools/catalog_tools.py` is called before re-researching a known organisation. It runs the **free** check with `service.run`, then emits a `NEXT:` line: a top-up researcher runs only for fields never answered or gaps `not_reached`; a redesign means a full research; changed pages are named with the `/import/check/<slug>` link; a busy check ends the tool's turn; no baseline or a failed check falls back to a top-up.

**CLI.** `make source-check SLUG=<slug> [UNTIL=<stage>] [WRITE=1] [REFRESH=1]` runs `python -m app.ingest.refresh.change_check` in the backend container. Without `WRITE`, it is read-only: it runs the stages up to `UNTIL` (`baseline`, `fetch`, `hash`, `diff`, `evidence`, `judge`, `discover`, `gaps`, in that order) at full depth, prints each stage's findings and saves nothing, not even a run row. With `WRITE=1` it goes through `service.run` at full depth, so it is a recorded, traced run that shows in the screen's history and respects the busy lock. `--write` cannot be combined with an early `--until`, and `--refresh` requires `--write`.

**Screen.** `/import/check/[slug]` (`frontend/app/(agent)/import/check/[slug]/page.tsx`) redirects non-staff to `/import`. `ChangeCheck.tsx` shows "What Sangam holds" (the baseline), a free "Check for changes" button, the latest run's verdict and per-source results, and the history of earlier runs. `lib/changeCheck.ts` maps the decision to a next action: `needs the judge` offers "Ask the judge" (confirm prompt, "a few cents"), `refresh` offers "Update what changed" (about $0.40, runs full with `refresh`), `full pull` sends the person back to Scout to research again, and a saved update links to Review & save. Each source expands into five step lines (fetch, fingerprints, text, facts, judge) derived from the saved row. The component's cost wording is hard-coded text, not read from the backend.

## Configuration

- `SOURCE_CHECK_JUDGE_MODEL` and `SOURCE_CHECK_GAP_MODEL` choose the judge/discover and gap-search models; empty values fall back to `UTILITY_MODEL`. The update uses `RESEARCH_MODEL`.
- `TAVILY_API_KEY` gates discover and gap search; without it a full check still runs but skips both with a stated reason.
- Source archive copies depend on Storage; without an archived baseline the diff cannot run and a differing page is simply `changed`.

## Status and caveats

Check `docs/CHANGELOG.md` before trusting the plan docs. Its "Not finished" table has no change-check row, but the CHANGELOG entries for the on-screen check (`/import/check/<slug>`), gap search, `0062` (`source_check_runs`), the tracing and the supervisor's `check_changes` are marked "(unmerged)" in the file as read here, while the earlier command stages (#431, #433, #434) are listed with PR numbers. The checkboxes in `docs/features/2026-11-18-scout-change-check-coding-steps.md` are all unticked even though the code exists, so treat that file as a build order, not as status. `docs/features/2026-11-27-incremental-discovery.md` describes the already-read reading and `check_changes` work; it states there is no new migration for it. The repository does not say which of these have actually merged, so verify against git history before relying on a given piece.

Known limits stated in the code and plans: a wrong fact that is not a gap is only caught by this check, not by a top-up researcher; the already-read lookup joins `entity_research.snapshot_ids` without an index; facts from older research rows are loaded for every URL but checked against the newest version of the page, so a fact an earlier row read from a version a later row replaced goes unchecked.

## Tests worth reading

- `backend/tests/test_source_check_service.py`: the free decision table, a free run saving every source and its decision, `NoBaseline` and `Busy` before any run row, one lock covering the busy check and the claim, failure and cancellation recorded on the run, the trace name and output keys, refresh refusals, dead-only pages asking no model, and a no-op delta moving the baseline.
- `backend/tests/test_source_check_routes.py`: staff-only access, 422 and 409 refusals, 404 on a missing run.
- `backend/tests/test_change_check.py` (CLI and baseline), `test_delta.py`, `test_discover.py`, `test_gap_search.py`, `test_judge.py`, `test_snapshots.py` and the two migration tests cover the stages individually; the frontend has `ChangeCheck.test.tsx`. See [Testing overview](../testing/overview.md).

## Related pages

[Sangam Import (Scout)](sangam-import-scout.md), [Import turn](../workflows/import-turn.md), [Data and migrations](data-and-migrations.md), [Frontend](frontend.md).
