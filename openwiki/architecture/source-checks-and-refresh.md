---
type: architecture
title: Source checks, snapshots and refresh
description: How Sangam re-checks entities it has already researched. It covers source snapshots and fingerprints, the change-check pipeline (fetch, hash, diff, evidence, judge, discovery, gap search), the decision, the delta refresh row and its supersedes semantics, the source_checks tables and routes, the ChangeCheck screen, manual registry checks and the brief-refresh command.
tags: [source-check, change-check, snapshots, refresh, scout, supersedes, ingest]
sources:
  - id: openwiki-source-1da3337d024735e7251b8486
    resource: repo://backend/app/api/routes/source_checks.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-061033398dccd82c78363707
    resource: repo://backend/app/ingest/brief_refresh.py
  - id: openwiki-source-7808196f4aecdc53b9018ae9
    resource: repo://backend/app/ingest/brief.py
  - id: openwiki-source-1132ca8ffc5f98086dd1e0ec
    resource: repo://backend/app/ingest/catalog/manual_checks.py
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
  - id: openwiki-source-4228bb0738d8450a4bf98323
    resource: repo://backend/tests/test_check_changes.py
  - id: openwiki-source-b64deeb9a8bb0de9f927d7c1
    resource: repo://backend/tests/test_fetch_status.py
  - id: openwiki-source-db97f9ee6663bdce6218c828
    resource: repo://db/migrations/0058_source_snapshots.sql
  - id: openwiki-source-a7998d397ed82918f1362ebf
    resource: repo://db/migrations/0059_source_checks.sql
  - id: openwiki-source-4d78510ac9551ba1acec19da
    resource: repo://db/migrations/0060_research_supersedes.sql
  - id: openwiki-source-28851a64ac73e4d767290380
    resource: repo://db/migrations/0062_source_check_runs.sql
  - id: openwiki-source-482ba02108336c7d3254345c
    resource: repo://db/migrations/0063_source_checks_gap.sql
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-9171cf3c4fcaaa0b5a5d59a6
    resource: repo://docs/features/2026-11-18-scout-change-check-coding-steps.md
  - id: openwiki-source-1825c6ab7bdcd42d628f6141
    resource: repo://docs/features/2026-11-27-incremental-discovery.md
  - id: openwiki-source-511bcb4aefda41c3ea30ea46
    resource: repo://frontend/features/ingest/components/ChangeCheck.tsx
  - id: openwiki-source-4f6489eed13203fcc0433e06
    resource: repo://frontend/features/ingest/lib/changeCheck.ts
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Source checks, snapshots and refresh

Scout (the research/import agent) saves research as `entity_research` rows whose findings each cite a source URL and an evidence sentence. This subsystem answers "is that saved research still current?" without re-researching. It records which version of every page or report a research run read (a **snapshot**), fetches each source again later, compares fingerprints, and escalates only for what differs. It can then turn the changes into a small **delta** research row that waits for a person in Review & save. Nothing reaches the catalog on its own.

Related: [Sangam import and Scout](sangam-import-scout.md), [Import turn workflow](../workflows/import-turn.md), [Data and migrations](data-and-migrations.md), [Frontend](frontend.md), [Testing overview](../testing/overview.md).

## Status: what is and is not finished

- `docs/CHANGELOG.md`'s **Not finished** table has no row for the change check, snapshots or refresh, so it lists no known unfinished part of this feature. The changelog entries describing it (the change-check screen, gap search, `check_changes`, the `0062` tables) are still marked `(unmerged)`, so the changelog does not confirm it as merged.
- The coding-steps plan (`docs/features/2026-11-18-scout-change-check-coding-steps.md`) has every checkbox unticked, although the code for all of its parts exists. Treat that file as the build order and design intent, not as status. `docs/features/2026-11-27-incremental-discovery.md` is likewise a design doc.
- The incremental-discovery doc flags one open scale item. The "already read" lookup joins `entity_research.snapshot_ids` without an index, and a GIN index is suggested at around 10k funders. No migration here adds one: `0058` only adds the column.
- Deliberate limits in code, not gaps to fix:
  - A refresh never removes a fact because its page is gone.
  - A source that does not fit one model question waits for the next check.
  - A gap page is never added to the baseline.

## Snapshots and fingerprints

`source_snapshots` (migration `0058`) holds one row per distinct version of a URL, unique on `(url, text_hash)`. It has `kind` (`page` or `document`), `archive_key` (the stored copy in the source archive bucket, NULL if Storage was off or the upload failed), and `first_seen_at` / `last_seen_at`. `entity_research.snapshot_ids bigint[]` links a research row to the versions it read. Both tables are staff-read-only under RLS.

- **Fingerprint** (`reading/fingerprint.py`): `text_hash` is sha256 of `normalise(text)`. Normalisation applies NFC, drops zero-width characters, the BOM and soft hyphens, and collapses whitespace. Case is kept because it can carry meaning. Re-spaced or re-encoded copies therefore hash the same. Documents use `document_hash` in `reading/fetch.py`, the same rule the tools use, with the page cap included. The check must hash exactly as the tools did or a long report would never match its baseline.
- **Recording** (`reading/snapshots.py`): when a reading tool archives a page, `remember()` calls `record_snapshot` (`INSERT … ON CONFLICT (url, text_hash) DO UPDATE SET last_seen_at = now()`, keeping the first archived copy). Details:
  - Nothing is recorded without an archived copy, so the file is written first and the row second, and a row never names a missing file.
  - Staff-source and Doc Vault URLs are never recorded.
  - `record_snapshot` never raises, because a read must not fail on bookkeeping.
  - A `collecting()` context variable gathers the ids each researcher read, and the research save writes them to `snapshot_ids`.
- **Already-read short-circuit**: during a Scout top-up (a researcher with a `collecting()` list and a subject slug), `saved_reading` finds the newest non-`wrong_entity` research row of the same slug that read this exact version and that this run has not already recorded. The page reader then answers "already read" instead of resending the text, and the document download tool says the saved file is the version the saved research read and to read its pages only for an open item. The version is still recorded in the run's list. A failed lookup never raises: the page is sent as usual. This is what makes incremental research cheaper.
- **Slow documents**: a PDF too slow to fingerprint (`PdfTooSlow`) is recorded by its bytes hash. A later check that is equally slow to read it reports `unverified`, not `changed`.
- **Archive keys follow moves**: `moved()` updates `archive_key` when promotion shelves a file elsewhere, or the check could not load old text. `read_key` returns the copy the research run actually read, not a newer one a check archived since.

## Entry points

| Entry | Path | Depth |
|---|---|---|
| Scout screen | `POST /ingest/research/{slug}/checks` in `api/routes/source_checks.py` | `free` or `full`, optional `refresh` |
| CLI | `make source-check SLUG=… [UNTIL=stage] [WRITE=1] [REFRESH=1]` → `refresh/change_check.py` | print-only up to a stage, or `WRITE=1` runs the full pipeline recorded |
| Supervisor agent | `check_changes` tool in `ingest/tools/catalog_tools.py` | always `free`, no refresh |

All three converge on `refresh/service.py`. `change_check.py` with `WRITE=1` calls `service.run(..., FULL, refresh, None)`, so a CLI write is a recorded run that shows in the screen's history and honours the busy lock. Without `--write` it calls `service.stages(..., until=…)` and saves nothing. `--write` cannot combine with `--until`, and `--refresh` requires `--write`.

The router is staff-only and uses the owner pool, like `make source-check`. Read routes:

- `GET /ingest/tracked`
- `GET /ingest/research/{slug}/baseline`
- `GET /ingest/research/{slug}/checks`
- `GET /ingest/checks/{run_id}`

## One check, end to end

```mermaid
flowchart TD
    A["POST /research/slug/checks"] --> B{"refresh without full depth?"}
    B -->|yes| X1["422"]
    B -->|no| C{"update_refused?"}
    C -->|yes| X2["409 with reason"]
    C -->|no| D["service.run: load_inputs"]
    D --> E{"any baseline?"}
    E -->|no| X3["NoBaseline, 409"]
    E -->|yes| F["advisory lock, BUSY_SQL, insert run row"]
    F -->|busy| X4["Busy, 409"]
    F --> G["fetch_all: ok, unverified or dead"]
    G --> H["compare fingerprints: unchanged or differs"]
    H --> I["diff against archived text"]
    I --> J["evidence: each fact intact, broken or unanchored"]
    J --> K{"depth and redesign?"}
    K -->|free| L["free_decision"]
    K -->|redesign| M["settle, skip judge and search"]
    K -->|full| N["judge, then discover, then gap_search"]
    L --> O["archive_all, then save.write in one transaction"]
    M --> O
    N --> O
    O --> P{"refresh and full and decision is refresh?"}
    P -->|yes| Q["_refresh: delta, apply, save_row"]
    P -->|no| R["FINISH_SQL records decision"]
    Q --> R
```

One change check from the route through the stages to the save and the optional refresh. A failure after the run row exists is recorded on that row instead.

### 1. Route guards
`run_check` rejects `refresh` with anything but `depth="full"` (422), because the update reads the judge's hints. For a refresh it calls `service.update_refused` before any model is paid for, returning 409 with the reason in these cases:
- no research on file;
- the entity was already researched today (a day holds one research row; `delta.researched_today` checks `researched_on = current_date`);
- `delta.cannot_refresh`: the newest research is `not_found` or its kind is `unknown`.

`NoBaseline` and `Busy` also map to 409.

### 2. Inputs and the baseline
`load_inputs` reads everything the stages need once, then the connection is released. The pool connection is never held while fetching or calling a model. The inputs are:
- the baselines;
- findings per URL;
- the judge `Context` (the newest row's entity kind and open gaps);
- the discovery `Subject` (name plus website domain);
- gap pages earlier checks read.

`baseline.load` runs `DISTINCT ON (url)` over every non-`wrong_entity` research row's `snapshot_ids`, newest row first. A narrow re-run therefore keeps older URLs at the version their own row read. Rows saved before snapshots (`snapshot_ids IS NULL`) are only counted as `unrecorded` and are not checked. With no baseline the run raises `NoBaseline` before anything is written.

### 3. Claiming the run
Inside one transaction `run` takes `pg_advisory_xact_lock(4105, hashtext(slug))`. Funder Match uses key 4104. It then checks `BUSY_SQL`, which looks for an unfinished run younger than `STALE_MINUTES = 30`, and inserts the `source_check_runs` row. Two simultaneous presses cannot both start a paid run. A run that died with its request stops blocking after 30 minutes, and the frontend's `runState` mirrors that window to show "stopped".

### 4. Stages (`service.stages`)
1. **Fetch** (`fetch_status.fetch_all`, three at a time). Each source becomes a `Today` with status `ok`, `unverified` or `dead`.
2. **Compare** (`compare.compare`). An `ok` fetch is `unchanged` if its fingerprint equals the baseline `text_hash`, otherwise `differs`. A failed fetch keeps its own status, so it is never a change. Most sources stop here.
3. **Diff** (`diff.run`). For `differs` sources it reads the baseline text back from the archive and diffs by paragraph. A paragraph that merely moved counts as neither added nor removed. No archive copy gives `changed` ("assumed changed"). An archived PDF too slow to read back gives `unverified`. A text-less document whose bytes changed gives `changed`. An empty diff gives `minor` ("only the order or spacing changed").
4. **Redesign test** (`decision.redesigned`). It needs at least 4 sources, and more than half must have lost most of their old paragraphs. It runs after the diff so a new footer year on every page is not a redesign.
5. **Evidence** (`evidence.run`). Each saved fact's evidence sentence is matched against old and new text with `rapidfuzz.partial_ratio_alignment` at a threshold of 95. Every word and every number of the sentence must also be present, because a changed figure barely moves the fuzzy score. The verdicts are:
   - `intact`: still on the page;
   - `broken`: on the old page but not the new one, which forces `changed` for free;
   - `unanchored`: never found on the old page (a paraphrase), so the check cannot say.
6. **Depth branch**:
   - `free`: no discovery, and `free_decision` returns `full pull` if redesigned, `refresh` if any source is `changed` or `dead`, `needs the judge` if any is still `differs`, otherwise `nothing to do`.
   - Redesign on `full`: `decision.settle` marks `differs` as `changed` and skips both judge and search, since a full pull rereads everything.
   - Otherwise `full`: the judge, discovery, then the gap search (below).
7. **Decision** (`decision.decide`): `full pull` on redesign. Otherwise `refresh` if there is any new source, any gap source actually read, or any `changed` or `dead` source (`ACT_ON`). Otherwise `nothing to do`. `unchanged`, `minor` and `unverified` never trigger work.

The decision values `nothing to do`, `refresh`, `full pull` and `needs the judge` are constrained in `source_check_runs.decision` (`0062`).

### Judge
`judge.run` calls a cheap model (`source_check_judge_model`, defaulting to `utility_model`) on `differs` pages only, with the diff capped at 12,000 characters per side.
- The prompt marks page text as data, not instructions.
- Structured output is `Judgement`: `meaningful`, `confidence`, `affected_findings`, `new_facts` and `gaps_it_may_fill`.
- `meaningful` gives `changed`, otherwise `minor`.
- A judge error or empty answer gives `changed`, never a crash.
- Out-of-range finding numbers are dropped, and `new_facts` are kept only if the excerpt is a verbatim quote of the added lines.
- The answer is kept on the check as `judgement`, as hints for the update.

### Discovery and gap search
Both need `TAVILY_API_KEY` and a recorded website for the entity. The run records why one was skipped (no key, no research row, no website, a website on a shared host, or no open gap a page elsewhere could fill).
- **Discovery** (`discover.run`): three Tavily searches restricted to the funder's own domain (annual or CSR report, new programme, call for proposals). Hosts on shared platforms are skipped.
  - Results whose URL is already known are dropped, and the picker model chooses among the rest.
  - Picks are fetched. A pick is dropped as "the same text as a source already read" if its fingerprint matches any known hash, or if it is `dead` or `unverified`.
  - Survivors are `new`. A failed lead judge leaves leads unjudged, to be retried next check, and a failed search leaves the other two.
- **Gap search** (`gap_search.run`): for open gaps whose reason is `not_stated` or `blocked`, at most 5 gaps and one Tavily search each, **excluding** the funder's domain.
  - It skips program field gaps that carry a programme detail.
  - `citable` drops the funder's own site, social media, wikipedia, manual-aggregator and media hosts.
  - A model picks at most 5 primary-source pages (`source_check_gap_model`).
  - Unlike discovery, a failed judge keeps nothing.
  - Scans and files with no text are dropped.
  - Picks become `gap` leads, merged into the `Discovery` by `gap_search.merge`, so decision, save and delta see one list.
- Pages found by discovery, plus URLs and hashes of gap pages an earlier check already read, are added to the "known" sets so nothing is read twice.

### 5. Save (`refresh/save.py`)
`archive_all` first archives today's version of each source whose fingerprint differs (`differed`), plus each new and gap page. Only then does `write` open one transaction: a run is saved whole or not at all. Inside it:
- `RECORD_SQL` upserts a snapshot for each archived version.
- One `source_checks` row is inserted per source, baseline source, `new` lead or `gap` lead.
- A failed archive leaves `new_snapshot_id` NULL and appends "archive failed" to `detail`, and the run still saves.

Each row stores:
- the status and the intact, broken and unanchored counts;
- the `judge` JSON, `detail`, and the removed and added paragraphs (NUL stripped for Postgres);
- `evidence` JSON of per-fact verdicts.

`Saved.snapshot_ids` maps URL to today's snapshot id, for the refresh step.

### 6. Finish, failure and cancellation
`FINISH_SQL` sets `decision`, `finished_at`, `refresh_row_id` and `refresh_summary`. The whole of `_check` runs inside `traced_job("sangam_source_check")`, and the Langfuse client is built off the event loop first.
- Any exception after the run row exists is caught: the run is marked with `error = "Type: message"` (truncated to 500 characters), and `run` still returns the id. The route therefore returns a 200 with `error` set, and the UI shows "The check failed".
- `asyncio.CancelledError` (a stopped chat turn) writes `error = "cancelled"` under `asyncio.shield`, then re-raises. Otherwise the run would look running and block checks for 30 minutes.
- Traces are flushed in a thread in `finally`.

## Fetch status handling

`fetch_status.classify` is built so a failed fetch is never mistaken for a change. It tests in a fixed order, so an earlier rule wins:

1. Sangam's own disk was full (`Fetched.disk_full`): `unverified` with the plain reason "Sangam's disk was full". This is checked first because the cause is Sangam's, not the source's, and the fetch layer also reports it as a refusal.
2. Refusal by the access registry: `unverified`.
3. HTTP 404 or 410: `dead`.
4. Over the download limit, a fetch error, or any other non-2xx status: `unverified`.
5. Redirect from a deep path to the site root (a soft 404): `dead`, unless the content still hashes to the baseline's fingerprint (`known`), as when the URL always landed on the home page.
6. The URL now serves the other kind (a document where a page was expected, or an HTML page where a document was expected): `unverified`.
7. No readable text and no downloaded file: `unverified`. A scanned document with a file but no text is still `ok`.
8. Otherwise `ok`, with text and a fingerprint.

`fetch_today` picks the fetch path by the baseline's kind. A new lead whose URL looks like a page but serves a document (such as `/download?id=42`, with no baseline hash) is re-fetched as a document. A baseline page that now serves a PDF is not: it stays `unverified` rather than being compared as a document. Each document is downloaded into its own scratch subfolder so two `annual-report.pdf` files never collide, and it is fingerprinted with the tools' `document_hash`. If a document is too slow to extract, it is `ok` only when its raw bytes hash equals the baseline's fingerprint, and otherwise `unverified`. Any other bytes hash would be a false change.

Unverified sources keep their own status through every later stage. They appear in the screen as "Couldn't open", and a `nothing to do` decision with unopened sources is explained in the UI, since those sources were not actually read.

## Delta refresh and supersedes

A refresh runs only when the request had `refresh=true`, depth is `full`, and the decision is exactly `refresh`. `service._refresh` re-checks that it can still run (entity exists, not researched today, `cannot_refresh` is clear). Then:

1. `delta.sources` builds what the updater reads: each `changed` or `dead` source with its facts numbered `f1..fN` and given their evidence verdict (`page gone` for a dead page), then each `new` and `gap` source. `fit` keeps as many as fit `MAX_QUESTION = 150,000` characters, with dead pages last. The rest wait for the next check with baselines unmoved.
2. If every remaining source is `dead`, no model is called: "a person decides whether their facts still hold".
3. `delta.propose` asks the research model (`research_model`, JSON-schema structured output) for a `Delta`: `keep`, `update`, `remove`, `add`, `gaps_closed` and a summary. The prompts are `prompts/research_delta.md` and `delta_rubric.md`. A utility-model grader checks it once against the rubric, and the delta is revised once if it fails. A failed grader or revision never vetoes. A reply that is no delta saves nothing and says so.
4. `delta.apply` is the code's gatekeeper, independent of the model:
   - Every new or updated finding must validate as a `Finding` and pass the same `source_guards.check_research` a research save runs (plus the org tiering rule).
   - Its evidence sentence must be on the source via `on_page`. For a changed page the sentence is checked against the added lines only, so an old sentence cannot pass as new.
   - A page read only for a gap may add only a fact filling that gap (`own_gap`), and never a fact the record already holds by `fact_key`.
   - A `remove` of a fact from a gone page is refused, and so is a `remove` of an `intact` fact. The latter is also counted as unhandled, so its page stays stale and a person reviews it next time.
   - A `broken` fact the model neither kept, updated nor removed is "unhandled".
   - Unhandled facts and sources too long to show in full (`was_cut`) are marked **stale**, so their baseline does not move and the next check flags them again.
5. If nothing was applied, `note_reread` appends today's snapshot ids to the newest row's `snapshot_ids`, so the baseline advances and the next check does not repay for the same versions. No new row is saved.
6. Otherwise `save_row` inserts today's `entity_research` row inside a transaction:
   - It carries the newest row's frame forward (name, kind, website, goals, years, resolved ids).
   - Findings are the applied ones plus private findings carried with a `carried` mark.
   - `supersedes` is the JSON list from `apply`.
   - `snapshot_ids` are today's versions of re-read tracked sources, plus the earlier row's ids for pages not re-read. Gap pages are read but never join the baseline, since rechecked as ordinary pages they could change their own facts.
   - Gaps close only if a saved finding actually fills them, with year and field respected.
   - It re-checks `researched_today` as a race guard.
   - `stopped_reason` begins "A refresh", and the summary gets one `Refreshed:` note.
   - The row waits in Review & save, and the run's `refresh_row_id` links to it.

Migration `0060` adds `entity_research.supersedes jsonb NOT NULL DEFAULT '[]'`. Each entry is `{key, source_url, evidence, updated?}` from `brief.superseded`, naming a fact by `brief.fact_key` plus its source and sentence, because one page can hold two facts with the same key. `brief.merge_findings` applies a row's `supersedes` to everything laid down before it, so a removed fact is not resurrected by older rows. Details:
- A removal ends only copies from the named source (and sentence, when named). A copy cited from another source was not rechecked and stays, and a stronger copy displaced earlier can come back.
- `updated: true` entries mark facts the same row's findings replace. An update outranks the copies it was checked against, even a stronger stale copy from another source.
- Entries saved before they named a sentence end every copy from their source.
- An update to another year or programme (a different `fact_key`) is counted as an add, and the old fact stands beside it.

## Tables and read model

| Table | Written by | Role |
|---|---|---|
| `source_snapshots` (`0058`) | reading tools, `save.write` | One row per URL and fingerprint |
| `source_checks` (`0059`, extended by `0062`/`0063`) | `save.write` | One row per source per run |
| `source_check_runs` (`0062`) | `service.run` | One row per run: depth, decision, requester, timestamps, error, refresh row id and summary |
| `entity_research.snapshot_ids`, `.supersedes` (`0058`, `0060`) | research save, `delta.save_row`, `note_reread` | The baseline link, and the removed facts |

`source_checks.status` values, as constrained by the migrations, are `unchanged`, `differs`, `minor`, `changed`, `unverified`, `dead`, `new` and `gap`. `0059` started with six values. `0062` added `differs`, meaning a free check stops before the judge. `0063` added `gap`. All three tables are staff-only SELECT under RLS.

`repositories/source_checks.py` provides the read model:
- `list_tracked` returns each slug that has snapshot-linked research. The kind and id come from the newest *saved* row with a resolved funder or org, because a refresh row is not saved yet and a later empty run has kind `unknown`.
- `list_runs` and `get_run` return runs. Rows are ordered by importance: changed, dead, new, differs, minor, unverified, then the rest.
- `today_hash` is derived: the baseline's hash for `unchanged`, the new snapshot's otherwise.

The gap-page memory is stored in these tables as well. `GAP_URLS_SQL` counts a gap URL as read only if a saved research row cites it. When an update reads a gap page, `MARK_READ_SQL` appends " · the update read it" to that row's `detail`, and `GAP_HASHES_SQL` uses that mark to avoid offering a page whose text has not changed.

## ChangeCheck UI

`frontend/features/ingest/components/ChangeCheck.tsx` backs `/import/check/[slug]`, using `lib/changeCheck.ts`.
- It loads the baseline (each source, kind, fact count, read date, whether a copy is kept, and the unrecorded count) and the run history, and shows the newest run.
- The buttons map to the decision. "Check for changes" runs the free check. `verdictOf` maps `needs the judge` to "Ask the judge" (a few cents, full depth), `refresh` to "Update what changed" (about $0.40, full plus `refresh`), `full pull` to a link back to Scout research (about $2), and a saved update to a Review & save link. Paid steps confirm first.
- Server refusals (busy, no baseline, researched today) surface as the error text.
- `stepOf` drives a four-step bar (Baseline, Compare, Decide, Review). Each source expands into stages (fetch, fingerprints, text diff, facts) with the removed and added paragraphs and each fact's verdict ("Still there", "Gone or changed", "Can't tell").
- A run that errored shows "The check failed".

The supervisor's `check_changes` tool also feeds Scout. It is staff-only and runs the free check (`service.run(..., FREE, False, ...)`) before researching a known organisation, matching saved research by name or slug (and saying so when the match was by name). Its optional `asked` list names fields the person requested, which force a top-up even where an earlier run found nothing. It returns a summary plus a NEXT line:
- Nothing changed and nothing open: launch no researcher and report the research as current.
- Unanswered fields or unreached gaps: a top-up researcher.
- `refresh` or `needs the judge`: name the changed pages and point to `/import/check/<slug>`, with a top-up when one is worth running.
- Redesign (`full pull`), or no baseline: research in full as usual.
- Unopened sources: if some sources were `unverified`, it never calls the research current, and if none could be opened it researches in full.
- Busy or failed check: it reports that, still topping up what was asked.

`gap` rows are excluded from its counts.

## Neighbouring checks and refreshes

Two other pieces share the vocabulary but are not part of the pipeline above. Neither reads `source_checks` or `source_snapshots`.

### Manual registry checks (`catalog/manual_checks.py`)
The staff-only supervisor tool `record_registry_check` records a registry check a staff member made by hand, such as when a CAPTCHA or sign-in stops Sangam reading the registry. `manual_checks.record` writes to `org_identifiers`, not to research.
- The checker is always the signed-in staff member of the conversation, never an argument. It refuses when no staff user is attached, for an unknown `id_type` or `status`, a non-http(s) `source_url`, or a note over 500 characters.
- It refuses a `checked_on` in the future. A date before today is stored as that day's noon IST.
- A document id must belong to the same organisation's Doc Vault. With one the check is stored as `evidenced`, and without one it is `claimed`.
- `manual_check` ranks level with a registry read, above everything else. Between equals a newer dated check replaces a different status, because registrations lapse. An older check, or an undated row with a different status, is kept and the difference is reported as a conflict.
- `check_blocked` never replaces a real status.
- A check that agrees with the stored row confirms it and refreshes the check date and checker. Anything not decided here goes through `write_org_identifier`, so the normal evidence-tier rules apply.
- The reply always says which of taken, replaced, confirmed, noted or held happened, and lists conflicts for a person.

### Brief refresh (`ingest/brief_refresh.py`)
`make brief-refresh [SLUG=x] [APPLY=1]` rebuilds published entity briefs from their own saved research rows, with no new research or fetching. It is a dry run unless `APPLY=1`.
- It loads every `entity_research` row (or one slug's) and refreshes up to 8 briefs at once (`AT_ONCE`). For each brief it reads the published markdown from the source archive and merges the facts. `needs_call` decides whether the executive summary needs a model call.
- A brief that cannot be read is counted as `unreadable` and left alone, never overwritten. A failed brief is counted as `failed` while the rest continue.
- Only a brief whose text changed is published, and only with `APPLY=1`. Without it the run prints counts and an estimate of model calls and tokens for `brief_summary_model`.

## Configuration and operations

- `SOURCE_CHECK_JUDGE_MODEL` and `SOURCE_CHECK_GAP_MODEL` default to `UTILITY_MODEL`. The delta uses `RESEARCH_MODEL` and its grader `UTILITY_MODEL`. Discovery picks use the judge model.
- `TAVILY_API_KEY` enables discovery and the gap search. Without it the full check still judges and decides but searches nothing.
- Per-run scratch files live in a temp folder that disappears at the end of the run. Fetches are capped at 3 concurrent.
- Each run is one Langfuse trace named `sangam_source_check`, with model calls named `source-check/<step>`.

## Where tests live

- `backend/tests/test_source_check_service.py`: the free decision table, busy lock and claim, failure and cancel marking, refresh gating, baseline movement and gap handling.
- `test_source_check_routes.py`: staff-only access, the 422 and 409 refusals, history.
- `test_delta.py`: `apply` refusals, supersedes merging, the delta prompt and `save_row`.
- `test_fetch_status.py`, `test_diff_evidence.py`, `test_judge.py`, `test_discover.py`, `test_gap_search.py` and `test_decision.py`: each stage in isolation.
- `test_fingerprint.py`, `test_snapshots.py`, `test_snapshots_integration.py`, `test_baseline_integration.py`, `test_source_snapshots_migration.py` and `test_source_checks_migration.py`: fingerprints, recording and the migrations.
- `test_check_changes.py`: the supervisor tool's NEXT line (staff gating, top-ups, asked fields, unopened sources, redesign, busy and failed checks, gap rows not counted).
- `frontend/features/ingest/components/__tests__/ChangeCheck.test.tsx`: the screen.

## Extending safely

- A new stage belongs in `service.stages` and the `STAGES` list in `change_check.py`, with a `describe` function for the CLI. A new source status needs a migration for the `source_checks_status_check` constraint (as `0062` and `0063` did), plus `statusOf`, `stepsOf` and the repository's ordering.
- Anything the refresh saves must pass `delta.apply`'s checks. Keep that code, not the model, as the authority on quoting and on what may be removed.
- Preserve the order "archive first, then rows", and the rule that a stale baseline never moves past something unsettled.
