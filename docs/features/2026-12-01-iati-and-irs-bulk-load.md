# Foreign funders from bulk data: IATI projects and the IRS 990-PF list

## Context

Two bulk downloads sit outside the repo (`~/Documents/import agent/`, about 1.5 GB, not committed):

| Folder | What it is | Size |
|---|---|---|
| `iati/` | Every IATI activity with India as a recipient, from the Code for IATI datastore (`recipient-country=IN`), pulled 2026-11-25 in pages of 1,000. A `.meta.json` beside each file keeps the URL, time and sha256 | 21,096 projects (22 files); 1.3M transactions (1,309 files) |
| `irs990pf/` | The IRS e-file index, 2022–2026: one row per return filed (EIN, name, form, tax period, `OBJECT_ID`) | 3.36M returns; 144,290 EINs file a 990-PF |

What each can answer:

- **IATI**: which governments, multilaterals and foundations fund projects in India, on what, since when, roughly how
  big, and who implements them. Not exact "money to India" (1,718 projects cover several countries), not funders
  that don't publish to IATI, and not grantee NGOs reliably (implementer names are free text, often blank).
- **IRS index**: whether a US organisation is a private foundation, its EIN, and which years it filed. Nothing about
  grants, amounts or India: those are in each filing's XML, which this index only points to.

Wanted: a foreign funder's India projects show on its Sangam profile and in Ask, with the amount as reported and in
rupees; and any US foundation can be looked up by EIN.

**Depends on the unmerged foreign-money stack** (`feat/foreign-money-identity`, migration `0071`):
`funders.external_ids`, `funder_activity.amount_original` and `currency` (any ISO code), and `core/fx.py`'s rates,
RBI's for USD/GBP/EUR/JPY and ECB cross rates through the euro for 28 more.

Also unbuilt: the FCRA "not judged" line for `money_origin = unknown` (M4 of `2026-11-25-funder-types-and-fcra.md`).
Until it ships, matches with IATI funders carry no FCRA caution.

## Decision: existing tables for IATI, one new table for the IRS list

| Data | Goes to | Why |
|---|---|---|
| IATI funders (about 150) | `funders`, IATI ID in `external_ids.iati_org_id` | They are funders; profiles and Funder Match already read this table |
| IATI projects (about 11,100) | `funder_activity`, kind `spend` | The Giving tab and Ask already read it, and `formatMoney` already prints "$200,000 (about ₹1.69 crore)". No new UI |
| US 990-PF filers (144,290) | **new** `us_foundations` | 144k rows in `funders` would bury the 500 researched ones. A lookup table keeps them apart |
| IATI transactions (1.3M) | nothing | The offset-paged download repeated rows across pages (3,942 reappear on the next page), so rows were also skipped. Project totals cover what we need |

Considered and not chosen:
- **A new `iati_projects` table for all 21k projects.** It keeps everything, but nothing shows on a profile until a new
  section is built. Most projects it would add have no money spent yet or no usable year.
- **Staff-source workbooks (#492 item 5).** Scout could read them, but they can't be queried and don't show on profiles.

## What loads from IATI

| | Projects |
|---|---|
| **Loads**: a funder-type publisher, money spent or disbursed, a currency `fx.py` converts, starts FY2015-16 to FY2025-26 | **8,994** from 152 funders |
| **Also loads**: starts before FY2015-16 but ends in FY2015-16 or later, filed under its end year (decision 1) | **2,138** |
| Starts and ends before FY2015-16, where `fx.py` has no rate | 4,278 |
| No money spent or disbursed yet | 3,055 |
| Publisher is not a funder: universities, contractors, Indian NGOs reporting their own work | 2,522 |
| Blank or mixed currency, or no date | 110 |

## The mapping

**Funders.** Publisher types Government and Multilateral → `bilateral_multilateral`, Foundation →
`private_foundation`, International NGO → `international_agency`. `india_csr = false`; `money_origin` stays
`unknown` (decision 3). Matched first by
`external_ids.iati_org_id`, then by name. Name matches are listed for a person to check before the first load: Gates
and Ford are already in Sangam, under EINs.

**One `funder_activity` row per project:**

| Column | Value |
|---|---|
| `kind` | `spend` |
| `project_name` | the title; the IATI ID is appended when two of one funder's projects share a title and year |
| `partner_name` | the implementing organisation, when given |
| `amount_original`, `currency` | total disbursed, or total spent when nothing was disbursed, in the reporting currency, times the India share when one is given (decision 2) |
| `amount` | INR at that `fiscal_year`'s rate (`fx.inr_for`); the rate goes in `notes` |
| `fiscal_year` | the FY the project started (April rule); for one that started before FY2015-16, the FY it ended |
| `is_ongoing` | from the IATI activity status |
| `notes` | IATI ID, status, DAC sector, India share, the rate, and "lifetime total" |
| `source_key`, `source_name` | `iati_d_portal`, "IATI via d-portal" |
| `source_url` | the project's d-portal page, built from its IATI ID |
| `fetched_at`, `as_of` | the download time from `.meta.json`; the project's start and end dates as reported |

**Trade-off:** a project's whole amount sits in its start year. A 2018–2023 project of $5M shows as
"FY2018-19: $5M (about ₹35 crore)". Yearly figures would need a clean transaction pull.

## `us_foundations`

One row per EIN that filed a 990-PF in any index year: `ein`, `name` (latest), `latest_tax_period`, `tax_years`
(every year it filed), and `object_id` and `xml_batch_id` of the latest filing, so its XML can be fetched later.
Read-only to everyone signed in (RLS), and a line in Ask's `catalog.py`, which is a security decision to sign off.
A Sangam funder whose `external_ids.ein` matches gets "US private foundation · files 990-PF" from it.

## Steps

1. **Migration**: the `us_foundations` table with RLS. Nothing else changes in the schema.
2. **Load script** (`scripts/load_foreign_bulk.py`, given the folder): it finds or creates the funders, deletes the
   `iati_d_portal` rows and loads them again, and refills `us_foundations`. Safe to re-run; prints counts only.
3. **Ask**: `us_foundations` in `catalog.py`. `funder_activity` and `funders` are already there.
4. **Check**: the Giving tab for Gates, BMZ and Sweden; Ask "who funds health in India?" and "is the Ford Foundation
   a private foundation?"; one Funder Match run.

## Decisions (2026-12-01)

1. **Projects that started before FY2015-16 are filed under their end year** when it falls in FY2015-16 to FY2025-26.
   UNOPS "Alliance of Civilizations" (Dec 2008 – May 2018, $37.8M) shows as FY2018-19, "$37.8M (about ₹264 crore)".
   This adds 2,138 projects. The 4,278 that ended before FY2015-16 stay out.
2. **A multi-country project is multiplied by India's share.** Gender at Work's "Power Up Programme" (2020, $1.35M,
   nine countries, India 6%) is stored as $81,180, about ₹60 lakh, with "6% of $1,352,996" in notes. With no
   share given, the full amount is stored.
3. **`money_origin` stays `unknown`**: a guessed origin would put a wrong FCRA line on a real NGO's match, so Scout
   sets it with a source. Today `matching/rules.py` adds the FCRA item only for `foreign` or `mixed`, so an `unknown`
   IATI funder such as BMZ shows no FCRA caution. The "not judged" line for `unknown` is unbuilt M4 work in
   `docs/features/2026-11-25-funder-types-and-fcra.md`, which waits on `docs/FCRA.md`.
4. **Funder Match counts IATI rows** like any other spend line. Gates's 1,147 India projects become evidence for a
   health NGO's match.

## Later

- 990-PF grants to Indian recipients: stream the 2025 XML batches, keep grants whose recipient country is India,
  and load them as `spend` rows for the foundations they name.
- A clean, per-activity transaction pull for yearly IATI figures.
