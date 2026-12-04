---
type: architecture
title: Funder data pipelines (CSR, foreign, filings)
description: How Sangam bulk-loads funder data outside Import and Scout. Covers the India CSR (MCA) load, the IATI and IRS 990-PF foreign loads, activity theming, RBI/ECB currency conversion, the foreign money columns, funder types and FCRA, and how these rows show on the registry funder profile.
tags: [funder-data, csr, mca, iati, irs-990pf, fx, fcra, funder-types, ingest, registry-profile]
verified:
  - by: openwiki/0.7.2
    at: 2026-12-04T09:10:24.969Z
sources:
  - id: openwiki-source-9e68154c86e9b9ed05177a51
    resource: repo://backend/app/core/fx_ecb.py
  - id: openwiki-source-0ae4885bc7445ca44dab063d
    resource: repo://backend/app/core/fx.py
  - id: openwiki-source-b9a20543b162cacdf91da26d
    resource: repo://backend/app/ingest/bulk/foreign.py
  - id: openwiki-source-76531686685b214afdff60b7
    resource: repo://backend/app/ingest/bulk/load.py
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
  - id: openwiki-source-fb41d771bdca0efc6df9cb62
    resource: repo://backend/app/ingest/funder_data/mca.py
  - id: openwiki-source-fc6752d7cff43043caf2cff8
    resource: repo://backend/app/ingest/funder_data/themes.py
  - id: openwiki-source-3abf34cc8ec9bdd9fd5c27d3
    resource: repo://backend/app/repositories/matching.py
  - id: openwiki-source-99918b924a58bd1535f3e9f7
    resource: repo://backend/app/repositories/profile_facts.py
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
generated: { by: "openwiki/0.7.2", at: "2026-12-04T09:10:24.969Z" }
---

# Funder data pipelines (CSR, foreign, filings)

Besides the researched path (Scout research, then Review and promote; see [Sangam Import and Scout](./sangam-import-scout.md)), Sangam fills funder tables from **bulk sources**: a government workbook of Indian CSR returns, the IATI aid registry, and the US IRS Form 990-PF e-file data. These loads are run by hand through `make` targets, they are dry runs unless told otherwise, and they feed [Funder Match](./funder-match.md) and the registry funder profile. The tables and constraints they rely on are described in [Data and migrations](./data-and-migrations.md).

## The three load families

| Target | Code | Source | Writes |
|---|---|---|---|
| `make csr-funder-data` | `backend/app/ingest/funder_data/csr.py` (steps `mca`, `themes`, `match`) | `CSRAnalytics-Report-FY-2014-2025.xlsx` in the `staff-sources` storage bucket (MCA, `mcacdm.nic.in/csr-data`) | `funder_csr_years`, theme columns on `funder_activity`, inferred `funder_tags` |
| `make foreign-load` | `backend/app/ingest/bulk/load.py`, `bulk/foreign.py` | A folder of IATI `activity_*.csv` (with `.meta.json`) and a folder of IRS `index_<year>.csv` | `funders` (matched or placeholder), `funder_activity` spend lines (`source_key = 'iati_d_portal'`), `us_foundations` |
| `make foreign-funder-data` | `backend/app/ingest/funder_data/foreign.py` (steps `irs`, `iati`, `dedupe`, `themes`, `match`) | A folder holding `irs990_returns.csv`, `irs990_grants.csv`, `iati_activity.csv` | `funder_activity` partner lines (`source_key = 'irs990pf'`), `funder_filings`, `duplicate_of` marks, IATI basis fields |

`funder_data/__init__.py` states the convention: one make target per source, and `themes.py` serves all of them. Every one of these targets already needs the funder to exist in Sangam, except `foreign-load`, which can add placeholders.

```mermaid
flowchart TD
    MCA["MCA workbook in staff storage"] --> CSRSTEP["csr-funder-data: mca step"]
    CSRSTEP --> CY["funder_csr_years"]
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
    THEMES["themes step: model classifies lines"] --> TAGS["activity themes and inferred funder tags"]
    CY --> MATCH["Funder Match re-run"]
    TAGS --> MATCH
    PART --> MATCH
    PROFILE["Registry funder profile"] -.reads.-> CY
    PROFILE -.reads.-> PART
    PROFILE -.reads.-> FILE
    PROFILE -.reads.-> SPEND
```

The diagram shows each load's input, the tables it writes, and the two consumers: Funder Match and the registry profile.

## How rows are written (and what these loads do not use)

These loads write **with their own fixed SQL**, not through the Import writer (`catalog/writer.py`, `writer_funder.py`, `writer_org.py`) that Review and promote use. The one shared piece of Import machinery is the undo log, plus the funder matcher in `foreign-load`:

- **Dry run by default.** Without `--apply` (make: `APPLY=1`) nothing is saved. `csr.py` also skips the Funder Match step in a dry run; `foreign.py` prints "Dry run: nothing was written."
- **Logged, so staff can undo.** Each write step opens a promotion with `undo.start(conn, None, "<load name> <step>", None)` (for example `csr-funder-data mca`, `foreign-funder-data irs`) and closes it with `undo.finish`. Triggers on the logged tables record each row into `catalog_writes` while the promotion is open, and a step that wrote nothing leaves no promotion behind. `funder_csr_years` and `funder_activity` are in the undo-logged set. The theme step's deletion of inferred `funder_tags` is the exception: the code notes that a delete is not logged, because the next run writes a tag back if it still earns it. `foreign-load` does not open a promotion.
- **Provenance on every row.** Written rows carry `source_name`, `source_url`, `fetched_at` and `as_of`. `funder_activity` lines add `source_key` (`irs990pf`, `iati_d_portal`; research saves are labelled `research` by migration `0073`/the Import writer) and `external_ref`, the source's own id (an IATI activity id, or an IRS `object_id:grant_no`). `(source_key, external_ref)` is a unique index where `external_ref` is set, which is what makes re-runs update lines in place and keep their ids (so Ask citations stay valid).
- **Bulk lines outrank research lines.** `catalog/writer.py` names `OFFICIAL_SOURCES = ("irs990pf", "iati_d_portal")`; when a research save hits a line whose key one of those sources already holds, `writer_funder._write_activity` returns `kept` ("the line is irs990pf's own") instead of rewriting it. In the other direction, both bulk loaders leave a line alone when a researched line already holds its key.

## India CSR (MCA): `make csr-funder-data`

`csr.py` runs `mca`, `themes` and `match` in order (`STEPS=` selects a subset; `FUNDER=<id>` limits the first two; `ORG=<slug>` limits the match re-run; `OUT=<dir>` writes `mca_held.csv` and `mca_skipped.csv`). It is run through docker compose with no environment gate. Per the changelog it is run by hand; **a schedule is not built and waits on #513**.

**`mca.py`** reads the workbook from storage (it exits if the object is missing), builds `(normalised company name, FYyyyy-yy) -> figures`, and fills `funder_csr_years` for funders Sangam already holds. Key rules:

- **Reading.** Figures repeat on every project row. A company-year with two different sets of the first three figures is dropped as ambiguous; when only the local-area spend differs (a filing under two RoCs), the larger is kept. Years not shaped like `FYyyyy-yy` are ignored. Workbook amounts are in crore and converted (`CR = 10_000_000`).
- **Matching a funder to a company.** `match_funders` uses the funder's own name first, then its aliases and `funder_pool` names. It *skips* (and reports) a funder that matches several companies in the same year, a foundation (name contains FOUNDATION/TRUST/SOCIETY/CHARITABLE) matched only to a parent company, and any company claimed by more than one funder.
- **Dataset wins unless it conflicts badly** (`decide`, per figure): a missing Sangam figure is filled; a stored 0 is replaced by a non-zero figure; differences within the larger of Rs 1 lakh or 1% are left alone; a ratio within 0.5x to 2x is replaced; a ratio near a power-of-ten unit (10, 100, 1e5) is a "unit fix"; an average-net-profit figure that is about 2% of the dataset's is treated as research having stored the obligation; anything else is **held** for a person ("differs more than 2x"). A new `spent_on_projects` above 1.05x a researched `total_spent` is also held.
- **Upsert shape.** `INSERT ... ON CONFLICT (funder_id, fiscal_year)` with `coalesce(excluded, existing)` for each figure, so a null never erases. An existing row keeps its own source columns; the `notes` column records `MCA load <date>`, the earlier source, and which fields were filled or replaced.

**`themes.py`** assigns a theme to `funder_activity` lines with none, using the model named by `RESEARCH_MODEL` with structured output. It is shared with `foreign-funder-data`.

- Candidate lines are India's only (`recipient_country` null or `IN`), unthemed, not `classification_confirmed`, and not already marked "activity classifier: no fit". Lines are sent in chunks of 50, 8 in parallel.
- The allowed taxonomy (domain > theme > sub-theme, plus populations) is read from `tags` in the database, so a code the model invents never resolves. A theme in a different domain than the line's inferred domain is counted as a mismatch and left open; a real "no fit" is written to `classification_note` so it is not paid for again. A failed chunk stays unthemed and is asked again next run.
- After saving lines, `retag` rewrites the affected funders' inferred `funder_tags` (`role = 'secondary'`, `is_inferred`, `tagged_by = 'activity-classifier'`): a tag is kept only when at least `MIN_SHARE = 5%` of the funder's themed India grant lines carry it (populations also count the figure already noted on the tag), and dropped otherwise. Funder Match reads these tags.
- **A whole-catalog dry run never calls the model**; it only counts lines. A dry run asks the model only with `FUNDER=`.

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

## How it shows on the registry funder profile

`funder_facts` in `backend/app/repositories/profile_facts.py` returns the data and the Giving tab (`FunderGiving.tsx`) renders it (see [Frontend](./frontend.md)):

- **Money to India** (`FunderIndiaMoney`): `_INDIA_MONEY` sums public lines per fiscal year and source (`irs`, `iati`, `research`). Counted lines are grants only (`flow_type` null or `grant`), not duplicates, not worldwide or share-unknown, with a dated year and India or null recipient country; IATI counts only `spend` lines with `india_only` or `india_share`. The UI's **Counted** column takes one source a year, never their sum, in the order IRS filing, then IATI, then research, and the rupee figures say they use RBI rates. A latest-filing line shows India's share of total grants and how many other countries it gave in.
- **Giving by country** (`FunderCountries`): from the latest 990-PF `figures.by_country`; the US row is only grants at home that the filing lists, and `XX` reads "Country not named".
- **Projects in India** (`FunderProjects`): the 25 largest IATI projects with basis and flow-type tags and counts of loans, untyped and share-unknown projects that are not counted.
- **Partners and grantee places**: grants abroad carry their country; a research line that repeats a filed grant is marked. Grantee places use a year's IRS India grants alone when there are any, since research repeats them.
- **CSR by year** (`funder_csr_years`) and programme-spend cards are hidden for a funder with `india_csr === false` unless rows exist, so an empty card does not look like a gap. The Identity card shows the type label and "India CSR funder".

Funder Match reads the same data under stricter rules: India grants only (`INDIA_GRANTS` in `repositories/matching.py`: grant or untyped, `india_only`/`india_share`/null basis, India or null country, `duplicate_of` null) and one source per funder and year (`ONE_SOURCE`: IATI when it counts any, else research).

## Operating notes and what is unfinished

- Funder Match is recomputed only by the `match` step of an applied `csr-funder-data` or `foreign-funder-data` run (`foreign-load` never runs it). After a scoped `foreign-funder-data` run (`FUNDER=`) run `make match` yourself.
- Held MCA figures and skipped matches are report-only: use `OUT=<dir>` to review them. Nothing re-applies them automatically.
- **Unfinished per the changelog**: no schedule for `csr-funder-data` (#513); `foreign-load` and `foreign-funder-data` are local-only until a production plan is agreed, and are listed as unmerged; the FCRA rule awaits legal review; regimes other than `irs_990pf` in `funder_filings` have no loader.
- A research save never rewrites a filed or IATI line, so correcting such a line means re-running the bulk load, not editing in Review.

## Tests

Backend tests that pin this behaviour: `tests/test_funder_data.py` (MCA name normalisation, workbook ambiguity, `decide`, held rows, theme verdicts and tag shares), `test_funder_data_run.py` and `test_funder_data_sql.py` (runner flow and that the MCA and theme SQL binds against a database), `test_foreign_funder_data.py` and `test_foreign_funder_data_run.py` (IRS country codes, one line per country, dedupe pairing, India-grant rules, the filing upsert), `test_foreign_bulk.py` (fiscal years, India basis, flow type, lifetime totals), `test_foreign_load.py` (match list round trip and refusals, placeholders, apply and re-runs), and `test_foreign_money.py` (FX conversion, never guessing a missing rate). The profile cards are covered by `frontend/features/registry/profile/__tests__/FunderIndiaMoney.test.tsx`. See [Testing overview](../testing/overview.md).
