---
type: architecture
title: Funder pool (queued research workers)
description: How the funder pool queue (funder_pool, funder_ingest_settings) is loaded from an export, claimed in rank order by a separate worker process, researched headlessly with Scout, and ended as done, skipped, needs_review, pending or failed. Covers concurrency limits, lock recovery, failure handling, Review requeue, and how results reach the catalog through Scout's automatic save.
tags: [funder-pool, queue, worker, scout, ingest, concurrency, postgres]
verified:
  - by: openwiki/0.7.2
    at: 2026-12-04T09:10:24.969Z
sources:
  - id: openwiki-source-5f5b95b3d6a215fa02ceb945
    resource: repo://.env.example
  - id: openwiki-source-10e08c1deca7d7728d8240c4
    resource: repo://backend/app/db/pool.py
  - id: openwiki-source-6d3f929e07c0db621e62c112
    resource: repo://backend/app/ingest/catalog/autosave.py
  - id: openwiki-source-7d480e75db10aae51a0f227b
    resource: repo://backend/app/ingest/middleware.py
  - id: openwiki-source-fb3fa8fb8ac4a60ccbeed7a5
    resource: repo://backend/app/ingest/pool/job.py
  - id: openwiki-source-b11fa3305a3784c7f18ec0ab
    resource: repo://backend/app/ingest/pool/load.py
  - id: openwiki-source-f92b3b8ad1b1f794f16c7183
    resource: repo://backend/app/ingest/pool/queue.py
  - id: openwiki-source-743bfe424fe58517ff750c74
    resource: repo://backend/app/ingest/pool/worker.py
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
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
generated: { by: "openwiki/0.7.2", at: "2026-12-04T09:10:24.969Z" }
---

# Funder pool (queued research workers)

The funder pool is a background queue of candidate funders. A single worker process claims them in rank order, resolves each against the funders Sangam already holds, and researches the rest with the same Scout (Sangam Import) agent that staff use interactively. It exists so that thousands of ranked candidates from an export can be researched without a person typing each one into Scout.

> **Disambiguation.** "Pool" here means the *work queue* in the `funder_pool` table. It is unrelated to the database connection pools: the owner `AsyncConnectionPool` returned by `app.db.pool.get_pool()` and the `CallerPool` wrapper that runs a request's queries as `anon` or `authenticated` so RLS applies (see [Auth, roles and RLS](auth-roles-rls.md); `backend/tests/test_caller_pool.py` tests that caller pool, not the funder pool). The funder pool worker does open an ordinary owner connection pool of its own, but that is plumbing, not the queue.

The code lives in `backend/app/ingest/pool/`:

| Module | Role |
|---|---|
| `load.py` | `make pool-load FILE=...`: upserts the export CSV into `funder_pool`. |
| `queue.py` | The queue's SQL: enabled settings, stale-lock recovery, free slots, claims, and how a row ends. |
| `job.py` | `process`: handles one claimed row (resolve, maybe research, record the verdict). |
| `worker.py` | `make pool-worker`: the long-running loop, the Scout driver, shutdown. |

`pool/__init__.py` is empty. The queue's tables come from migrations `0065`, `0067`, `0068` and `0069` (see [Data and migrations](data-and-migrations.md)).

## Data model

- **`funder_pool`** has one row per candidate: `pool_funder_id` (unique), `category`, `name`, `cin`, `rank_in_category`, `score_total`, `csr_spend_3y_avg_cr`, a free-form `signals` JSON object, and the worker's state: `ingest_status`, `priority_override`, `attempts`, `locked_at`, `locked_by`, `last_attempt_at`, `last_completed_at`, `last_error`, `last_run_id` (to `ingest_runs`) and `funder_id` (to `funders`, `ON DELETE SET NULL`). `ingest_status` is checked to be one of `pending`, `running`, `done`, `failed`, `skipped`, `needs_review`.
- **`funder_ingest_settings`** has one row per category and is the operator's control panel: `enabled`, `max_parallel` (0 to 20), `min_csr_spend_cr`, `daily_cap`, `max_attempts` (default 3) and `lock_timeout_min` (default 60). The migration seeds five categories (`indian_csr`, `western_funders`, `hni_family`, `government_india`, `bilateral_multilateral`), **all disabled**, so a fresh worker claims nothing until someone enables a category.
- **`funder_pool_status`** is a view that full-joins `funders` and the pool, so every funder, pooled or not, shows a pull status (`in_sangam` when never pooled). It is `security_invoker`, so the caller's RLS still applies.
- Staff can read all three through RLS policies on `app.is_staff()`. Nothing in the migration lets `authenticated` write: the worker and loader write as the database owner. The Ask Sangam SQL catalog deliberately excludes these tables (see [Ask Sangam](ask-sangam.md)).

The table is "a queue, not a second funders table": once a row is researched, `funders` is the truth, and `funder_pool.funder_id` merely links to it.

### Migrations

- `0065_funder_pool.sql` creates the two tables, the index on `(category, ingest_status, priority_override, rank_in_category)`, the view and the RLS.
- `0067_funder_pool_max_parallel.sql` changes the `max_parallel` default from 2 to 5 and moves only seeded rows still at 2 with `updated_by = 'migration'`; a value a person set (even 2) is kept. The reasoning is that the per-machine `POOL_MAX_JOBS` is what normally limits a worker.
- `0068_funder_pool_requeue_answered.sql` is a one-off data fix: pool rows parked as `needs_review` with a "a close name in Sangam…" error whose queue item was already `accepted` or `rejected` go back to `pending`, error cleared, one attempt given back. It back-fills what the Review answer now does going forward (see [Review requeue](#review-requeue)).
- `0069_funder_pool_worker_user.sql` inserts the worker's own `users` row (`00000000-0000-0000-0000-000000000002`, `funder-pool-worker@sangam.invalid`) so its automatic saves record who made them. It is not staff in RLS, and nobody can sign in as it. Details are in [Auth, roles and RLS](auth-roles-rls.md).

## Loading candidates

`load.py` reads the CSV with exactly the columns in `COLUMNS` (a missing column raises `ValueError`), turns blanks into NULL, parses `signals` as JSON (empty becomes `{}`), defaults `ingest_status` to `pending`, and upserts every row in one transaction, then prints inserted/updated counts and a category-by-status table.

The upsert is deliberately narrow. On conflict it refreshes only what ranks and describes a candidate: `name`, `rank_in_category`, `score_total`, `csr_spend_3y_avg_cr`, `signals`, `export_version`, `updated_at`. Ingest state, `cin`, `funder_id`, attempts and locks stay the worker's, so re-running a newer export never resets progress. `test_funder_pool.py::test_the_update_never_touches_worker_state` pins this.

## The worker process

`python -m app.ingest.pool.worker` is started by `make pool-worker`, which runs the `pool-worker` compose service from the `pool` profile. That service reuses the backend image and environment, exposes no port, restarts `unless-stopped`, and gets a `stop_grace_period` (150 s) longer than the worker's own shutdown grace (120 s). It is off unless asked for.

### Loop and concurrency

`main()` opens an owner connection pool, assigns it to `app.db.pool.pool` (so Scout's tools find it through `get_pool()`), installs `SIGTERM`/`SIGINT` handlers, and then runs `tick` every `TICK_SECONDS` (60 s). Each tick:

1. Reads enabled categories from `funder_ingest_settings`, so toggling `enabled` or changing limits takes effect within a minute with no restart.
2. Rotates the category order by `time // 60 % n` so one category cannot always take every slot.
3. For each category, asks `queue.claim(...)` for at most `MAX_JOBS - len(running)` rows. A failing category is logged and skipped; it does not strand rows another category already claimed.
4. Starts an `asyncio` task per claimed row immediately (a claimed row with no task would sit `running` until its lock expired).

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

`queue.finish` ends both the pool row and its `ingest_runs` row, but only `WHERE id = %s AND locked_by = %s AND attempts = %s`. If lock recovery already gave the row to another worker, a late `finish` from the first claim touches nothing (integration test: the first claim ending late must not disturb `w2`'s). `funder_id` and `cin` are applied with `coalesce`, so they only fill in and never clear. Status `done` or `skipped` stamps `last_completed_at`. The run is marked `failed` for `pending`/`failed`, otherwise `finished`.

`queue.fail` handles an attempt that raised: back to `pending`, or `failed` once `attempts` has reached the category's `max_attempts` (3 if the settings row is gone). The error is truncated to 1000 characters.

### Failure handling and shutdown

`worker.run_one` wraps `job.process`:

- An ordinary exception fails **that attempt only** (`queue.fail`), logs, and never stops the worker.
- `CancelledError` (shutdown) puts the row back to `pending` with `refund=True`, giving the attempt back, since a shutdown is not a failure, then re-raises.
- On SIGTERM the loop stops ticking, waits up to `POOL_SHUTDOWN_GRACE_SECONDS` (default 120) for running jobs, then cancels the rest.
- A single research run is capped at `RUN_TIMEOUT_SECONDS` (1800 s); past that it counts as a failed attempt and the row retries. Crashed or killed workers are covered by lock expiry (default 60 min).

### Driving Scout headlessly

`Scout` builds one Import agent (`build_ingest_agent`) lazily on first use, with an in-memory checkpointer, and runs each row in its own thread `funder-pool-<pool_funder_id>-<attempts>`; the thread is deleted afterwards so finished rows' messages do not accumulate.

- `request(row)` composes what a staff member would type: name and category, aliases, parent, CIN, IATI id, and for US foundations the EIN and IRS India grant totals. It says "Research this one organisation only and report back" and does not mention saving; saving is Scout's automatic save.
- `research` sets `chat_scope` to `CallerScope(user_id=WORKER_USER_ID, is_staff=True)`, so Scout's tools see a staff caller and automatic saves are attributed to the worker user.
- Scout normally pauses to ask which sources to use. `_until_done` answers that one interrupt (`choose_sources`) with a fixed `SOURCES`: the open web and Sangam's library, no vault, no staff paths. Any other pause raises ("which the worker never answers"), and more than three pauses raises "kept pausing".
- `summaries(state)` collects each researcher's JSON summary from the supervisor's `task` tool messages (only those with a `slug`).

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
    V -->|"complete or partial"| DN["done"]
    V -->|"unmatched or other status"| N
    V -->|"nothing saved"| X["raise: attempt fails"]
```

Caption: the decision paths of `job.process`, ending in `skipped`, `needs_review`, `done`, or a raised error handled by `queue.fail`.

### Resolve first

`resolve_funder` (the catalog matcher) uses the name, CIN, `signals.website`, and `signals.ein` as an external id. An existing funder match writes an `ingest_run_items` "matched" item and finishes the row `skipped` with `funder_id` set. The one exception is a **stub fill**: if the row's `signals.research_existing` is set and the matched funder is still `registry_status = 'placeholder'` (for example, placeholders created by `make foreign-load`), research proceeds and Scout's save writes onto the placeholder.

### Close names

A trigram match is a name that only resembles a stored funder:

- If `resolution_queue` (keyed by `funder`, name and source `funder_pool`) already holds an `accepted` answer with a funder, the row is `skipped` and linked to it. A `rejected` answer means the row is researched as its own funder, and nothing new is queued.
- If the item is `pending` (or new), `same_or_not` asks the model through `identity.against_all`, but only when the row has a CIN or website to compare. With neither, it checks `separate_filers` (the row is an MCA CSR filer with recent spend and every candidate also filed its own latest-year MCA return, so they are two companies, `DIFFERENT`); otherwise `UNSURE`.
- `SAME` is recorded in `resolution_queue` as `accepted` and the row is `skipped`. `DIFFERENT` is recorded as `rejected` and the row is researched.
- Otherwise (`UNSURE`, or a pending item awaiting a person) a `resolution_queue` item with the candidates is inserted (`ON CONFLICT DO NOTHING`, so not queued twice) and the row is `needs_review` with a `last_error` starting "a close name in Sangam…".

### Research and verdict

After research returns, the second transaction:

- Fails the attempt (raises) if researchers ran but none saved, or if nothing could be found even via `EARLIER` (a fallback to the funder's most recent earlier research when Scout's change check found nothing new and ran no researcher). It also raises if some researcher saved nothing and none of the saved research is this funder's own: a parent's failed save is tolerated, the row's own is not.
- Stamps this run's id on today's unattached `entity_research` rows for those slugs.
- Uses `pick` to choose **this row's own** research: a name or canonical-name match (case-folded), skipping `wrong_entity`, preferring one with a CIN. With several researched and none named, it returns status `unmatched` and no CIN, never a parent's, so a parent company's CIN is never stored on the row.
- `verdict`: `complete` or `partial` is `done`; `unmatched` is `needs_review` ("research saved for other entities, none matching this funder"); any other status is `needs_review` ("research ended <status>").
- If the research has a CIN and no linked funder, `cin_holder` checks whether another funder already holds that CIN; if so the row is `needs_review` naming that funder.
- A `done` row takes `resolved_funder_id` from the research, so an automatic save links the new funder. If the automatic save was held, the row is still `done`, with `last_error = "held for Review: <reason>"`.
- An `ingest_run_items` item records `added` when the automatic save created the funder, otherwise `queued`.

So `done` means research found the funder and was saved to `entity_research`; the funder itself exists in `funders` only if the automatic save went through.

## Relationship to Scout save and Funder Match

The worker never writes funders itself. It relies on Scout's automatic save, `AutoSave` middleware on the supervisor, which calls `catalog/autosave.autosave(slug, scope)` after each researcher's `task` returns (see [Sangam Import and Scout](sangam-import-scout.md)). It is gated by `SCOUT_AUTO_SAVE` and the completeness floor `AUTO_SAVE_FLOOR`:

- Saves only organisations that are new to Sangam: if the research already resolves to a held funder, or the parent might be in Sangam under another name, it holds.
- For a close name, asks the model: `DIFFERENT` from every candidate saves as new; `SAME` or `UNSURE` holds for a person.
- `save_to_catalog(..., floor=...)` rolls back if the saved profile would be under the floor, which also holds.
- The outcome (`saved` or `held` plus reason) is written to `entity_research.auto_save`, which `job.process` reads to link the funder and word `last_error`.

Because the worker runs as the worker user with staff scope, these saves are recorded against it. Anything a person must judge waits in Review, where the same question that was parked can be answered.

[Funder Match](funder-match.md) reads the `funders` catalog. The pool does not call it, but every candidate that is saved becomes a funder it can score, and a `skipped` or `needs_review` row adds nothing until resolved. So the pool's reach into matching is only through newly saved funders.

### Review requeue

When a person answers a pool-originated close-name item in Review, `repositories/ingest.answer_queue` accepts or rejects it in `resolution_queue` and, when the item's `source` is `funder_pool`, runs `REQUEUE_POOL_ROWS`: all `needs_review` pool rows of that name whose `last_error` starts "a close name in Sangam" go back to `pending` with the error cleared and one attempt given back. The next tick then skips an accepted name (an accepted answer also adds the name as an alias of the chosen funder) or researches a rejected one. Items from other sources leave the pool alone (integration test).

## Row lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: pool-load
    pending --> running: claim within slots
    running --> done: research found the funder
    running --> skipped: already in Sangam
    running --> needs_review: close name or unmatched
    running --> pending: error with attempts left
    running --> pending: lock expired with attempts left
    running --> pending: shutdown, attempt refunded
    running --> failed: attempts used up
    needs_review --> pending: answered in Review
```

Caption: `funder_pool.ingest_status` transitions; `done`, `skipped` and `failed` are terminal for the worker.

## Operating it

- `make pool-load FILE=path/funder_pool_load.csv` loads or refreshes candidates; it is safe to rerun.
- `make pool-worker` starts the worker (compose profile `pool`); enable a category with `UPDATE funder_ingest_settings SET enabled = true ...`, then tune `max_parallel`, `daily_cap`, `min_csr_spend_cr`, `max_attempts` and `lock_timeout_min` per category.
- Worker logs: `claim`, `finish`, and a per-tick `heartbeat` line (`enabled`, `running`, `claimed`).
- Environment: `POOL_MAX_JOBS`, `POOL_WORKER_MEM_LIMIT`, `POOL_SHUTDOWN_GRACE_SECONDS`, `SCOUT_AUTO_SAVE`, `AUTO_SAVE_FLOOR`.
- Inspect progress with `funder_pool_status` or `funder_pool` (staff RLS applies), and the per-row run in `ingest_runs` / `ingest_run_items` with source `funder_pool`.

## Tests that matter

- `backend/tests/test_funder_pool.py`: pure functions: loader row parsing and the "upsert never touches worker state" invariant, `request` wording (no save instruction), `summaries`, per-row thread cleanup, `verdict`, `pick` (own research beats a parent's CIN), and `separate_filers`.
- `backend/tests/test_funder_pool_flow.py`: `queue` and `job.process` against a fake connection (resolve outcomes, stub fills, close-name branches, saved/held/unmatched research, CIN holder, partial save failures), `Scout._until_done` pause handling, `run_one` failure and cancellation, `tick` (fast starts, `MAX_JOBS` cap, nothing enabled), and the loader's counts.
- `backend/tests/test_funder_pool_integration.py` (marker `integration`, skipped without Postgres on `:5433`): claim order and floor, daily cap, stale lock recovery, refunds, retry limit, Review requeue and the `RECENT_FILERS` query. See [Testing overview](../testing/overview.md).
