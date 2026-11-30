---
type: architecture subsystem
title: Funder Pool
description: The background funder ingest pool, a Postgres-backed queue of candidate funders (funder_pool) that one worker claims in rank order under per-category settings and researches with headless Scout. Covers claim, advisory lock, daily cap, max_parallel, lock expiry, how a row ends, the requeue after a Review answer, the loader, and the nine funder types.
tags: [funder-pool, ingest, queue, worker, scout, funder-types, operations]
verified:
  - by: openwiki/0.7.2
    at: 2026-11-30T16:33:31.550Z
sources:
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
  - id: openwiki-source-1cd15f53dc1d091e85e02209
    resource: repo://db/migrations/0064_funder_types.sql
  - id: openwiki-source-e76e6517b35f9f6f33646a49
    resource: repo://db/migrations/0065_funder_pool.sql
  - id: openwiki-source-c461fc4a94e90bccec10fe02
    resource: repo://db/migrations/0067_funder_pool_max_parallel.sql
  - id: openwiki-source-4e0831b8f1a85a416b108341
    resource: repo://db/migrations/0068_funder_pool_requeue_answered.sql
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-585769524cbb878d019610b9
    resource: repo://docs/FUNDER_TYPES.md
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-11-30T16:33:31.550Z" }
---

# Funder Pool

The funder pool is a **queue of candidate funders** waiting to be researched, plus a **background worker** that drains it. It is how Sangam grows its funder catalog in bulk without a staff member typing each name into Scout. It lives in `backend/app/ingest/pool/` and is built on three tables from migration `0065` (`funder_pool`, `funder_ingest_settings`, and the view `funder_pool_status`).

It is a queue, not a second `funders` table: once a candidate is researched, `funders` is the truth. And a row that ends `done` has only had its research *saved* for Review; nothing is promoted into the catalog (see [Sangam Import / Scout](sangam-import-scout.md) for Review and promotion).

> **Not the DB connection pools.** "Pool" here means a pool of candidate funders. It is unrelated to `CallerPool` / the owner pool (psycopg connection pools; see [Auth, roles and RLS](auth-roles-rls.md)) and to `backend/tests/test_caller_pool.py`, which tests the per-request database role of those connection pools, not this queue. The worker does open a psycopg connection pool of its own (`make_pool`), which is incidental.

## Parts

| Part | File | Role |
|---|---|---|
| Loader | `pool/load.py` (`make pool-load FILE=...`) | Upserts the export CSV into `funder_pool`. |
| Queue | `pool/queue.py` | SQL for settings, stale-lock recovery, free slots, claim, run bookkeeping, and how a claimed row ends. |
| Job | `pool/job.py` | Processes one claimed row: resolve against Sangam, else research, then decide the verdict. |
| Worker | `pool/worker.py` (`python -m app.ingest.pool.worker`, `make pool-worker`) | The long-lived process: tick loop, Scout wrapper, shutdown. |

## Data model

`funder_pool` has one row per candidate: a unique `pool_funder_id`, `category`, `name`, optional `cin`, `rank_in_category`, `score_total`, `csr_spend_3y_avg_cr`, a `signals` jsonb (aliases, parent name, website), an optional `priority_override`, and the worker's state: `ingest_status`, `attempts`, `locked_at`, `locked_by`, `last_attempt_at`, `last_completed_at`, `last_error`, `last_run_id` (to `ingest_runs`) and `funder_id` (to `funders`, set null on delete). `ingest_status` is checked to one of `pending`, `running`, `done`, `failed`, `skipped`, `needs_review`.

`funder_ingest_settings` has one row per category and is the worker's only switch:

| Column | Meaning |
|---|---|
| `enabled` | Default false. A disabled category claims nothing; every seeded category starts off. |
| `max_parallel` | 0 to 20 rows of this category running at once. Default 5 since `0067` (was 2). |
| `min_csr_spend_cr` | Spend floor. A row is claimable only if the floor is NULL or `csr_spend_3y_avg_cr` meets it. |
| `daily_cap` | Maximum claims per calendar day for the category (NULL means no cap). |
| `max_attempts` | Default 3. Attempts a row may use before it is `failed`. |
| `lock_timeout_min` | Default 60. Age after which a `running` lock counts as cut off. |

Migration `0065` seeds five categories, all disabled: `indian_csr`, `western_funders`, `hni_family`, `government_india`, `bilateral_multilateral`. Only `indian_csr` has a research path today. `0067_funder_pool_max_parallel` changed the default to 5 and moved only seeded rows still at 2 with `updated_by = 'migration'`; a value a person set, even 2, is kept. The `funder_pool_status` view is a `security_invoker` full join of `funder_pool` and `funders` (reporting `in_sangam` for unpooled funders). Staff can read all three under RLS; the worker and loader write as the owner. Ask Sangam cannot see them (they are in its `KNOWN_EXCLUDED`; see [Ask Sangam](ask-sangam.md)). Schema context is in [Data and migrations](data-and-migrations.md).

## Loading

`make pool-load FILE=/path/to/funder_pool_load.csv` runs `python -m app.ingest.pool.load` in a one-off container. It reads every CSV row (a missing column is an error; blank cells become NULL; empty `signals` becomes `{}`; a blank status becomes `pending`) and upserts all rows in one transaction on `pool_funder_id`. On conflict it refreshes only `name`, `rank_in_category`, `score_total`, `csr_spend_3y_avg_cr`, `signals`, `export_version` and `updated_at`. **Ingest status, links, `funder_id`, `cin`, attempts and locks are never touched**, so rerunning with a newer export is safe and never resets progress. It prints inserted and updated counts and a per-category, per-status table.

## The worker loop

```mermaid
flowchart TD
    A["tick every 60 s"] --> B["read enabled settings"]
    B --> C["rotate category order by time"]
    C --> D{"room left under POOL_MAX_JOBS?"}
    D -- no --> H["heartbeat log"]
    D -- yes --> E["queue.claim for category with limit = room"]
    E --> F["start one asyncio task per claimed row"]
    F --> D
    H --> A
```

One tick, rotating through enabled categories until the process-wide job cap is full.

`tick` (every `TICK_SECONDS = 60`) reads the enabled settings, then rotates the category order by `time // 60` so one category cannot hold every slot. For each category it asks `queue.claim` for at most `MAX_JOBS - running` rows and starts each as an `asyncio` task **immediately**: a claimed row with no task would sit `running` until its lock expired. A failing claim for one category is logged and skipped; a failing tick is logged and the loop carries on, so a database blip never stops the worker.

Two separate ceilings apply. `max_parallel` is per category and lives in the database. `POOL_MAX_JOBS` (env, default 2) is per process: the worker never runs more jobs at once than this, however much the categories' `max_parallel` add up to (and since `max_parallel` defaults to 5, `POOL_MAX_JOBS` is normally the limit that binds on one machine). One job peaked near 940 MiB, so `POOL_WORKER_MEM_LIMIT` (compose `mem_limit`, default 2g) should rise with it, about 1g per job. The `pool-worker` compose service is under the `pool` profile (`docker compose --profile pool up -d pool-worker`), reuses the backend image and settings, has no port, restarts `unless-stopped`, and has a `stop_grace_period` of 150 s to sit above the worker's own grace. See [Environments](../operations/environments.md) for how these are provisioned.

### Claiming

`queue.claim(conn, category, worker, limit)` runs in a single transaction:

1. `pg_advisory_xact_lock(hashtext('funder_pool:<category>'))` serialises count-then-claim per category, so two workers cannot each take a full `max_parallel`.
2. `RECOVER` retries or fails locks older than `lock_timeout_min` (see below).
3. `FREE` computes free slots: `max_parallel` minus rows currently `running`, bounded by what remains of `daily_cap` (rows whose `last_attempt_at` is today, since the start of the day). The result is clamped to at least 0 and, if the worker passes a `limit`, to that limit.
4. `CLAIM` selects `pending` rows above the spend floor, ordered by `priority_override NULLS LAST, rank_in_category`, with `LIMIT free FOR UPDATE OF p SKIP LOCKED`, and sets them `running` with `locked_at`, `locked_by` (`hostname:pid`), `attempts + 1` and `last_attempt_at`.

Because the daily cap counts rows by `last_attempt_at`, retries and refunded attempts count against the day's total as claims, and the integration test shows a cap of 3 leaves exactly one claim after two claimed rows complete.

## Processing one row (`job.process`)

```mermaid
flowchart TD
    S["claimed row"] --> R["start ingest run"]
    R --> M{"resolve_funder in Sangam"}
    M -- resolved --> K["skipped with funder_id"]
    M -- trigram close name --> Q{"earlier answer?"}
    Q -- accepted --> K
    Q -- none or pending --> NR1["needs_review, queue for resolution"]
    Q -- rejected --> X
    M -- no match --> X["research with Scout"]
    X --> V{"research saved and found funder?"}
    V -- found --> D["done"]
    V -- other entity, wrong, CIN held --> NR2["needs_review"]
    V -- nothing saved --> E["raise, so the attempt fails"]
```

Outcome decision for a claimed row: skipped, parked for review, researched, or failed.

1. `queue.start_run` inserts an `ingest_runs` row (`requested_sources = {funder_pool}`) and links it as `last_run_id`.
2. `resolve_funder` (the Import matcher) checks the name, CIN and `signals.website` against Sangam's funders. A resolved match records a `matched` item and ends the row **`skipped`** with `funder_id` filled in. A website match is recorded as an `identifier` match, because `ingest_run_items.match_method` has no `website` value.
3. A close (`trigram`) name is a person's call. If `resolution_queue` already holds an `accepted` answer for this name and `funder_pool` source, the row is `skipped` with that funder. If it was `rejected`, the row is researched as its own funder. Otherwise a `resolution_queue` entry is inserted (`ON CONFLICT DO NOTHING`, so a pending one is not queued twice) and the row ends **`needs_review`** with the error "a close name in Sangam; a person decides whether it is the same funder".
4. Otherwise Scout researches it (next section). The job then reads each saved slug's latest `entity_research` and its identity-finding CIN. Only researchers that actually saved count. If researchers ran but none saved, or the row's own researcher failed to save while only a parent's saved, the attempt raises. If Scout's change check ran no researcher at all, the funder's earlier research stands (found by entity or canonical name). Saved research is linked to the run (`entity_research.run_id`).
5. `pick` chooses the row's *own* research (matching entity or canonical name, case-folded; `wrong_entity` passed over; a CIN preferred). When several were researched and none is named for the row, the result is `unmatched` with no CIN, so a parent's CIN is never stored on the row.
6. `verdict`: `complete` or `partial` is **`done`**; `unmatched` and every other status (`not_found`, `wrong_entity`) is **`needs_review`** with the reason. If the found CIN is already on another funder (`cin_holder`), the row is `needs_review` naming that funder. A `queued` run item records the saved research for Review, and `queue.finish` stores the CIN.

## Researching with Scout (`worker.Scout`)

One Scout (the Import agent from `build_ingest_agent`) is built lazily on first use, so an idle worker never loads the agent stack. Each attempt gets its own thread `funder-pool-<pool_funder_id>-<attempts>` in an in-memory checkpointer and the thread is deleted when the attempt ends. The call runs as staff (`CallerScope(user_id=None, is_staff=True)`). `request(row)` builds the prompt a staff member would type: research this funder (with aliases, parent and CIN from the row), **research this one organisation only and do not save anything to the catalog**.

Scout normally pauses for a human to choose sources. `_until_done` answers only that pause (`choose_sources`) with a fixed selection (`SOURCES`: the open web and Sangam's library, no vault or staff paths), at most three times. Any other pause (for example a save) raises "the worker never answers" so the attempt fails rather than writing. Each attempt has `RUN_TIMEOUT_SECONDS = 1800`; one funder is 10 to 20 minutes of reading.

## How a row ends, and recovery

```mermaid
stateDiagram-v2
    [*] --> pending: loaded
    pending --> running: claim
    running --> done: research found funder
    running --> skipped: already in Sangam
    running --> needs_review: close name or CIN clash or not found
    running --> pending: error with attempts left, shutdown, lock expired
    running --> failed: error or lock expiry at max_attempts
    needs_review --> pending: close name answered in Review
```

Row statuses and the transitions that matter; `done`, `skipped` and `failed` are terminal for the worker.

`queue.finish` ends both the claim and its run, but its UPDATE is guarded by `locked_by`, and `attempts` matching the claimed row. If lock recovery has already taken the row back (and possibly a second worker re-claimed it), a late finish **touches nothing**, so a slow first claim cannot overwrite a newer one. `funder_id` and `cin` only fill in (`coalesce`), never clear. The run ends `failed` for a `pending` or `failed` row status, otherwise `finished`; `last_completed_at` is set only for `done` and `skipped`.

Failure and recovery paths:

- **Exception during an attempt** (`run_one` catches everything except cancellation): `queue.fail` reads the category's `max_attempts` (3 if the settings row is missing) and sends the row back to `pending` or, once `attempts >= max_attempts`, to `failed`, storing the first 1000 characters of the error as `last_error`. One funder's failure never stops the worker. A timeout counts as a failure.
- **Shutdown**: on SIGTERM or SIGINT the loop stops claiming, waits up to `POOL_SHUTDOWN_GRACE_SECONDS` (default 120) for running jobs, then cancels stragglers. A cancelled job is put back to `pending` with `refund=True`, which gives the attempt back, because a shutdown is not a failure.
- **Lock expiry** (a crashed or killed worker): at the start of every claim for that category, `RECOVER` finds `running` rows with `locked_at` older than `lock_timeout_min`. Each goes to `pending`, or `failed` if it has used `max_attempts`, with `last_error = 'lock expired after N min'` and the lock cleared; its linked `ingest_runs` row is marked `failed` with a "lock expired" note. Recovery therefore only happens while the category is enabled and some worker is ticking. The per-attempt timeout (30 min) is shorter than the default lock timeout (60 min), so lock expiry is the fallback for a dead process, not the normal path.
- **A person answers a close name in Review**: `answer_queue` (`repositories/ingest.py`) sets the `resolution_queue` item `accepted` or `rejected`, and when its `source` is `funder_pool` runs `REQUEUE_POOL_ROWS` in the same transaction. Every pool row with that name still `needs_review` with a "close name in Sangam" error goes back to `pending` with `last_error` cleared and one attempt given back, because the worker claims nothing else. The next claim then skips an accepted name or researches a rejected one. Answers for items from other sources leave the pool alone. Migration `0068` applied the same repair once to rows answered before that behavior existed.

Rows left in `needs_review` for other reasons (a CIN held elsewhere, research that did not find the funder) are not requeued automatically and wait for a person in Review. A `failed` row is not retried automatically either.

## Funder types

The pool's *category* (`indian_csr`, `western_funders`, ...) is the queue grouping. It is distinct from the **funder type** stored on `funders`, set by migration `0064_funder_types` and documented in `docs/FUNDER_TYPES.md`. `funders.funder_type` is checked to nine values, and the generated column `funder_group` rolls them up:

| `funder_type` | `funder_group` |
|---|---|
| `csr_company`, `csr_foundation` | `corporate` |
| `hni` | `hni` |
| `private_foundation`, `intermediary`, `international_agency` | `philanthropy` |
| `bilateral_multilateral`, `government` | `govt` |
| `other` | `other` |

NULL means the type has not been researched. A second field, `money_origin` (`domestic`, `foreign`, `mixed`, `unknown`; default `unknown`, which never means domestic), records whether the money is foreign under FCRA, with its source in `profile->>'money_origin_source'`. A type is not the CSR law: whether an NGO needs CSR-1 depends on whether the money is Section 135 CSR money, not on the type. `0064` mapped old values mechanically (`corporate_csr` to `csr_company`, `corporate_foundation` to `csr_foundation`, family trusts to `private_foundation`, anything else to `other`), kept a replaced label in `profile.source_funder_type`, rewrote the same rows in the undo log (`catalog_writes`), and marked a reviewed list of funders with `profile.funder_type_reviewed` so re-imports do not change them. The pool does not set the type itself; a researched funder gets it through the normal Import promotion path.

## Tests

- `backend/tests/test_funder_pool.py`: pure units for loader row parsing (the upsert never touches worker state), the Scout prompt, summary extraction, `verdict` and `pick` (own funder beats a parent with a CIN, no CIN when none is named).
- `backend/tests/test_funder_pool_flow.py`: queue, job, `tick` and `run_one` against a fake connection: no free slot claims nothing, the cap limits the claim, finish leaves a reclaimed row alone and can refund, close-name and CIN-clash routing, the choose-sources pause is answered and any other pause refused, claimed rows start at once, and the process never exceeds `MAX_JOBS`.
- `backend/tests/test_funder_pool_integration.py` (needs Postgres on :5433, rolled back): priority then rank above the floor within `max_parallel`, the daily cap, stale-lock recovery with a late finish ignored, refunded attempts on shutdown, `max_attempts`, and `answer_queue` requeuing pool rows only for the `funder_pool` source.
- `backend/tests/test_caller_pool.py` belongs to the connection-pool topic noted above, not this queue.

## Operating notes

- Enable a category by setting `funder_ingest_settings.enabled` (and sensible `max_parallel`, `daily_cap`, `min_csr_spend_cr`); the worker rereads settings every minute, so no restart is needed. `make pool-worker` starts a worker that claims nothing until then.
- Logs carry `claim`, `finish` and a per-tick `heartbeat enabled=... running=... claimed=...` line; traces flush to Langfuse after each job.
- To add a category's research path, the extension points are the setting row (the category) and `request` / `SOURCES` in the worker; the job's resolve, review and verdict logic is category-agnostic.
