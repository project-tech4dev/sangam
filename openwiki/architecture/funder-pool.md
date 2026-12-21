---
type: architecture
title: Funder pool (queued research workers)
description: How the funder pool queue (funder_pool, funder_ingest_settings) is loaded from an export, claimed in rank order by a separate worker process, researched headlessly with Scout, and ended as done, not_saved, skipped, needs_review, pending or failed. Covers concurrency and disk limits, lock recovery, failure handling, the not_saved state and its Review save/undo link, Review requeue, the researcher context each request carries, and how results reach the catalog through Scout's automatic save.
tags: [funder-pool, queue, worker, scout, ingest, concurrency, postgres, not-saved]
sources:
  - id: openwiki-source-5f5b95b3d6a215fa02ceb945
    resource: repo://.env.example
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-10e08c1deca7d7728d8240c4
    resource: repo://backend/app/db/pool.py
  - id: openwiki-source-6d3f929e07c0db621e62c112
    resource: repo://backend/app/ingest/catalog/autosave.py
  - id: openwiki-source-2eada54180282613e1f83f95
    resource: repo://backend/app/ingest/catalog/identity.py
  - id: openwiki-source-538e8da8e6d92b2f24b1a6fa
    resource: repo://backend/app/ingest/catalog/save.py
  - id: openwiki-source-37b999e1f6fb5c4cc27629cd
    resource: repo://backend/app/ingest/catalog/undo.py
  - id: openwiki-source-7d480e75db10aae51a0f227b
    resource: repo://backend/app/ingest/middleware.py
  - id: openwiki-source-fb3fa8fb8ac4a60ccbeed7a5
    resource: repo://backend/app/ingest/pool/job.py
  - id: openwiki-source-b11fa3305a3784c7f18ec0ab
    resource: repo://backend/app/ingest/pool/load.py
  - id: openwiki-source-f92b3b8ad1b1f794f16c7183
    resource: repo://backend/app/ingest/pool/queue.py
  - id: openwiki-source-2254c70745b0740356800a41
    resource: repo://backend/app/ingest/pool/resave.py
  - id: openwiki-source-e4f171e3afdd1a1a6b300f1b
    resource: repo://backend/app/ingest/pool/spec.py
  - id: openwiki-source-743bfe424fe58517ff750c74
    resource: repo://backend/app/ingest/pool/worker.py
  - id: openwiki-source-5bbf3fdda505faeaf7f77eec
    resource: repo://backend/app/ingest/reading/search_health.py
  - id: openwiki-source-0d17131d8d0622af15048684
    resource: repo://backend/app/repositories/ingest.py
  - id: openwiki-source-6cd6a3e15677a10b977b60b9
    resource: repo://backend/tests/test_funder_pool_flow.py
  - id: openwiki-source-cfe8cf02caea31fba98834d8
    resource: repo://backend/tests/test_funder_pool_integration.py
  - id: openwiki-source-6189b5ce088e6b1cdba5f53f
    resource: repo://backend/tests/test_funder_pool.py
  - id: openwiki-source-e76e6517b35f9f6f33646a49
    resource: repo://db/migrations/0065_funder_pool.sql
  - id: openwiki-source-c461fc4a94e90bccec10fe02
    resource: repo://db/migrations/0067_funder_pool_max_parallel.sql
  - id: openwiki-source-4e0831b8f1a85a416b108341
    resource: repo://db/migrations/0068_funder_pool_requeue_answered.sql
  - id: openwiki-source-f8a51de8528fc37cd40c5315
    resource: repo://db/migrations/0069_funder_pool_worker_user.sql
  - id: openwiki-source-e55cc9f06626ee09176d91c3
    resource: repo://db/migrations/0074_funder_pool_not_saved.sql
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-4ac33c45218d6389e604f981
    resource: repo://features-plans/funder-pool/2026-12-06-pool-researcher-context.md
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Funder pool (queued research workers)

The funder pool is a background queue of candidate funders. A single worker process claims them in rank order, resolves each against the funders Sangam already holds, and researches the rest with the same Scout (Sangam Import) agent that staff use interactively. It exists so that thousands of ranked candidates from an export can be researched without a person typing each one into Scout.

> **Disambiguation.** "Pool" here means the *work queue* in the `funder_pool` table. It is unrelated to the database connection pools: the owner `AsyncConnectionPool` returned by `app.db.pool.get_pool()` and the `CallerPool` wrapper that runs a request's queries as `anon` or `authenticated` so RLS applies (see [Auth, roles and RLS](auth-roles-rls.md); `backend/tests/test_caller_pool.py` tests that caller pool, not the funder pool). The funder pool worker does open an ordinary owner connection pool of its own, but that is plumbing, not the queue.

The code lives in `backend/app/ingest/pool/`:

| Module | Role |
|---|---|
| `spec.py` | `PoolSpec`: what one pool is (table, settings table, row key, the column linking to Sangam, the columns `finish` fills, claim filter, loader columns and refresh clause). `FUNDER` is the funder pool's. |
| `load.py` | `make pool-load FILE=...`: upserts the export CSV into the spec's table. |
| `queue.py` | The queue's SQL: enabled settings, stale-lock recovery, free slots, claims, and how a row ends. |
| `job.py` | `process`: handles one claimed row (resolve, maybe research, record the verdict). |
| `worker.py` | `make pool-worker`: the long-running loop, the Scout request and driver, disk and search guards, shutdown. |
| `resave.py` | One-off `python -m app.ingest.pool.resave [--dry-run]`: runs automatic save again over `not_saved` rows that were held as too thin. |

`pool/__init__.py` is empty. The queue's tables come from migrations `0065`, `0067`, `0068`, `0069` and `0074` (see [Data and migrations](data-and-migrations.md)).

**One engine, two pools.** `queue.py`, `load.py` and `worker.py` take a `PoolSpec` and default to `FUNDER`; the NGO pool (`app.ingest.ngo_pool`, with its own `ngo-pool-worker` compose service that extends `pool-worker`) supplies its own spec, process and request. The spec's name is the advisory-lock prefix, the `ingest_runs` source and the logger name. A non-funder pool must bring its own `process` and `ask`, or `worker.main` raises `ValueError`. The worker's lock, status and run behaviour below is therefore shared, but the resolve-and-research logic in `job.py` and the not-saved link back from Review described here are the funder pool's.

## Data model

- **`funder_pool`** has one row per candidate: `pool_funder_id` (unique), `category`, `name`, `cin`, `rank_in_category`, `score_total`, `csr_spend_3y_avg_cr`, a free-form `signals` JSON object, and the worker's state: `ingest_status`, `priority_override`, `attempts`, `locked_at`, `locked_by`, `last_attempt_at`, `last_completed_at`, `last_error`, `last_run_id` (to `ingest_runs`), `research_slug` (the row's own saved research, added by `0074`) and `funder_id` (to `funders`, `ON DELETE SET NULL`). `ingest_status` is checked to be one of `pending`, `running`, `done`, `not_saved`, `failed`, `skipped`, `needs_review`.
- **`funder_ingest_settings`** has one row per category and is the operator's control panel: `enabled`, `max_parallel` (0 to 20), `min_csr_spend_cr`, `daily_cap`, `max_attempts` (default 3) and `lock_timeout_min` (default 60). The migration seeds five categories (`indian_csr`, `western_funders`, `hni_family`, `government_india`, `bilateral_multilateral`), **all disabled**, so a fresh worker claims nothing until someone enables a category.
- **`funder_pool_status`** is a view that full-joins `funders` and the pool, so every funder, pooled or not, shows a pull status (`in_sangam` when never pooled). It is `security_invoker`, so the caller's RLS still applies.
- Staff can read all three through RLS policies on `app.is_staff()`. Nothing in the migration lets `authenticated` write: the worker and loader write as the database owner. The Ask Sangam SQL catalog deliberately excludes these tables (see [Ask Sangam](ask-sangam.md)).

The table is "a queue, not a second funders table": once a row is researched, `funders` is the truth, and `funder_pool.funder_id` merely links to it.

### Migrations

- `0065_funder_pool.sql` creates the two tables, the index on `(category, ingest_status, priority_override, rank_in_category)`, the view and the RLS.
- `0067_funder_pool_max_parallel.sql` changes the `max_parallel` default from 2 to 5 and moves only seeded rows still at 2 with `updated_by = 'migration'`; a value a person set (even 2) is kept. The reasoning is that the per-machine `POOL_MAX_JOBS` is what normally limits a worker.
- `0068_funder_pool_requeue_answered.sql` is a one-off data fix: pool rows parked as `needs_review` with a "a close name in Sangam…" error whose queue item was already `accepted` or `rejected` go back to `pending`, error cleared, one attempt given back. It back-fills what the Review answer now does going forward (see [Review requeue](#review-requeue)).
- `0069_funder_pool_worker_user.sql` inserts the worker's own `users` row (`00000000-0000-0000-0000-000000000002`, `funder-pool-worker@sangam.invalid`) so its automatic saves record who made them. It is not staff in RLS, and nobody can sign in as it. Details are in [Auth, roles and RLS](auth-roles-rls.md).
- `0074_funder_pool_not_saved.sql` adds the `not_saved` status and the `research_slug` column (partial index where not null), then repairs history: each `done` row gets one research slug (its run's research by name, else the sole research in its run, else the newest by name, using plain equality joins because an `OR` join timed out in production); `done` rows whose research a person already saved from Review are linked to the funder it made; every other `done` row without a `funder_id` becomes `not_saved`, with the automatic save's reason as `last_error` when one was recorded (see [Not saved](#not-saved-and-the-link-back-from-review)).

## Loading candidates

`load.py` reads the CSV with exactly the spec's `columns` (a missing column raises `ValueError`), turns blanks into NULL, parses `signals` as JSON (empty becomes `{}`), defaults `ingest_status` to `pending`, and upserts every row in one transaction keyed on the spec's `key` (`pool_funder_id`), then prints inserted/updated counts and a category-by-status table.

The upsert is deliberately narrow. On conflict it refreshes only the spec's `refresh` clause, what ranks and describes a candidate: `name`, `rank_in_category`, `score_total`, `csr_spend_3y_avg_cr`, `signals`, `export_version`, plus `updated_at`. Ingest state, `cin`, `funder_id`, attempts and locks stay the worker's, so re-running a newer export never resets progress. `test_funder_pool.py::test_the_update_never_touches_worker_state` pins this.

## The worker process

`python -m app.ingest.pool.worker` is started by `make pool-worker`, which runs the `pool-worker` compose service from the `pool` profile. That service reuses the backend image and environment, exposes no port, restarts `unless-stopped`, and gets a `stop_grace_period` (150 s) longer than the worker's own shutdown grace (120 s). It is off unless asked for.

### Loop and concurrency

`main()` opens an owner connection pool, assigns it to `app.db.pool.pool` (so Scout's tools find it through `get_pool()`), installs `SIGTERM`/`SIGINT` handlers, and then runs `tick` every `TICK_SECONDS` (60 s). Each tick:

1. **Disk housekeeping first.** It deletes downloads older than `DOWNLOADS_MAX_AGE_MIN` (default 60, validated to be at least 30 so no file a 30-minute run could still be reading is removed), then checks free space where downloads are written. Below `POOL_MIN_FREE_DISK_MB` (default 2048) it logs "heartbeat paused: low disk" and claims nothing, because a full disk would read as a gap in every source and waste researches.
2. **Web-search health.** If the process-wide `HEALTH` tracker has seen ten web searches fail in a row (`FAILS_TO_PAUSE`) the tick claims nothing, because empty research still costs money. While paused it runs one test search when due (5 min, 15 min, then hourly) and resumes when it succeeds. Credit or key errors (HTTP 401, 432, 433) are never retried: only restarting the worker clears them. Other 4xx errors are treated as the query's fault and do not count.
3. Reads enabled categories from `funder_ingest_settings`, so toggling `enabled` or changing limits takes effect within a minute with no restart.
4. Rotates the category order by `time // 60 % n` so one category cannot always take every slot.
5. For each category, asks `queue.claim(...)` for at most `MAX_JOBS - len(running)` rows. A failing category is logged and skipped; it does not strand rows another category already claimed.
6. Starts an `asyncio` task per claimed row immediately (a claimed row with no task would sit `running` until its lock expired).

A failing tick is logged and the loop carries on.

Three independent limits bound parallelism:

| Limit | Scope | Where |
|---|---|---|
| `POOL_MAX_JOBS` (default 2) | Jobs at once in one worker process, across categories | env, `worker.MAX_JOBS` |
| `max_parallel` | Rows `running` in one category, across **all** workers | `funder_ingest_settings` |
| `daily_cap` and `min_csr_spend_cr` | Attempts started today per category, and a minimum 3-year average CSR spend | `funder_ingest_settings` |

`.env.example` documents sizing: one job peaked near 940 MiB, so budget about 1 GB per job via `POOL_WORKER_MEM_LIMIT`, and raise `DB_POOL_MAX_SIZE` as jobs hold pooled connections too.

### How a claim works

`queue.claim` runs in one transaction and takes `pg_advisory_xact_lock(hashtext('funder_pool:<category>'))`, so two workers cannot each count free slots and then each take a full `max_parallel`. Under that lock it:

1. **Recovers stale locks** (`RECOVER`): a `running` row locked longer than the category's `lock_timeout_min` goes back to `pending`, or to `failed` once `attempts >= max_attempts`, with `last_error = 'lock expired after N min'`; its last `ingest_runs` row is marked `failed`.
2. **Computes free slots** (`FREE`): `max_parallel` minus rows currently `running`, capped by what is left of `daily_cap` (rows with `last_attempt_at` today); never below 0, and no cap if `daily_cap` is NULL.
3. **Claims** (`CLAIM`): selects `pending` rows whose spend meets `min_csr_spend_cr`, ordered by `priority_override NULLS LAST, rank_in_category`, `LIMIT free FOR UPDATE SKIP LOCKED`, and sets `running`, `locked_at`, `locked_by`, `attempts + 1`, `last_attempt_at`.

`test_funder_pool_integration.py` proves this against a real Postgres inside a rolled-back transaction: a priority-overridden row jumps the queue, a row under the spend floor is never claimed, a second claim when slots are full returns nothing, the daily cap counts today's attempts, and a stale lock returns to `pending` and fails its run.

### Ending a row

`queue.finish` ends both the pool row and its `ingest_runs` row, but only `WHERE id = %s AND locked_by = %s AND attempts = %s`. If lock recovery already gave the row to another worker, a late `finish` from the first claim touches nothing (integration test: the first claim ending late must not disturb `w2`'s). `funder_id`, `cin` and `research_slug` are applied with `coalesce`, so they only fill in and never clear. Status `done`, `not_saved` or `skipped` stamps `last_completed_at`, and when the ended row names a funder the spec's `on_complete` runs (`sectors.sync`, which fills Schedule VII clause tags from the funder's MCA sectors). The run is marked `failed` for `pending`/`failed`, otherwise `finished`.

`queue.fail` handles an attempt that raised: back to `pending`, or `failed` once `attempts` has reached the category's `max_attempts` (3 if the settings row is gone). The error is truncated to 1000 characters.

### Failure handling and shutdown

`worker.run_one` wraps `job.process`:

- An ordinary exception fails **that attempt only** (`queue.fail`), logs, and never stops the worker.
- `CancelledError` (shutdown) puts the row back to `pending` with `refund=True`, giving the attempt back, since a shutdown is not a failure, then re-raises.
- On SIGTERM the loop stops ticking, waits up to `POOL_SHUTDOWN_GRACE_SECONDS` (default 120) for running jobs, then cancels the rest.
- A single research run is capped at `RUN_TIMEOUT_SECONDS` (1800 s); past that it counts as a failed attempt and the row retries. Crashed or killed workers are covered by lock expiry (default 60 min).

### Driving Scout headlessly

`Scout` builds one Import agent (`build_ingest_agent`) lazily on first use, with an in-memory checkpointer, and runs each row in its own thread `funder-pool-<pool_funder_id>-<attempts>`; the thread is deleted afterwards so finished rows' messages do not accumulate.

- `request(row)` composes what a staff member would type: name and category, aliases, parent, CIN, IATI id, and for US foundations the EIN and IRS India grant totals, plus the researcher context described [below](#researcher-context-in-the-request). It says "Research this one organisation only and report back" and does not mention saving; saving is Scout's automatic save.
- `research` sets `chat_scope` to `job.WORKER` (`CallerScope` with the worker user id and `is_staff=True`), so Scout's tools see a staff caller and automatic saves are attributed to the worker user.
- Scout normally pauses to ask which sources to use. `_until_done` answers that one interrupt (`choose_sources`) with a fixed `SOURCES`: the open web and Sangam's library, no vault, no staff paths. Any other pause raises ("which the worker never answers"), and more than three pauses raises "kept pausing".
- `summaries(state)` collects each researcher's JSON summary from the supervisor's `task` tool messages (only those with a `slug`).

### Researcher context in the request

Pool research used to spend much of its time chasing MCA sites, staff files and company-data aggregators for facts the pool row already held or Sangam loads from elsewhere. The request (and the researcher prompt and funder skill it leans on) now says what is already known and where the rest comes from:

- **MCA facts**, only when `signals.sources` contains `mca_csr`: the 3-year average CSR spend (`₹2.60 crore` form, omitted unless the average parses and is above 0, so no "₹0.00"), the last filed year when known, and `signals.themes` when it is a non-empty list. `mca_lines` always adds that Sangam loads the yearly statutory CSR figures from MCA data separately, so the researcher must not look on `mca.gov.in` or `csr.gov.in`, should record CSR spend the funder's own annual report states, and otherwise leave one `csr_spend` gap per year with reason `not_reached` and detail `MCA_LOADED` ("loaded from MCA data separately"). A foreign or IATI row gets none of this.
- **No staff files**, for every request: "do not call read_source_rows, and a staff file is never a gap". The researcher prompt (`entity_researcher.md`) matches: a staff file not chosen is never a gap's source or a reason for `partial`. A normal staff-driven Import run, where files were chosen, is unaffected.
- **A known CIN skips company-data sites**: the funder skill tells the researcher, when the task gives a CIN, to open no aggregator (InstaFinancials, IndiaFilings, Zauba, Tofler and the like) and go to the funder's own domain and exchange-filed annual report.

`test_funder_pool.py` pins the request wording (spend formatting for `Decimal`/`str`, missing year, non-list themes, non-MCA rows, the no-staff sentence) and `TestResearchPromptScope` pins the prompt and skill sentences.

The statutory yearly figures, themes and Funder Match are not produced by the pool. They come from `make csr-funder-data` (steps `mca,themes,match`; a dry run unless `APPLY=1`), which the plan treats as a documented batch step to run after a pool batch. Check the dry run's count first, since the `themes` step calls a model. The plan's own trial of about five real rows against the previous 3,955 pool runs is an operator step, not code, and `docs/CHANGELOG.md`'s "Not finished" table lists nothing open for this plan; what it does list for the pool is the missing admin screen for settings and status (SQL until then) and Celery (#504). The plan also split loading MCA project lines into `funder_activity` out to #590.

## Processing one row (`job.process`)

Each row gets its own `ingest_runs` record (`start_run`, source `funder_pool`), then:

```mermaid
flowchart TD
    A["Claimed row"] --> B["resolve_funder: name, CIN, website, EIN"]
    B -->|"resolved"| C{"loaded to fill a stub?"}
    C -->|"no"| S["skipped, linked to existing funder"]
    C -->|"yes: placeholder"| R
    B -->|"close name (trigram)"| D{"earlier answer in resolution_queue?"}
    D -->|"accepted"| S
    D -->|"rejected"| R
    D -->|"pending"| E["identity check by model"]
    E -->|"same funder"| S
    E -->|"different"| R
    E -->|"unsure or nothing to compare"| N["needs_review, queued for a person"]
    B -->|"no match"| R["Research with Scout"]
    R --> V{"saved research found this funder?"}
    V -->|"complete or partial"| F{"funder linked?"}
    F -->|"yes: automatic save"| DN["done"]
    F -->|"no: held or not a funder"| NS["not_saved"]
    V -->|"unmatched or other status, or CIN held elsewhere"| N
    V -->|"nothing saved"| X["raise: attempt fails"]
    V -->|"nothing saved during a search outage"| P["pending, attempt refunded"]
```

Caption: the decision paths of `job.process`, ending in `skipped`, `needs_review`, `done`, `not_saved`, a requeue to `pending`, or a raised error handled by `queue.fail`.

### Resolve first

`resolve_funder` (the catalog matcher) uses the name, CIN, `signals.website`, and `signals.ein` as an external id. An existing funder match writes an `ingest_run_items` "matched" item and finishes the row `skipped` with `funder_id` set. The one exception is a **stub fill**: if the row's `signals.research_existing` is set and the matched funder is still `registry_status = 'placeholder'` (for example, placeholders created by `make foreign-load`), research proceeds and Scout's save writes onto the placeholder.

### Close names

A trigram match is a name that only resembles a stored funder:

- If `resolution_queue` (keyed by `funder`, name and source `funder_pool`) already holds an `accepted` answer with a funder, the row is `skipped` and linked to it. A `rejected` answer means the row is researched as its own funder, and nothing new is queued.
- If the item is `pending` (or new), `same_or_not` asks the model through `identity.against_all`, but only when the row has a CIN or website to compare. With neither, it first checks `separate_filers` (the row is an MCA CSR filer with recent spend and every candidate also filed its own latest-year MCA return, so they are two companies, `DIFFERENT`). Failing that, `by_name` asks the model on names alone (`identity.name_only`), and names alone may only reject: `DIFFERENT` needs confidence between `NAME_ONLY_REJECT` (0.9) and 1; "same" or "related" is `UNSURE`, with the model's named candidate moved first on the queue card and its reason carried in the note. Nothing to compare at all is `UNSURE`.
- `SAME` is recorded in `resolution_queue` as `accepted` (with the matched funder) and the row is `skipped`. `DIFFERENT` is recorded as `rejected` and the row is researched. Either model decision also runs `REQUEUE_POOL_ROWS` for that name, so other pool rows parked behind the same item go back to the worker.
- Otherwise (`UNSURE`, or a pending item awaiting a person) a `resolution_queue` item with the candidates is inserted and the row is `needs_review` with a `last_error` starting "a close name in Sangam…". An existing pending item is not queued twice; it is rewritten (candidates and note) only when the new note is a name-only judgement.

### Research and verdict

After research returns, the slugs that saved are collected (a summary with `saved: false` is set aside as unsaved). When no researcher ran at all, `EARLIER` supplies a fallback: the funder's most recent earlier research, found by name, when Scout's change check found nothing new.

- **Search outage.** If web search is down (`HEALTH.down`) and no research saved, the row goes back to `pending` with the attempt refunded and an error starting `search outage:`. A row already put back once for an outage is then charged through `queue.fail`, so it can eventually fail. Research that did save, or earlier research that still stands, finishes normally.
- **Placeholder fill.** For a stub row, before the verdict transaction, `fill` runs `autosave(slug, WORKER, stub=..., filed_lifts_floor=True)` on the row's own research, but only if the research would be called done; a failure is logged and the row ends `not_saved`, held for Review.
- Fails the attempt (raises) if researchers ran but none saved, or if nothing could be found even via `EARLIER`. It also raises if some researcher saved nothing and none of the saved research is this funder's own: a parent's failed save is tolerated, the row's own is not.
- Stamps this run's id on today's unattached `entity_research` rows for those slugs.
- Uses `pick` to choose **this row's own** research: a name or canonical-name match (case-folded), skipping `wrong_entity`, preferring one with a CIN. With several researched and none named, it returns status `unmatched` and no CIN, never a parent's, so a parent company's CIN is never stored on the row.
- `verdict`: `complete` or `partial` is `done`; `unmatched` is `needs_review` ("research saved for other entities, none matching this funder"); any other status is `needs_review` ("research ended <status>").
- If the research has a CIN and no linked funder, `cin_holder` checks whether another funder already holds that CIN; if so the row is `needs_review` naming that funder.
- A `done` verdict takes `resolved_funder_id` from the research, so an automatic save links the new funder. **`done` always carries its funder**: a `done` verdict with no linked funder is changed to `not_saved` and its `last_error` says why (see below). If the automatic save was held but a funder is still linked (a re-run of a funder an earlier attempt saved), the row is `done` with `last_error = "held for Review: <reason>"`.
- An `ingest_run_items` item records `added` when the automatic save created the funder, otherwise `queued`.
- `queue.finish` also stores `research_slug` for `done` and `not_saved` rows, so a later save of that research can find the row.

### Not saved and the link back from Review

`not_saved` is "research found the funder and was saved to `entity_research`, but no funder in `funders` exists for it yet". It was introduced (`#557`, migration `0074`) because `done` used to cover research that only waited for Review, and could not be told from a row that really had its funder. `last_error` carries the reason:

| Automatic save outcome | `last_error` |
|---|---|
| `held` | `held for Review: <reason>` |
| `saved`, but not as a funder (for example saved as an organisation) | `saved, but not as a funder: <reason>` |
| no automatic save recorded | `research saved; not saved to Sangam` |

A parent's automatic save is never linked to the row: only the row's own research supplies `funder_id`, `cin` and `research_slug`.

The row is then moved by saves made outside the worker, through `research_slug`:

- `catalog/save`: when a person saves the research from Review and the save writes a funder, `_link_filings` first sets `funder_id` on the `not_saved` pool rows with that slug (so the row's own filer name joins the MCA filings match before the completeness floor counts the profile), and `_record_save` then turns those rows into `done` with that `funder_id` and a cleared `last_error`, running `sectors.sync` for the funder.
- `catalog/undo`: undoing the save that inserted the funder puts the `done` rows with that `funder_id` back to `not_saved`, clears `funder_id`, and sets `last_error = 'the save that made its funder was undone'`. A save that merged into an existing funder is undone the same way by `research_slug`, but only when no un-undone promotion of the slug remains. The same undo handles `ngo_pool` rows for orgs.

`pool/resave.py` is the repair path for rows held as too thin: it selects `not_saved` rows with a `research_slug` and a `last_error` containing "complete (", reruns `autosave` for each (finding a placeholder stub the way the worker does, with `filed_lifts_floor=True` so MCA spend lines lift the floor), and rewrites `last_error` to `held for Review: <reason>` when it is still held. A save that succeeds marks the row `done` itself through the Review save path above. It refuses to run for real when `SCOUT_AUTO_SAVE` is off, and one failing row never stops the rest.

`not_saved` is terminal for the worker: it is never reclaimed, and only these Review actions change it.

## Relationship to Scout save and Funder Match

The worker never writes funders itself. It relies on Scout's automatic save, `AutoSave` middleware on the supervisor, which calls `catalog/autosave.autosave(slug, scope)` after each researcher's `task` returns (see [Sangam Import and Scout](sangam-import-scout.md)). It is gated by `SCOUT_AUTO_SAVE` and the completeness floor `AUTO_SAVE_FLOOR`:

- Returns nothing (no outcome recorded) when `SCOUT_AUTO_SAVE` is off, the caller has no user id, or the research is already saved and the save still covers its findings.
- Saves only organisations that are new to Sangam: research not recorded as a funder or NGO, research that already resolves to a held funder (other than the placeholder `stub` a pool row fills), or a parent that might be in Sangam under another name, is held. A parent Sangam simply lacks is saved without the link.
- For a close name, asks the model: `DIFFERENT` from every candidate saves as new; `SAME` or `UNSURE` holds for a person.
- `save_to_catalog(..., floor=..., filed_lifts_floor=...)` rolls back if the saved profile would be under the floor, which also holds; `filed_lifts_floor` is passed only by the pool (the fill path and `resave`), so linked MCA spend lines count towards the floor.
- The outcome (`saved` or `held` plus reason) is written to `entity_research.auto_save`, which `job.process` reads to link the funder and word `last_error`.

Because the worker runs as the worker user with staff scope, these saves are recorded against it. Anything a person must judge waits in Review, where the same question that was parked can be answered.

[Funder Match](funder-match.md) reads the `funders` catalog. The pool does not call it, but every candidate that is saved becomes a funder it can score, and a `skipped`, `not_saved` or `needs_review` row adds nothing until resolved. So the pool's reach into matching is only through newly saved funders.

### Review requeue

When a person answers a pool-originated close-name item in Review, `repositories/ingest.answer_queue` accepts or rejects it in `resolution_queue` and, when the item's `source` is `funder_pool`, runs `REQUEUE_POOL_ROWS`: all `needs_review` pool rows of that name whose `last_error` starts "a close name in Sangam" go back to `pending` with the error cleared and one attempt given back. The next tick then skips an accepted name (an accepted answer also adds the name as an alias of the chosen funder) or researches a rejected one. A `ngo_pool` item runs the NGO variant (`REQUEUE_NGO_ROWS`) instead, and items from other sources leave the pool alone (integration test). The worker itself uses the same `REQUEUE_POOL_ROWS` when the model decides a close name.

## Row lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: pool-load
    pending --> running: claim within slots
    running --> done: research saved and funder linked
    running --> not_saved: research saved, no funder yet
    running --> skipped: already in Sangam
    running --> needs_review: close name, unmatched or CIN held elsewhere
    running --> pending: error with attempts left
    running --> pending: lock expired with attempts left
    running --> pending: shutdown or search outage, attempt refunded
    running --> failed: attempts used up
    needs_review --> pending: answered in Review
    not_saved --> done: saved from Review
    done --> not_saved: that save undone
```

Caption: `funder_pool.ingest_status` transitions; `skipped` and `failed` are terminal, `done` and `not_saved` are terminal for the worker but move with Review saves and undos.

## Operating it

- `make pool-load FILE=path/funder_pool_load.csv` loads or refreshes candidates; it is safe to rerun.
- `make pool-worker` starts the worker (compose profile `pool`); enable a category with `UPDATE funder_ingest_settings SET enabled = true ...`, then tune `max_parallel`, `daily_cap`, `min_csr_spend_cr`, `max_attempts` and `lock_timeout_min` per category.
- Worker logs: `claim`, `finish`, `pruned downloads`, low-disk and web-search pause warnings (the latter says whether a credit or key fix and a restart is needed, or it is an outage being retried), and a per-tick `heartbeat` line (`enabled`, `running`, `claimed`).
- `python -m app.ingest.pool.resave --dry-run` counts thin `not_saved` rows; without `--dry-run` it re-runs their automatic save (needs `SCOUT_AUTO_SAVE`).
- Environment: `POOL_MAX_JOBS`, `POOL_WORKER_MEM_LIMIT`, `POOL_SHUTDOWN_GRACE_SECONDS`, `POOL_MIN_FREE_DISK_MB` (default 2048), `DOWNLOADS_MAX_AGE_MIN` (default 60, minimum 30), `SCOUT_AUTO_SAVE`, `AUTO_SAVE_FLOOR`.
- Inspect progress with `funder_pool_status` or `funder_pool` (staff RLS applies), and the per-row run in `ingest_runs` / `ingest_run_items` with source `funder_pool`. Rows to look at for follow-up are `not_saved` (research waiting on Review; the reason is in `last_error`) and `needs_review`.
- After a pool batch of MCA filers, run `make csr-funder-data` (dry run, then `APPLY=1`) to load their yearly figures, themes and Funder Match scores.

## Tests that matter

- `backend/tests/test_funder_pool.py`: pure functions: loader row parsing and the "upsert never touches worker state" invariant, `request` wording (no save instruction, MCA context, no staff files), `summaries`, per-row thread cleanup, `verdict`, `pick` (own research beats a parent's CIN), `separate_filers`, and the prompt/skill scope sentences.
- `backend/tests/test_funder_pool_flow.py`: `queue` and `job.process` against a fake connection (resolve outcomes, stub fills, close-name branches, `not_saved` versus `done` for held, unlinked and automatically saved research, CIN holder, partial save failures), `Scout._until_done` pause handling, `run_one` failure and cancellation, `tick` (low-disk and search-outage pauses, download pruning, fast starts, `MAX_JOBS` cap, nothing enabled), the outage requeue and re-charge paths, placeholder fill, name-only close-name judgements, and the loader's counts; a final test checks that another pool must bring its own process and ask.
- `backend/tests/test_funder_pool_integration.py` (marker `integration`, skipped without Postgres on `:5433`): claim order and floor, daily cap, stale lock recovery, refunds, retry limit, Review requeue and the `RECENT_FILERS` query. See [Testing overview](../testing/overview.md).
