---
type: workflow
title: Writing and Applying a Migration
description: Step-by-step for adding a schema change in db/migrations/ (next number 0086) - file naming (and why the duplicate 0044 and 0067 numbers pass), transaction and checksum rules, RLS and grants for new tables, the separate SQL-catalog decision, the checkpointer step, and applying locally and then to staging after a backup.
tags: [migrations, database, rls, sql-catalog, workflow, staging]
sources:
  - id: openwiki-source-f87376c232395da9df1de706
    resource: repo://backend/app/ask/tools/sql/catalog.py
  - id: openwiki-source-8022e4b3b752a8ae8a84ccf9
    resource: repo://backend/app/ask/tools/sql/executor.py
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
  - id: openwiki-source-bbb88a9dc2dd928de209ddbb
    resource: repo://backend/app/integrations/storage.py
  - id: openwiki-source-d60b08cb80d147b2160a5bfd
    resource: repo://backend/tests/test_ask_memory_rls.py
  - id: openwiki-source-e5554658094627ddf1bb9942
    resource: repo://backend/tests/test_cov_db_migrate.py
  - id: openwiki-source-b64deeb9a8bb0de9f927d7c1
    resource: repo://backend/tests/test_fetch_status.py
  - id: openwiki-source-c19bf12e33dd13dd52164b8e
    resource: repo://backend/tests/test_migration_integrity.py
  - id: openwiki-source-07ca0e4c27acfd28d4d53aca
    resource: repo://backend/tests/test_source_checks_migration.py
  - id: openwiki-source-a8745e5b1bce9228d6fb49c4
    resource: repo://backend/tests/test_source_names.py
  - id: openwiki-source-b9b33576e920a6ec443c1309
    resource: repo://backend/tests/test_sql_catalog.py
  - id: openwiki-source-428476beae4aa2e70ded4bae
    resource: repo://backend/tests/test_sql_integration.py
  - id: openwiki-source-77a336ada304965e7aa89c22
    resource: repo://backend/tests/test_storage.py
  - id: openwiki-source-5871ea1c2ab913bbd11be84f
    resource: repo://db/CLAUDE.md
  - id: openwiki-source-a63cf999b1937db913f804d5
    resource: repo://db/migrations/0025_table_grants.sql
  - id: openwiki-source-a51b4e8aa8968bfd9e155474
    resource: repo://db/migrations/0027_rls.sql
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
  - id: openwiki-source-db97f9ee6663bdce6218c828
    resource: repo://db/migrations/0058_source_snapshots.sql
  - id: openwiki-source-a7998d397ed82918f1362ebf
    resource: repo://db/migrations/0059_source_checks.sql
  - id: openwiki-source-28851a64ac73e4d767290380
    resource: repo://db/migrations/0062_source_check_runs.sql
  - id: openwiki-source-1cd15f53dc1d091e85e02209
    resource: repo://db/migrations/0064_funder_types.sql
  - id: openwiki-source-3fcfa5ed1e1de827faefb3d9
    resource: repo://db/migrations/0067_funder_match_hidden.sql
  - id: openwiki-source-c461fc4a94e90bccec10fe02
    resource: repo://db/migrations/0067_funder_pool_max_parallel.sql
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
  - id: openwiki-source-0675e54c7321756cec1d0148
    resource: repo://db/migrations/0085_plain_source_names.sql
  - id: openwiki-source-82b4a7ca109f9768db60ccbf
    resource: repo://db/migrations/README.md
  - id: openwiki-source-093cd3e20819d97ab4faddda
    resource: repo://db/scripts/truncate_all.sql
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Writing and Applying a Migration

Every schema change after the baseline is a new forward-only SQL file in `db/migrations/`. Nothing applies it for you on a managed database: locally `make up` runs it, but staging is migrated only when someone deliberately runs `make migrate ENV=staging`, after taking a backup. For the table groups and the baseline/migration split see [Data and Migrations](../architecture/data-and-migrations.md); for what the policies mean see [Auth, Roles and RLS](../architecture/auth-roles-rls.md).

## The rules in one place

- **Schema changes go only in `db/migrations/*.sql`.** `db/init/02_schema.sql` is the baseline for a brand-new database and is not edited for later changes ([README](../../db/migrations/README.md), [db/CLAUDE.md](../../db/CLAUDE.md)).
- **A new table needs RLS policies and an explicit grant.** Adding it to the agent's SQL catalog is a separate security decision (see below).
- **Apply migrations only with `make migrate`** (add `ENV=staging` for the managed database). It is the one path that records the version and checksum in `schema_migrations` and then brings the LangGraph checkpoint tables to the expected version; running a file by hand through `psql` skips the ledger, so the runner would apply it again.
- **Never edit a file once it has been applied anywhere.** Write a new migration instead.
- **Record the change** in `docs/CHANGELOG.md`, then run `make wiki-update` so the generated wiki pages that cite changed sources are refreshed (per `db/CLAUDE.md`). Do not hand-edit generated `openwiki/` pages. The rules themselves live in `docs/ARCHITECTURE.md` §7 (Data) and §8 (Auth, roles and RLS); edit those only if a rule changes, not for an ordinary schema change.

## 1. Create the file

Name it `NNNN_short_name.sql`, taking the next number after the highest in `db/migrations/` (currently `0085_plain_source_names.sql`, so the next file is `0086_…`; re-list the directory before you pick, since another branch may have taken it). Branch collisions have happened: `0076_ask_memory.sql` says in its header comment that `0075` is taken on a branch, and `0075_source_class.sql` did later land, so the sequence has no gap today. Skipping a number would be harmless to the runner, which only sorts names. Order is plain filename order, because the runner sorts `*.sql` by name. The runner records the *full stem* as the version, so two files may share a prefix without a primary-key clash, and two pairs do: `0044_news.sql` with `0044_one_read_policy_and_fk_indexes.sql`, and `0067_funder_match_hidden.sql` with `0067_funder_pool_max_parallel.sql`. The `0067` pair arose because two unmerged branches each took the next number (the Funder Match plan says to renumber if the earlier branch changes before merge; neither file was renamed).

**Nothing checks numbering.** `backend/tests/test_migration_integrity.py` reads data from a migrated database (and replays `0070` and `0085` by name); it never lists the directory or parses file names, and neither do the runner's own tests (`backend/tests/test_cov_db_migrate.py` drives it with throwaway files in a temporary directory). The runner itself only sorts names. That is why the duplicate `0044` and `0067` files pass. Within a shared number the order is alphabetical (`0067_funder_match_hidden` runs before `0067_funder_pool_max_parallel`), so two files that share a number must be independent of each other. Never rename an applied file to "fix" a duplicate: the runner would see a new version and run it again on a database that already applied it. For a new file, pick the next free number rather than relying on this leniency.

Conventions from the migrations README:

- One logical change per file.
- **Additive by default**: `ADD COLUMN`, new tables, backfills. A destructive change (`DROP`, type narrowing, `NOT NULL` on an existing column) needs a comment in the file explaining the data situation that makes it safe. `0031_funder_consolidation` and `0034_grants_into_funder_activity` are the precedents for table-dropping migrations: they copy every row to its new home first.
- The whole file runs inside a single transaction, so write it so that a failure at any statement leaves nothing half-applied. Avoid statements that cannot run in a transaction.
- **Every pending file runs on one database session** (the runner opens one connection and loops over the files). A `pg_temp` helper function created by one file therefore still exists when the next file runs, so give helpers names no earlier migration used: `0070_india_csr.sql` says its helper names differ from `0064`'s for exactly this reason.
- `org_identifiers` is granted by column (since 0033). A new column on it is unreadable by `anon`/`authenticated` until you add `GRANT SELECT (col) ON org_identifiers TO anon, authenticated`.

## 2. RLS and grants for a new table

Two layers decide whether a role can read a table, and a new table must satisfy both:

1. **Grant.** `0025_table_grants.sql` revoked everything from `anon` and `authenticated` and also revoked *default privileges* for tables and sequences created later. A table created afterwards is therefore closed until your migration grants it. Add `GRANT SELECT ON <table> TO anon, authenticated` for public data, `TO authenticated` only for signed-in data, or nothing for staff/infrastructure tables. Writes the API makes as the caller need explicit `GRANT INSERT/UPDATE` (and `GRANT USAGE` on the sequence); import and research write as the owner.
2. **Policy.** `0027_rls.sql` enabled RLS on every table that existed at that time with a loop, so later tables do not inherit it. Each new table needs `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` and at least one policy, wrapping `app.*` calls as `(SELECT app.is_staff())` so Postgres evaluates them once per query. With RLS on and no policy a role reads nothing.

`0047_document_links.sql` is a compact worked example: it creates the table with indexes on its foreign keys, enables RLS, grants `SELECT` to `anon, authenticated`, adds a `document_links_read` policy that is only as visible as the parent `documents` row (via `EXISTS`), and attaches the `log_catalog_write` trigger so Import's undo covers it. Staff-only tables (`promotions`, `catalog_writes` in `0041`) use `FOR SELECT USING ((SELECT app.is_staff()))` with no grant to the public roles.

`0048_proposal_work.sql` is the recent example for changing an *existing* table. It adds two `NOT NULL DEFAULT '{}'::jsonb` columns (`work`, `summary`) to `proposals`, so existing rows backfill without a rewrite step; it tightens who may write with `ALTER POLICY` on `proposals_insert`, `proposals_update` and `documents_insert` rather than dropping and recreating them; and it ends with a `DO $$` guard, repeating `0027`'s, that raises an exception if any table readable by `anon` or `authenticated` has no read policy. Because the whole file is one transaction, that guard aborts and rolls back the entire migration if a policy is missing. Note that `proposals` is in the catalog's `KNOWN_EXCLUDED` list, so adding columns to it needed no `catalog.py` change.

`0049_rfp_match_saved.sql` is the smallest kind of change: an RFP Watch org may now *save* a call, so it widens the `status` CHECK on `rfp_matches` to `('flagged', 'saved', 'reviewed', 'dismissed')`. A CHECK cannot be altered in place, so one `ALTER TABLE` drops `rfp_matches_status_check` and adds it back with the new list. It needed no grant or policy work because the table already has `GRANT UPDATE … TO authenticated` (0025) and the `rfp_matches_update` policy (0027), which the PATCH `/api/rfps/{id}/matches/{org_id}` route uses; the catalog's `status` column lists the same four values in `values=(…)`, so a value-list change like this is also a `catalog.py` edit.

The migrations from 0050 onward show the other common shapes:

- `0050_proposal_stage_shift.sql` is a pure data migration: one `UPDATE` on `proposals` that shifts the stored `work.stage` (and the copy in `summary`) up by one for stages 3 and above, because a new step was inserted. It leans on "each file runs once" for correctness, which is exactly why an applied file must never be re-edited and re-run.
- `0051_documents_delete.sql` and `0052_proposals_delete.sql` add *delete* access for routes that now run as the caller. Each pairs an explicit `GRANT DELETE … TO authenticated` with a `CREATE POLICY … FOR DELETE` that repeats the route's own authorization in the database (staff only for vault uploads; org admins/stewards or staff for proposals and their `proposal_draft` documents via `documents_delete_draft`). A caller-run write route needs both halves, since the grant alone leaves RLS denying every row.

Migrations 0053-0056 are all part of the Doc Vault delete-and-upload hardening and cover three more shapes:

- **A logging table plus a `SECURITY DEFINER` trigger (`0053_deleted_documents.sql`).** It creates `deleted_documents` (the old row as `jsonb`, who deleted it, and nullable `restored_by`/`restored_at`) and an `AFTER DELETE` trigger on `documents` that writes to it, so no delete path can skip the log. The deletes run as the caller, who has no grant on the log table, so the function `app.log_document_delete()` is `SECURITY DEFINER` with `SET search_path = public` and `REVOKE ALL … FROM PUBLIC`. The table is staff-only: RLS is enabled, there is one `FOR SELECT USING ((SELECT app.is_staff()))` policy, and no grant to `authenticated`. It is also listed in the catalog's `KNOWN_EXCLUDED` ("private uploads included"), so the catalog decision was to keep it out of the agent's reach.
- **Guarded storage-bucket updates (`0054_org_vault_mime_types.sql`, `0055_org_vault_pptx.sql`).** Both `UPDATE storage.buckets SET allowed_mime_types` for `org-vault` and `org-vault-local`, inside a `DO $$` block that first checks `pg_namespace` for a `storage` schema and, if absent, raises a NOTICE and returns. The bundled local Postgres has no `storage` schema, so without the guard the migration would fail there (the same guard as `0020`). `0055` repeats the whole list with the `.pptx` type added, because an `UPDATE` replaces the array rather than appending. That list is duplicated in `storage.VAULT_TYPES` in `backend/app/integrations/storage.py`, and `test_the_vault_bucket_takes_exactly_the_types_the_routes_allow` in `backend/tests/test_storage.py` compares the two. The test reads `0055` by name, so a later migration that changes the list must update the test too.
- **Tightening a policy with `ALTER POLICY` (`0056_documents_path_in_org.sql`).** It adds a `starts_with(storage_path, 'org-vault/' || org_id::text || '/')` condition to the `documents_insert` `WITH CHECK`, so a signed-in caller's row can only name a file in its own org's vault folder. Rows written on the owner pool (library, staff dataset, seeds) are not subject to RLS. Its comment notes there is no update policy to tighten because `authenticated` has no `UPDATE` on `documents`.

Migrations 0057-0085 repeat those patterns and add more:

- **Staff-only evidence tables, copied from each other.** `0058_source_snapshots.sql`, `0059_source_checks.sql` and `0062_source_check_runs.sql` each create a table, `GRANT SELECT ... TO authenticated`, enable RLS and add one `FOR SELECT TO authenticated USING ((SELECT app.is_staff()))` policy; the grant is to `authenticated` and the policy narrows it to staff, with nothing for `anon`. `0062` also swaps `source_checks_status_check` in the same `ALTER TABLE` (drop and re-add), and `0063_source_checks_gap.sql` is the one-statement version of that. Pair such a table with a test that reads `pg_class`, `has_table_privilege` and `pg_policies`: `test_source_snapshots_migration.py` and `test_source_checks_migration.py` (which reuses the first file's `conn` fixture) check columns, the CHECK values and that the roles' access matches. They are integration tests and skip when compose Postgres is unreachable, like `test_migration_integrity.py`. `0060` (`entity_research.supersedes`) has the same shape of test.
- **Rewriting the Import undo log when a logged table changes.** Import's undo compares `to_jsonb(row)` of a live row with the row its save logged in `catalog_writes`, so any change to a table Import writes must leave the log consistent with the live rows. `0064_funder_types.sql` and `0070_india_csr.sql` map funder values and the renamed column over `catalog_writes.new_row`/`old_row` (through `pg_temp` helpers) as well as over `funders`; `0071_foreign_money.sql` and `0073_funder_filings.sql` add columns and prepend the new keys at their defaults to every logged `funders`/`funder_activity` row. `test_india_csr_backfills_corporate_funders_and_their_undo_log` in `test_migration_integrity.py` replays `0070` in a rolled-back transaction to prove it. Skip this step and Undo stops recognising rows as the save left them. The later ones follow the same rule: `0075_source_class.sql` adds a `source_class smallint CHECK (source_class IN (1, 2, 3))` column to eight tables plus `funders.claimed_fields`, and prepends the new keys at their defaults to every logged row of those tables; `0078_partner_lines_link_csr1.sql` links `funder_activity.partner_org_id` by CSR-1 or exact name, collects the changed ids in a `pg_temp` table (`linked_0078`, `ON COMMIT DROP`) and writes the link into the matching `catalog_writes` rows with `jsonb_set`.
- **A CHECK swap with a data backfill (`0074_funder_pool_not_saved.sql`).** It drops and re-adds `funder_pool_ingest_status_check` to allow `not_saved`, adds `funder_pool.research_slug` with a partial index, then runs `UPDATE`s that link or reclassify existing `done` rows. Its comment notes it uses plain equality joins because an `OR` join timed out on production, so test a backfill's plan against realistic volume.
- **Seeded rows and a changed default (`0067_funder_pool_max_parallel.sql`).** It sets the column default and moves only rows still at the old value with `updated_by = 'migration'`, so a value a person chose is kept. Funder-pool tables (`0065`) are staff-read through the same `is_staff()` policy and written as the owner by the worker; `0069` inserts the worker's own `users` row with `ON CONFLICT (id) DO NOTHING`.
- **New public data tables.** `us_foundations` (`0072`) and `funder_filings` (`0073`) are open data, so each has `GRANT SELECT ... TO anon, authenticated` and a `USING (true)` read policy; both are catalogued in `catalog.py`, which `verify_against_db` then checks against the grants. `funder_match_hidden` (`0067_funder_match_hidden.sql`) shows per-command policies for a caller-written table: `SELECT, INSERT, DELETE` granted, with policies tied to `app.my_org_ids()` / `app.my_match_org_ids()` and an insert check that `hidden_by = (SELECT app.user_id())`.

- **A person-owned table with no staff bypass (`0076_ask_memory.sql`).** `ask_memory` holds what Ask remembers about someone: a `NULL` `org_id` row is its author's alone, a row with an `org_id` is shared with that org. It grants `SELECT, INSERT, DELETE` to `authenticated`, but `UPDATE` only on `(text, updated_at)`, so an edit cannot change a row's author, org or dates, and `GRANT USAGE ON SEQUENCE ask_memory_id_seq` for the identity column. Reads use `app.user_id()` and `app.my_org_ids()`; inserts must name the caller as `user_id` and an org row also needs `app.my_match_org_ids()` (stewards and admins); update and delete follow the same rule. Its header comment says staff get no bypass, because a person's memory is not catalogue data, so, unlike the staff-only tables above, there is no `app.is_staff()` branch. `thread_id` deliberately has no foreign key, so deleting a chat keeps the memory. The table is in `KNOWN_EXCLUDED` with the reason "read only by its own middleware, as the caller, never by db_query". `backend/tests/test_ask_memory_rls.py` is the integration test for this access shape (see [Ask memory](../architecture/ask-memory.md)).
- **Public filing tables, one catalogued and one not (`0079_mca_csr_lines.sql`).** `mca_csr_lines` (the MCA CSRAnalytics export, one row per company, year and project) and its loader ledger `mca_csr_loads` are both public: `GRANT SELECT ... TO anon, authenticated`, RLS on, and a `USING (true)` read policy each. The catalog decision differs: `mca_csr_lines` is in `_TABLES` (with its own `mca` citation kind), while `mca_csr_loads` is bookkeeping and sits in `KNOWN_EXCLUDED` even though it is publicly readable, so a grant to `anon` does not by itself mean "catalogue it".
- **Another staff-read queue (`0082_ngo_pool.sql`).** `ngo_pool` and `ngo_ingest_settings` repeat the funder-pool shape (`0065`): `GRANT SELECT ... TO authenticated`, RLS, `FOR SELECT ... USING ((SELECT app.is_staff()))`, with settings rows seeded off (`'migration'` as `updated_by`) and the worker writing as the owner. It also creates the `ngo_pool_status` view with `security_invoker = true`, so the view runs as its caller and RLS on the base tables still applies. All three names are in `KNOWN_EXCLUDED`.
- **Replacing a CHECK you cannot name (`0080_catalog_delete_log.sql`, `0081_funder_tags_stated.sql`).** `0080` looks up the unnamed `action` CHECK on `catalog_writes` in `pg_constraint` inside a `DO` block, drops it by the discovered name and re-adds it as `catalog_writes_action_check` with `'delete'` allowed; it also adds `app.log_catalog_delete()` and an `AFTER DELETE` trigger on `funder_activity`, so deletes made under a promotion are logged and Undo can restore them. `0081` swaps `funder_tags_role_check` in one `ALTER TABLE` with `DROP CONSTRAINT IF EXISTS` and `ADD CONSTRAINT`. A CHECK enum that the catalog mirrors in `values=(…)` needs the matching `catalog.py` edit.
- **Idempotent and defensive changes.** `0084_source_snapshots_ocr.sql` uses `ADD COLUMN IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS`. `0083_storage_buckets_100mb.sql` sets every bucket's `file_size_limit` to 100 MB under the same `storage`-schema guard as `0054`; the limit is one number with `storage.MAX_ARCHIVE_BYTES`, and `test_one_limit_for_downloads_and_every_bucket` in `backend/tests/test_fetch_status.py` reads that migration by name, so renaming or superseding it means updating the test. `0077_research_our_failure_gaps.sql` is a data-only clean-up (regexp rewrite of saved `entity_research.gaps`, requeueing `funder_pool` rows) that again keeps each `UPDATE` to equality joins after the `0074` timeout.
- **A migration that rewrites text across every table (`0085_plain_source_names.sql`).** A `DO` block loops over every public base table that has a `source_name` column and renames values by pattern only, using `EXECUTE format(...)`. Its header comment gives dry-run `SELECT count(*)` queries to run before `make migrate`, and it never copies the name of a `hidden` org or funder because it runs as the owner, past RLS. It is safe to run twice. `test_plain_source_names_rename_by_pattern` in `test_migration_integrity.py` replays it in a rolled-back transaction, and `backend/tests/test_source_names.py` pins its patterns and the two `registry_status <> 'hidden'` guards.

Choose the policy by the kind of table: public rows, a child that follows its org or funder, signed-in-only, or staff-only. The existing rules in `0027` are the patterns to copy.

### Which connection will read it

The migration runner and the shared pool connect as the database owner (a superuser), which bypasses RLS and grants. Whether your policy is ever exercised depends on how the code reads the table (`backend/app/db/pool.py`):

- **`PoolDep` (routers) is a `CallerPool`.** Each connection is one transaction that first runs `set_config('role', …, true)` and `set_config('request.jwt.claims', …, true)` (plus the REST statement timeout, in the same round trip), so the rest of the transaction runs as `anon` or `authenticated` with the token's claims (`anon` and empty claims when the request has no user). Both settings are `SET LOCAL`, so they end with the transaction, and the connection returns to the pool as the owner. A route that reads or writes your new table therefore needs the grant *and* the policy, or it fails or returns no rows.
- **`OwnerPoolDep` is the owner pool.** Identity code (who the caller is, `users` and `threads` rows) and a few staff or Import routes take it. It ignores RLS, so a missing policy will not show up there.
- **Ask Sangam's SQL tool also runs as the caller.** `ask_access` sets the `agent_caller` context variable per `/agent` request, and the executor calls `set_caller` inside a read-only transaction; with no caller set it runs as `anon`. Import keeps the owner, since it writes the catalog.

This is why the policy matters even for a table you only plan to read from the agent: catalogued rows are filtered by RLS and grants for whoever is asking.

## 3. Decide separately about the SQL catalog

`backend/app/ask/tools/sql/catalog.py` is the allowlist of tables and columns the agent's SQL tool may read. **Adding a table or column there is a security decision, not a mechanical follow-up to the migration.** The tool queries as the caller, so grants and RLS apply, but the catalog also decides what the model is told exists and how it is cited. Tables holding private or sensitive data stay in `KNOWN_EXCLUDED` regardless of grants. **Counts:** counting `catalog.py` today gives **40** catalogued tables (40 `Table(...)` entries in `_TABLES`; the `Makefile` comment on `make up` also says "12 of the catalog's 40 tables" arrive via migrations) and **35** names in `KNOWN_EXCLUDED`. Older notes and briefs say **37** allowlisted and **22** excluded, and an earlier revision of this page said 39 and 31; those figures predate later additions (such as `mca_csr_lines` on the allowlist and `ask_memory`, `mca_csr_loads` and the NGO-pool tables on the excluded side), so treat them as historical and re-count from the file when you change either set. No test pins the totals; `backend/tests/test_sql_catalog.py` pins membership rules, not counts. Today the excluded set covers chat history (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`, `threads`), accounts and membership (`users`, `org_members`), private per-org and per-person data (`proposals`, `funder_matches`, `funder_match_details`, `funder_match_hidden`, `vault_research`, `ask_memory`), the delete log (`deleted_documents`), Import's save log and bookkeeping (`promotions`, `catalog_writes`, `ingest_runs`, `ingest_run_items`, `ingest_source_proposals`, `entity_research`, `resolution_queue`), the funder and NGO pool queues (`funder_pool`, `funder_ingest_settings`, `funder_pool_status`, `ngo_pool`, `ngo_ingest_settings`, `ngo_pool_status`), Scout's change-check evidence (`source_snapshots`, `source_checks`, `source_check_runs`), news pipeline state (`news_link_scores`, `news_watch`), a loader ledger (`mca_csr_loads`) and infrastructure (`schema_migrations`, `graph_ingest_log`). Open-data tables such as `us_foundations`, `funder_filings` and `mca_csr_lines` are catalogued instead. A new table:

- stays invisible to the agent by default;
- is only logged at INFO at boot as "not readable by the SQL tool and not declared as excluded" until someone either adds it to `_TABLES` or lists it in `KNOWN_EXCLUDED`, with a comment giving the reason. Declare the exclusion in the same change as the migration, as `0053` did for `deleted_documents`, so the INFO line does not become noise that hides a real undecided table. The integration test `test_every_live_table_is_either_catalogued_or_knowingly_excluded` in `backend/tests/test_sql_integration.py` makes the same check strict: against a migrated compose Postgres it fails when `undeclared_tables` is non-empty, so an undecided table shows up as a red test even though boot only logs it.

If you do add it, supply a `Table` with a one-line description, primary key, columns, foreign keys and `defects` describing known data problems. `_self_check()` runs at import and rejects a catalogued table with no columns or primary key, a primary or foreign key column that is not listed, foreign keys pointing at tables or columns not in the catalog, and a column whose `cites` kind is not one of `org`, `funder`, `activity`, `score`, `news` or `mca` (`test_citation_kinds_stay_within_the_frontend_union` pins the same set to the frontend's citation union). A catalog mistake therefore fails the import of the module, not just a test.

### Drift fails the boot

`verify_against_db()` compares the catalog with `information_schema.columns` and with column privileges. In the backend lifespan (`app/core/lifespan.py`), any problem it returns makes `_verify_sql_catalog` log "SQL catalog drift" and raise `RuntimeError`, so the app does not start. It reports a problem when a catalogued table is missing, when a catalogued column is missing, or when a catalogued column cannot be read by a role: `authenticated` must be able to `SELECT` every catalogued column (the chat runs as the caller, so one denied column fails with 42501 for everyone), and `anon` may be shut out of a whole table (as with `rfp_matches`) but not out of part of one, because that breaks `SELECT *`. The check is otherwise one-directional:

| Situation | Effect |
| --- | --- |
| Catalog lists a table/column the DB lacks (code deployed before the migration, or a column renamed/dropped in a migration but left in the catalog) | Backend refuses to boot |
| A catalogued column is not `SELECT`-able by `authenticated`, or by `anon` on a table it reads only in part (for example a new column on a column-granted table such as `org_identifiers` with no `GRANT SELECT (col)`) | Backend refuses to boot |
| DB has extra tables not in the catalog or `KNOWN_EXCLUDED` | INFO log only |
| DB has extra columns on a catalogued table | Not checked |

Consequences for ordering: a migration that adds a table does not break the running backend, but a catalog edit shipped before the migration reaches a database does. Conversely, **dropping or renaming a catalogued column or table requires updating `catalog.py` in the same change**, and the migration must be applied before the new backend boots. This is also why `make up` migrates the bundled Postgres *before* starting the backend: several catalogued tables exist only through migrations, so a clean checkout would otherwise fail at boot.

## 4. Tests and docs to update

- If the migration changes the `org-vault` bucket's allowed types, change `storage.VAULT_TYPES` with it and update `backend/tests/test_storage.py`, which pins that list to a specific migration file.
- `backend/tests/test_sql_catalog.py` checks catalog contents (readability of excluded tables and withheld columns, `SELECT *` expansion, citation kinds, defect wording). If you changed `catalog.py`, update or extend it, and run it. With compose Postgres up, `backend/tests/test_sql_integration.py` adds the drift check and the "every live table is catalogued or excluded" check against the migrated database.
- If a file's behaviour is pinned by a test that reads it by name (`0055` in `test_storage.py`, `0083` in `test_fetch_status.py`, `0085` in `test_source_names.py` and `test_migration_integrity.py`), a superseding migration must update that test too.
- `backend/tests/test_migration_integrity.py` is an integration test against the live compose Postgres (`localhost:5433`, or `TEST_DATABASE_URL`); it is skipped when the database is unreachable. It asserts preserved row counts and seeded content (documents, `graph_ingest_log`, specific org/funder ids, funder activity, contacts), that every typed funder maps to one of the nine funder types and rolls up to its group with no null `money_origin` and CHECKs that refuse unknown values (`0064`), and rolled-back replays of `0070`'s backfill and its undo-log rewrite and of `0085`'s source-name renames (run twice to show it is idempotent). If a migration legitimately changes such data it will need adjusting; it is not a general schema test, does not verify RLS or grants, and does not check file numbering.
- Per-table migration tests (`test_source_snapshots_migration.py`, `test_source_checks_migration.py`, `test_research_supersedes_migration.py`) pin a new table's columns, constraints, RLS flag and role privileges against the migrated database. Add one when a table's access shape matters; they share the `conn` fixture from `test_source_snapshots_migration.py`.
- `backend/tests/test_cov_db_migrate.py` covers the runner itself (order, drift, failure stops the run, checkpointer step skipped on failure, `--status`) with fakes and a throwaway Postgres schema; change it only if you change `migrate.py`.
- Check any code that selects the changed columns (repositories, routes, seeds). Seeds that write new columns depend on the migration (`seed.taxonomy_seed` needs `0002_taxonomy.sql`), which is why local `make seed` runs `migrate` first.
- `docs/CHANGELOG.md`, then `make wiki-update`. Touch `docs/ARCHITECTURE.md` §7/§8 only when the change alters a rule rather than a fact.

## 5. Apply locally

```bash
make migrate-status   # list applied (=), drifted (!) and pending (+) files
make migrate          # apply pending migrations
```

Both targets run `python -m app.db.migrate` in a one-off backend container (`docker compose run --rm --no-deps backend`), reading `DATABASE_URL` from the compose environment. What the runner (`backend/app/db/migrate.py`) does:

1. Creates `schema_migrations (version, checksum, applied_at)` if missing.
2. Lists `*.sql` in `MIGRATIONS_DIR` (default `/srv/db/migrations`, the mounted `db/migrations`) in sorted order.
3. For each file already recorded, compares a SHA-256 checksum prefix. A mismatch prints `! <version> - DRIFT: file changed after it was applied`. This is a warning, not a failure, and the file is skipped.
4. Runs each pending file in its own transaction together with the `INSERT INTO schema_migrations`. On any error it rolls back that file, prints `x <version> FAILED`, and stops: later files are not attempted. Earlier files stay applied.
5. `--status` (via `make migrate-status`) only reports; it never writes migrations, though it does create the ledger table if absent.
6. When the SQL step succeeds (exit code 0), `main()` then runs `migrate_checkpointer`, which has LangGraph's `PostgresSaver` set up its own checkpoint tables (or, with `--status`, report `checkpointer vN of vM`). It is done here rather than at boot so a langgraph upgrade migrates once, on purpose; `app/db/checkpointer.py` raises "run make migrate" at startup if the version does not match. A failed SQL migration skips this step.

Fix a failed migration by correcting the file (it was never recorded, so editing it is safe) and re-running. If you see DRIFT, someone edited an applied file: restore it and put the change in a new migration.

`make db-clean` (which runs `db/scripts/truncate_all.sql`) empties every public table except `schema_migrations`, so it keeps the schema and the ledger and never causes migrations to replay; it then restores the local dev user. A new table needs nothing added to that script.

After applying, run `make up` (or restart the backend) and confirm it boots; a "SQL catalog drift" error means the catalog and database disagree. Run `cd backend && pytest tests/test_sql_catalog.py`, plus `tests/test_migration_integrity.py` with compose Postgres up.

## 6. Apply to staging

`ENV=staging` points tooling at the managed database through the `STAGING_DB_*` block in `.env`; it deploys nothing (see [Environments](../operations/environments.md)). Migrating it is deliberately a separate, explicit step: `make up` and `make seed` skip it for staging because a shared instance can be many migrations behind, which is a back-it-up-first operation.

1. **Back up first.** `make db-backup` is local-only and refuses other `ENV` values. For staging use the provider's snapshots (the Makefile says so) and confirm one exists.
2. Check the target: `make db-url ENV=staging` prints the resolved connection string, including the password, so do not paste it anywhere.
3. `make migrate-status ENV=staging` to see what is pending and whether any file shows DRIFT.
4. `make migrate ENV=staging`.
5. Deploy the backend code that matches the schema; see [Deploying by Hand](deploying-by-hand.md). Migrate first when the new code or catalog needs the new schema, because the backend will not boot with a catalog that lists missing tables or columns. The reverse hazard exists for destructive migrations: old code still reading a dropped column breaks until the new code is live, so keep changes additive where you can.

`make db-init-remote` and `make db-push-remote` are different tools: they build or copy a whole database into an *empty* managed instance and are not part of ordinary schema changes.

## Checklist

- [ ] New `db/migrations/NNNN_name.sql`, one logical change, additive or justified in a comment
- [ ] New tables: `ENABLE ROW LEVEL SECURITY`, policy, explicit `GRANT`, FK indexes
- [ ] New `org_identifiers` columns: column-level `GRANT SELECT`
- [ ] Catalog decision made (`_TABLES` entry or `KNOWN_EXCLUDED`) and `catalog.py` consistent with the schema
- [ ] `make migrate-status`, `make migrate` locally, backend boots
- [ ] Tests run; `docs/CHANGELOG.md` updated and `make wiki-update` run
- [ ] Staging: backup taken, `make migrate ENV=staging`, then deploy
