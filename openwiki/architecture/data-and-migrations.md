---
type: architecture concept
title: Data and Migrations
description: How Sangam's Postgres schema is organised by table group (including RFP Watch's rfps tables, server-side proposals, document links, the deleted_documents log, change-check snapshots and checks, the nine funder types, the funder pool queue and the Funder Match hidden list), why a baseline plus forward-only migrations (latest 0068, with two files numbered 0044 and two numbered 0067 and no 0066) define it, how `make migrate` also brings LangGraph's checkpoint tables to the expected version, how the SQL catalog drift check and the checkpointer version check gate backend boot, how shared public SQL fragments hide private sources, how the Registry and other lists page on the server (`fetch_page`, `FacetedPage`, `registry_page_sql`), where documents live in storage buckets (including the org-vault type list and soft-delete trash), and how provenance columns keep the optional Neo4j graph rebuildable.
tags: [database, postgres, migrations, provenance, storage, neo4j, schema, source-snapshots, funder-pool, funder-types]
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
  - id: openwiki-source-005aaff315c996a45f8735d6
    resource: repo://backend/app/ingest/calls/run.py
  - id: openwiki-source-4bd6f1fe5b9237b8b61a4024
    resource: repo://backend/app/ingest/catalog/promote_documents.py
  - id: openwiki-source-7d480e75db10aae51a0f227b
    resource: repo://backend/app/ingest/middleware.py
  - id: openwiki-source-9a78159bc32f1e4e6ca68b3f
    resource: repo://backend/app/ingest/news/run.py
  - id: openwiki-source-fb3fa8fb8ac4a60ccbeed7a5
    resource: repo://backend/app/ingest/pool/job.py
  - id: openwiki-source-f92b3b8ad1b1f794f16c7183
    resource: repo://backend/app/ingest/pool/queue.py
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
  - id: openwiki-source-697868bd3a418ce8115944eb
    resource: repo://backend/app/repositories/documents.py
  - id: openwiki-source-a7e905ea6574e0a7f28478ab
    resource: repo://backend/app/repositories/facets.py
  - id: openwiki-source-92830c579a4b35108978ae40
    resource: repo://backend/app/repositories/funder_matches.py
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
  - id: openwiki-source-72e1eb609e10b8cb867999de
    resource: repo://backend/app/repositories/threads.py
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
  - id: openwiki-source-3fcfa5ed1e1de827faefb3d9
    resource: repo://db/migrations/0067_funder_match_hidden.sql
  - id: openwiki-source-c461fc4a94e90bccec10fe02
    resource: repo://db/migrations/0067_funder_pool_max_parallel.sql
  - id: openwiki-source-4e0831b8f1a85a416b108341
    resource: repo://db/migrations/0068_funder_pool_requeue_answered.sql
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
  - id: openwiki-source-c81c1173da8a972eb4985591
    resource: repo://scripts/sql/checkpoint_sizes.sql
  - id: openwiki-source-60b751726aee2d4aae078a12
    resource: repo://seed/graph_seed.py
generated: { by: "openwiki/0.7.2", at: "2026-11-30T16:33:31.550Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-11-30T16:33:31.550Z
---

# Data and Migrations

Postgres is Sangam's system of record. Everything researched, imported, scored or saved ends up as rows there, and every other store is either derived from it (the Neo4j graph) or holds bytes that rows point at (Supabase Storage). This page covers the shape of the schema, how it changes, what stops the backend from booting against a mismatched schema, and how provenance ties facts back to sources.

Related pages: [Auth, roles and RLS](auth-roles-rls.md) (the policies and grants those migrations create), [Change Check and Source Snapshots](change-check.md) (the owner of `source_snapshots`, `source_checks` and `source_check_runs`), [Funder pool](funder-pool.md) (the owner of `funder_pool` and `funder_ingest_settings`), [Media and signals](media-and-signals.md) (the `news_*` tables), [RFP Watch](rfp-watch.md) (the feature that owns the `rfps` table group), [Proposal Copilot](proposal-copilot.md) (the feature that owns `proposals.work`), [Ask Sangam](ask-sangam.md) (the SQL tool whose catalog is checked at boot), [Sangam Import / Scout](sangam-import-scout.md) (the main writer of catalog rows and documents), and the how-to [Writing a migration](../workflows/writing-a-migration.md).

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

### Duplicate and missing numbers: two `0044`, two `0067`, no `0066`

The directory holds 69 `.sql` files (the latest is `0068_funder_pool_requeue_answered.sql`). The numbering has three quirks: **two files are numbered `0044`**, **two are numbered `0067`**, and **there is no `0066`** (the funder-types plan reserved it for a migration that proved unnecessary, because the FCRA rule reads `money_origin` from `0064` and `org_identifiers` rows that already exist). Since the runner orders and keys on the full file name, none of this breaks anything; just do not renumber. The `0044` pair: `0044_news.sql` (the Media & Signals tables) and `0044_one_read_policy_and_fk_indexes.sql` (folds duplicate `users`/`org_members` read policies and adds three FK indexes). Both landed in parallel branches; staging had already applied `0044_news`, and because the runner keys on the full file name (not the number), both were kept rather than renumbered. Order between them is alphabetical (`0044_news` before `0044_one_read…`). Do not "fix" this by renaming either file, as that would make the runner treat the renamed file as new and re-run it. `0045_drop_news_mentions.sql`, `0046_import_columns.sql`, `0047_document_links.sql`, `0048_proposal_work.sql`, `0049_rfp_match_saved.sql`, `0050_proposal_stage_shift.sql` (a data migration: proposals at step 3 or later move up one in `work` and `summary`, because "Make a case" became the new step 3), `0051_documents_delete.sql` and `0052_proposals_delete.sql` (both add DELETE policies, described below) follow, then `0053_deleted_documents.sql` (the delete log), `0054_org_vault_mime_types.sql` and `0055_org_vault_pptx.sql` (the `org-vault` bucket's type list, see Storage buckets) and `0056_documents_path_in_org.sql` (a tighter `documents_insert`).

The twelve migrations after that, `0057` to `0068`, each land in a table group below: `0057_entity_research_resolved_indexes` (two partial indexes the Registry's research counts use), `0058_source_snapshots`, `0059_source_checks`, `0060_research_supersedes`, `0061_thread_questions` (Access), `0062_source_check_runs`, `0063_source_checks_gap` (the change check, under Import), `0064_funder_types` (Funders), `0065_funder_pool`, the two `0067` files and `0068_funder_pool_requeue_answered`. The two `0067` files arrived from parallel branches and are unrelated: `0067_funder_match_hidden.sql` (the `funder_match_hidden` table for Funder Match) and `0067_funder_pool_max_parallel.sql` (a default and a data change for the funder pool). They sort alphabetically `funder_match_hidden` first, and as with `0044`, renaming either would make the runner treat it as new and re-run it.

### Conventions worth knowing

- One logical change per file; additive by default. A destructive change (`DROP`, type narrowing, new `NOT NULL`) should carry a comment explaining why the data makes it safe. Migrations that did drop tables copied rows first: `0031` consolidated nine funder tables into five (into `funders`, `funder_activity`, `documents`), `0033` folded `credential_events` into `org_identifiers.status`, and `0034` retired `grants` into `funder_activity` partner lines.
- A migration that changes the meaning of a column Import saves into must also rewrite that table's rows in `catalog_writes`, or Import's undo would restore old-shaped rows. `0064` does this for `funders` with throwaway `pg_temp` functions (so no helper stays in the schema) applied to both the live rows and every logged `old_row`/`new_row`.
- New staff-only tables follow one shape (`0058`, `0059`, `0062`, `0065`): `GRANT SELECT … TO authenticated`, `ENABLE ROW LEVEL SECURITY`, and a read policy on `(SELECT app.is_staff())`; the worker or check writes as the owner. A table with this shape that Ask must not read also goes in `KNOWN_EXCLUDED`.
- `org_identifiers` is granted **by column** (`0033`), so a new column there needs an explicit `GRANT SELECT (col) … TO anon, authenticated` to be readable.
- Storage-related migrations are guarded: `0020`, `0032`, `0054` and `0055` skip their bucket work when there is no `storage` schema (the local Postgres container is not Supabase), recording themselves as applied so the ledgers still match.
- A migration that adds a table also needs it listed in `docs/CHANGELOG.md` and `docs/ARCHITECTURE.md` §7 in the same PR.
- `make db-clean` (`db/scripts/truncate_all.sql`) truncates every public table with `RESTART IDENTITY CASCADE` but keeps `schema_migrations` (dropping it would make `make migrate` replay everything), then re-inserts the local dev user and marks it staff, because every local request resolves to it; `app.db.replicate` copies one database's rows into another with an **identical** schema (see below).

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
    documents ||--o{ chunks : "text and embeddings"
    documents ||--o{ document_links : "backs"
    orgs ||--o{ proposals : "writes"
    funders ||--o{ proposals : "applied to"
    orgs ||--o{ org_members : "who may see"
    users ||--o{ org_members : "role"
    users ||--o{ threads : "owns"
    tags ||--o{ tag_links : "taxonomy"
    locations ||--o{ funder_activity : "state and district"
```

Caption: a simplified slice of the entity relationships; every fact table also carries source columns that point back at `documents`.

| Group | Tables (as of the latest migration) |
|---|---|
| CSOs | `orgs`, `org_identifiers` (carries a status, validity dates and an evidence tier), `org_locations`, `org_tags`, `org_financials`, `metrics`, `programs`, `program_tags`, `contacts` |
| Funders | `funders` (with `funder_type`, `funder_group` and `money_origin` from `0064`, see below), `funder_activity` (one row per filing line, `kind` = spend / footprint / partner / programme; a grant is a partner line), `funder_csr_years`, `funder_locations`, `funder_tags` |
| Funder pool | `funder_pool` (the queue of candidate funders to research), `funder_ingest_settings` (per-category worker switches) and the view `funder_pool_status` (all from `0065`; `0067_funder_pool_max_parallel` and `0068` adjust them) |
| Taxonomy and geography | `tags` (every vocabulary by `kind`), `tag_links`, `locations` (LGD codes), `location_designations` |
| Documents | `documents` (`doc_type` is free text, with reserved and proposal-related values described below), `chunks` (pgvector embeddings plus a generated `tsvector`), `document_links`, `extraction_log`, `deleted_documents` (`0053`, the log of every deleted `documents` row; staff read it, see below) |
| Import | `entity_research` (with `snapshot_ids` from `0058` and `supersedes` from `0060`), `vault_research`, `ingest_runs`, `ingest_run_items`, `resolution_queue`, `ingest_source_proposals`, `promotions`, `catalog_writes` |
| Change check | `source_snapshots` (`0058`), `source_checks` (`0059`, widened by `0062` and `0063`), `source_check_runs` (`0062`); all staff-only |
| Scores | `rubrics`, `rubric_criteria`, `fit_scores`, `fit_score_items`, `score_adjustments`, `reference_figures` |
| RFPs | `rfps` (a funder's call, with `status` open / closed / removed, `deadline`, amount range and provenance), `rfp_tags` and `rfp_locations` (link tables), and `rfp_matches` (one row per org and call; `status` is `flagged`, `saved`, `reviewed` or `dismissed`, widened to include `saved` by `0049`) |
| Match | `funder_matches`, `funder_match_details` (saved runs, private to an org), `funder_match_hidden` (`0067_funder_match_hidden`, the funders an org's team has hidden from its list) |
| Proposals | `proposals` (an org's proposal to one funder; `work` and `summary` jsonb added in `0048`); a funder's form is a `documents` row of type `proposal_template`, since `0031` dropped `proposal_templates` and `template_items` and re-pointed `proposals.template_id` at `documents` |
| News | `news_stories`, `news_links`, `news_link_scores`, `news_story_entities`, `news_story_locations`, `news_story_tags`, `news_watch` (from `0044_news`; `news_mentions` was dropped in `0045`) |
| Access | `users`, `org_members`, `threads` (with the `questions` counter from `0061`) |
| Infrastructure | `schema_migrations`, `graph_ingest_log`, and LangGraph's `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations` |

A few notes on specific groups:

- **RFPs and `rfp_matches` (`0049`).** The `rfps` tables belong to [RFP Watch](rfp-watch.md). `rfps` rows are written by `make calls-pull` and Import, never by a caller, and are unique on `(funder_id, title, deadline)` (`0019`). `rfp_matches` is org-private: `0027` gives it a read policy for the org's people and staff and an update policy for `app.my_writable_org_ids()` (members and admins, never stewards) or staff, and `0025` grants `authenticated` only `UPDATE`, no insert and no delete. `0049_rfp_match_saved.sql` is a one-statement migration: it drops `rfp_matches_status_check` and re-adds it with `saved` in the allowed set (the baseline allowed only `flagged`, `reviewed` and `dismissed`). It is the whole schema change behind the Save button, and needs no new policy or grant because the existing update policy already covers the column. Rows must exist before anyone acts, since callers can only update: `repositories/rfps.py` `flag_matches` inserts one row per org with members and per open, unexpired call sharing a domain, with `matched_by = 'rules:domain'` and `week_of`, using `ON CONFLICT DO NOTHING` so a re-run never overwrites an org's choice. `update_match` (behind `PATCH /api/rfps/{id}/matches/{org_id}`) then sets `status` and stamps `matched_by` with the user's id. The `RfpMatchUpdate` schema's `Literal["flagged", "saved", "reviewed", "dismissed"]` mirrors the CHECK constraint, so a new status needs both a migration and a schema edit (and the SQL catalog's `status` `values` for `rfp_matches`). The feed query shows an org its `saved` calls whatever became of the call, and its non-dismissed calls only while the call is open and not past its deadline (computed in `Asia/Kolkata`). Both `rfps` and `rfp_matches` are in the SQL catalog.
- **Import bookkeeping.** `promotions` and `catalog_writes` (`0041`) are the undo log for saving Import research into the catalog. A trigger `app.log_catalog_write()` records old and new row JSON for a fixed list of catalog tables, but only while a save has set `sangam.promotion_id`; nothing else is logged. A newly added table that Import saves into must be given the same trigger, as `0047` does for `document_links`. See [Sangam Import / Scout](sangam-import-scout.md).
- **`resolution_queue`.** Names that identifiers, exact match and trigram similarity could not resolve wait here for a reviewer; a new name is never auto-merged into a registry org without an identifier or exact match.
- **Change-check tables (`0058`, `0059`, `0062`, `0063`).** `source_snapshots` holds one row per distinct version of a page or report Scout read, `UNIQUE (url, text_hash)` with `kind` (`page` or `document`), an `archive_key` naming the Storage copy (null when Storage was off or the upload failed) and `first_seen_at`/`last_seen_at`; re-reading an unchanged source bumps `last_seen_at` instead of adding a row. `text_hash` hashes normalised text and is deliberately named apart from `documents.content_hash`, which hashes bytes. `entity_research.snapshot_ids bigint[]` lists the versions a research run read. `source_check_runs` has one row per check (`depth` free or full, `decision`, `requested_by`, timings, `error`, and `refresh_row_id`/`refresh_summary` for the partial update it saved), and `source_checks` one row per source per run, sharing `run_id`, with `baseline_snapshot_id`/`new_snapshot_id` (both `ON DELETE SET NULL`), the intact/broken/unanchored fact counts, the judge's `jsonb`, `removed_text`/`added_text` and per-fact `evidence`. Its `status` CHECK was widened twice: `0062` added `differs` (a free check stops before the judge) and `0063` added `gap`. `0060` adds `entity_research.supersedes jsonb DEFAULT '[]'`, the facts a refresh removed, so merging older rows into the brief does not bring them back. All three tables are staff-read-only and written as the owner, and all three are in `KNOWN_EXCLUDED`. The pipeline that fills them is described in [Change Check and Source Snapshots](change-check.md). `0057` adds partial indexes on `entity_research.resolved_org_id` and `resolved_funder_id` because the Registry now counts research runs through them (see Server-side paging).
- **Funder types (`0064`).** `funders.funder_type` is checked against nine values (`csr_company`, `csr_foundation`, `private_foundation`, `hni`, `intermediary`, `international_agency`, `bilateral_multilateral`, `government`, `other`) by `funders_funder_type_known`. The migration maps old values mechanically (`corporate_csr` becomes `csr_company`, `corporate_foundation` becomes `csr_foundation`, family trusts become `private_foundation`, anything else `other`) and keeps a label it does not carry over in `profile.source_funder_type`, so no row fails the new CHECK. `funder_group` is a stored generated column rolling the nine up into `corporate`, `hni`, `philanthropy`, `govt` and `other` (NULL while the type is not researched), so it cannot be written; Import's `expectations.py` lists it as a computed identity field. `money_origin` (`domestic`, `foreign`, `mixed`, `unknown`, default `unknown`, CHECK `funders_money_origin_known`) records whether the money counts as foreign for FCRA; it is set only where the funder's own website shows the source, and `unknown` is not `domestic`. A reviewed-by-slug list retypes 19 funders and sets `profile.funder_type_reviewed` so a re-import does not replace the reviewed type. `backend/tests/test_migration_integrity.py` checks the nine types, the roll-up and that an unknown type or origin raises `CheckViolation`. Both new columns are in the SQL catalog.
- **Funder pool (`0065`, `0067_funder_pool_max_parallel`, `0068`).** `funder_pool` is a queue, not a second `funders` table: once a candidate is researched, `funders` is the truth. Each row has a unique `pool_funder_id`, a nullable `funder_id` (set null if the funder is deleted), `category`, `cin`, rank and score columns, a `signals` jsonb and an `ingest_status` of `pending`, `running`, `done`, `failed`, `skipped` or `needs_review`, with `attempts`, `locked_at`/`locked_by`, `last_error` and `last_run_id` (a reference to `ingest_runs`). `funder_ingest_settings` has one row per category (`indian_csr`, `western_funders`, `hni_family`, `government_india`, `bilateral_multilateral`), each inserted **disabled** (`enabled` false) with `max_parallel` (0 to 20), `min_csr_spend_cr`, `daily_cap`, `max_attempts` (default 3) and `lock_timeout_min` (default 60); the worker reads it every minute. `funder_pool_status` is a `security_invoker` view over a full join of `funder_pool` and `funders`, reporting `in_sangam` for funders not pooled, so RLS applies to the viewer. All three are staff-read and written by the worker and loader as the owner. `0067_funder_pool_max_parallel` raises the `max_parallel` default from 2 to 5 and moves only seeded rows still at 2 (`updated_by = 'migration'`), keeping any value a person set. `0068` is a data repair: pool rows in `needs_review` for "a close name in Sangam" whose `resolution_queue` entry (`source = 'funder_pool'`) was already accepted or rejected go back to `pending`, with that claim's attempt given back, so the worker skips an accepted name and researches a rejected one as its own funder. The queue mechanics (advisory-locked claim, stale lock recovery, daily cap) live in `backend/app/ingest/pool/queue.py`; see [Funder pool](funder-pool.md).
- **`funder_match_hidden` (`0067_funder_match_hidden`).** One row per org and funder (composite primary key, so a rerun never undoes a hide); `hidden_by` references `users` and `hidden_by_name` is stored at hide time because a member cannot read a teammate's `users` row. `authenticated` has `SELECT, INSERT, DELETE` only: the read policy lets the org's people and staff see rows, while insert and delete need `app.my_match_org_ids()` (admins and stewards) or staff, and insert also requires `hidden_by = app.user_id()`. `repositories/funder_matches.py` `hide` inserts with `ON CONFLICT DO NOTHING`, `restore` deletes, and the match list left-joins the table to flag `hidden`. It is in `KNOWN_EXCLUDED`; the page reads it through `/api/funder-matches`.
- **`threads.questions` (`0061`).** `threads` gained `questions integer NOT NULL DEFAULT 0` with a `threads_questions_not_negative` CHECK. It counts the metered Ask turns of a chat: a person outside any organisation gets `FREE_QUESTIONS` in all. The CHECK matters because `authenticated` may insert its own `threads` row through the Data API, and a negative count would cancel the limit. `claim_thread` (`repositories/threads.py`) adds one per metered turn on an upsert, sums `questions` over all of the user's threads (the thread id is the browser's to choose, so per-chat counts would be gameable) and locks the `users` row `FOR UPDATE` first so two tabs cannot both take the last question; `threads` stays excluded from the SQL catalog.
- **Checkpoint tables** are not in any SQL migration; `make migrate` creates them through LangGraph's own `setup()` (see the runner above). Boot does **no DDL**: `open_checkpointer` (`backend/app/db/checkpointer.py`) reads `checkpoint_migrations` and raises `RuntimeError` ("no checkpoint tables" or "checkpoint schema vN, this langgraph expects vM: run make migrate") if the database is not at `CHECKPOINT_VERSION`, because concurrent cold starts running DDL would race. They hold every user's serialized conversation history and are deliberately kept away from the SQL tool and from `app.db.replicate`. Their size is watched two ways: `make checkpoint-sizes` runs `scripts/sql/checkpoint_sizes.sql` (read-only; bytes by table, thread, namespace and channel, optionally `THREAD=<id>`), and `thread_bytes` in `checkpointer.py` sums a thread's `checkpoint_blobs` and `checkpoint_writes` bytes in every namespace the same way, which the `CheckpointSize` middleware (`backend/app/ingest/middleware.py`) scores as `checkpoint_mb` when a turn finishes (a busy pool never holds a turn up for it). `make prune-checkpoints` deletes old subagent namespaces of idle threads, as a dry run unless `APPLY=1`.
- **`proposals` is a live, server-side table.** (`docs/ARCHITECTURE.md` still says it "exists but nothing uses it"; that is out of date, since `backend/app/repositories/proposals.py` reads and writes it.) `0009_proposals` created it (with `status`, `requested_amount`, `thread_id`, document pointers and so on), and `0048_proposal_work` made it the store for the [Proposal Copilot](proposal-copilot.md): `work jsonb NOT NULL DEFAULT '{}'` holds everything the proposal screen and its agent edit, and `summary jsonb` is what the list shows, recomputed from `work` on every save. `backend/app/repositories/proposals.py` runs as the caller (RLS decides access): `list_proposals` never reads `work`, and every change to `work` goes through `save`, which takes `SELECT … FOR UPDATE` on the row, applies a change function (`app.proposals.work`) and writes `work`, `summary`, title and `updated_at` back in one transaction. The agent side (`org_of`, `load`) uses the owner pool, since chat access and `require_edit` decide who gets there. Each person's chat is a per-user thread `proposal-<id>-<user_id>`. `proposals` is still in the SQL catalog's `KNOWN_EXCLUDED`, because it holds every org's private drafts. Older `0009` columns such as `status`, `template_id` (now a foreign key to `documents`) and `awarded_activity_id` (replacing `grant_id`, `0034`) remain in the schema. `save` first queues on a per-proposal in-process `asyncio.Lock`, so many waiting writers do not each hold a pooled connection while blocked on `FOR UPDATE`. `repositories.proposals.delete` (behind `DELETE /api/proposals/{id}`) removes the proposal row, then each saved version's `proposal_draft` document found under that proposal's own vault folder (`<org_id>/proposals/<id>/`) and then moves the files to the bucket's `trash/` prefix (`storage.trash`), in one transaction. A draft another row still references is kept (foreign-key violation), and if Storage fails to move the files the transaction rolls back and the route answers 502.
- **Who may write proposals.** `0048` rewrites the `proposals_insert` and `proposals_update` policies to `app.my_match_org_ids()` (the org's admins and stewards, the same set that may save a Funder Match run) or staff; ordinary members still read through the unchanged `proposals_read` and no longer write. The same migration widens `documents_insert` to `app.my_org_ids()` or staff, so a Doc Vault upload is open to every role in the org, and re-runs `0027`'s guard that fails the migration if any readable public table has no read policy. In code, `org_id_for_member(..., write=False)` in `backend/app/repositories/documents.py` is what the vault upload routes pass so stewards are admitted. `0056_documents_path_in_org.sql` then tightens `documents_insert` with `ALTER POLICY`: besides the org-or-staff test, a row's `storage_path` must be null or start with `org-vault/<org_id>/`, so a signed-in caller cannot record a file from another org's vault folder. Library, staff-dataset and seed rows are written on the owner pool, which RLS does not reach; `authenticated` has no `UPDATE` on `documents`, so there is no update policy to tighten. The upload route enforces the same rule in code, and `storage.owned_split` applies it again when a file link is minted. See [Auth, roles and RLS](auth-roles-rls.md).
- **Who may delete (`0051`, `0052`).** `0052` grants `DELETE` on `proposals` to `authenticated` with a `proposals_delete` policy for `app.my_match_org_ids()` or staff (the same people who edit), plus a `documents_delete_draft` policy that lets those people delete a private, org-owned `proposal_draft` row. `0051` grants `DELETE` on `documents` with `documents_delete`, staff only and only for a private, org-owned `vault_upload`; it backs `DELETE /api/documents/{id}`. `repositories/documents.delete_vault_upload` deletes the row first (so every foreign key is checked before the file goes), refuses with `DocumentInUse` if `chunks`, `extraction_log`, `document_links` or a proposal's `draft_document_id` still point at it, and rolls the row back if Storage cannot move the file to the trash (`FileNotRemoved`); if the file is gone but the row cannot be committed it raises `RowNotRemoved` and a repeat delete finishes the job.
- **Soft delete (`0053`).** `deleted_documents` keeps every deleted `documents` row so a mistake can be undone without a hand-made backup: `document_id`, `org_id`, the whole old row as `old_row` jsonb, `deleted_by` (`app.user_id()`) and `deleted_at`, plus nullable `restored_by`/`restored_at` for a restore. An `AFTER DELETE ... FOR EACH ROW` trigger `log_document_delete` on `documents` writes it through `app.log_document_delete()`, which is `SECURITY DEFINER` (the delete runs as the caller, who has no grant on the log) and revoked from `PUBLIC`. Being a trigger, it covers every delete path, and it rolls back with a refused delete, so a refused delete logs nothing. The table has RLS on and one staff-only `SELECT` policy, with no grant to `authenticated`; it is read through the owner pool, and the SQL catalog lists it in `KNOWN_EXCLUDED` because it holds private uploads. The files follow the rows: the vault and proposal deletes call `storage.trash`, which moves the object to `trash/<key>` inside the same bucket, outside every org's folder so nothing serves it. This page found no restore code in the backend; the restore columns are there for a staff-run restore. `backend/tests/test_deleted_documents.py` checks the log.
- **Proposal-related document types.** `documents.doc_type` is free text, not a CHECK enum. `proposal_template` (a funder's application form, one of `RESERVED_DOC_TYPES` in `backend/app/ingest/research/expectations.py` that Import research may not write; `funder_form` picks the newest by `fetched_at`) and `proposal_draft` are the two proposal types. `insert_draft` stores a saved proposal version's Word file as a private (`is_public = false`) `proposal_draft` document in the org's Doc Vault, with `is_ai_generated = true`, `source_name = 'Sangam Pitch'` and status `received`. The other reserved values are `funder_eligibility` and `source_dataset`.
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
- **Does not fail** for extra live tables or extra live columns. (A view such as `funder_pool_status` is excluded by name; the undeclared-table check, `undeclared_tables`, compares against the live base-table list.) New tables are logged at INFO as "not readable by the SQL tool and not declared as excluded" until someone either adds them to the catalog or to `KNOWN_EXCLUDED`. That means a migration can ship without making the agent see the table; exposing it is a deliberate, separate step.
- The catalog allowlists 37 tables. `KNOWN_EXCLUDED` names the 30 tables and views deliberately withheld (the four checkpoint tables, `users`, `threads`, `org_members`, `proposals`, the Import run and review tables `ingest_runs`, `ingest_run_items`, `ingest_source_proposals`, `entity_research` and `resolution_queue`, `vault_research`, the change-check tables `source_snapshots`, `source_checks` and `source_check_runs`, the funder pool's `funder_pool`, `funder_ingest_settings` and the `funder_pool_status` view, `funder_matches`, `funder_match_details` and `funder_match_hidden`, the Media pipeline state `news_link_scores` and `news_watch`, `promotions` and `catalog_writes`, `deleted_documents`, `schema_migrations`, `graph_ingest_log`). The entries added since `0056` follow the staff-only shape: Ask has no use for them, and the SQL tool queries as the caller, who could not read most of them anyway. `backend/tests/test_sql_catalog.py` asserts that the most sensitive of these are not in `TABLE_NAMES` and are declared excluded, and that withheld columns such as `contacts.email` are absent even from the `*` expansion.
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
- **Caller pool versus owner pool.** `registry_page_sql(pool, owner, filters, limit=, offset=)` (see Server-side paging below) reads the entity index, places, tags, programmes, partner counts, open calls, CSR years and story counts on the caller pool, so RLS decides which orgs and funders appear, and the shared fragments apply `is_public` (partner lines) and `visibility` (stories) themselves. Two reads go through the owner pool so the list reads the same for every viewer: which registration types an org has on file (`ON_FILE`: current, registered or provisional, public or not; read by `_add_registrations` for the page's orgs only, and by `_registered` for the Registrations filter) and `entity_research` counts (`research_counts`; the table is staff-only, and `GET /api/registry` shows only a run count and latest date for the page's rows). The route treats a failure of the research read as a hint to drop: it logs a warning and returns the page without counts. The shared `IDENTIFIERS` query is likewise written for the owner pool: a non-public registration is listed as on file with its number and detail nulled and `number_withheld` set. The registration read waits until the caller connection has been returned, because both pools are the same pool and holding two connections at once could wait on itself.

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
| `source-archive` | `0020` | Documents Import fetched, plus rendered briefs at `entities/<slug>.md`; 50 MB limit | at fetch `<sha256(url)[:12]>/<sha256(bytes)>-<name>`, after promotion `<funders or orgs>/<slug>/<year>-<name>` (`catalog_key`'s `prefix`; a same-funder, same-year, same-filename collision with different bytes gets the first 8 hash characters as a suffix) |
| `org-vault` | `0020`, type list from `0054`/`0055` | What an organisation uploads to its Doc Vault, private by default; 50 MB limit; only the types below | `<org_id>/<uuid4>-<name>` (the leading `org_id` is what the storage RLS policy reads); deleted files wait at `trash/<org_id>/...` |
| `staff-sources` | `0032` | Staff-uploaded workbooks, readable only by staff; 100 MB limit | `<registry key>/<sha256(file name)[:12]>.xlsx` |

### The org-vault type list

`0020` left `allowed_mime_types` null on purpose (servers send `application/octet-stream` for good PDFs). `0054` then restricted `org-vault` (and `org-vault-local`, when it exists) to the types the Doc Vault can read, and `0055` re-issued the whole list with PowerPoint added so earlier slide decks can be imported: PDF, `.docx`, `.xlsx`, `.pptx`, CSV, Markdown, plain text, and PNG, JPEG and WebP images. Each migration restates the complete array rather than appending, so the latest one is the truth. The same list lives in code as `storage.VAULT_TYPES` (extension to type), and `backend/tests/test_storage.py` holds migration and constant together, because a type in only one is refused somewhere. The upload routes in `backend/app/api/routes/documents.py` check three times: the extension against `VAULT_TYPES` (415 otherwise) when a signed upload URL is requested, and again at confirm; and at confirm the bytes are read back and matched to a signature (`%PDF-`, `PK\x03\x04` for the Office formats, the PNG, JPEG and `RIFF…WEBP` headers, or no NUL bytes for text), and a mismatch removes the object and answers 415. The browser is handed the type the backend names, so the type list does not depend on its own guess. Text is extracted at confirm for PDF, Word, Excel and PowerPoint (slides become `## Slide n` sections); an unreadable file keeps its row with no `content_md`.

Behaviour to rely on:

- **Buckets are one Supabase project; a suffix keeps a local backend apart.** `STORAGE_BUCKET_SUFFIX` (for example `-local`) is appended to every bucket name on the wire (`org-vault-local`, `source-archive-local`, `staff-sources-local`), while `documents.storage_path` rows keep the plain name. `Settings.bucket_suffix` ignores the suffix when `DATABASE_URL` is the Storage project's own database (staging and deployed rows name the plain buckets). With Storage on, no suffix and a database outside the Storage project, boot logs a warning (`_warn_on_shared_storage`) that files will land in the deployed buckets while the rows stay local. Local databases and cloud buckets can still disagree about which objects a row refers to.
- **Two keys for the archive.** At fetch time no funder id exists, so the key is derived from the URL and content hash (a republished PDF adds a version rather than overwriting what a finding was read from). At promotion the object is moved to a readable per-entity key under `funders/` or `orgs/` (`move`/`catalog_key`, via `_shelve` in `ingest/catalog/promote_documents.py`), and `snapshots.note_moved` updates `source_snapshots.archive_key` to the new key, so the change check can still find the text it read; an object still under a hash folder was downloaded but never cited. `app/ingest/reshelve.py` re-runs the rename if the scheme changes. Scout's reading tools (`ingest/reading/fetch.py`) archive both pages and files under the fetch-time `archive_key` scheme, and `archived_key` finds the newest version of a URL by listing its hash folder (`list_prefix`; `list_all` walks a whole prefix, folders included, capped at 1,000 files, and backs the ingest route that lists a bucket).
- **Storage is optional and non-fatal.** With `SUPABASE_URL` or `SUPABASE_SERVICE_KEY` unset every call is a no-op that logs once; helpers return `None`/`False`/empty on any HTTP failure instead of raising, so an outage never aborts research or promotion and callers store a null `storage_path`. The exception is `read`, which raises on Storage errors and returns `None` only for a missing object.
- Uploads are checked against the bucket ceiling before the bytes go out; a duplicate key counts as success (Supabase reports it as HTTP 400 with a 409 body); `split` rejects empty, `.` or `..` path segments and unknown buckets so a stored path cannot be turned into a cross-bucket URL.
- Vault uploads go browser to Storage via `signed_upload_url` (valid two hours), keeping large files off the backend; `content_hash` is computed server-side afterwards from the bytes read back, and `stat` confirms an object landed before a `documents` row claims it.

## Neo4j graph: optional and rebuildable

Postgres is authoritative; Neo4j (via Graphiti, `backend/app/integrations/graphiti.py`) is a derived index. The graph is enabled only when both `NEO4J_URI` and `OPENAI_API_KEY` are set (`graph_status`); otherwise `open_graph` logs the reason and returns `None`, and `graphiti_core` is imported lazily so the app boots without it. The lifespan opens the graph after the catalog check and closes it on shutdown.

`make graph-seed` (`python -m seed.graph_seed`) rebuilds it: it reads funder profiles, two named orgs' registrations, `funder_activity` partner lines and the `score_adjustments` vetting log from Postgres, turns each into a deterministically named Graphiti episode, and ingests them with `add_episode`. Because episode names are deterministic and every episode comes from rows, the graph can always be dropped and recreated from the database. The invariant is that **nothing may live only in the graph**. `graph_ingest_log` is an infrastructure table kept out of the SQL catalog, and `make db-reset` also wipes Neo4j's volume.

## Copying data between databases

`python -m app.db.replicate` (sibling of `migrate.py`) copies contents, not shape: target is `DATABASE_URL`, source is `REPLICATE_SOURCE_URL`. It refuses to run if the two column sets differ ("run the migrations first"), orders tables parents-before-children from foreign keys, and, with `--yes` (otherwise it is a dry run), deletes the target's rows for those tables and binary-`COPY`s the source's rows in a single transaction, then resyncs identity sequences and compares counts. It excludes `schema_migrations` and the checkpoint tables. The source is authoritative and ids are preserved so no foreign key needs remapping.

## Tests that matter

- `backend/tests/test_migration_integrity.py` (marked `integration`, skips when the compose Postgres on port 5433 is unreachable) checks that restored research data survived: at least 96 `documents`, 29 `graph_ingest_log` rows, stable seed-order ids for the first orgs and funders, an advanced `documents` identity sequence, and seeded v2 content. It is mainly a guard on preserved data; the one schema-shaped part is `0064`'s: funder types roll up to the right `funder_group`, a legacy label survives in `profile.source_funder_type`, no `money_origin` is null, and the CHECK constraints reject an unknown type or origin.
- `backend/tests/test_sql_catalog.py` guards what the catalog must not expose.
- `backend/tests/test_funder_pool_flow.py` and `test_funder_pool_integration.py` exercise the pool queue against the `0065` tables (see [Funder pool](funder-pool.md)); `test_sql_integration.py` checks `thread_bytes` counts one thread across every namespace.
- `backend/tests/test_paging.py` (no database) pins `fetch_page`; `backend/tests/test_registry_sql.py` (Postgres) pins the Registry's paged SQL. See Server-side paging.
- `backend/tests/test_cov_db_migrate.py` pins the runner's behaviour with a fake connection (ordered apply, drift reported but not fatal, `--status` writes nothing, a failing file stops the run and skips the checkpointer step). `backend/tests/test_pool_limits.py` pins the pool's timeouts and health check, REST's single role-claims-timeout statement, that `set_caller` does not raise Ask's lower timeout, and that boot refuses a checkpointer schema `make migrate` has not set while issuing no DDL itself.
- `backend/tests/test_storage.py` pins the storage helpers (trash moves and rollback, the bucket suffix, `split`/`owned_split`) and that `storage.VAULT_TYPES` equals the types in `0055`; `backend/tests/test_deleted_documents.py` (integration) proves every `documents` delete is logged with the whole row and a refused vault delete logs nothing.
- `backend/tests/test_rls.py` and `test_caller_pool.py` exercise policies and the caller pool against a real database; see [Auth, roles and RLS](auth-roles-rls.md).
