---
type: architecture
title: NGO pool (bulk NGO credential research)
description: How the NGO pool (ngo_pool, ngo_ingest_settings, migration 0082) loads NGOs named in funders' partner lines, claims them in ngo_p1 to ngo_p4 waves with the shared pool worker, links them to existing Registry orgs or researches them with Scout, and how it differs from the funder pool. Also covers the ngo-refresh top-up, Review requeue and undo hooks.
tags: [ngo-pool, queue, worker, scout, ingest, orgs, registry, csr1, ngo-refresh, postgres]
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
sources:
  - id: openwiki-source-2eada54180282613e1f83f95
    resource: repo://backend/app/ingest/catalog/identity.py
  - id: openwiki-source-66bb8206019a8a9c34dd067a
    resource: repo://backend/app/ingest/catalog/link.py
  - id: openwiki-source-538e8da8e6d92b2f24b1a6fa
    resource: repo://backend/app/ingest/catalog/save.py
  - id: openwiki-source-37b999e1f6fb5c4cc27629cd
    resource: repo://backend/app/ingest/catalog/undo.py
  - id: openwiki-source-f01ad5688e9a376e62ab1927
    resource: repo://backend/app/ingest/ngo_pool/job.py
  - id: openwiki-source-22a9f0b66be81e1893203482
    resource: repo://backend/app/ingest/ngo_pool/load.py
  - id: openwiki-source-8435235ab2cb71b0a59e945a
    resource: repo://backend/app/ingest/ngo_pool/refresh.py
  - id: openwiki-source-a9bd305071f7d525cb06b30c
    resource: repo://backend/app/ingest/ngo_pool/request.py
  - id: openwiki-source-2c86d077a7a77e1495f1dbef
    resource: repo://backend/app/ingest/ngo_pool/spec.py
  - id: openwiki-source-2f211539470cf9057a8820e1
    resource: repo://backend/app/ingest/ngo_pool/worker.py
  - id: openwiki-source-fb3fa8fb8ac4a60ccbeed7a5
    resource: repo://backend/app/ingest/pool/job.py
  - id: openwiki-source-b11fa3305a3784c7f18ec0ab
    resource: repo://backend/app/ingest/pool/load.py
  - id: openwiki-source-f92b3b8ad1b1f794f16c7183
    resource: repo://backend/app/ingest/pool/queue.py
  - id: openwiki-source-e4f171e3afdd1a1a6b300f1b
    resource: repo://backend/app/ingest/pool/spec.py
  - id: openwiki-source-743bfe424fe58517ff750c74
    resource: repo://backend/app/ingest/pool/worker.py
  - id: openwiki-source-56058f5eddbabd21de358cbb
    resource: repo://backend/app/ingest/skills/research/ngo-credential-research/SKILL.md
  - id: openwiki-source-0d17131d8d0622af15048684
    resource: repo://backend/app/repositories/ingest.py
  - id: openwiki-source-cd86b6166bb443a2283e9442
    resource: repo://backend/tests/test_ngo_no_parent.py
  - id: openwiki-source-2899e9fa3794fe2bbd34eda8
    resource: repo://backend/tests/test_ngo_pool_integration.py
  - id: openwiki-source-3966d249bc0d770b139e53ab
    resource: repo://backend/tests/test_ngo_pool.py
  - id: openwiki-source-07b55f18c97a9c4c511d9544
    resource: repo://backend/tests/test_ngo_refresh.py
  - id: openwiki-source-d55c5966968b70c4531d013e
    resource: repo://db/migrations/0082_ngo_pool.sql
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
---

# NGO pool

The NGO pool is a bulk research queue for **NGOs that funders name as partners or grantees**. It is the org-side twin of the [funder pool](funder-pool.md): the same queue, claim, lock and worker machinery, but a different resolve-and-research step, because an NGO is identified by its name and CSR-1 registration rather than by a CIN or website. It arrived with `db/migrations/0082_ngo_pool.sql`, whose own comment calls it "a queue, not a second orgs table: once a row is researched, `orgs` is the truth" (see [Data and migrations](data-and-migrations.md)).

Code lives in `backend/app/ingest/ngo_pool/`:

| Module | Role |
|---|---|
| `spec.py` | the `NGO` `PoolSpec` that binds the generic engine to `ngo_pool` |
| `load.py` | `make ngo-pool-load`: turn the NGO package CSV into `ngo_pool` rows |
| `request.py` | the text Scout is given for one NGO |
| `job.py` | `process()`: decide link, park for a person, or research, for one claimed row |
| `worker.py` | `make ngo-pool-worker` entrypoint: `worker.main(NGO, job.process, request)` |
| `refresh.py` | `make ngo-refresh`: top up already-saved NGOs a scanned page had blocked |

## What is shared with `ingest/pool/` and what is not

Code shows the NGO pool reusing the funder pool's engine rather than copying it:

- **Shared (imported from `app.ingest.pool`)**: `queue.py` (settings read, stale-lock recovery, free-slot count, `claim`, `start_run`, `finish`, `fail`), `load.py` (`upsert`, `row_values`, `load`), `worker.py` (`tick`, `run_one`, `Scout`, `main`), and from `pool/job.py` the helpers `OUTAGE`, `Research`, `WORKER`, `method`, `named`, `pick` and `verdict`. So heartbeat cadence, disk and search-outage pauses, `MAX_JOBS`, shutdown grace, advisory-lock claim, attempts accounting and the `ingest_runs` bookkeeping behave as described on the funder pool page.
- **Parameterised by `PoolSpec`**: the table, settings table, key column (`pool_ngo_id`), entity column (`org_id`), the columns `finish()` may fill (`fill=("org_id",)`, no CIN), the upload columns, and the `refresh` clause an upsert applies. The spec's `name="ngo_pool"` is the advisory-lock prefix, the run source and the logger; `thread="ngo-pool"` prefixes Scout thread ids. `worker.main` refuses a non-funder spec that does not bring its own `process` and `ask`.
- **NGO-specific**: `job.process` (below), `request()`, the CSV loader, the identity of a row (CSR-1 or name key), `claim_filter=""` (the funder spec adds a minimum-CSR-spend filter and an `on_complete` sector sync; the NGO spec has neither), and the `ngo_ingest_settings` table, which has no `min_csr_spend_cr` column.

The NGO pool does **not** have the funder pool's placeholder-stub filling, MCA CSR text in its request, CIN-holder conflict check, or model-accepted close names. Those live only in `pool/job.py`.

## Data model

`ngo_pool` carries the worker columns the generic queue reads by name (status, `attempts`, `locked_at`/`locked_by`, `last_run_id`, `priority_override`, `rank_in_category`, `research_slug`) plus NGO identity: `pool_ngo_id` (unique), `category`, `name`, `csr1`, `state`, `signals jsonb`, and `org_id` (FK to `orgs`, `ON DELETE SET NULL`). `ingest_status` is constrained to `pending`, `running`, `done`, `not_saved`, `failed`, `skipped`, `needs_review`.

`ngo_ingest_settings` has one row per category (`ngo_p1` to `ngo_p4`), seeded **disabled** by the migration, with `max_parallel` default 2 (0 to 20), optional `daily_cap`, `max_attempts` 3 and `lock_timeout_min` 60. A worker therefore claims nothing until staff enable a wave.

The `ngo_pool_status` view full-joins `ngo_pool` to `orgs`, so every org shows with its pull status (`in_sangam` when it was never pooled). It is `security_invoker`, and both tables are read-only to staff through RLS (`app.is_staff()`); the loader and worker write as the table owner. Ask Sangam's SQL tool lists the three objects among importer bookkeeping tables it does not expose.

## Loading: `make ngo-pool-load FILE=…`

`load.pool_rows` converts the NGO package CSV:

- The leading digit of `priority` picks the wave: `1`..`4` map to `ngo_p1`..`ngo_p4`. Priority 5 ("check first"), 6 ("out") and blanks are **not loaded** and are counted in the printed summary.
- A row's key is `csr1:<normalised CSR-1>` when it has a usable CSR-1, else `name:<name comparison key>`. A row with neither (name key empty) is left out rather than folded, since every nameless row would share one key.
- A key seen twice in the file is the same NGO spelt again: it folds into the first row, its names added to `signals.spellings`, and is counted as "folded into an earlier row".
- `rank_in_category` is file order within each category. `signals` collects the CSV's text columns (partner line counts and amount, first/last year, address, `pasted_mentions`, notes and so on), plus `funders` (split on `;`) and `spellings` (split on `|`).

The rows then go through the shared `pool.load.load`, one transaction, upsert on `pool_ngo_id`. A reload refreshes only what ranks and describes a row (`name`, `category`, `rank_in_category`, `csr1`, `state`, `signals`, `export_version`); ingest state and links stay the worker's, so it is safe to run twice.

## The request Scout receives

`request.request(row)` builds one paragraph as a staff member would type it: "Research the NGO …, an Indian organisation funders name as a partner or grantee", then the funders that name it (first 10, "and N more"), how many funder lines Sangam holds and their total in ₹ crore, the year span, the place funders give, its CSR-1, and other spellings. It always ends with the same two instructions as the funder pool: no staff files are chosen (do not call `read_source_rows`, and a staff file is never a gap), and research this one organisation only. A new NGO saves itself through Scout's automatic save.

The org-side research contract Scout follows is the `ngo-credential-research` skill: every field of the organisation brief (identity, registrations, locations, programme tree, money in, people, documents, themes) ends as a cited finding or a gap, with a source order of the CSO's own documents, readable registries, funders' pages, staff workbooks last, and earlier research or aggregators only as leads. Registration status is recorded with an evidence tier, and the skill produces raw values with no verdict or catalog write. NGOs carry no parent: `test_ngo_no_parent.py` shows research saved with `parent_name` still loads but the field is dropped, never asked for, and never merges a parent body into the NGO.

## Processing one claimed row: `job.process`

```mermaid
flowchart TD
    A["claimed row"] --> B["resolve_partner by CSR-1 then name"]
    B -->|"org found"| L["link funder lines, skipped"]
    B -->|"none, person accepted earlier"| L
    B -->|"csr1 differs, person rejected"| NS["needs_review: not the namesake"]
    B -->|"csr1 differs"| O["queue card, needs_review"]
    B -->|"close name only"| C["name-only identity check"]
    C -->|"confident different"| R["research with Scout"]
    C -->|"otherwise"| Q["queue card, needs_review"]
    B -->|"no match"| R
    R --> V["verdict and autosave outcome"]
    V --> D["done, with org_id"]
    V --> N["not_saved"]
    V --> P["pending, search outage"]
```

Caption: the branches `ngo_pool/job.py` takes for one NGO row.

1. **Resolve.** `catalog.link.resolve_partner(name, csr1)` returns `(org_id, why)`. A CSR-1 held by exactly one org wins outright (`identifier`). Otherwise the matcher resolves the name, but never to an org whose own CSR-1s differ from the row's, which returns `why = "org's csr1 differs"`. A trigram-only hit returns `"proposed only"`.
2. **The NGO is already in the Registry** (an org id, or an earlier person-accepted answer on its `resolution_queue` item): `linked()` records the match, then in one transaction opens an undoable `link-partners` promotion, links the `funder_activity` lines that name that org (`link_lines`), and, only when a person accepted the org for this row (found again by alias, or via the saved alias), also links lines carrying the row's CSR-1 (`link_csr1`), which the matcher would decline on another CSR-1. The row ends `skipped` with `org_id`. A CSR-1 held by one org outranks a person's earlier answer on the name.
3. **Another CSR-1** (`csr1 differs`): if a person already rejected the match (`reviewed_at` set) the row parks `needs_review` with "a person said this is not the Registry org of its name; saving it as a new org needs a person", because Scout would otherwise merge it into that org. If not yet rejected, `other_csr1` writes a `resolution_queue` card naming the holding org and parks the row `needs_review`. A rejection made by the name check (no `reviewed_at`) lets the row research on.
4. **Close name only** (`proposed only`, not already rejected): `close_name` runs `identity.name_only` against the candidates with the row's state, CSR-1 and address as context. **Names alone may only reject**: a `different` verdict at confidence `identity.NAME_ONLY_REJECT` (0.9) or above writes a `rejected` queue item, requeues the rows of that name and the row goes on to research. Anything else queues a card (the model's named candidate first) and parks the row `needs_review` with the error "a close name in Sangam; a person decides whether it is the same NGO". The model never accepts a match by itself, unlike the funder pool, whose `same_or_not` can accept and alias a close funder name.
5. **Research.** `research(row)` runs Scout. The ending logic mirrors the funder pool: if Scout's change check produced no researcher, the earlier research stands (found via `EARLIER`); a down search backend with nothing saved sends the row back to `pending` with the attempt refunded (a second consecutive outage counts as a failure); researchers that saved nothing raise so the worker's `fail` retries or fails the row.
6. **Verdict.** The latest research for the saved slugs is read (`LATEST`), `pick` chooses this NGO's own research and `verdict` maps its status to `done` or `needs_review`. A `done` that did not yield an `org_id` becomes `not_saved` (held for Review, or saved but not as an NGO). Autosave `saved` records an `added` run item; everything else records `queued`. `queue.finish` stores the status, `org_id` and `research_slug` (for `done` and `not_saved`).

Both research queries are restricted to `entity_kind = 'org'`, so a namesake funder's newer research never hides or replaces the NGO's. `LATEST` also returns `NULL AS cin`, because `pick()` reads a CIN that NGO research does not have.

## Hooks outside the pool package

- **Save from Review or Scout** (`catalog/save._record_save`): saving research whose entity is an org flips `ngo_pool` rows with that `research_slug` from `not_saved` to `done` and sets `org_id`.
- **Undo** (`catalog/undo`): undoing a save that inserted an org sets its `done` pool rows back to `not_saved` (`last_error = 'the save that made its org was undone'`) and sends `skipped` rows linked to that org back to `pending`, to be researched again. A save that merged into an existing org is undone by `research_slug`, only when no live promotion of that slug remains.
- **Review requeue** (`repositories/ingest.answer_queue`): answering a `resolution_queue` item whose `source` is `ngo_pool` runs `REQUEUE_NGO_ROWS`, which is the funder requeue rewritten for `ngo_pool` and also matching the other-CSR-1 error ("the Registry org of this name holds…"). Matching `needs_review` rows go back to `pending`, error cleared, one attempt refunded. The worker uses the same statement itself when the name check rejects.

## `make ngo-refresh`: topping up saved NGOs

`refresh.py` is a separate CLI (not the worker) for NGOs Sangam already holds whose saved research hit a **scanned page** the system could not read, now that OCR reads them. It selects the newest `entity_research` row per org slug that is saved onto an org (`resolved_org_id`), keeps those with gaps that are `rescannable`, not `loaded_from_mca`, and not `no_longer_asked` for orgs (so retired fields like `parent_name` are never reopened), and lists them. Without `--apply` it only prints. With `--apply` it builds a `Scout` on the NGO spec with its own `ask`, a top-up request that names the org (`[org:<id>]`) and the blocked fields, and runs up to `--jobs` NGOs concurrently (default `POOL_MAX_JOBS`, 2); `--limit` and `--slugs` narrow the set.

`refresh_one` researches the NGO, and if Scout saved nothing for that slug reports "nothing new saved by the researcher". Otherwise it saves the research onto the NGO as a person's Save in Review would (skipping the save when autosave already saved it), because autosave holds an NGO Sangam already has. A refused save returns "researched, not saved (…)": the research is kept for Review. One NGO's failure never stops the rest. It is the NGO-side counterpart of the change-check flows in [Source checks and refresh](source-checks-and-refresh.md).

## Operating it

| Command | Effect |
|---|---|
| `make ngo-pool-load FILE=/path/ngo_pool.csv` | load priorities 1-4, safe to rerun |
| `make ngo-pool-worker` | start the `ngo-pool-worker` compose service (profile `pool`) |
| `make ngo-refresh [APPLY=1 LIMIT= SLUGS= JOBS=]` | list, or run, the scanned-page top-ups |

`ngo-pool-worker` extends `pool-worker` in `docker-compose.yml` (same image, grace period and `POOL_WORKER_MEM_LIMIT`, about 1 GB per `POOL_MAX_JOBS`) and only changes the command to `python -m app.ingest.ngo_pool.worker`; the staging compose file defines it too. Enable a wave by setting `enabled` on its `ngo_ingest_settings` row. The worker runs as the same `WORKER` staff user as the funder pool, and a funder worker and an NGO worker use different advisory-lock prefixes and tables, so they do not contend for slots.

## Tests

- `tests/test_ngo_pool.py`: loader keying, folding and ranking; request content; every `process` branch (registry link, another CSR-1, accepted/rejected cards, alias, close name, new NGO saved, saved-nothing raises, org-only research queries), using `FakeConn` from the funder-pool tests.
- `tests/test_ngo_pool_integration.py` (real Postgres): a save finishes the pool row and its undo puts it back, `link_csr1` links lines and ignores punctuation-only CSR-1s, `LATEST` skips a newer namesake funder's research, and answering a card requeues the row.
- `tests/test_ngo_refresh.py`: which NGOs are due, the top-up ask, save-or-not outcomes, dry run versus `--apply`.
- `tests/test_ngo_no_parent.py`: NGOs have no parent field.
