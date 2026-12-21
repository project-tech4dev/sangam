---
type: architecture concept
title: Data and Migrations
description: How Sangam's Postgres schema is organised by table group (RFP Watch, proposals, document links and the deleted_documents log, source snapshots with OCR and checks, the funder pool and NGO pool, funder types, India CSR, foreign money, US foundations, funder filings and MCA CSR lines), the person-owned `ask_memory` table, the `not_saved` pool status, source_class trust marks and plain source names, why a baseline plus forward-only migrations (latest 0085, with two pairs of shared numbers, 0044 and 0067) define it, how `make migrate` also brings LangGraph's checkpoint tables to the expected version, how the SQL catalog drift check (40 tables allowlisted, 35 names withheld) and the checkpointer version check gate backend boot, how shared public SQL fragments hide private sources, how the Registry and other lists page on the server, where documents live in the three 100 MB storage buckets, and how provenance columns keep the optional Neo4j graph rebuildable.
tags: [database, postgres, migrations, provenance, storage, neo4j, schema, funder-pool, ngo-pool, source-checks, foreign-money, ocr]
sources:
  - id: openwiki-source-45827b3e47c07055c8ad6543
    resource: repo://backend/app/api/deps.py
  - id: openwiki-source-ca736c25c2a1bb0e95531706
    resource: repo://backend/app/api/routes/documents.py
  - id: openwiki-source-e0103e1ba2cbec5a0f421c56
    resource: repo://backend/app/api/routes/proposals.py
  - id: openwiki-source-e962a60de608d42004eac41b
    resource: repo://backend/app/api/routes/registry.py
  - id: openwiki-source-bb520e58d272c5fe6ee64d79
    resource: repo://backend/app/api/routes/rfps.py
  - id: openwiki-source-1da3337d024735e7251b8486
    resource: repo://backend/app/api/routes/source_checks.py
  - id: openwiki-source-3192bec586b9c8cb72b78cff
    resource: repo://backend/app/ask/memory.py
  - id: openwiki-source-ae97ea8be42d4cb7691d779d
    resource: repo://backend/app/ask/tools/sql_tools.py
  - id: openwiki-source-f87376c232395da9df1de706
    resource: repo://backend/app/ask/tools/sql/catalog.py
  - id: openwiki-source-8022e4b3b752a8ae8a84ccf9
    resource: repo://backend/app/ask/tools/sql/executor.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-51ead927cc43f35e220ea627
    resource: repo://backend/app/db/checkpointer.py
  - id: openwiki-source-48da13ff10650a1cb4ac7718
    resource: repo://backend/app/db/migrate.py
  - id: openwiki-source-10e08c1deca7d7728d8240c4
    resource: repo://backend/app/db/pool.py
  - id: openwiki-source-1d8678f87564f9d42020ba27
    resource: repo://backend/app/db/replicate.py
  - id: openwiki-source-76531686685b214afdff60b7
    resource: repo://backend/app/ingest/bulk/load.py
  - id: openwiki-source-005aaff315c996a45f8735d6
    resource: repo://backend/app/ingest/calls/run.py
  - id: openwiki-source-9a6e6a4e4a7cd8031491ea8d
    resource: repo://backend/app/ingest/catalog/promote_records.py
  - id: openwiki-source-538e8da8e6d92b2f24b1a6fa
    resource: repo://backend/app/ingest/catalog/save.py
  - id: openwiki-source-37b999e1f6fb5c4cc27629cd
    resource: repo://backend/app/ingest/catalog/undo.py
  - id: openwiki-source-57fcfa63d8e0c07bf82a0ba0
    resource: repo://backend/app/ingest/funder_data/foreign.py
  - id: openwiki-source-96e24f3a21fbc086d727ddf0
    resource: repo://backend/app/ingest/funder_data/mca_load.py
  - id: openwiki-source-9a78159bc32f1e4e6ca68b3f
    resource: repo://backend/app/ingest/news/run.py
  - id: openwiki-source-f01ad5688e9a376e62ab1927
    resource: repo://backend/app/ingest/ngo_pool/job.py
  - id: openwiki-source-fb3fa8fb8ac4a60ccbeed7a5
    resource: repo://backend/app/ingest/pool/job.py
  - id: openwiki-source-6f72dc9fc2c243528a213552
    resource: repo://backend/app/ingest/reading/ocr.py
  - id: openwiki-source-87b5e94e59fb8fae2eeca5ee
    resource: repo://backend/app/ingest/reading/snapshots.py
  - id: openwiki-source-294450018f64cf78f4a02c96
    resource: repo://backend/app/ingest/refresh/save.py
  - id: openwiki-source-af043db8d96ae8860a308bbc
    resource: repo://backend/app/ingest/refresh/service.py
  - id: openwiki-source-c009f6ca7dc356309d11555d
    resource: repo://backend/app/ingest/research/expectations.py
  - id: openwiki-source-7c81dc34ef98ea2bb422d08d
    resource: repo://backend/app/ingest/research/source_guards.py
  - id: openwiki-source-465a2de3f088ab05c5629202
    resource: repo://backend/app/integrations/graphiti.py
  - id: openwiki-source-bbb88a9dc2dd928de209ddbb
    resource: repo://backend/app/integrations/storage.py
  - id: openwiki-source-0fc683b5c9f0801e9edbf645
    resource: repo://backend/app/matching/run.py
  - id: openwiki-source-58a44bb1d7a58b4822339853
    resource: repo://backend/app/repositories/ask_memory.py
  - id: openwiki-source-697868bd3a418ce8115944eb
    resource: repo://backend/app/repositories/documents.py
  - id: openwiki-source-a7e905ea6574e0a7f28478ab
    resource: repo://backend/app/repositories/facets.py
  - id: openwiki-source-92830c579a4b35108978ae40
    resource: repo://backend/app/repositories/funder_matches.py
  - id: openwiki-source-3abf34cc8ec9bdd9fd5c27d3
    resource: repo://backend/app/repositories/matching.py
  - id: openwiki-source-a68ab3b1d774c1be72fdfbca
    resource: repo://backend/app/repositories/news_stories.py
  - id: openwiki-source-ba18d0cbe843f3b2c07ce30c
    resource: repo://backend/app/repositories/paging.py
  - id: openwiki-source-03add8b7bfee3cbc8b94e31a
    resource: repo://backend/app/repositories/partner_groups.py
  - id: openwiki-source-99918b924a58bd1535f3e9f7
    resource: repo://backend/app/repositories/profile_facts.py
  - id: openwiki-source-1157f5d2ae5aa2bccc1057d0
    resource: repo://backend/app/repositories/proposals.py
  - id: openwiki-source-e1e1f5d3920af8337551a6ac
    resource: repo://backend/app/repositories/public_sql.py
  - id: openwiki-source-75dfe6dd359f71f41900608d
    resource: repo://backend/app/repositories/registry.py
  - id: openwiki-source-7883f648138e78c1e5c84c85
    resource: repo://backend/app/repositories/rfps.py
  - id: openwiki-source-33cf316a6bd97db5d3738d28
    resource: repo://backend/app/schemas/common.py
  - id: openwiki-source-4c6d60c2e2f8ab95a2d7a587
    resource: repo://backend/app/schemas/registry.py
  - id: openwiki-source-8b5590d38dd10784b7da1f6d
    resource: repo://backend/app/schemas/rfps.py
  - id: openwiki-source-e5554658094627ddf1bb9942
    resource: repo://backend/tests/test_cov_db_migrate.py
  - id: openwiki-source-3fc2c8bed6b7ee0888a6c3eb
    resource: repo://backend/tests/test_deleted_documents.py
  - id: openwiki-source-c19bf12e33dd13dd52164b8e
    resource: repo://backend/tests/test_migration_integrity.py
  - id: openwiki-source-ca30f17cb9dd7937a8d05058
    resource: repo://backend/tests/test_paging.py
  - id: openwiki-source-f44878a3e6212fc5978caacf
    resource: repo://backend/tests/test_pool_limits.py
  - id: openwiki-source-0eb35035a6a3d8b4021f5dac
    resource: repo://backend/tests/test_registry_sql.py
  - id: openwiki-source-b9b33576e920a6ec443c1309
    resource: repo://backend/tests/test_sql_catalog.py
  - id: openwiki-source-77a336ada304965e7aa89c22
    resource: repo://backend/tests/test_storage.py
  - id: openwiki-source-5871ea1c2ab913bbd11be84f
    resource: repo://db/CLAUDE.md
  - id: openwiki-source-ae9507c4a442eab54c70e7da
    resource: repo://db/init/02_schema.sql
  - id: openwiki-source-5d936c732a0a021ab7221170
    resource: repo://db/migrations/0001_provenance.sql
  - id: openwiki-source-3960d3e6bb146b4c53ddd9e9
    resource: repo://db/migrations/0019_rfp_identity_and_funding_profile.sql
  - id: openwiki-source-dfac4787d4864ec73643d276
    resource: repo://db/migrations/0020_storage_buckets.sql
  - id: openwiki-source-a63cf999b1937db913f804d5
    resource: repo://db/migrations/0025_table_grants.sql
  - id: openwiki-source-a51b4e8aa8968bfd9e155474
    resource: repo://db/migrations/0027_rls.sql
  - id: openwiki-source-4f00b570b8820dd507c244db
    resource: repo://db/migrations/0031_funder_consolidation.sql
  - id: openwiki-source-8a68723db5e310243ef50c5d
    resource: repo://db/migrations/0032_staff_sources_bucket.sql
  - id: openwiki-source-b4e85bafe598be11046fc009
    resource: repo://db/migrations/0033_cso_consolidation.sql
  - id: openwiki-source-dfabaf3b44724986c797abe6
    resource: repo://db/migrations/0034_grants_into_funder_activity.sql
  - id: openwiki-source-bedfa05c67900013e140a5fc
    resource: repo://db/migrations/0041_catalog_writes.sql
  - id: openwiki-source-2939d404ec1a27d9be23ffd5
    resource: repo://db/migrations/0042_funder_matches.sql
  - id: openwiki-source-3a57c4fb7f0662ab72e2805d
    resource: repo://db/migrations/0044_news.sql
  - id: openwiki-source-afa502fc99bdec75aa59f7f1
    resource: repo://db/migrations/0044_one_read_policy_and_fk_indexes.sql
  - id: openwiki-source-d1c5532960252357e823b43e
    resource: repo://db/migrations/0047_document_links.sql
  - id: openwiki-source-3d121c1ca466c424ca2b4936
    resource: repo://db/migrations/0048_proposal_work.sql
  - id: openwiki-source-d2d39b77b74bd31e2a50555d
    resource: repo://db/migrations/0049_rfp_match_saved.sql
  - id: openwiki-source-2e81fea55b6132d8610d3e6a
    resource: repo://db/migrations/0050_proposal_stage_shift.sql
  - id: openwiki-source-1b63786a729c5707f451c676
    resource: repo://db/migrations/0051_documents_delete.sql
  - id: openwiki-source-81d52d179dc30e354d43cc8c
    resource: repo://db/migrations/0052_proposals_delete.sql
  - id: openwiki-source-c1c958c5ad68d020fdee6247
    resource: repo://db/migrations/0053_deleted_documents.sql
  - id: openwiki-source-8f575ff676890e4ced99399f
    resource: repo://db/migrations/0054_org_vault_mime_types.sql
  - id: openwiki-source-4a2873ef1ff538439f9b05f6
    resource: repo://db/migrations/0055_org_vault_pptx.sql
  - id: openwiki-source-f7343e7810aa811970783067
    resource: repo://db/migrations/0056_documents_path_in_org.sql
  - id: openwiki-source-0cad0c372cdc2ed5d912c2ae
    resource: repo://db/migrations/0057_entity_research_resolved_indexes.sql
  - id: openwiki-source-db97f9ee6663bdce6218c828
    resource: repo://db/migrations/0058_source_snapshots.sql
  - id: openwiki-source-a7998d397ed82918f1362ebf
    resource: repo://db/migrations/0059_source_checks.sql
  - id: openwiki-source-4d78510ac9551ba1acec19da
    resource: repo://db/migrations/0060_research_supersedes.sql
  - id: openwiki-source-4ab3fe671e935762306043fc
    resource: repo://db/migrations/0061_thread_questions.sql
  - id: openwiki-source-28851a64ac73e4d767290380
    resource: repo://db/migrations/0062_source_check_runs.sql
  - id: openwiki-source-482ba02108336c7d3254345c
    resource: repo://db/migrations/0063_source_checks_gap.sql
  - id: openwiki-source-1cd15f53dc1d091e85e02209
    resource: repo://db/migrations/0064_funder_types.sql
  - id: openwiki-source-e76e6517b35f9f6f33646a49
    resource: repo://db/migrations/0065_funder_pool.sql
  - id: openwiki-source-7c5ca400210fa7689e91010a
    resource: repo://db/migrations/0066_entity_research_auto_save.sql
  - id: openwiki-source-3fcfa5ed1e1de827faefb3d9
    resource: repo://db/migrations/0067_funder_match_hidden.sql
  - id: openwiki-source-c461fc4a94e90bccec10fe02
    resource: repo://db/migrations/0067_funder_pool_max_parallel.sql
  - id: openwiki-source-4e0831b8f1a85a416b108341
    resource: repo://db/migrations/0068_funder_pool_requeue_answered.sql
  - id: openwiki-source-f8a51de8528fc37cd40c5315
    resource: repo://db/migrations/0069_funder_pool_worker_user.sql
  - id: openwiki-source-8fbf94f8b29f0974f917b01c
    resource: repo://db/migrations/0070_india_csr.sql
  - id: openwiki-source-0e929d4c43ec74acd36f7eae
    resource: repo://db/migrations/0071_foreign_money.sql
  - id: openwiki-source-9929bf59530cc36f2d3d59b4
    resource: repo://db/migrations/0072_us_foundations.sql
  - id: openwiki-source-4126cf768824b7c54e37ba79
    resource: repo://db/migrations/0073_funder_filings.sql
  - id: openwiki-source-e55cc9f06626ee09176d91c3
    resource: repo://db/migrations/0074_funder_pool_not_saved.sql
  - id: openwiki-source-683193395a4db5dd10e06c15
    resource: repo://db/migrations/0075_source_class.sql
  - id: openwiki-source-b187d26088a4f6f346d2fd59
    resource: repo://db/migrations/0076_ask_memory.sql
  - id: openwiki-source-e4feb486edc67b79781002ae
    resource: repo://db/migrations/0077_research_our_failure_gaps.sql
  - id: openwiki-source-fece481f1325e70fa46d1549
    resource: repo://db/migrations/0078_partner_lines_link_csr1.sql
  - id: openwiki-source-b32b0bdf7aa42a0d07736f26
    resource: repo://db/migrations/0079_mca_csr_lines.sql
  - id: openwiki-source-f4a5a63946c6420c0315ff0d
    resource: repo://db/migrations/0080_catalog_delete_log.sql
  - id: openwiki-source-bcb2daef0ad777f73c92a03f
    resource: repo://db/migrations/0081_funder_tags_stated.sql
  - id: openwiki-source-d55c5966968b70c4531d013e
    resource: repo://db/migrations/0082_ngo_pool.sql
  - id: openwiki-source-d30055a5d1805fa7fbb732a7
    resource: repo://db/migrations/0083_storage_buckets_100mb.sql
  - id: openwiki-source-2d7160408a6a06a9089a6e9a
    resource: repo://db/migrations/0084_source_snapshots_ocr.sql
  - id: openwiki-source-0675e54c7321756cec1d0148
    resource: repo://db/migrations/0085_plain_source_names.sql
  - id: openwiki-source-82b4a7ca109f9768db60ccbf
    resource: repo://db/migrations/README.md
  - id: openwiki-source-093cd3e20819d97ab4faddda
    resource: repo://db/scripts/truncate_all.sql
  - id: openwiki-source-e8e61d605125cac4d909755e
    resource: repo://docs/ARCHITECTURE.md
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-3625960871aaf9afc169d0c3
    resource: repo://docs/DATA_PLATFORM.md
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-60b751726aee2d4aae078a12
    resource: repo://seed/graph_seed.py
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Data and Migrations

Postgres is Sangam's system of record. Everything researched, imported, scored or saved ends up as rows there, and every other store is either derived from it (the Neo4j graph) or holds bytes that rows point at (Supabase Storage). This page covers the shape of the schema, how it changes, what stops the backend from booting against a mismatched schema, and how provenance ties facts back to sources.

Related pages: [Auth, roles and RLS](auth-roles-rls.md) (the policies and grants those migrations create), [RFP Watch](rfp-watch.md) (the feature that owns the `rfps` table group), [Proposal Copilot](proposal-copilot.md) (the feature that owns `proposals.work`), [Ask Sangam](ask-sangam.md) (the SQL tool whose catalog is checked at boot), [Sangam Import / Scout](sangam-import-scout.md) (the main writer of catalog rows and documents), [Funder pool](funder-pool.md) (the queue behind `0065` and `0074`), [NGO pool](ngo-pool.md) (the sibling queue behind `0082`), [Ask memory](ask-memory.md) (the reader and writer of `ask_memory`), [Funder data pipelines](funder-data-pipelines.md) (the loaders that fill the India CSR, foreign-money and filings tables), [Source checks and refresh](source-checks-and-refresh.md) (the readers and writers of `source_snapshots`, `source_checks` and `source_check_runs`), and the how-to [Writing a migration](../workflows/writing-a-migration.md).

## Baseline plus forward-only migrations

There are two places SQL lives, and they have different jobs.

| Location | Role | When it runs |
|---|---|---|
| `db/init/01_extensions.sql`, `02_schema.sql`, `03_dev_user.sql` | The **baseline** (the "v2" schema): `pgvector` and `pg_trgm` extensions, the original ~30 tables, and the seeded dev user | Automatically on first boot of the bundled Postgres container, or once by hand with `make db-init-remote` against an empty managed database |
| `db/migrations/NNNN_name.sql` | Every schema change **after** the baseline | Only when someone runs `make migrate` |

The baseline is deliberately not rewritten as a "migration 0000", so a fresh install is one fast `CREATE TABLE` pass instead of a replay of history ([migrations README](../../db/migrations/README.md)). `02_schema.sql` still describes the v2 world (for example `grants`, `funder_identifiers`, `news_mentions`); the current table set exists only after the migrations are applied. The planning history of that decision, including why additive migrations were chosen over a wipe-and-reseed, is in `docs/DATA_PLATFORM.md`.

**Rule: schema changes go only in a new `db/migrations/*.sql` file** (`db/CLAUDE.md`). A new table also needs RLS policies, and reaching Ask needs an entry in `backend/app/ask/tools/sql/catalog.py`, which is a security decision, not a convenience.

### The runner

`backend/app/db/migrate.py` is a small forward-only runner, invoked as `make migrate` and `make migrate-status` (`python -m app.db.migrate [--status]` inside the backend container, reading `DATABASE_URL` and `MIGRATIONS_DIR`, default `/srv/db/migrations`, which compose mounts from `./db`).

- It creates a `schema_migrations(version, checksum, applied_at)` ledger if missing, then walks `*.sql` files in sorted **filename** order.
- A file's `version` is its stem; the checksum is the first 16 hex chars of a SHA-256 of its text.
- Each pending file runs in **its own transaction** together with its ledger insert. On any error the file is rolled back, the failure is printed to stderr, and the run stops: nothing later is attempted.
- If a recorded version's checksum differs from the file on disk, the runner prints `DRIFT: file changed after it was applied` but continues and does not fail. The convention is therefore: never edit an applied file, write a new one.
- `--status` lists applied, drifted and pending files without writing anything.
- **LangGraph's own tables come second.** When the SQL files finish without a failure, `main()` calls `migrate_checkpointer`, which runs `PostgresSaver.setup()` so the `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` and `checkpoint_migrations` tables reach `CHECKPOINT_VERSION` (the last entry of `AsyncPostgresSaver.MIGRATIONS`, defined in `backend/app/db/checkpointer.py`). It runs even when no SQL file was pending, so a langgraph upgrade migrates once and on purpose. With `--status` it only prints `checkpointer vN of vM (up to date | pending)`. A failed SQL file returns before this step. These tables are not in `db/migrations/` and not in the ledger.

### Migrations are not automatic

Nothing applies migrations behind your back, with one local exception. `make up` runs `make migrate ENV=local` first, but only when `ENV=local` and the bundled `postgres` service exists, because the backend cannot boot against an unmigrated database (see the boot checks below: the SQL catalog and the checkpointer version). `make seed` likewise depends on `migrate` locally. Against a managed database (`ENV=staging`) migrating is an explicit, separate decision, normally after a backup; `make up ENV=staging` only prints a reminder.

### Shared numbers: two files each for `0044` and `0067`

The directory holds 87 `.sql` files (the latest is `0085_plain_source_names.sql`) and **two numbers are used twice**. Every number from `0001` to `0085` has a file. `0075` was for a while a gap, because `0076_ask_memory.sql` says in its header that `0075` was taken on another branch; that branch landed as `0075_source_class.sql`, so the sequence is now unbroken.

- `0044_news.sql` (the Media & Signals tables) and `0044_one_read_policy_and_fk_indexes.sql` (folds duplicate `users`/`org_members` read policies and adds three FK indexes). Both landed in parallel branches; staging had already applied `0044_news`.
- `0067_funder_match_hidden.sql` (the team-wide "hide this funder" table for Funder Match) and `0067_funder_pool_max_parallel.sql` (a new default for the funder pool's `max_parallel`). They are unrelated, and the pool one was written on a branch that was still unmerged when the Funder Match one took `0067` (the Funder Match plan notes `0066_` was held by another unmerged branch, and says to renumber if that changes before merge). Neither was renumbered.

**What governs numbering.** Nothing enforces uniqueness of the number: the runner keys on the full file stem and applies files in sorted filename order, so within a shared number the order is alphabetical (`0044_news` before `0044_one_read…`; `0067_funder_match_hidden` before `0067_funder_pool_max_parallel`). The migrations README sets the `NNNN_short_name.sql` convention, and no test checks it, including `backend/tests/test_migration_integrity.py`, which checks data (see Tests that matter), not file names. Two files sharing a number must therefore be independent of each other, and nobody should "fix" a duplicate by renaming a file: that would make the runner treat the renamed file as new and re-run it on a database that already applied it.

**Migrations since `0056`**, by what they change (the groups are described under Table groups):

| Migration | Change |
|---|---|
| `0057_entity_research_resolved_indexes` | Partial indexes on `entity_research.resolved_org_id` and `resolved_funder_id`, so the Registry's per-page research counts find rows through an index. |
| `0058_source_snapshots` | `source_snapshots`, plus `entity_research.snapshot_ids`. |
| `0059_source_checks`, `0062_source_check_runs`, `0063_source_checks_gap` | `source_checks`, then `source_check_runs` and the per-source diff columns, then the `gap` status. |
| `0060_research_supersedes`, `0066_entity_research_auto_save` | `entity_research.supersedes` (facts a refresh removes) and `auto_save` (what Scout's automatic save did). |
| `0061_thread_questions` | `threads.questions`, a never-negative counter behind the free-question limit. |
| `0064_funder_types` | Nine funder types with a CHECK, `funder_group` roll-up and `money_origin`. |
| `0065_funder_pool`, `0067_funder_pool_max_parallel`, `0068_funder_pool_requeue_answered`, `0069_funder_pool_worker_user` | The funder pool queue and its switches, then three follow-ups. |
| `0067_funder_match_hidden` | `funder_match_hidden`. |
| `0070_india_csr` | `funders.section_135_bound` becomes `india_csr`. |
| `0071_foreign_money` | `funders.external_ids`, and `funder_activity.amount_original`/`currency`. |
| `0072_us_foundations` | The `us_foundations` lookup. |
| `0073_funder_filings` | `funder_filings` and the money-line columns on `funder_activity`. |
| `0074_funder_pool_not_saved` | The `not_saved` pool status and `funder_pool.research_slug`, with a backfill of finished rows that never got a funder. |
| `0075_source_class` | `source_class` (1 official record, 2 the funder's own word, 3 a third party) on eight fact tables, and `funders.claimed_fields`. |
| `0076_ask_memory` | `ask_memory`, what Ask remembers about a person, under RLS with no staff bypass. |
| `0077_research_our_failure_gaps` | A data fix: saved gaps lose a wrongly blamed "no staff file chosen" clause, and pool rows whose newest research hit a full disk go back to `pending`. |
| `0078_partner_lines_link_csr1` | A data migration that links earlier partner lines to their NGO by CSR-1, then by exact name. |
| `0079_mca_csr_lines` | `mca_csr_lines` and `mca_csr_loads`: the MCA CSR export as filed, public. |
| `0080_catalog_delete_log` | `catalog_writes` may log `delete`, and a trigger logs deletes on `funder_activity` (so undo can put rows back). |
| `0081_funder_tags_stated` | `funder_tags.role` may be `stated`. |
| `0082_ngo_pool` | `ngo_pool`, `ngo_ingest_settings` and the `ngo_pool_status` view. |
| `0083_storage_buckets_100mb` | All three buckets get a 100 MB limit. |
| `0084_source_snapshots_ocr` | `source_snapshots.ocr` and an index on its bytes hash. |
| `0085_plain_source_names` | Rewrites technical `source_name` values into plain words, by pattern, across every public table that has one. |

Between `0044` and `0056`: `0045_drop_news_mentions.sql`, `0046_import_columns.sql`, `0047_document_links.sql`, `0048_proposal_work.sql`, `0049_rfp_match_saved.sql`, `0050_proposal_stage_shift.sql` (a data migration: proposals at step 3 or later move up one in `work` and `summary`, because "Make a case" became the new step 3), `0051_documents_delete.sql` and `0052_proposals_delete.sql` (both add DELETE policies, described below), then `0053_deleted_documents.sql` (the delete log), `0054_org_vault_mime_types.sql` and `0055_org_vault_pptx.sql` (the `org-vault` bucket's type list, see Storage buckets) and `0056_documents_path_in_org.sql` (a tighter `documents_insert`).

### Conventions worth knowing

- One logical change per file; additive by default. A destructive change (`DROP`, type narrowing, new `NOT NULL`) should carry a comment explaining why the data makes it safe. Migrations that did drop tables copied rows first: `0031` consolidated nine funder tables into five (into `funders`, `funder_activity`, `documents`), `0033` folded `credential_events` into `org_identifiers.status`, and `0034` retired `grants` into `funder_activity` partner lines.
- `org_identifiers` is granted **by column** (`0033`), so a new column there needs an explicit `GRANT SELECT (col) … TO anon, authenticated` to be readable.
- Storage-related migrations are guarded: `0020`, `0032`, `0054`, `0055` and `0083` skip their bucket work when there is no `storage` schema (the local Postgres container is not Supabase), recording themselves as applied so the ledgers still match.
- A migration that adds a table also needs it listed in `docs/CHANGELOG.md` and `docs/ARCHITECTURE.md` §7 in the same PR.
- **A column added to a table Import saves into must also be added to the undo log.** `catalog_writes` keeps old and new row JSON, and undo compares a live row's `to_jsonb(row)` with the last row a save logged, so a new or renamed column on `funders` or `funder_activity` breaks undo for rows already logged. `0064`, `0070`, `0071`, `0073` and `0075` therefore rewrite every logged row of the tables they change in the same file (new keys at their defaults, the `section_135_bound` rename, the funder type mapping, `claimed_fields` and `source_class` as `{}` and null), and `0073` also labels research-written `funder_activity` lines `source_key = 'research'` in the table and the log together. A migration that changes row *values* does the same: `0078` writes the `partner_org_id` links it makes into the logged `new_row` and `old_row` of the matching `funder_activity` writes. `test_migration_integrity.py` replays `0070` to prove it.
- **Deletes are logged too (`0080`).** `catalog_writes.action` was `insert` or `update`; `0080` drops its CHECK by looking the constraint up in `pg_constraint` (the baseline never named it) and re-adds `catalog_writes_action_check` with `delete`. The new `app.log_catalog_delete()` trigger runs `AFTER DELETE` on `funder_activity` and, only while `sangam.promotion_id` is set, stores the whole old row as both `old_row` and `new_row`. It exists because the MCA filing replaces another source's line on its key and drops a filed line that left the sheet; undo's `delete` branch re-inserts the row with its id (`OVERRIDING SYSTEM VALUE`) from the logged JSON. Any other table whose deletes a save can make needs the same trigger and an entry in `LOGGED` in `backend/app/ingest/catalog/undo.py`.
- **Temporary helper functions share one session.** The runner applies every pending file on one connection, so a `pg_temp` function from one file is still there for the next; `0070` names its helpers differently from `0064`'s for that reason.
- **Data migrations match by pattern and are safe to run twice.** `0085` rewrites `source_name` text by `LIKE`/`ILIKE` patterns only and a second run changes nothing; its header gives dry-run `SELECT count(*)` queries to run before `make migrate`. `0077` and `0078` use one equality join per way of matching rather than an `OR` join, after one timed out on production (see `0074`); `0078` keeps its working set in a `pg_temp` table named `linked_0078` with `ON COMMIT DROP`.
- `make db-clean` (`db/scripts/truncate_all.sql`) truncates every public table with `RESTART IDENTITY CASCADE` but keeps `schema_migrations` (dropping it would make `make migrate` replay everything), then re-inserts the local dev user and marks it staff, because every local request resolves to it, and the funder pool worker's user (its comment calls it `0067`; the migration that creates it is `0069`); `app.db.replicate` copies one database's rows into another with an **identical** schema (see below).

## Table groups

The model is grouped by what the tables mean; the exact column lists live in the migrations and in the SQL catalog.

```mermaid
erDiagram
    orgs ||--o{ org_identifiers : "registrations"
    orgs ||--o{ programs : "runs"
    funders ||--o{ programs : "flagship"
    funders ||--o{ funder_activity : "spend footprint partner programme"
    orgs ||--o{ funder_activity : "partner_org_id"
    documents ||--o{ funder_activity : "document_id evidence"
    funders ||--o{ funder_filings : "yearly filing totals"
    funders ||--o{ funder_pool : "queued then researched as"
    orgs ||--o{ ngo_pool : "queued then researched as"
    source_snapshots ||--o{ source_checks : "baseline and new version"
    source_check_runs ||--o{ source_checks : "run_id, no foreign key"
    funders ||--o{ funder_match_hidden : "hidden by an org"
    documents ||--o{ chunks : "text and embeddings"
    documents ||--o{ document_links : "backs"
    orgs ||--o{ proposals : "writes"
    funders ||--o{ proposals : "applied to"
    orgs ||--o{ org_members : "who may see"
    users ||--o{ org_members : "role"
    users ||--o{ threads : "owns"
    users ||--o{ ask_memory : "remembered for"
    orgs ||--o{ ask_memory : "shared with team, org_id may be null"
    tags ||--o{ tag_links : "taxonomy"
    locations ||--o{ funder_activity : "state and district"
```

Caption: a simplified slice of the entity relationships; every fact table also carries source columns that point back at `documents`.

| Group | Tables (as of the latest migration) |
|---|---|
| CSOs | `orgs`, `org_identifiers` (carries a status, validity dates and an evidence tier), `org_locations`, `org_tags`, `org_financials`, `metrics`, `programs`, `program_tags`, `contacts` |
| Funders | `funders` (`funder_type` from nine values, the generated `funder_group`, `money_origin`, `india_csr`, `external_ids`, `claimed_fields`), `funder_activity` (one row per filing line, `kind` = spend / footprint / partner / programme; a grant is a partner line), `funder_csr_years`, `funder_locations`, `funder_tags` (`role` is `primary`, `secondary` or, since `0081`, `stated`) |
| MCA CSR lines | `mca_csr_lines` (`0079`): one row per company, fiscal year and CSR project of the MCA CSRAnalytics export as filed, plus `mca_csr_loads`, each year's row hash |
| Source trust | `source_class` (`0075`) on `funder_csr_years`, `funder_activity`, `funder_locations`, `programs`, `metrics`, `contacts`, `documents` and `rfps`, and `funders.claimed_fields` |
| India CSR | `funders.india_csr` (`0070`) and `funder_csr_years`, the statutory CSR obligation and spend per fiscal year |
| Foreign money | `funders.money_origin` and `external_ids` (`0064`, `0071`), `funder_activity`'s original-currency and India-basis columns (`0071`, `0073`) and `funder_filings` (`0073`) |
| US foundations | `us_foundations` (`0072`), a public lookup of every US organisation that e-filed a Form 990-PF |
| Filings | `funder_filings` (`0073`): a funder's yearly totals as an official filing states them, one row per funder, fiscal year and regime |
| Funder pool | `funder_pool` (with `research_slug` and the `not_saved` status from `0074`), `funder_ingest_settings`, the `funder_pool_status` view (`0065`) |
| NGO pool | `ngo_pool`, `ngo_ingest_settings` and the `ngo_pool_status` view (`0082`) |
| Taxonomy and geography | `tags` (every vocabulary by `kind`), `tag_links`, `locations` (LGD codes), `location_designations` |
| Documents | `documents` (`doc_type` is free text, with reserved and proposal-related values described below), `chunks` (pgvector embeddings plus a generated `tsvector`), `document_links`, `extraction_log`, `deleted_documents` (`0053`, the log of every deleted `documents` row; staff read it, see below) |
| Import | `entity_research` (since `0057`, `0058`, `0060` and `0066` also `snapshot_ids`, `supersedes`, `auto_save` and two partial indexes), `vault_research`, `ingest_runs`, `ingest_run_items`, `resolution_queue`, `ingest_source_proposals`, `promotions`, `catalog_writes` |
| Source snapshots and checks | `source_snapshots` (`0058`, with the `ocr` column from `0084`), `source_checks` (`0059`, widened by `0062`, `0063`), `source_check_runs` (`0062`) |
| Scores | `rubrics`, `rubric_criteria`, `fit_scores`, `fit_score_items`, `score_adjustments`, `reference_figures` |
| RFPs | `rfps` (a funder's call, with `status` open / closed / removed, `deadline`, amount range and provenance), `rfp_tags` and `rfp_locations` (link tables), and `rfp_matches` (one row per org and call; `status` is `flagged`, `saved`, `reviewed` or `dismissed`, widened to include `saved` by `0049`) |
| Match | `funder_matches`, `funder_match_details` (saved runs, private to an org) and `funder_match_hidden` (`0067`, funders an org's team has hidden from its list) |
| Proposals | `proposals` (an org's proposal to one funder; `work` and `summary` jsonb added in `0048`); a funder's form is a `documents` row of type `proposal_template`, since `0031` dropped `proposal_templates` and `template_items` and re-pointed `proposals.template_id` at `documents` |
| News | `news_stories`, `news_links`, `news_link_scores`, `news_story_entities`, `news_story_locations`, `news_story_tags`, `news_watch` (from `0044_news`; `news_mentions` was dropped in `0045`) |
| Access | `users`, `org_members`, `threads` (`questions` counter from `0061`) |
| Ask memory | `ask_memory` (`0076`): short notes a person asked Ask to remember, personal (`org_id` null) or shared with an organisation |
| Infrastructure | `schema_migrations`, `graph_ingest_log`, and LangGraph's `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations` |

A few notes on specific groups:

- **RFPs and `rfp_matches` (`0049`).** The `rfps` tables belong to [RFP Watch](rfp-watch.md). `rfps` rows are written by `make calls-pull` and Import, never by a caller, and are unique on `(funder_id, title, deadline)` (`0019`). `rfp_matches` is org-private: `0027` gives it a read policy for the org's people and staff and an update policy for `app.my_writable_org_ids()` (members and admins, never stewards) or staff, and `0025` grants `authenticated` only `UPDATE`, no insert and no delete. `0049_rfp_match_saved.sql` is a one-statement migration: it drops `rfp_matches_status_check` and re-adds it with `saved` in the allowed set (the baseline allowed only `flagged`, `reviewed` and `dismissed`). It is the whole schema change behind the Save button, and needs no new policy or grant because the existing update policy already covers the column. Rows must exist before anyone acts, since callers can only update: `repositories/rfps.py` `flag_matches` inserts one row per org with members and per open, unexpired call sharing a domain, with `matched_by = 'rules:domain'` and `week_of`, using `ON CONFLICT DO NOTHING` so a re-run never overwrites an org's choice. `update_match` (behind `PATCH /api/rfps/{id}/matches/{org_id}`) then sets `status` and stamps `matched_by` with the user's id. The `RfpMatchUpdate` schema's `Literal["flagged", "saved", "reviewed", "dismissed"]` mirrors the CHECK constraint, so a new status needs both a migration and a schema edit (and the SQL catalog's `status` `values` for `rfp_matches`). The feed query shows an org its `saved` calls whatever became of the call, and its non-dismissed calls only while the call is open and not past its deadline (computed in `Asia/Kolkata`). Both `rfps` and `rfp_matches` are in the SQL catalog.
- **Import bookkeeping.** `promotions` and `catalog_writes` (`0041`) are the undo log for saving Import research into the catalog. A trigger `app.log_catalog_write()` records old and new row JSON for a fixed list of catalog tables, but only while a save has set `sangam.promotion_id`; nothing else is logged. A newly added table that Import saves into must be given the same trigger, as `0047` does for `document_links`. See [Sangam Import / Scout](sangam-import-scout.md).
- **`resolution_queue`.** Names that identifiers, exact match and trigram similarity could not resolve wait here for a reviewer; a new name is never auto-merged into a registry org without an identifier or exact match.
- **Checkpoint tables** are not in any SQL migration; `make migrate` creates them through LangGraph's own `setup()` (see the runner above). Boot does **no DDL**: `open_checkpointer` (`backend/app/db/checkpointer.py`) reads `checkpoint_migrations` and raises `RuntimeError` ("no checkpoint tables" or "checkpoint schema vN, this langgraph expects vM: run make migrate") if the database is not at `CHECKPOINT_VERSION`, because concurrent cold starts running DDL would race. They hold every user's serialized conversation history and are deliberately kept away from the SQL tool and from `app.db.replicate`.
- **`proposals` is a live, server-side table.** `0009_proposals` created it (with `status`, `requested_amount`, `thread_id`, document pointers and so on), and `0048_proposal_work` made it the store for the [Proposal Copilot](proposal-copilot.md): `work jsonb NOT NULL DEFAULT '{}'` holds everything the proposal screen and its agent edit, and `summary jsonb` is what the list shows, recomputed from `work` on every save. `backend/app/repositories/proposals.py` runs as the caller (RLS decides access): `list_proposals` never reads `work`, and every change to `work` goes through `save`, which takes `SELECT … FOR UPDATE` on the row, applies a change function (`app.proposals.work`) and writes `work`, `summary`, title and `updated_at` back in one transaction. The agent side (`org_of`, `load`) uses the owner pool, since chat access and `require_edit` decide who gets there. Each person's chat is a per-user thread `proposal-<id>-<user_id>`. `proposals` is still in the SQL catalog's `KNOWN_EXCLUDED`, because it holds every org's private drafts. Older `0009` columns such as `status`, `template_id` (now a foreign key to `documents`) and `awarded_activity_id` (replacing `grant_id`, `0034`) remain in the schema. `save` first queues on a per-proposal in-process `asyncio.Lock`, so many waiting writers do not each hold a pooled connection while blocked on `FOR UPDATE`. `repositories.proposals.delete` (behind `DELETE /api/proposals/{id}`) removes the proposal row, then each saved version's `proposal_draft` document found under that proposal's own vault folder (`<org_id>/proposals/<id>/`) and then moves the files to the bucket's `trash/` prefix (`storage.trash`), in one transaction. A draft another row still references is kept (foreign-key violation), and if Storage fails to move the files the transaction rolls back and the route answers 502.
- **Who may write proposals.** `0048` rewrites the `proposals_insert` and `proposals_update` policies to `app.my_match_org_ids()` (the org's admins and stewards, the same set that may save a Funder Match run) or staff; ordinary members still read through the unchanged `proposals_read` and no longer write. The same migration widens `documents_insert` to `app.my_org_ids()` or staff, so a Doc Vault upload is open to every role in the org, and re-runs `0027`'s guard that fails the migration if any readable public table has no read policy. In code, `org_id_for_member(..., write=False)` in `backend/app/repositories/documents.py` is what the vault upload routes pass so stewards are admitted. `0056_documents_path_in_org.sql` then tightens `documents_insert` with `ALTER POLICY`: besides the org-or-staff test, a row's `storage_path` must be null or start with `org-vault/<org_id>/`, so a signed-in caller cannot record a file from another org's vault folder. Library, staff-dataset and seed rows are written on the owner pool, which RLS does not reach; `authenticated` has no `UPDATE` on `documents`, so there is no update policy to tighten. The upload route enforces the same rule in code, and `storage.owned_split` applies it again when a file link is minted. See [Auth, roles and RLS](auth-roles-rls.md).
- **Who may delete (`0051`, `0052`).** `0052` grants `DELETE` on `proposals` to `authenticated` with a `proposals_delete` policy for `app.my_match_org_ids()` or staff (the same people who edit), plus a `documents_delete_draft` policy that lets those people delete a private, org-owned `proposal_draft` row. `0051` grants `DELETE` on `documents` with `documents_delete`, staff only and only for a private, org-owned `vault_upload`; it backs `DELETE /api/documents/{id}`. `repositories/documents.delete_vault_upload` deletes the row first (so every foreign key is checked before the file goes), refuses with `DocumentInUse` if `chunks`, `extraction_log`, `document_links` or a proposal's `draft_document_id` still point at it, and rolls the row back if Storage cannot move the file to the trash (`FileNotRemoved`); if the file is gone but the row cannot be committed it raises `RowNotRemoved` and a repeat delete finishes the job.
- **Soft delete (`0053`).** `deleted_documents` keeps every deleted `documents` row so a mistake can be undone without a hand-made backup: `document_id`, `org_id`, the whole old row as `old_row` jsonb, `deleted_by` (`app.user_id()`) and `deleted_at`, plus nullable `restored_by`/`restored_at` for a restore. An `AFTER DELETE ... FOR EACH ROW` trigger `log_document_delete` on `documents` writes it through `app.log_document_delete()`, which is `SECURITY DEFINER` (the delete runs as the caller, who has no grant on the log) and revoked from `PUBLIC`. Being a trigger, it covers every delete path, and it rolls back with a refused delete, so a refused delete logs nothing. The table has RLS on and one staff-only `SELECT` policy, with no grant to `authenticated`; it is read through the owner pool, and the SQL catalog lists it in `KNOWN_EXCLUDED` because it holds private uploads. The files follow the rows: the vault and proposal deletes call `storage.trash`, which moves the object to `trash/<key>` inside the same bucket, outside every org's folder so nothing serves it. This page found no restore code in the backend; the restore columns are there for a staff-run restore. `backend/tests/test_deleted_documents.py` checks the log.
- **Proposal-related document types.** `documents.doc_type` is free text, not a CHECK enum. `proposal_template` (a funder's application form, one of `RESERVED_DOC_TYPES` in `backend/app/ingest/research/expectations.py` that Import research may not write; `funder_form` picks the newest by `fetched_at`) and `proposal_draft` are the two proposal types. `insert_draft` stores a saved proposal version's Word file as a private (`is_public = false`) `proposal_draft` document in the org's Doc Vault, with `is_ai_generated = true`, `source_name = 'Sangam Pitch'` and status `received`. The other reserved values are `funder_eligibility` and `source_dataset`.
- **Source snapshots (`0058`).** `source_snapshots` holds every distinct version of a page or report Scout has read, so a later check can tell whether it changed: one row per `(url, text_hash)`, where `text_hash` is a hash of the normalised text and is named apart from `documents.content_hash`, which hashes bytes. `kind` is `page` or `document`; `archive_key` is the object in `source-archive`, null when Storage was off or the upload failed. `ingest/reading/snapshots.py` writes it with an upsert: re-reading an unchanged source bumps `last_seen_at` and keeps the first archived copy. It records nothing without an archived copy and nothing for a staff-sheet or Doc Vault URL, and a failure is logged, never raised, so bookkeeping cannot fail a read. `entity_research.snapshot_ids` lists the versions a research run read. When promotion renames an archived object to its catalog key, the storage moves are collected and applied to `source_snapshots.archive_key` once the promotion releases its connection (`note_moved`, `moved`), so a later check can still load the old text; the index on `archive_key` serves that.
- **Snapshot OCR (`0084`).** `source_snapshots.ocr` is a `jsonb` that holds the pages of a scanned PDF transcribed by the vision model named in `OCR_MODEL` (`backend/app/ingest/reading/ocr.py`; OCR is off when that setting is empty). Its shape is `{sha256, pages: {<n>: {text, prompt, at, tokens_in, model, ...}}}`, where `sha256` is the hash of the file's bytes. Reuse goes by that bytes hash, not by snapshot id: `kept_pages` reads every row whose `ocr->>'sha256'` matches (the partial expression index `source_snapshots_ocr_sha256`), so a page is never transcribed twice even when another URL or snapshot row holds the same file. Each page is written in one `jsonb_set` statement so two readers keeping different pages merge instead of overwriting, and only when the row's `ocr` is empty or has the same `sha256`, since one snapshot row can hold two scans over time. `fetch_document_file` registers the snapshot id for a downloaded file (`note_file`) so a later transcription can find its row; a run is limited to `OCR_MAX_PAGES` new pages, pages that never reached the model do not use that budget, and every failure (render, timeout, cut-off answer, bad model) fails only that page, never the read or the save.
- **Source checks (`0059`, `0062`, `0063`).** A source check compares today's version of each source of an entity's saved research with its baseline snapshot. `source_checks` has one row per source per run (`run_id` is a shared uuid, not a foreign key), with `baseline_snapshot_id` and `new_snapshot_id` pointing at `source_snapshots` (`ON DELETE SET NULL`), the counts of findings intact, broken and unanchored, the judge's `jsonb` answer when it was asked, and `detail`. `0062` adds the changed and added paragraphs (`removed_text`, `added_text`) and an `evidence` verdict per fact, and widens `status` with `differs`, which a free run leaves on a page whose facts all still hold because it stops before the judge; `0063` adds `gap`, a page off the funder's own site that a full check read for one open gap. `source_check_runs` (`0062`) has one row per run started from the Scout screen or `make source-check`: `depth` (`free`, or `full` with the judge and the new-source search), the `decision` (`nothing to do`, `refresh`, `full pull`, `needs the judge`), who asked, and `refresh_row_id`, the partial update the run saved as an `entity_research` row waiting in Review & save. All three tables are staff-read only through RLS (`app.is_staff()`), with no `anon` grant and no write grant; runs and checks are written on the owner pool by `ingest/refresh`. They are in the SQL catalog's `KNOWN_EXCLUDED`. See [Source checks and refresh](source-checks-and-refresh.md).
- **`entity_research` additions.** `0057` adds partial indexes on `resolved_org_id` and `resolved_funder_id` for the Registry's research counts; `0060` adds `supersedes` (`jsonb`, default `[]`, the `brief.fact_key` values a refresh removes, so merging older rows into the brief does not bring them back); `0066` adds `auto_save` (`{outcome: saved | held, reason, at}`, null when Scout's automatic save never ran).
- **Funder pool (`0065`).** A queue, not a second `funders` table: once a candidate is researched, `funders` is the truth. `funder_pool` has one row per candidate (`pool_funder_id` unique; `funder_id` is set and `ON DELETE SET NULL` once it has a funder; `category`, rank, score, spend and `signals` from the export) and the worker's state: `ingest_status` (`pending`, `running`, `done`, `not_saved`, `failed`, `skipped` or `needs_review`; `not_saved` was added by `0074`), `attempts`, `locked_at`/`locked_by`, `last_error` and `last_run_id` (to `ingest_runs`). An index on `(category, ingest_status, priority_override, rank_in_category)` is the claim order. `funder_ingest_settings` has one row per category (`indian_csr`, `western_funders`, `hni_family`, `government_india`, `bilateral_multilateral`) with `enabled` (every category starts off), `max_parallel` (0 to 20), `min_csr_spend_cr`, `daily_cap`, `max_attempts` and `lock_timeout_min`; the worker rereads it every minute, so it is the only switch. `funder_pool_status` is a view over a full join of `funders` and the pool that reports `in_sangam` for a funder never pooled; it is `security_invoker`, so the caller's RLS still applies, and it uses `funders.fetched_at` because funders have no `updated_at`. Staff read all three; the worker and the loader write as the owner. Four follow-ups: `0067_funder_pool_max_parallel` changes the column default from 2 to 5 and moves only seeded rows (`updated_by = 'migration'`) still at 2, keeping any value a person set; `0068` is a data fix that puts parked pool rows whose "close name in Sangam" question was already answered in Review back to `pending` (clearing `last_error` and giving back one attempt); `0069` inserts the worker's own `users` row (id `00000000-0000-0000-0000-000000000002`, a `.invalid` address) so its automatic saves record who made them. It is not staff in RLS, and its `auth_user_id` is its own id, which no Supabase sign-up can be given. `0074_funder_pool_not_saved` is the fourth (see the next bullet). See [Funder pool](funder-pool.md).
- **Funder pool: `not_saved` (`0074`).** The rule is that `done` always carries its `funder_id`: research that finished but was not saved as a funder (held for Review, saved as an organisation, or never auto-saved) is `not_saved` instead. The migration drops and re-adds `funder_pool_ingest_status_check` with `not_saved` in the set, adds `research_slug` (the slug of the row's own `entity_research`, so a later save from Review can find the pool row) and a partial index on it where not null. Its data steps then run in order: they give every `done` row a `research_slug`, picking one research per row (the run's research matched by name, else the sole research in its run, else the newest by name) with plain equality joins, one per way of matching, because an `OR` join timed out on production; they link a `done` row with no funder to the funder a person saved from Review after the worker finished; and they move the remaining `done` rows without a funder to `not_saved`, copying the reason from the research's `auto_save` (`held for Review: ...` or `automatic save: ...`) into `last_error`, or `research saved; not saved to Sangam` when there is none. In code the pool job (`backend/app/ingest/pool/job.py`) sets `not_saved` with the same reason strings and records `research_slug` for `done` and `not_saved` rows; saving research from Review (`ingest/catalog/save.py`) turns a matching `not_saved` row into `done` with its `funder_id`; and undoing a save (`ingest/catalog/undo.py`) puts the pool row back to `not_saved` with `funder_id` cleared.
- **NGO pool (`0082`).** `ngo_pool` is the same queue shape for candidate NGOs named in funders' partner lines: `pool_ngo_id` (unique), `org_id` (set and `ON DELETE SET NULL` once the NGO has an org), `category` (`ngo_p1` to `ngo_p4`, the waves), `name`, `csr1`, `state`, `rank_in_category`, `signals`, the same `ingest_status` set including `not_saved`, the worker's lock and attempt columns, `last_run_id` and `research_slug`, with a claim-order index and partial/lookup indexes on `research_slug`, `csr1` and `org_id`. `ngo_ingest_settings` has one row per wave (all four start off) with `enabled`, `max_parallel`, `daily_cap`, `max_attempts` and `lock_timeout_min`; it has no `min_csr_spend_cr`, which is a funder-only setting. `ngo_pool_status` is a `security_invoker` view over a full join of `orgs` and the pool, reporting `in_sangam` for an org never pooled, with `org_fetched_at` standing in because `orgs` has no `updated_at`. Staff read all three (a `SELECT` grant to `authenticated` and an `app.is_staff()` policy); the worker and the loader (`make ngo-pool-load`) write as the owner. The `done` rule is the same: `ingest/ngo_pool/job.py` ends a row `not_saved` when research is saved but no org resulted, saving from Review turns a `not_saved` row into `done` with its `org_id`, and undoing the save that made an org puts its `done` rows back to `not_saved` and any `skipped` rows linked to it back to `pending`. See [NGO pool](ngo-pool.md).
- **Source class and claimed fields (`0075`).** `source_class` records how far a promoted fact's source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party; the migration comment says code computes it from the source URL, never the model, and null means a row written before the column. A class 3 value is stored but marked so nothing reads it as confirmed. Because one `funders` row is built from many identity facts, `funders.claimed_fields` (a `jsonb` object) names each field only a third party gave, with that source's host (`{"founded_year": "finanvo.in"}`), and a field leaves it when a class 1 or 2 source states it. The importer carries the value through (`promote_records.py`, `writer.py`, `writer_funder.py`); the migration also rewrites the undo log as described under Conventions.
- **MCA CSR lines (`0079`).** `mca_csr_lines` holds the MCA CSRAnalytics export as filed, every company in it, one row per company, fiscal year and CSR project. `line_key` is unique and is built from the year, company, serial number, project, state and district plus the row's place among identical ones, with no amount, so a revised amount keeps its key. A year is replaced whole when its rows change, and `mca_csr_loads` keeps each year's hash and row count so an unchanged year is skipped (`ingest/funder_data/mca_load.py`). Both tables are public (`anon` and `authenticated` may read, RLS policy `true`). `mca_csr_lines` is in the SQL catalog, with its own citation kind `mca`; `mca_csr_loads` is loader bookkeeping and in `KNOWN_EXCLUDED`. `ingest/funder_data/mca.py` turns the lines of funders Sangam holds into `funder_csr_years` and `funder_activity` spend lines.
- **Funder tag role `stated` (`0081`).** `funder_tags_role_check` now allows `primary`, `secondary` and `stated`. A research tag the funder's filings contradict is kept as `stated`: shown, not read as focus by Funder Match (the matching queries exclude `role = 'stated'`).
- **Plain source names (`0085`).** Source names a person reads become words. For every base table in `public` that has a `source_name` column, one `UPDATE` per rule strips a ` (activity backfill)` suffix, turns `staff-sources…` into `Sangam vetted sources…`, turns `org-grant-intelligence…` into `Sangam research notes on <organisation or funder name>` (or just `Sangam research notes` when the owner is hidden or missing; the migration runs past RLS), renames the `mca_csr` workbook key to `MCA CSR Data (MCA CDM)`, and normalises every spelling of ProPublica to `ProPublica Nonprofit Explorer (US tax filings…)` keeping a tax year. Because `source_name` is also what the SQL tools and the Registry print as a citation, this is what a reader sees, and `test_plain_source_names_rename_by_pattern` replays it in a rolled-back transaction.
- **Ask memory (`0076`).** `ask_memory` holds what Ask remembers about a person (see [Ask memory](ask-memory.md) for the middleware, the approval-gated `remember` tool and the REST routes). Columns: `user_id` (cascades with the user), `org_id` (null means personal, cascades with the org), `kind` (`org_profile`, `funder_status` or `preference`), `text` (`varchar(500)`, never blank), `thread_id` (no foreign key, so deleting a chat keeps the memory), `saved_at` and `updated_at`; indexes serve the per-user and per-org lists. `authenticated` has `SELECT`, `INSERT` and `DELETE`, plus `UPDATE` on `(text, updated_at)` only, so an edit cannot change an author, org or date. RLS reads: a personal row by its author, or any row of an org the caller belongs to (`app.my_org_ids()`); inserts must name the caller as `user_id` and an org row needs `app.my_match_org_ids()` (admins and stewards); update and delete follow the same rule. **Staff get no bypass**, because a memory is not catalogue data. The table is in the SQL catalog's `KNOWN_EXCLUDED`, so `db_query` can never read it; only Ask's own middleware reads it, as the caller. The header comment says it is numbered `0076` because `0075` was taken on a branch.
- **Funder types and money origin (`0064`).** `funders.funder_type` is held to nine values by `funders_funder_type_known`: `csr_company`, `csr_foundation`, `private_foundation`, `hni`, `intermediary`, `international_agency`, `bilateral_multilateral`, `government`, `other` (null while the type is not researched). `funder_group` is a stored generated column rolling them up into `corporate`, `hni`, `philanthropy`, `govt` or `other`. The migration maps old values mechanically (`corporate_csr` to `csr_company`, `corporate_foundation` to `csr_foundation`, the family-trust labels to `private_foundation`), sends anything else to `other`, and keeps a replaced label in `profile.source_funder_type` so no row fails the new CHECK. It then applies a reviewed list of slugs, marking them `profile.funder_type_reviewed` so a re-import does not replace the reviewed type; a slug this database lacks is skipped. `money_origin` (`domestic`, `foreign`, `mixed` or `unknown`, `NOT NULL`, default `unknown`, with its own CHECK) is set from the list only where the funder's own website shows where its money comes from.
- **India CSR (`0070`).** `funders.section_135_bound` is renamed `india_csr`: true when the money counts as Section 135 CSR spend, so the NGO needs a CSR-1 registration; null is unknown. The backfill sets a foreign funder's null or false to false, a corporate funder's null to true and its false to null ("to be re-checked"), and leaves other types as they were. `funder_csr_years` (older) remains the per-year statutory obligation and spend.
- **Foreign money (`0071`).** `funders.external_ids` is a `jsonb` object whose keys a CHECK limits to `ein`, `uk_charity_no`, `oscr_no`, `rsin`, `iati_org_id` and `oecd_donor_code`, with a unique index on `external_ids->>'ein'` so one EIN is one funder (`0073` adds the same for `iati_org_id`). `funder_activity.amount` stays rupees for every reader; `amount_original` and a three-letter `currency` (never `INR`, and both set or both null) keep what the source printed. Which currencies convert, and at what rate, is code (`core/fx.py`), not a CHECK.
- **US foundations (`0072`).** `us_foundations` is a lookup of every US organisation that e-filed a Form 990-PF in the IRS index years, not funders: putting about 144 thousand rows in `funders` would bury the researched ones. Primary key `ein` (checked as `NN-NNNNNNN`, as `funders.external_ids` spells it), latest name, `latest_tax_period` (`YYYYMM`), every period filed, the latest filing's object id and the index file it came from, with a trigram index on `name`. It is public (`anon` and `authenticated` may read), and `make foreign-load` refills it whole (`TRUNCATE`, then `COPY`), so nothing else writes it. A funder joins it through `external_ids->>'ein'`. The catalog warns that it says only that an organisation files a 990-PF, never whether it funds India.
- **Funder filings (`0073`).** `funder_filings` keeps a funder's yearly totals as an official filing states them (the IRS 990-PF now; IATI, the UK Charity Commission and annual reports are allowed `regime` values): primary key `(funder_id, fiscal_year, regime)` with `fiscal_year` in `FYyyyy-yy` by the period's end date, `total_grants` for every country, `grants_to_india`, `grants_other_countries`, `assets`, a `jsonb` `figures` object for one regime's own numbers, and the same provenance columns as other fact tables; it is public. It is kept apart from `funder_activity` because Funder Match adds up `spend` lines as money a funder gives in India, and a worldwide total there would be counted as Indian money. The same migration adds money-line columns to `funder_activity`: `external_ref` (the source's own id, unique with `source_key` where set), `flow_type`, `amount_basis` (`india_only`, `india_share`, `share_unknown`, `worldwide`), `india_share` (above 0, at most 1), `recipient_country` (ISO, `XX` when the source names none; null before `0073` means India), `recipient_address`, and `duplicate_of`, a self-reference to the official line this one repeats, shown and never counted. The spend CHECK becomes "a spend line has an amount or `amount_basis = 'share_unknown'`", so a project covering several countries without India's share keeps no amount rather than the whole one. `app/ingest/funder_data/foreign.py` (`make foreign-funder-data`, `ENV=local` only) fills the filings and these columns. `funder_filings` and `us_foundations` are both in the SQL catalog, with caveats against reading a worldwide total, or a mere filing, as India money.
- **Hidden matches (`0067_funder_match_hidden`).** `funder_match_hidden` is one row per `(org_id, funder_id)`, so a rerun of Funder Match never undoes it and hiding is team-wide rather than per run. `hidden_by_name` is stored at hide time because a member cannot read a teammate's `users` row. `authenticated` has `SELECT`, `INSERT` and `DELETE` only: the org's people and staff read; admins, stewards (`app.my_match_org_ids()`) and staff insert, and insert must name the caller as `hidden_by`; the same people delete. `repositories/funder_matches.py` inserts, deletes and left-joins it; it is in `KNOWN_EXCLUDED`.
- **Free-question counter (`0061`).** `threads.questions` counts turns asked in each chat; a person outside any organisation gets `FREE_QUESTIONS` (default 10) Ask questions in all (`free_question_limit` in `backend/app/core/security.py` returns no limit for staff, org members or when the setting is 0). It carries a `>= 0` CHECK because `authenticated` may insert its own `threads` row through the Data API, and a negative count would cancel the limit. A request that only answers the Save card of a thread paused on `remember` (`_answers_interrupt`) carries no new question and is not metered.
- **RLS everywhere.** `0027` enables row-level security on every public table, and later migrations add their tables' policies; the grants and policies are covered in [Auth, roles and RLS](auth-roles-rls.md).

## Connection pools and the runtime view of the schema

`make_pool` (`backend/app/db/checkpointer.py`) builds the single `AsyncConnectionPool` shared by REST, agent tools and the checkpointer; it is opened in the FastAPI lifespan, set as `app.db.pool.pool`, and sized by `DB_POOL_MAX_SIZE` (default 10). It connects as the owner with `min_size=1`, `autocommit=True`, `prepare_threshold=0` and dict rows, and states its limits instead of hanging: a request waits at most `DB_POOL_TIMEOUT_S` (10 s) for a connection, a new connection gets `DB_CONNECT_TIMEOUT_S` (5 s), idle connections are retired after 300 s and every checkout is health-checked with `check_connection` (a thawed serverless instance may hold sockets the pooler closed). The checkpointer writes on every graph step through this same pool, so concurrency gates (`Settings.db_gate_slots`, `max(2, pool size - 3)`, used by Ask's SQL executor and the Import runner) deliberately sit under the pool size. The standalone batch jobs (`app/ingest/calls/run.py`, `app/ingest/news/run.py`, `app/matching/run.py`) call `make_pool` themselves with a small explicit `max_size` (1 to 4) and the same limits, so they never touch the server's pool. `backend/app/db/pool.py` exposes the server's pool in three ways, plus a per-turn companion variable:

- `get_pool()` / `OwnerPoolDep` return the raw owner pool. Only identity code (which decides who the caller is and writes `users` and `threads` rows no caller may write), Import, seeds and the proposal agent's `org_of`/`load` helpers take it; unit tests override `get_pool` to keep a real database.
- `CallerPool` (`PoolDep`, built by `get_caller_pool` from the role and claims `AuthMiddleware` put on the request; anon without them) wraps the pool so each connection is one transaction that first runs a single `set_config(..., true)` (`SET LOCAL`) statement for the Postgres role, `request.jwt.claims` and a per-statement `statement_timeout` (`DB_STATEMENT_TIMEOUT_MS`, default 15 s). All three end with the transaction, error included, so the connection returns to the pool as the owner. `set_caller` (role and claims only, no timeout) is what Ask's executor uses after setting its own lower timeout, so REST's value never raises it. Routers and repositories such as `proposals.py` take this, so RLS applies without each route asking.
- `agent_caller`, a `ContextVar` holding `(role, claims)` set per `/agent` request, is how Ask Sangam's SQL tools, which run outside any request, query as the caller; unset, their SQL runs as `anon`. `ask_access` (`backend/app/core/security.py`) sets it after the thread-ownership check; Import's agent keeps the owner pool because it writes the catalog.
- `caveats_given`, a second `ContextVar` (a fresh `set()` per `/agent` request, also set by `ask_access`), records which tables' data caveats the SQL tools have already spelled out this turn, so `sql_tools._caveats_for` gives them in full once and then a one-line pointer. Unset, every result gives them in full.

## Boot checks: SQL catalog and checkpointer version

The lifespan (`backend/app/core/lifespan.py`) opens the pool, runs the catalog check below, opens the optional graph, and only then calls `open_checkpointer`, which refuses to start when the LangGraph tables are not at the expected version (see the checkpoint bullet above). Both failures mean "run `make migrate`". The agents themselves are built lazily on the first request that needs one.

### SQL catalog drift check

Ask Sangam's SQL tool can only read what `backend/app/ask/tools/sql/catalog.py` lists: a hand-curated allowlist of tables and columns. Because that catalog is a security control, the backend compares it with the live database before serving anything.

```mermaid
flowchart TD
    A["lifespan opens pool"] --> B["verify_against_db reads information_schema.columns and column privileges"]
    B --> C{"catalog table or column missing, or not SELECTable by a role"}
    C -- yes --> D["log SQL catalog drift errors and raise RuntimeError, boot fails"]
    C -- no --> E["list live base tables"]
    E --> F{"tables in neither CATALOG nor KNOWN_EXCLUDED"}
    F -- yes --> G["log at INFO, table stays invisible to the SQL tool"]
    F -- no --> H["continue: graph, checkpointer, agents"]
    G --> H
```

Caption: the boot-time catalog gate in `_verify_sql_catalog` (`backend/app/core/lifespan.py`).

Semantics, which matter when you write a migration:

- **Fails boot** when the catalog lists a table that does not exist, or a column the table lacks. So a migration that drops or renames a catalogued table or column must update `catalog.py` in the same change, and an unmigrated database fails fast (this is why `make up` migrates first).
- **Also fails boot on privileges.** Chat queries run as the caller, so `verify_against_db` additionally checks `has_column_privilege`: any catalogued column that `authenticated` cannot `SELECT` is a problem, as is a table `anon` reads only in part (a whole table closed to `anon` is allowed), because that would break `SELECT *`. A migration that narrows grants, such as the column-level grant on `org_identifiers`, can therefore break boot until the catalog matches.
- **Does not fail** for extra live tables or extra live columns. New tables are logged at INFO as "not readable by the SQL tool and not declared as excluded" until someone either adds them to the catalog or to `KNOWN_EXCLUDED`. That means a migration can ship without making the agent see the table; exposing it is a deliberate, separate step.
- The catalog allowlists 40 tables, including `funder_filings`, `us_foundations` and `mca_csr_lines` (the other group tables since `0056` are staff-only or private and stay out). `KNOWN_EXCLUDED` names 35 names deliberately withheld (`ask_memory`, the four checkpoint tables, `users`, `threads`, `org_members`, `proposals`, the Import run and review tables `ingest_runs`, `ingest_run_items`, `ingest_source_proposals`, `entity_research` and `resolution_queue`, `vault_research`, `funder_matches`, `funder_match_details` and `funder_match_hidden`, the funder pool's `funder_pool`, `funder_ingest_settings` and `funder_pool_status`, the NGO pool's `ngo_pool`, `ngo_ingest_settings` and `ngo_pool_status`, the Scout change-check state `source_snapshots`, `source_checks` and `source_check_runs`, the Media pipeline state `news_link_scores` and `news_watch`, `promotions` and `catalog_writes`, `deleted_documents`, `mca_csr_loads`, `schema_migrations`, `graph_ingest_log`); two of them, `funder_pool_status` and `ngo_pool_status`, are views. `backend/tests/test_sql_catalog.py` asserts that the most sensitive of these (checkpoints, `users`, `threads`, `schema_migrations`, `graph_ingest_log`, and the news pipeline state) are not in `TABLE_NAMES` and are declared excluded, and that withheld columns such as `contacts.email` are absent even from the `*` expansion.
- The catalog also validates itself at import (`_self_check`): every table needs columns and a primary key, and foreign keys must target catalogued tables and columns.
- `backend/app/ingest/research/expectations.py` derives Import's researchable fields from the same catalog (`CONCEPTS` maps each research concept to a catalogued table, optionally restricted by a `row_filter` such as `funder_activity.kind`), so it stays in sync with the schema without a second list.

## Provenance columns

Every table that holds a scraped or extracted fact carries the same provenance block. The baseline defined `source_url`, `source_name`, `fetched_at`, `content_hash`, `extractor_version`; `0001_provenance` and later migrations add `as_of` (the period the source describes, for example `FY2025-26`), `document_id` (a foreign key to `documents` when the text is stored) and `archive_url` (a web-archive snapshot).

- `source_url` is always set, even for pages never stored; `document_id` is set only when the content is in `documents`, which turns "show me the source" into a join. `as_of` is separate from `fetched_at` because one PDF can be the source for several fiscal years of facts.
- `documents` is the join target; `document_links` (`0047`) records what each document backs (owner, programme, fiscal year, cited pages) and is written by Import's promotion. It is as private as its document via an RLS policy that reads `documents`.
- Tag and location link tables use `is_inferred`, `tagged_by`, `note` and validity dates to separate what a source states from what a person or model inferred.
- Import fills provenance itself from a finding's evidence; researchers are never asked for it (`PROVENANCE` and `TIER` in `ingest/research/expectations.py`). The evidence tier (`source_type`, `evidence`) is paired by a CHECK constraint, and `aggregator` or `prior_research` sources may only be `claimed` (`0046`).
- The SQL tools derive which catalogued tables expose citations from the presence of `source_url`/`source_name`/`fetched_at` (`PROVENANCE_COLUMNS`), so a table that follows the convention gets its sources surfaced without another edit.

### Public read SQL and private sources

Not every reader of these columns is the SQL tool. The public Registry list and profile pages share one set of SQL fragments in `backend/app/repositories/public_sql.py`, used by `registry.py`, `profile_facts.py`, `partner_groups.py` and `news_stories.py`, so the list and the profile say the same thing by construction.

- **Private sources are hidden in SQL.** Staff datasets and the Doc Vault cite a synthetic URL on the reserved domain `sangam.invalid` (`PRIVATE_SOURCE_DOMAIN` in `backend/app/ingest/research/source_guards.py`). `public_sql.is_private_url` is the SQL twin of Python's `is_private_source`: it extracts the host with a regex and tests it against that domain or a subdomain. `public_url` and `public_name` return `NULL` for such a row (a sheet's title names the sheet), and `public_text` drops a note or quote whole if it mentions the domain. Every URL a public query selects goes through these. The SQL form is deliberately a little stricter than the Python check for a scheme-less `x.sangam.invalid`.
- **Shared predicates.** `OPEN_CALL` (`status = 'open'` and no deadline or one not yet past, using `current_date`), `PUBLIC_STORY` (`visibility = 'public'` and `is_news`), `STORY_CHANNEL` (social versus press by source type) and `story_counts`, `entity_tags` and `entity_sdgs` keep the Registry's filters and counts consistent. The `Asia/Kolkata` date in the RFP feed is a separate computation in `repositories/rfps.py`.
- **Caller pool versus owner pool.** `registry_page_sql(pool, owner, filters, limit=, offset=)` (see Server-side paging below) reads the entity index, places, tags, programmes, partner counts, open calls, CSR years and story counts on the caller pool, so RLS decides which orgs and funders appear, and the shared fragments apply `is_public` (partner lines) and `visibility` (stories) themselves. Two reads go through the owner pool so the list reads the same for every viewer: which registration types an org has on file (`ON_FILE`: current, registered or provisional, public or not; read by `_add_registrations` for the page's orgs only, and by `_registered` for the Registrations filter) and `entity_research` counts (`research_counts`; the table is staff-only, and `GET /api/registry` shows only a run count and latest date for the page's rows). `research_counts` takes the page's `(kind, id, slug)` rows and runs the `public_sql.research_match` rule (a run resolved to the entity, or unresolved under its slug with a matching or `unknown` kind, and never a `wrong_entity` run) as three equality joins, so each finds its rows through the partial `resolved_org_id` and `resolved_funder_id` indexes from `0057` and the slug key rather than an `OR`; the profile page keeps the single-predicate form. The route treats a failure of the research read as a hint to drop: it logs a warning and returns the page without counts. The shared `IDENTIFIERS` query is likewise written for the owner pool: a non-public registration is listed as on file with its number and detail nulled and `number_withheld` set. The registration read waits until the caller connection has been returned, because both pools are the same pool and holding two connections at once could wait on itself.

## Server-side paging

The Registry used to send every org and funder to the browser, which filtered and counted them. It is now paged, filtered, searched and counted in Postgres, and the rest of the list screens share the same paging helper (`docs/features/2026-11-03-registry-server-paging.md` records the design; where it differs from the code, such as the deleted Python `matches()` path and `Facet.n`, the code wins).

| Piece | Role |
|---|---|
| `PageParams` (`backend/app/api/deps.py`) | `limit` 1 to 100 (default 50) and `offset` 0 or more, validated by FastAPI (422 otherwise); `build_page` turns rows and a total into a `Page[M]`. |
| `Page[T]`, `Facet`, `FacetedPage[T]` (`backend/app/schemas/common.py`) | `Page` is `items`, `total`, `limit`, `offset`; `Facet` is `value` and `count`; `FacetedPage` adds `counts` (the bucket cards) and `facets` (each dropdown's options). `RegistryPage = FacetedPage[RegistryRow]`. |
| `fetch_page` (`backend/app/repositories/paging.py`) | `(rows, total)` for one-query lists: contacts, documents, funders, meta tags and locations, orgs, partner lines, programs, rfps and scores. |
| `facets.ordered` (`backend/app/repositories/facets.py`) | Pure ordering of dropdown options: most common first, ties A to Z ignoring case; SDGs in number order. |
| `registry_page_sql` (`backend/app/repositories/registry.py`) | The Registry's own paged query (not `fetch_page`), because it also returns counts and options. |

**`fetch_page` contract.** The SQL must select `COUNT(*) OVER () AS total` and end in an outermost `ORDER BY ... id` (optionally `ASC`/`DESC`, `NULLS FIRST/LAST`) with no `LIMIT`, `;` or comment after it; a regex check raises `ValueError` before any query runs, so tied rows cannot move between pages. It appends `LIMIT %(limit)s OFFSET %(offset)s`. The total is read from the first row; an empty first page is total 0 with no second query; a page past the end triggers one `SELECT count(*) ... FROM (<sql>) listed` so the total still reports the whole list. `backend/tests/test_paging.py` pins this and, for each of the ten list functions, that its sort ends in a unique id.

**`registry_page_sql` flow.**

<!-- openwiki: mermaid parse failed and this diagram was converted to a text fence so it does not break rendering. Fix the diagram source and restore the mermaid fence. Parser error: Heuristic: a semicolon inside a label breaks rendering; rephrase the label. -->
```text
flowchart TD
    R["GET /api/registry: type, theme, population, sdg, where, reg, ftype, approach, q, limit, offset"] --> F["Filters dataclass; type cso/funder maps to org/funder, anything else is all"]
    F --> G{"kind is org and reg set?"}
    G -- yes --> H["_registered on the owner pool: org ids with every needed registration on file"]
    G -- no --> I["one SQL statement on the caller pool"]
    H --> I
    I --> J["_INDEX CTE: one lean row per org and funder; kept = WHERE filters and search; page = ORDER BY kind, lower(name), id LIMIT/OFFSET"]
    J --> K["returns total, page JSON and, on offset 0 only, facet counts"]
    K --> L["_rows: per-entity detail queries pipelined in one round trip, only for the page's orgs and funders"]
    L --> M["_add_registrations on the owner pool, orgs on the page only"]
    M --> N["route: _add_research on owner pool, drop search, validate RegistryPage"]
```

- **One lean index.** `_INDEX` rebuilds, per entity, only what filters, sort and search read, from the same fragments (`_ORG_PLACES`, `entity_tag_domains`, `entity_sdgs`, `_PROGRAMS`, ...) that `_rows` uses for the displayed row, with `%(ids)s` replaced by every row of `orgs` or `funders` (`_over_all`). A row therefore cannot show something its filters do not read. `search` is the lower-cased name, aliases, districts, states, programme names and partner names, matched with `strpos` (a match anywhere in a word); the route drops it from the response (`response_model_exclude`).
- **Filter scope.** `reg` applies only when `type=cso`; `ftype` and `approach` only when `type=funder`. The "works in" filter understands `any`, `ne` (the `NORTH_EAST` states, kept in step with `frontend/features/registry/rows.ts` by a test), `out` (some state outside them) or one state.
- **Order and totals.** CSOs first, then funders, each by `lower(name) COLLATE "C"`, then `id`. `total` counts every kept row, so a page past the end is empty with the right total.
- **Counts and options.** The bucket cards (`counts`: `all`, `org`, `funder`) and the dropdowns (`facets`: theme, population, sdg, where, ftype, approach) cover the whole Registry whatever the filters. They are computed only for `offset == 0`; later pages return `{}` for both, and the SQL is written (`WHERE %(with_facets)s`) so Postgres cuts the counting from the plan rather than computing and discarding it.
- **Detail rows.** Only the page's orgs and funders get detail queries (a kind with no entities on the page sends none), sent through `conn.pipeline()` in one round trip. A page of funders reads no registrations.
- **Frontend contract.** The server-rendered first batch and the `usePagedList` scroller consume this shape; see [Frontend](frontend.md).

`backend/tests/test_registry_sql.py` runs this against Postgres: ordering, each filter and their combination, search inside a word, limit/offset with a total past the end, whole-Registry counts and options, that registrations are read for the page's orgs only (and for the filter only for the orgs it keeps), that later pages skip facet counting (checked with `EXPLAIN`), and that the join-based tag-domain lookup equals a recursive walk of the taxonomy.

## Storage buckets

Documents' bytes live in Supabase Storage, not Postgres; `documents.storage_path` is `<bucket>/<key>` (`storage.qualify`/`split`). `backend/app/integrations/storage.py` is the only module that talks to Storage and uses the service-role key, which bypasses RLS and so stays server-side; the browser only receives short-lived signed URLs (download links last 10 minutes, `SIGNED_URL_TTL_SECONDS`). Deleting a vault file or a proposal's saved versions goes through `storage.trash`, which moves objects under `trash/` (see Soft delete above); `storage.remove` is a hard delete that is now used only to discard an upload whose bytes do not match its extension. The route-level helpers refuse any key outside the `org-vault` bucket (and, for a vault upload, outside that org's own folder) before calling either.

| Bucket | Created by | Holds | Key shape |
|---|---|---|---|
| `source-archive` | `0020` (limit raised by `0083`) | Documents Import fetched, plus rendered briefs at `entities/<slug>.md`; 100 MB limit | at fetch `<sha256(url)[:12]>/<sha256(bytes)>-<name>`, after promotion `funders/<slug>/<year>-<name>` (`orgs/<slug>/...` for an organisation) |
| `org-vault` | `0020`, type list from `0054`/`0055`, limit raised by `0083` | What an organisation uploads to its Doc Vault, private by default; 100 MB limit; only the types below | `<org_id>/<uuid4>-<name>` (the leading `org_id` is what the storage RLS policy reads); deleted files wait at `trash/<org_id>/...` |
| `staff-sources` | `0032` (100 MB from the start, restated by `0083`) | Staff-uploaded workbooks, readable only by staff; 100 MB limit | `<registry key>/<sha256(file name)[:12]>.xlsx` |

**One ceiling, three places.** `0083_storage_buckets_100mb` sets `file_size_limit` to 104857600 bytes on all three buckets and their `-local` twins. The same number is `storage.MAX_ARCHIVE_BYTES` (checked before an upload so an oversized file fails with a readable line), the cap on what `fetch_document` downloads, and the vault confirm route's `EXTRACT_LIMIT_BYTES`, so whatever research reads can be archived and every reader takes the same ceiling. Raise the bucket limit and the constant together, or one of them refuses the file. Like `0020`, `0083` is a no-op where there is no `storage` schema.

### The org-vault type list

`0020` left `allowed_mime_types` null on purpose (servers send `application/octet-stream` for good PDFs). `0054` then restricted `org-vault` (and `org-vault-local`, when it exists) to the types the Doc Vault can read, and `0055` re-issued the whole list with PowerPoint added so earlier slide decks can be imported: PDF, `.docx`, `.xlsx`, `.pptx`, CSV, Markdown, plain text, and PNG, JPEG and WebP images. Each migration restates the complete array rather than appending, so the latest one is the truth. The same list lives in code as `storage.VAULT_TYPES` (extension to type), and `backend/tests/test_storage.py` holds migration and constant together, because a type in only one is refused somewhere. The upload routes in `backend/app/api/routes/documents.py` check three times: the extension against `VAULT_TYPES` (415 otherwise) when a signed upload URL is requested, and again at confirm; and at confirm the bytes are read back and matched to a signature (`%PDF-`, `PK\x03\x04` for the Office formats, the PNG, JPEG and `RIFF…WEBP` headers, or no NUL bytes for text), and a mismatch removes the object and answers 415. The browser is handed the type the backend names, so the type list does not depend on its own guess. Text is extracted at confirm for PDF, Word, Excel and PowerPoint (slides become `## Slide n` sections); an unreadable file keeps its row with no `content_md`.

Behaviour to rely on:

- **Buckets are one Supabase project; a suffix keeps a local backend apart.** `STORAGE_BUCKET_SUFFIX` (for example `-local`) is appended to every bucket name on the wire (`org-vault-local`, `source-archive-local`, `staff-sources-local`), while `documents.storage_path` rows keep the plain name. `Settings.bucket_suffix` ignores the suffix when `DATABASE_URL` is the Storage project's own database (staging and deployed rows name the plain buckets). With Storage on, no suffix and a database outside the Storage project, boot logs a warning (`_warn_on_shared_storage`) that files will land in the deployed buckets while the rows stay local. Local databases and cloud buckets can still disagree about which objects a row refers to.
- **Two keys for the archive.** At fetch time no funder id exists, so the key is derived from the URL and content hash (a republished PDF adds a version rather than overwriting what a finding was read from). At promotion the object is moved to a readable per-entity key (`move`/`catalog_key`); an object still under a hash folder was downloaded but never cited. `app/ingest/reshelve.py` re-runs the rename if the scheme changes. A rename also has to reach `source_snapshots.archive_key` (see Source snapshots above), or the change check could not load the old text.
- **Storage is optional and non-fatal.** With `SUPABASE_URL` or `SUPABASE_SERVICE_KEY` unset every call is a no-op that logs once; helpers return `None`/`False`/empty on any HTTP failure instead of raising, so an outage never aborts research or promotion and callers store a null `storage_path`. The exception is `read`, which raises on Storage errors and returns `None` only for a missing object.
- Uploads are checked against the bucket ceiling before the bytes go out; a duplicate key counts as success (Supabase reports it as HTTP 400 with a 409 body); `split` rejects empty, `.` or `..` path segments and unknown buckets so a stored path cannot be turned into a cross-bucket URL.
- Vault uploads go browser to Storage via `signed_upload_url` (valid two hours), keeping large files off the backend; `content_hash` is computed server-side afterwards from the bytes read back, and `stat` confirms an object landed before a `documents` row claims it.

## Neo4j graph: optional and rebuildable

Postgres is authoritative; Neo4j (via Graphiti, `backend/app/integrations/graphiti.py`) is a derived index. The graph is enabled only when both `NEO4J_URI` and `OPENAI_API_KEY` are set (`graph_status`); otherwise `open_graph` logs the reason and returns `None`, and `graphiti_core` is imported lazily so the app boots without it. The lifespan opens the graph after the catalog check and closes it on shutdown.

`make graph-seed` (`python -m seed.graph_seed`) rebuilds it: it reads funder profiles, two named orgs' registrations, `funder_activity` partner lines and the `score_adjustments` vetting log from Postgres, turns each into a deterministically named Graphiti episode, and ingests them with `add_episode`. Because episode names are deterministic and every episode comes from rows, the graph can always be dropped and recreated from the database. The invariant is that **nothing may live only in the graph**. `graph_ingest_log` is an infrastructure table kept out of the SQL catalog, and `make db-reset` also wipes Neo4j's volume.

## Copying data between databases

`python -m app.db.replicate` (sibling of `migrate.py`) copies contents, not shape: target is `DATABASE_URL`, source is `REPLICATE_SOURCE_URL`. It refuses to run if the two column sets differ ("run the migrations first"), orders tables parents-before-children from foreign keys, and, with `--yes` (otherwise it is a dry run), deletes the target's rows for those tables and binary-`COPY`s the source's rows in a single transaction, then resyncs identity sequences and compares counts. It excludes `schema_migrations` and the checkpoint tables. The source is authoritative and ids are preserved so no foreign key needs remapping.

## Tests that matter

- `backend/tests/test_migration_integrity.py` (marked `integration`, skips when the compose Postgres on port 5433 is unreachable, `TEST_DATABASE_URL` overrides the DSN) runs against a migrated database and checks data, not file layout. Its original guard is that restored research data survived: at least 96 `documents`, 29 `graph_ingest_log` rows, stable seed-order ids for the first orgs and funders, an advanced `documents` identity sequence, and seeded v2 content. Since `0064` it also checks that every typed funder maps to one of the nine types and rolls up (`csr_company` to `corporate`, `private_foundation` to `philanthropy`, Tata Trusts keeping `family_trust_network` in `profile.source_funder_type`), that no funder has a null `money_origin`, and that the CHECKs reject an unknown type or origin. And it replays `0070` inside a transaction it rolls back, on rows written the way Import wrote them before the rename, proving the backfill values and that undo's rule (the live funder row equals the last row its save logged) still holds. It replays `0085` the same way (inside a rolled-back transaction, on rows set to the old names) and shows the renames come out as expected and that a second run changes nothing. It does not check migration numbering, so the duplicate `0044` and `0067` files pass.
- `backend/tests/test_sql_catalog.py` guards what the catalog must not expose.
- `backend/tests/test_paging.py` (no database) pins `fetch_page`; `backend/tests/test_registry_sql.py` (Postgres) pins the Registry's paged SQL. See Server-side paging.
- `backend/tests/test_cov_db_migrate.py` pins the runner's behaviour with a fake connection (ordered apply, drift reported but not fatal, `--status` writes nothing, a failing file stops the run and skips the checkpointer step). `backend/tests/test_pool_limits.py` pins the pool's timeouts and health check, REST's single role-claims-timeout statement, that `set_caller` does not raise Ask's lower timeout, and that boot refuses a checkpointer schema `make migrate` has not set while issuing no DDL itself.
- `backend/tests/test_storage.py` pins the storage helpers (trash moves and rollback, the bucket suffix, `split`/`owned_split`) and that `storage.VAULT_TYPES` equals the types in `0055`; `backend/tests/test_deleted_documents.py` (integration) proves every `documents` delete is logged with the whole row and a refused vault delete logs nothing.
- `backend/tests/test_rls.py` and `test_caller_pool.py` exercise policies and the caller pool against a real database; see [Auth, roles and RLS](auth-roles-rls.md).
