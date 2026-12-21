---
type: architecture
title: Funder data pipelines (CSR, foreign, filings)
description: How Sangam bulk-loads funder data outside Import and Scout. Covers the MCA CSR workbook load into mca_csr_lines and the funder figures and spend lines drawn from it, activity themes, filed-sector tags and the 'stated' tag role, the IATI and IRS 990-PF foreign loads, RBI/ECB currency conversion, funder types and FCRA, and how these rows reach Funder Match and the registry funder profile.
tags: [funder-data, csr, mca, mca-csr-lines, themes, funder-tags, iati, irs-990pf, fx, fcra, funder-types, ingest, registry-profile]
sources:
  - id: openwiki-source-9e68154c86e9b9ed05177a51
    resource: repo://backend/app/core/fx_ecb.py
  - id: openwiki-source-0ae4885bc7445ca44dab063d
    resource: repo://backend/app/core/fx.py
  - id: openwiki-source-b9a20543b162cacdf91da26d
    resource: repo://backend/app/ingest/bulk/foreign.py
  - id: openwiki-source-76531686685b214afdff60b7
    resource: repo://backend/app/ingest/bulk/load.py
  - id: openwiki-source-da7e5350451b140c7b43eda3
    resource: repo://backend/app/ingest/catalog/promote.py
  - id: openwiki-source-538e8da8e6d92b2f24b1a6fa
    resource: repo://backend/app/ingest/catalog/save.py
  - id: openwiki-source-37b999e1f6fb5c4cc27629cd
    resource: repo://backend/app/ingest/catalog/undo.py
  - id: openwiki-source-38cffcd1cd7e602e91b3f353
    resource: repo://backend/app/ingest/catalog/writer_funder.py
  - id: openwiki-source-b5f27a4e0b6c698c597d50c4
    resource: repo://backend/app/ingest/catalog/writer.py
  - id: openwiki-source-82d63983783a1b4062101ca1
    resource: repo://backend/app/ingest/funder_data/csr.py
  - id: openwiki-source-57fcfa63d8e0c07bf82a0ba0
    resource: repo://backend/app/ingest/funder_data/foreign.py
  - id: openwiki-source-96e24f3a21fbc086d727ddf0
    resource: repo://backend/app/ingest/funder_data/mca_load.py
  - id: openwiki-source-fb41d771bdca0efc6df9cb62
    resource: repo://backend/app/ingest/funder_data/mca.py
  - id: openwiki-source-28cbfd9adc116d0b47477f01
    resource: repo://backend/app/ingest/funder_data/sectors.py
  - id: openwiki-source-fc6752d7cff43043caf2cff8
    resource: repo://backend/app/ingest/funder_data/themes.py
  - id: openwiki-source-3abf34cc8ec9bdd9fd5c27d3
    resource: repo://backend/app/repositories/matching.py
  - id: openwiki-source-99918b924a58bd1535f3e9f7
    resource: repo://backend/app/repositories/profile_facts.py
  - id: openwiki-source-007ef6192027d510c88ddb1c
    resource: repo://backend/tests/test_funder_data_run.py
  - id: openwiki-source-6e5897c055c1e20598eebcfd
    resource: repo://backend/tests/test_mca_load.py
  - id: openwiki-source-1cd15f53dc1d091e85e02209
    resource: repo://db/migrations/0064_funder_types.sql
  - id: openwiki-source-8fbf94f8b29f0974f917b01c
    resource: repo://db/migrations/0070_india_csr.sql
  - id: openwiki-source-0e929d4c43ec74acd36f7eae
    resource: repo://db/migrations/0071_foreign_money.sql
  - id: openwiki-source-9929bf59530cc36f2d3d59b4
    resource: repo://db/migrations/0072_us_foundations.sql
  - id: openwiki-source-4126cf768824b7c54e37ba79
    resource: repo://db/migrations/0073_funder_filings.sql
  - id: openwiki-source-b32b0bdf7aa42a0d07736f26
    resource: repo://db/migrations/0079_mca_csr_lines.sql
  - id: openwiki-source-f4a5a63946c6420c0315ff0d
    resource: repo://db/migrations/0080_catalog_delete_log.sql
  - id: openwiki-source-bcb2daef0ad777f73c92a03f
    resource: repo://db/migrations/0081_funder_tags_stated.sql
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-4ed74ace9512f3e45900fe72
    resource: repo://docs/FCRA.md
  - id: openwiki-source-585769524cbb878d019610b9
    resource: repo://docs/FUNDER_TYPES.md
  - id: openwiki-source-c73ad4b264a1c3cc0e9452bc
    resource: repo://frontend/features/registry/profile/FunderGiving.tsx
  - id: openwiki-source-ee2b727aaaa7dd04ff7e3ea8
    resource: repo://frontend/features/registry/profile/FunderIndiaMoney.tsx
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
  - id: openwiki-source-2d53a6ac589fa39a694c576a
    resource: repo://scripts/fx_ecb_rates.py
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Funder data pipelines (CSR, foreign, filings)

Besides the researched path (Scout research, then Review and promote; see [Sangam Import and Scout](./sangam-import-scout.md)), Sangam fills funder tables from **bulk sources**: a government workbook of Indian CSR returns, the IATI aid registry, and the US IRS Form 990-PF e-file data. These loads are run by hand through `make` targets, they are dry runs unless told otherwise, and they feed [Funder Match](./funder-match.md) and the registry funder profile. The tables and constraints they rely on are described in [Data and migrations](./data-and-migrations.md).

## The load families

| Target | Code | Source | Writes |
|---|---|---|---|
| `make csr-funder-data` | `backend/app/ingest/funder_data/csr.py` (steps `load`, `mca`, `themes`, `retag`, `sectors`, `match`) | `CSRAnalytics-Report-FY-2014-2025.xlsx` in the `staff-sources` storage bucket (MCA, `mcacdm.nic.in/csr-data`), or `FILE=` | `mca_csr_lines` and `mca_csr_loads` (the `load` step), `funder_csr_years`, `mca_csr` spend lines in `funder_activity`, theme columns on lines, inferred and `stated` `funder_tags` |
| `make foreign-load` | `backend/app/ingest/bulk/load.py`, `bulk/foreign.py` | A folder of IATI `activity_*.csv` (with `.meta.json`) and a folder of IRS `index_<year>.csv` | `funders` (matched or placeholder), `funder_activity` spend lines (`source_key = 'iati_d_portal'`), `us_foundations` |
| `make foreign-funder-data` | `backend/app/ingest/funder_data/foreign.py` (steps `irs`, `iati`, `dedupe`, `themes`, `match`) | A folder holding `irs990_returns.csv`, `irs990_grants.csv`, `iati_activity.csv` | `funder_activity` partner lines (`source_key = 'irs990pf'`), `funder_filings`, `duplicate_of` marks, IATI basis fields |

`funder_data/__init__.py` states the convention: one make target per source, and `themes.py` serves all of them. Every one of these targets already needs the funder to exist in Sangam, except `foreign-load`, which can add placeholders.

```mermaid
flowchart TD
    MCA["MCA workbook in staff storage"] --> LOAD["csr-funder-data: load step"]
    LOAD --> LINES["mca_csr_lines: every company, as filed"]
    LINES --> MCASTEP["mca step: match held funders to companies"]
    MCASTEP --> CY["funder_csr_years"]
    MCASTEP --> MSPEND["funder_activity spend lines: mca_csr"]
    SAVE["Funder save in Review"] -.links one funder.-> MCASTEP
    IATI["IATI activity CSVs"] --> FL["foreign-load"]
    IRSIDX["IRS index CSVs"] --> FL
    FL --> SPEND["funder_activity spend lines: iati_d_portal"]
    FL --> USF["us_foundations lookup"]
    FL --> FNEW["funders: matched or placeholder"]
    IRSX["irs990 returns and grants CSVs"] --> FFD["foreign-funder-data: irs step"]
    FFD --> PART["funder_activity partner lines: irs990pf"]
    FFD --> FILE["funder_filings"]
    FFD --> DUP["dedupe: duplicate_of marks"]
    SPEND --> IATIFIX["iati step: flow type and India basis"]
    MSPEND --> THEMES["themes step: model classifies lines"]
    SPEND --> THEMES
    THEMES --> TAGS["retag: inferred and stated funder_tags"]
    POOL["funder_pool filed sectors"] --> SECT["sectors step: clause tags"]
    SECT --> TAGS
    CY --> MATCH["Funder Match re-run"]
    TAGS --> MATCH
    MSPEND --> MATCH
    PART --> MATCH
    PROFILE["Registry funder profile"] -.reads.-> CY
    PROFILE -.reads.-> MSPEND
    PROFILE -.reads.-> PART
    PROFILE -.reads.-> FILE
    PROFILE -.reads.-> SPEND
```

The diagram shows each load's input, the tables it writes, and the two consumers: Funder Match and the registry profile.

## How rows are written (and what these loads do not use)

These loads write **with their own fixed SQL**, not through the Import writer (`catalog/writer.py`, `writer_funder.py`, `writer_org.py`) that Review and promote use. The one shared piece of Import machinery is the undo log, plus the funder matcher in `foreign-load` and the entity-name matcher (`link_names`) the MCA step uses:

- **Dry run by default.** Without `--apply` (make: `APPLY=1`) nothing is saved. `csr.py` also skips the Funder Match step in a dry run; `foreign.py` prints "Dry run: nothing was written." The MCA step's dry run does its writes inside a transaction forced to roll back, so its counts are the apply's.
- **Logged, so staff can undo.** Each write step opens a promotion with `undo.start(conn, None, "<load name> <step>", None)` (for example `csr-funder-data mca`, `csr-funder-data themes`, `csr-funder-data sectors`, `foreign-funder-data irs`) and closes it with `undo.finish`. Triggers on the logged tables record each row into `catalog_writes` while the promotion is open, and a step that wrote nothing leaves no promotion behind. `funder_csr_years`, `funder_activity` and `funder_tags` are in the undo-logged set. Migration `0080` adds a delete trigger on `funder_activity`, so a line a filing replaces or drops is put back by undo. Two writes are the exception and are not logged: the retag's deletes of inferred `funder_tags` and its role changes to `stated`, because the next run writes them again if the lines still earn them. The `load` step is not logged either (`mca_csr_lines` is not in the undo set); it replaces a year whole instead. `foreign-load` does not open a promotion.
- **Provenance on every row.** Written rows carry `source_name`, `source_url`, `fetched_at` and `as_of`. `funder_activity` lines add `source_key` (`irs990pf`, `iati_d_portal`, `mca_csr`; research saves are labelled `research` by the Import writer) and `external_ref`, the source's own id (an IATI activity id, an IRS `object_id:grant_no`, or `mca:<line_key>`). `(source_key, external_ref)` is a unique index where `external_ref` is set, which is what makes re-runs update lines in place and keep their ids (so Ask citations stay valid).
- **Filed lines outrank research lines.** `catalog/writer.py` names `OFFICIAL_SOURCES = ("irs990pf", "iati_d_portal", "mca_csr")`; when a research save hits a line whose key one of those sources already holds, `writer_funder._write_activity` returns `kept` ("the line is irs990pf's own") instead of rewriting it, and a close-name check skips them too. In the other direction the two foreign loaders leave a line alone when a researched line already holds its key, but the **MCA filing replaces** a research line (or another source's) on the same funder, year, clause, place and project, since Match ranks the filing above research anyway.

## India CSR (MCA): `make csr-funder-data`

`csr.py` has six steps: `load`, `mca`, `themes`, `retag`, `sectors`, `match`. By default it runs `mca`, `themes`, `sectors`, `match` in that order; `load` and `retag` run only when asked (`STEPS=`). Other options: `FUNDER=<id>` limits `mca`, `themes` and `sectors`; `ORG=<slug>` limits the match re-run; `YEAR=FY2024-25` and `FILE=<xlsx>` feed `load`; `REASK=1` feeds `themes`; `OUT=<dir>` writes `mca_held.csv`, `mca_skipped.csv`, `mca_fuzzy.csv` and the funders still without a theme or place. It is run through docker compose with no environment gate. Per the changelog it is run by hand; **a schedule is not built and waits on #513**.

### `load`: the workbook as filed (`mca_load.py`, migration `0079`)

`mca_load.load` reads the workbook from `staff-sources` (it exits if the object is missing, or takes `FILE=`) and loads **every company in it**, not only funders Sangam holds, into `mca_csr_lines`: one row per company, fiscal year and CSR project, with the company's yearly figures repeated on each row. Workbook amounts are in crore and converted to rupees (`CR = 10_000_000`); columns are read by position because the sheet repeats "State". Years not shaped like `FYyyyy-yy` are dropped, and a year spread over two sheets is gathered whole.

- **A year at a time.** `mca_csr_loads` keeps each year's content hash (which also folds in `VERSION = "mca-load-v1"`, so a new loader reloads every year). An unchanged year is skipped; a changed one is deleted and re-inserted in one transaction. `YEAR=` limits the load to one year; a dry run only counts.
- **Stable keys.** `line_key` is a hash of year, company, S_No, project, state and district plus the row's place among identical ones. It leaves out amounts, so a revised amount keeps its key.
- **Public.** Both tables are readable by `anon` and `authenticated` under RLS, so Ask can query them.

### `mca`: figures and spend lines for held funders (`mca.py`)

`mca.py` works from `mca_csr_lines` and writes to `funder_csr_years` and to `funder_activity` spend lines, for funders Sangam already holds. Key rules:

- **Reading.** Figures repeat on every project row. A company-year with two different sets of the first three figures is dropped as ambiguous; when only the local-area spend differs (a filing under two RoCs), the larger is kept.
- **Matching a funder to a company.** `match_funders` uses the funder's own name first, then its aliases and `funder_pool` names, by normalised spelling. A funder not matched exactly gets a second chance through the shared entity matcher (`link_names`, with one shared word enough to link, since an unlinked funder's filed lines are deleted as stale). `settle` then *skips* (and reports) a funder that matches several companies in the same year and any company claimed by more than one funder; a foundation (name contains FOUNDATION/TRUST/SOCIETY/CHARITABLE) matched only to a parent company is skipped and also kept out of the fuzzy pass.
- **Dataset wins unless it conflicts badly** (`decide`, per figure): a missing Sangam figure is filled; a stored 0 is replaced by a non-zero figure; differences within the larger of Rs 1 lakh or 1% are left alone; a ratio within 0.5x to 2x is replaced; a ratio near a power-of-ten unit (10, 100, 1e5) is a "unit fix"; an average-net-profit figure that is about 2% of the dataset's is treated as research having stored the obligation; anything else is **held** for a person ("differs more than 2x"). A new `spent_on_projects` above 1.05x a researched `total_spent` is also held.
- **Upsert shape.** `INSERT ... ON CONFLICT (funder_id, fiscal_year)` with `coalesce(excluded, existing)` for each figure, so a null never erases. An existing row keeps its own source columns; the `notes` column records `MCA load <date>`, the earlier source, and which fields were filled or replaced.
- **Spend lines.** Each matched funder's filed project rows with `amount_spent > 0` become `funder_activity` `spend` lines with `source_key = 'mca_csr'`, `external_ref = 'mca:<line_key>'`, `flow_type = 'grant'`, `amount_basis = 'india_only'`, `recipient_country = 'IN'`, `source_type = 'registry'`. The MCA development sector maps through `sectors.CLAUSE_OF` to a Schedule VII `csr_sector` tag (an unmapped sector is reported as "left out" but the line is kept); the state, and the district when it resolves cleanly, come from the geography resolver, and a "PAN India" line takes India itself as its place. Lines sharing funder_activity's key are merged (amounts summed, the larger line's implementation mode kept, the smallest `external_ref` used), a negative outlay is not stored, and a company-year whose figures were ambiguous is left out.
- **Write order** in one transaction: upsert figures, re-key a line a revised sheet renumbered (it keeps its id), delete another source's line that holds an arriving line's key (the filing replaces it; counted as "other sources' lines the filing replaced"), delete this funder's old `mca_csr` lines that left the sheet (`STALE`), then upsert the lines. An unchanged line is left alone, so a re-run logs no write and an earlier save stays undoable.

### Linking on a save

When a funder is saved in Review, `save._link_filings` first points the funder's `not_saved` pool row at it, then calls `mca.link` in a savepoint (a failure is logged and never fails the save). `link` finds candidate filer names with a trigram search on `mca_csr_lines`, runs the same matching rules scoped to that funder, and writes only that funder's figures and lines. If any spend lines came with it, the filing also counts toward the thin-profile floor when the caller asks for that, and `sectors.sync` runs. After the save commits, a background task (`_theme_filed`) themes the funder's new lines with `themes.run(join=promotion_id)`, so they are logged under the save's own promotion and undo still reverses them first. Theming is cut off at `THEME_SECONDS = 120`; the funder is then retagged from the lines done, and what is left waits for `make csr-funder-data`.

### `themes`: activity classifier (`themes.py`)

The shared `themes.py` assigns a domain and theme to `funder_activity` lines with none, using the model named by `RESEARCH_MODEL` with structured output. It serves `csr-funder-data`, `foreign-funder-data` and the save-time theming. The taxonomy is read from `tags` (the vocabulary seeded from `backend/app/ingest/data/themes.json`, which the Import tagging code also reads), so a code the model invents never resolves.

- **Candidate lines** are India's only (`recipient_country` null or `IN`), have no theme, are not `classification_confirmed`, and carry no earlier verdict note. Each line is sent with the sector it was filed under (its Schedule VII clause, or the DAC sector an IATI activity names), which can settle a theme but never a sub-theme alone. Lines sharing kind, domain, project, partner and sector are asked once and the answer saved to all. Lines go in chunks of 50, 8 in parallel.
- **Outcomes.** A theme inside the line's inferred domain is saved with its domain. An answer that is only a domain keeps that domain (note `activity classifier: domain only`) and is never asked again. An answer in a different domain than the line's is a "domain mismatch": it replaces a domain read only from the filed clause (note `domain over the filed sector's ...`), and otherwise the line is noted `no fit`. A real "no fit" is written to `classification_note` so it is not paid for again (a line first asked without its sector is asked once more with it); the catch-all domain `others` is no answer. A failed chunk stays unthemed and is asked again next run. `REASK=1` asks once more the no-fit lines that have no domain or only the filed clause's.
- **A whole-catalog dry run never calls the model**; it only counts lines. A dry run asks the model only with `FUNDER=`.

### `retag` and the `stated` role

After saving lines, `retag` rewrites the affected funders' inferred `funder_tags` (`role = 'secondary'`, `is_inferred`, `tagged_by = 'activity-classifier'`) from all their themed lines. `STEPS=retag` does this for every funder with no model call, 500 funders per transaction.

- **Which lines count.** India grant lines (`INDIA_GRANTS`), and a research line only in a year the funder filed no complete record: `counted_line` drops research lines in a year with an `mca_csr` filing. A clause a line was filed under backs the funder's clause tag even when the line has its own theme; an unthemed, unclauseed line to a partner Sangam holds takes the partner's themes, split.
- **Share rule.** A tag is kept only when it covers at least `MIN_SHARE = 5%` of the funder's themed India spend, measured by amount when every themed line is priced and by line count otherwise (so rupees and counts never mix). A theme is a share of the themed lines; a filed clause a share of those plus clause-only lines, so many filings never crowd out a theme; a population is a share of lines (also counting the figure already in its tag note). Other taggers' rows are left as they are.
- **`stated` (migration `0081`).** A research tag (`tagged_by` `sangam-import`, `sonnet-backfill` or `activity-backfill`) that the funder's filings contradict becomes `role = 'stated'`, with `stated (was <role>)` in its note; it is shown on the profile but read by neither Funder Match nor the focus list. A funder's filings judge only when they are a complete filing (MCA) alone, or a partial one (IATI, 990-PF) with research lines, and not when thin (under 3 themed lines, or under half the weight themed). A tag backed again returns to its earlier role. Staff tags are never judged, and the undo check tolerates a tag a later retag only marked `stated`.

### `sectors`: filed-sector clause tags (`sectors.py`)

For a funder with no theme Funder Match can read, `sectors.sync` adds Schedule VII clause tags (`funder_tags`, `tagged_by = 'mca-filed-sector'`, inferred, primary) from the sectors it filed with MCA, kept on its `funder_pool` row (`signals.themes`). `CLAUSE_OF` is a fixed table from each sector name to a clause slug, or `None` for names that are no cause ("nec/not mentioned", "other", government relief funds). It is a clause, not a sub-theme, because a sector such as "education" spans many sub-themes. Once the funder has a theme, sub-theme or clause of its own (or a themed line), `sync` drops its own rows; a domain alone does not count. It runs on a save, when a pool row is linked, and as the `sectors` backfill step, which reports funders still without a theme or place (`OUT=` writes them to CSV). After an undo, `resync` restores the clauses a save's unlogged delete removed. Design notes are in `features-plans/tagging/2026-12-10-mca-filed-sector-themes.md`.

## Foreign funders: `make foreign-load` then `make foreign-funder-data`

Both foreign targets are **local only for now**: the Makefile refuses to run unless `ENV=local`, "until the production plan is agreed". The changelog lists both as unmerged. Neither runs against staging or production.

### Pass 1: `foreign-load` (`app/ingest/bulk/`)

`make foreign-load IATI=<dir> IRS=<dir> MATCHES=<csv> [APPLY=1]` runs from the host venv against the local database. It works in two passes so that a person decides every close name before anything is written:

1. Without `APPLY`, `read_iati` converts activities into spend lines and `resolve` runs `resolve_funder` on each IATI publisher, writing `MATCHES` with `use_funder_id` filled for an id, exact name or alias match, `new` when nothing matched, and **blank for a close name**.
2. With `APPLY`, `read_matches` refuses a blank, unknown or missing row, then one transaction creates or links funders, upserts lines and refills `us_foundations`.

Mechanics:

- Only IATI reporting-org types that give money are kept (Government and Multilateral map to `bilateral_multilateral`, Foundation to `private_foundation`, International NGO to `international_agency`).
- A project becomes **one `spend` line**: its lifetime total disbursed (else spent), filed under the fiscal year it started, or the year it ended if the start year has no rate (`has_rate`). Skipped activities are counted by reason (mixed currencies, no money, currency not convertible, no year with a rate).
- `india_basis` classifies India's share: `india_only` (India the only country, no region), `india_share` (a stated percentage between 0 and 100, and the amount is scaled), or `share_unknown` (no amount is kept; the line has `amount = NULL`, allowed by the `0073` CHECK). `flow_type` comes from the IATI finance-type code (`1xx` grant, `4xx` loan, `5xx` equity, `1100` guarantee, else `unknown`).
- Funders: a chosen id gets `funder_type` (only if null) and the IATI org id in `external_ids`; a refused clash is an error if the id belongs to another funder. A `new` publisher is inserted as a **placeholder** (`registry_status = 'placeholder'`, `india_csr = false`, `money_origin = 'unknown'`). Re-runs find the earlier funder by IATI id, or by same-name lines.
- Lines upsert on the table's key, only over rows already owned by `iati_d_portal`; a line whose key a researched line holds is left to it. A project re-pulled under a new title or year has its old line deleted first (`REKEYED`), and lines no longer in the files are deleted. `us_foundations` is truncated and refilled by `COPY` from the IRS index (one row per EIN that filed a 990-PF; a lookup of about 144k organisations, not funders).

### Pass 2: `foreign-funder-data`

`make foreign-funder-data DATA="<folder>" [STEPS=irs,iati,dedupe,themes,match] [FUNDER=id,id] [APPLY=1]` mounts the folder read-only into the backend container. Steps:

- **`irs`.** Funders are joined by `funders.external_ids->>'ein'`. For each tax period only the latest `object_id` is kept, so an amended return replaces the one it amends. For each return it builds one `funder_filings` row (regime `irs_990pf`, currency USD, `total_grants`, `grants_to_india`, `grants_other_countries`, `countries_count`, `assets`, and `figures.by_country` as `[grant count, USD]` per ISO country, with `XX` for an unnamed country) and one partner line per **non-US** grant. US grants are counted only in the filing's figures, because the extract lists a filer's grants abroad and only some at home. IRS e-file country codes (FIPS-based) are mapped to ISO by `countries.py`; `GB` is read as Britain unless the city is Libreville.
  - Grants with no amount, no recipient or an "individual" recipient are left out and counted. Indian recipients get a state (and district when the city resolves; districts are never created) from the province, a two-letter code, or a city table. Grants sharing a line's key (funder, year, place, purpose, recipient) are summed; the key has no country, so a recipient filed in two countries takes the larger grant's.
  - Each line converts USD to INR with `core/fx.py` at the filing's fiscal year; if there is no rate the grant is left out ("no RBI rate for the year"). `amount` is INR, `amount_original`/`currency` keep the dollars, and the notes name the rate.
  - **Write order** inside one transaction: re-key lines whose external ref changed (an amendment renumbers grants, so the existing line keeps its id and links), delete the stale lines of the years just read, upsert the lines, upsert `funder_filings`, then mark `worldwide`.
  - A research `spend` line (USD, no basis yet) within 2% of a filing's total grants, in the same or an adjacent year, is marked `amount_basis = 'worldwide'` with a note, so Funder Match stops counting it as India money.
- **`dedupe`** recomputes `duplicate_of` each run: a non-IRS grant line that repeats a filed grant (same funder, fiscal year at most one apart, the same amount: to the dollar, or within 5% in rupees) gets `duplicate_of` pointing at the filed grant. A like name (half of the shorter name's telling words in the other) settles a match; without one, only a dollar amount that a single filed grant fits does. Each filed grant is repeated by at most one line. The line is still shown but never counted.
- **`iati`** re-reads `iati_activity.csv` and updates each existing `iati_d_portal` line with its flow type, India basis, India share and amounts. It does not create lines; those come from `foreign-load`.
- **`themes`** runs the shared themer per funder (or the whole catalog).
- **`match`** re-runs Funder Match for the whole catalog; it is skipped in a dry run and when `--funder` is given (run `make match` instead).

## Foreign money model and FX conversion

Foreign amounts are stored beside the rupee value rather than instead of it (migration `0071`; `0073` adds the money-line columns):

- `funder_activity.amount` is always INR. `amount_original` and `currency` hold what the source printed; a CHECK requires both or neither, and the currency is any ISO code except INR. Which currencies convert is decided by code, not by the CHECK.
- `funders.external_ids` (a jsonb object with CHECKed keys `ein`, `uk_charity_no`, `oscr_no`, `rsin`, `iati_org_id`, `oecd_donor_code`) lets a foreign funder be found again by registry number before name. `ein` and `iati_org_id` are each unique among funders.
- `funder_filings` keeps a filer's yearly totals apart from `funder_activity` because Funder Match sums `spend` lines as India money and a worldwide total there would be counted as Indian. Its `regime` allows `irs_990pf`, `iati_org`, `uk_cc` and `annual_report`, but only `irs_990pf` is written by code in this area; the other regimes are reserved. Primary key `(funder_id, fiscal_year, regime)`; public read under RLS.
- `funder_activity` also gains `flow_type` (`grant`, `loan`, `equity`, `guarantee`, `unknown`), `amount_basis` (`india_only`, `india_share`, `share_unknown`, `worldwide`), `india_share`, `recipient_country` (ISO, `XX` when unnamed; NULL means India, which is how older lines read) and `recipient_address`.

**`core/fx.py`** converts at a fixed yearly rate per Indian fiscal year (April to March). `_TABLE` holds the RBI Handbook of Statistics annual averages for USD, GBP, EUR and JPY (JPY per 100 yen) for FY2015-16 to FY2025-26. Any other currency ECB quotes is crossed through the euro: `RBI INR per EUR / ECB units per EUR`, with ECB figures in the generated `core/fx_ecb.py`. `inr_for` returns the INR amount plus a note naming the rate, or `None` when no rate exists, in which case callers hold the amount rather than guess. `CY2024` and `TY2024` periods are filed as FY2024-25 (`fiscal_year_for`); a bare `2024` is refused.

`core/fx_ecb.py` is generated, never edited by hand. To add a year: download `eurofxref-hist.zip` from the ECB and run `python scripts/fx_ecb_rates.py eurofxref-hist.zip`. The script takes the mean of daily rates for each April-March year from FY2015 to FY2025 for every ECB currency not in RBI's set, and **omits a currency-year quoted on fewer than 95% of the year's ECB days**. (The RBI `_TABLE` is edited by hand; the script's `FIRST_FY, LAST_FY` must match its years.)

## Funder types, `india_csr` and FCRA

`0064` and `0070` put three classification fields on `funders` (see also `docs/FUNDER_TYPES.md` and `docs/FCRA.md`):

- **`funder_type`**: one of nine CHECKed values (`csr_company`, `csr_foundation`, `private_foundation`, `hni`, `intermediary`, `international_agency`, `bilateral_multilateral`, `government`, `other`); NULL means not researched. `funder_group` is a stored generated roll-up (`corporate`, `hni`, `philanthropy`, `govt`, `other`). Old labels were mapped (`corporate_csr` to `csr_company`, and so on) with unmapped ones kept in `profile.source_funder_type`; a reviewed list of slugs carries `profile.funder_type_reviewed`, which stops re-imports replacing the type. The IATI loader assigns a type only when none is set.
- **`india_csr`** (renamed from `section_135_bound` by `0070`): true when the money counts as Section 135 CSR spend, so the NGO needs CSR-1. NULL is unknown, never false. A type is not the CSR law: a US company foundation is `csr_foundation` and needs no CSR-1. Placeholders written by `foreign-load` get `false`.
- **`money_origin`**: `domestic`, `foreign`, `mixed` or `unknown` (default). It is **never inferred** from where a funder is based; Scout records it only with a cited source (kept in `profile->>'money_origin_source'`), and a research gap never turns a known value back to `unknown`. Funder Match adds an FCRA check for `foreign` and `mixed`, and the "not judged" line for `unknown`; it is a check, never a score or disqualifier. Pitch step 1 treats FCRA as a hard requirement when the match checked it.

**Status: provisional.** `docs/FCRA.md` is marked provisional (2026-11-30) pending legal review, with three open questions (an Indian office of a foreign foundation, an Indian subsidiary of a multinational giving CSR, and the 2020 bar on passing on foreign contributions to another organisation). Until answered, such funders stay `unknown`. `docs/FUNDER_TYPES.md` still says the legal rule "is still to be written", which is older than `FCRA.md`. Its mapping table for foreign source labels (Kindora, Candid, IRS) is guidance for loading foreign funders, not code.

## How it feeds Funder Match

`repositories/matching.py` reads these rows under stricter rules than the profile:

- **India grants only** (`INDIA_GRANTS`): grant or untyped flow, `india_only`/`india_share`/null basis, India or null recipient country, `duplicate_of` null.
- **One source per funder and year, ranked.** `FILED_SOURCES = ("iati_d_portal", "mca_csr", "irs990pf")`: the `SPEND` query keeps, per funder and year, only the lines of the best-ranked source present (IATI, then MCA, then 990-PF, else research). Only India grants rank, so a year of IATI loans leaves the next source standing.
- **MCA is the one complete record** (`COMPLETE_SOURCES = ("mca_csr",)`). A research line in a year the funder has an `mca_csr` spend line is not counted toward the funder's line-derived tags (`counted_line`, `_COUNTED` in the `TAGS` and `BREADTH` queries); filed lines always count.
- **Tags Match reads** are the funder's `funder_tags` with `role <> 'stated'` plus the domain, theme and clause tags of its counted India lines, minus any tag the funder holds as `stated` (`NOT_STATED`). `funder.filed` is set when it has an `mca_csr` or `iati_d_portal` India spend line.

## How it shows on the registry funder profile

`funder_facts` in `backend/app/repositories/profile_facts.py` returns the data and the Giving tab (`FunderGiving.tsx`) renders it (see [Frontend](./frontend.md)):

- **Money to India** (`FunderIndiaMoney`): `_INDIA_MONEY` sums public lines per fiscal year and source (`irs`, `iati`, `research`). Counted lines are grants only (`flow_type` null or `grant`), not duplicates, not worldwide or share-unknown, with a dated year and India or null recipient country; IATI counts only `spend` lines with `india_only` or `india_share`. The UI's **Counted** column takes one source a year, never their sum, in the order IRS filing, then IATI, then research, and the rupee figures say they use RBI rates. A latest-filing line shows India's share of total grants and how many other countries it gave in.
- **Giving by country** (`FunderCountries`): from the latest 990-PF `figures.by_country`; the US row is only grants at home that the filing lists, and `XX` reads "Country not named".
- **Projects in India** (`FunderProjects`): the 25 largest IATI projects with basis and flow-type tags and counts of loans, untyped and share-unknown projects that are not counted.
- **CSR by year** (`funder_csr_years`) and programme-spend cards are hidden for a funder with `india_csr === false` unless rows exist, so an empty card does not look like a gap.
- **Where the money went** (a domain share chart or table by year, plus a list of the top eight themes over the latest five years) and the spend map are built from the funder's CSR spend lines (`_CSR_LINES`): `mca_csr` and `research` lines only, one source a year (the MCA filing when the year has one, else research), IATI lines left out because they hold loans and worldwide totals. A line with no domain counts as "Not classified". The section appears only when there are such lines, so the filed lines the `mca` step writes and the `themes` step classifies are what fill it.
- **Partners and grantee places**: grants abroad carry their country; a research line that repeats a filed grant is marked. Grantee places use a year's IRS India grants alone when there are any, since research repeats them. The Identity card shows the type label and "India CSR funder".

## Operating notes and what is unfinished

- Funder Match is recomputed only by the `match` step of an applied `csr-funder-data` or `foreign-funder-data` run (`foreign-load` never runs it). After a scoped run (`FUNDER=`) run `make match` yourself. The changelog's deploy sequence for the retag work is: migrate, deploy, `--steps retag` dry run, apply, then `make match`; a new theme in the taxonomy needs `python -m seed.taxonomy_seed` before `themes` runs, or lines that fit it are marked no-fit and not asked again.
- Held MCA figures, skipped matches and fuzzy matches are report-only: use `OUT=<dir>` to review them. Nothing re-applies them automatically.
- **Unfinished per the changelog**: no schedule for `csr-funder-data` (#513); `foreign-load` and `foreign-funder-data` are local-only until a production plan is agreed, and are listed as unmerged; the FCRA rule awaits legal review; regimes other than `irs_990pf` in `funder_filings` have no loader.
- A research save never rewrites a filed, MCA or IATI line, so correcting such a line means re-running the bulk load, not editing in Review.

## Tests

Backend tests that pin this behaviour: `tests/test_funder_data.py` (MCA name normalisation, workbook ambiguity, `decide`, held rows, theme verdicts and tag shares), `test_mca_load.py` (crore to rupee conversion, keys that ignore amounts, an unchanged year skipped and a changed one replaced, a year split across sheets, a dry run writing nothing), `test_funder_data_run.py` (theme saves, no-fit and domain-only notes, a save's theming joining its promotion, dry runs of the model, the MCA run opening a promotion only when applied, links scoped to one funder, default steps leaving out `load`, and that an applied run matches last) and `test_funder_data_sql.py` (that the MCA and theme SQL binds against a database), `test_foreign_funder_data.py` and `test_foreign_funder_data_run.py` (IRS country codes, one line per country, dedupe pairing, India-grant rules, the filing upsert), `test_foreign_bulk.py` (fiscal years, India basis, flow type, lifetime totals), `test_foreign_load.py` (match list round trip and refusals, placeholders, apply and re-runs), and `test_foreign_money.py` (FX conversion, never guessing a missing rate). The profile cards are covered by `frontend/features/registry/profile/__tests__/FunderIndiaMoney.test.tsx`. See [Testing overview](../testing/overview.md).
