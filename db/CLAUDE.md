# Data

Facts: `openwiki/architecture/data-and-migrations.md`, `openwiki/workflows/writing-a-migration.md`, `openwiki/architecture/auth-roles-rls.md`. Rules: `docs/ARCHITECTURE.md` §7 and §8.
- Schema changes go only in a new `db/migrations/*.sql`, with the new table's RLS policies.
- To reach Ask a table needs a line in `backend/app/ask/tools/sql/catalog.py`, which is a security decision.
- Add the migration to `docs/CHANGELOG.md`, then run `make wiki-update`.

**Migrations are not automatic, and two things depend on them.** `db/init/` is a baseline only:
many of the SQL catalog's tables arrive in `db/migrations/`, and `_verify_sql_catalog` raises
at boot when one is missing, so the backend will not start against an unmigrated database.
`seed.taxonomy_seed` needs `0002_taxonomy.sql` as well.

Locally, `make up` therefore starts Postgres, runs `migrate`, and only then starts the backend,
and `make seed` runs `migrate` too. Both are pinned to `ENV=local`: against a managed database
you run `make migrate ENV=staging` yourself, deliberately and after a backup.

**Schema changes go in `db/migrations/*.sql`, never in `db/init/02_schema.sql`.** The
baseline is what a brand-new database gets; migrations carry everything after it. See
`db/migrations/README.md`. `0001_`–`0010_` carry the v3 data model on top of the v2 baseline:
provenance columns, the taxonomy, geography, identity, credentials, funder activity, org facts,
proposals and signals. They are purely additive — 23 tables gain columns, 14 are new, nothing is
dropped — so a fresh database is `db/init/02_schema.sql` plus `make migrate`. Later ones
continue on top (two are numbered `0044`, both kept because the runner keys on the file
name). Which PR added each one, and what it did, is in `docs/CHANGELOG.md`; the tables they leave are in
`docs/ARCHITECTURE.md` §7. The design and the before/after are in `docs/DATA_PLATFORM.md`.

**Provenance columns on every scraped or extracted table**: `source_url`, `source_name`,
`fetched_at`, `content_hash`, `extractor_version`. Populate them — the product promise is
that every field traces to a source.
