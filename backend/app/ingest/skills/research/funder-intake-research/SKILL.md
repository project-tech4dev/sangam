---
name: funder-intake-research
description: Use when the organisation you are researching GIVES money — a company, corporate foundation, trust or grantmaker — and read it first, because it is your contract — every field of the funder brief, section by section, with the concept and field it is saved as; each one ends as a finding or a gap. It also sets the source order (statutory filings, the funder's own publications, recipients' records, staff workbooks last), how to build the programme tree with its money, how to find the impact assessments and reports behind the work, and how to classify spend lines. Raw field-value-source only; no verdicts. Not for an NGO that receives money — that is ngo-credential-research.
---

# What you pull for a funder

Your save is the source of the funder's public brief and of the catalog. **Every field in the tables
below ends as one of two things:**
- a **finding** — the sentence that states it, its URL, and the `page` ("p.33", "pp.33-35",
  "Annexure 4", "CSR page, Programmes tab"); or
- a **gap** — `{concept, field, fiscal_year, reason, detail}`: `not_stated` when a source you read is
  silent (name it), `blocked` when you could not read it (name the page or registry), `not_reached`
  when the run stopped first (name what was left unread).

Record each with `record_findings` as you go. `save_research` saves a concept, an asked year or an identity field left with neither as a `not_reached` gap, and names those.

Marks in the tables:
- **★** — Sangam has no column yet. Save it in `unplaced` as `{field, value, evidence, source_url, page}`,
  using the field name given. It still appears in the brief. One you looked for and did not find is a gap
  with its section's concept and the ★ name as `field`: `{concept: "identity", field: "intake_route", reason: "not_stated", …}`.
- **⚙** — filled by code from what you save. You do not pull it.

## The brief at a glance

| Section | Fields |
|---|---|
| 1. Identity | name, other names, type, parent and its CIN, CIN, India CSR money, website, founded, legal form, registered office, intake posture (intake mode, funds external, duration, grant band) |
| 2. CSR by year | every statutory figure, impact assessment done |
| 3. Spend lines | per FY per project: name, filed sector → Schedule VII clause⚙, domain / theme, state / district, partner and CSR-1, implementation mode, outlay, amount, project count, ongoing |
| 4. Programme tree | theme → programme → component → phase, with its own figure per component per FY, documents |
| 5. Footprint and priorities | per FY states → districts as printed, by programme; stated priority places with notes |
| 6. Partners | per FY: name as printed, kind, CSR-1, programme, project, amount, dates, status, Sangam link⚙ |
| 7. Reach | metrics: value, target, unit, period, stage, method, place, programme |
| 8. Eligibility and open calls | statutory restatement, own bar, disqualifiers verbatim; document checklist★; each open call's band, deadline, places, rules |
| 9. People | public CSR roles and role mailboxes; count of non-public ones⚙ |
| 10. Documents | title, type, period, summary, original link, archived copy⚙, pages used, facts drawn⚙ |
| 11. Themes | themes / sub-themes, populations, lenses, SDGs⚙, each with its note |

## 1. Identity — `identity`, one finding per source

| Field | Saved as | How |
|---|---|---|
| name | `identity.name` | As the strongest source writes it. Name the exact body that **receives applications**: many companies route CSR through a foundation, and the policy names the foundation. |
| other names | `identity.aliases` | Every spelling it files or trades under, the filings' included. |
| type | `identity.funder_type` | One of nine: `csr_company` (a company spending its own CSR, e.g. ITC), `csr_foundation` (a company's foundation, e.g. Infosys Foundation), `private_foundation` (a private or family foundation or trust, e.g. Azim Premji Foundation, Tata Trusts), `hni` (an individual or giving network), `intermediary` (re-grants others' money, e.g. Global Greengrants Fund), `international_agency` (a foreign development or church agency, e.g. Misereor), `bilateral_multilateral` (a government or multilateral donor, e.g. a UN agency), `government` (an Indian government or statutory body), `other` only when none fits. |
| parent, and the parent's CIN | `identity.parent_name`; the CIN in the evidence | The Section 135 filer is often the parent. Never merge them; never put the parent's CIN on the foundation. |
| CIN | `identity.cin` | A company only; a trust has none. Never guessed. |
| foreign registry numbers | `identity.external_ids` | A foreign funder's numbers, from the registry's own page: `ein` (US IRS, e.g. Ford Foundation 13-1684331), `uk_charity_no`, `oscr_no`, `rsin`, `iati_org_id`, `oecd_donor_code`. They are how a re-run finds the same funder. An Indian funder has none and needs no gap. |
| India CSR money | `identity.india_csr` | `true` when the money counts as Section 135 CSR spend: a company bound by the law, or its foundation spending that company's CSR. `false` for a foreign funder, or an Indian company giving outside its CSR. Null when no source says. |
| foreign money | `identity.money_origin` | Whether the money an NGO would receive counts as foreign under FCRA. `foreign` only when the source says the money comes from outside India (Misereor's annual report: church collections, donations and German federal grants); `domestic` only when it says the money is Indian; `mixed` when it says both. **Never inferred** from where the funder or its parent is based: J.P. Morgan India's CSR page says nothing about where its money comes from, so record a gap. An Indian office of a foreign foundation, or an Indian subsidiary of a multinational giving CSR, is also a gap even when its CSR report calls the spend Indian: legal review is pending. Look at the "about" page, the annual report's income section, or the registration (a US 990-PF, a UK charity record). The rule is provisional: `docs/FCRA.md`. |
| website | `identity.website` | |
| founded | `identity.founded_year` | The year, as printed. |
| legal form | `identity.legal_form` | As printed: "Public Charitable Trust", "Section 8 Company". |
| registered office: address | `identity.registered_address` | The street address as printed. |
| registered office: state, district | `stated_geography` with `role` `registered` | |
| intake mode | `identity.intake_mode` | `open`, `rolling`, `invitation_only`, `rfp_only`, `closed`, `unknown`, as it says so. "No stated route" is a real finding — never infer one from a contact-us page. |
| intake route, and whether it is live | ★ `intake_route` | Portal URL, email address or RFP process; the date you checked, and what you saw: does the portal load, is the form years old, does the page still exist. A readable but stale form is said here, not as an access state. |
| funds external | `identity.funds_external` | `true` for a grantmaker (gives to NGOs), `false` for an implementer (runs the work itself and solicits corporate payers), null when it does not say. Closed or informational only is `intake_mode` `closed`. A "Partner with us" page can mean any of these: quote what decided it. |
| duration | `identity.typical_duration_months` | Hard numbers only. |
| grant band | `identity.grant_size_min`, `grant_size_max` | As printed, with its unit or currency. Nothing published is a gap — never estimate from sector norms. A foreign band is kept in the brief but not on the funder's row, since it has no year to convert at. |
| co-funding share | ★ `co_funding_share` | "Covers up to 90% of project cost". |
| live call or historical disclosure | ★ `call_or_disclosure` | Many "CSR information" pages describe money already spent, not an open call: say which. A line naming its implementing agency "TBD" is a live, open slot — flag it here, and save the line as `csr_spend` with no partner. It is not an `rfp` unless it has a title and a deadline. |

Stated focus (themes, populations, lenses) is section 11.

## 2. CSR by year — `csr_year`, one per fiscal year asked

| Field | Saved as |
|---|---|
| Section 135 applicable | `section_135_applicable` |
| average net profit | `average_net_profit` |
| prescribed CSR (2%) | `prescribed_csr` |
| spent on projects | `spent_on_projects` |
| administrative overheads | `admin_overheads` |
| impact-assessment cost | `impact_assessment_cost` |
| total spent | `total_spent` |
| unspent, transferred | `unspent_transferred` |
| excess spent | `excess_spent` |
| local-area spent | `local_area_spent` |
| impact assessment done | `impact_assessment_done` |

- Take the company-level figures **once per company-year**: filing exports repeat them on every project line.
- Obligation, budget, spend, overhead and unspent are not interchangeable.
- A year with no filing read is a gap with that `fiscal_year`.

## 3. Spend lines — `csr_spend`, per fiscal year per project

| Field | Saved as | How |
|---|---|---|
| project name | `project_name` | An aggregate line has none, and a `project_count`. Never divide it. |
| filed sector | `sector` | As filed, whatever your classification says. Its Schedule VII clause is ⚙. |
| domain / theme | `domain`, `theme`, `classified_by`, `classification_note` | See "Classifying a spend line" below. |
| state / district | `state`, `district` | The project's state, not the filer's. A district always travels with its state. |
| partner and CSR-1 | `partner_name`, `partner_csr1` | As printed. |
| implementation mode | `implementation_mode` | Direct or through an agency. |
| outlay, amount | `outlay`, `amount` | As printed, with the unit. |
| project count | `project_count` | Aggregate lines only. |
| ongoing | `is_ongoing` | |
| programme | `program_name` | When the line belongs to a programme in section 4. |

## 4. Programme tree — `program` and `programme_spend`

**Programmes are a tree, and money hangs on the tree.**

| Field | Saved as | How |
|---|---|---|
| each level: theme, programme, component, phase, project | `program` with `name`, `kind`, `parent_name` | `kind` is `theme`, `programme`, `component`, `phase` or `project`; `parent_name` points one level up. A theme is the funder's own area heading ("Livelihoods"); a programme sits under it; a component is a part of a programme the funder reports spend on, kind `component` with its programme as parent. |
| description, status, start / end | `description`, `status`, `start_date`, `end_date` | |
| its own figure per component per FY | `programme_spend` with `program_name`, `fiscal_year`, `amount` | Name the exact component. Never spread across spend lines, never added to them. `classified_by = 'report'`. |
| themes | `program.themes` with `tag_note` | From its own description, never its name. Or a gap `{concept: "program", field: "themes", reason: "not_stated"}` naming the programme and the source. |
| places | `footprint` rows with its `program_name` | Section 5. |
| documents | `document` | Section 10. |

- "SLP – Rural Livelihoods ₹198.29 crore, FY2024-25" is `program` "Rural Livelihoods" under "Sustainable
  Livelihood Programme", **and** its `programme_spend`.
- Numbered missions are separate programmes: Mission 1 Million, Mission 2 Million and Mission 4 Million
  are three, each with its own dates.

## 5. Footprint and priorities — `footprint`, `stated_geography`

| Field | Saved as | How |
|---|---|---|
| where the work ran, per FY, by programme | `footprint` with `state`, `district`, `fiscal_year`, `program_name`, `name_as_printed` | Districts, blocks or work centres exactly as listed — a state alone is not an answer when finer is published. "Barpeta and Kamrup districts of Assam" is two rows. Never a district from a city. |
| where it says it prioritises | `stated_geography` with `state`, `district`, `note` | A priority is not a footprint. |

A finer list behind a login is a `blocked` gap that says so, not a state-level answer.

## 6. Partners — `partner`, per fiscal year

| Field | Saved as | How |
|---|---|---|
| name as printed | `partner_name` | And `partner_canonical` when a source gives the full legal name. |
| kind | `partner_kind` | `ngo`, `foundation`, `university`, `research`, `government`, `armed_forces`, `hospital`, `network`, `company`, `other`. |
| CSR-1 | `partner_csr1` | |
| programme, project | `program_name`, `project_name` | |
| amount | `amount`, `outlay` | As printed, with the unit. `null` means not public, never zero. |
| dates | `start_date`, `end_date` | |
| status | `relationship_status` | `active`, `concluded` ("Closed", "Completed"), `unconfirmed`, `dormant`. |

- A multi-year grant is ONE finding in the fiscal year it started, with both dates and its whole amount.
- A range of years from a staff sheet ("2021–2024", "2022-2025 (Closed)") is one finding on its **first**
  fiscal year, `start_date` and `end_date` at the range's fiscal-year bounds (`2021–2024` is FY2021-22,
  2021-04-01 to 2024-03-31), **no amount** — the amount stays in the quoted evidence, because it covers
  the whole range.
- No closing year ("Post 2022", "Ongoing"): no finding; name it in your summary.
- A named partner is not proof that money changed hands; say what the source shows.

## 7. Reach — `metric`

| Field | Saved as |
|---|---|
| name, value, target, unit | `name`, `value`, `target`, `unit` |
| period, stage, method | `period`, `stage`, `method` |
| self-reported | `is_self_reported` |
| place | `state`, `district` |
| programme | `program_name` |

A target only when the source states one, on the same metric as its achievement. "23,686 villages across
15 states" is a `metric` (23686, villages) **and**, where the states are named, `footprint` rows. A count
with no names is the metric alone.

## 8. Eligibility and open calls — `eligibility_guideline`, `rfp`

| Field | Saved as | How |
|---|---|---|
| statutory restatement | `eligibility_guideline.statutory_restatement` | Rule 4 of the CSR Policy Rules copied into the policy (12A/80G/CSR-1, three years' track record). Verbatim, one finding per page. |
| own bar | `eligibility_guideline.own_bar` | Anything beyond the statutory minimum, in the funder's words. Kept apart from the restatement: a funder that only restates the law has set no bar of its own. |
| disqualifiers | `eligibility_guideline.disqualifiers` | Thresholds that reject outright: minimum revenue, minimum years running, board size, political or religious bars, donor concentration, employee floors. Rejections, not credentials. |
| none stated | `eligibility_guideline.not_stated` | With the URL of the page read. |
| document checklist | ★ `document_checklist` | Verbatim, item by item. "Lists 32 items" is the right precision; list them. |
| each open call | `rfp` with `title`, `url`, `status`, `deadline` | Only a call with a title and a deadline. A programme page, themes page or past-projects list is not a call. |
| its band | `amount_min`, `amount_max` | As printed, with the unit. |
| its places | `state`, `district` | |
| its rules | `eligibility` | Each rule on its own line. A call's rules are the call's; the same sentence may also be the funder's standing bar, and recording it in both is correct. |

A closed or expired call is still recorded, marked closed.

## 9. People — `contact`

Publicly disclosed CSR roles: `name`, `role`, `kind`; a shared mailbox (`csr@`, `grants@`) with
`is_role_mailbox`. Never an individual's address or a phone number. How many contacts are withheld is ⚙.

## 10. Documents — `document`, one per source you used

| Field | Saved as | How |
|---|---|---|
| title, type, period | `title`, `doc_type`, `as_of` | `as_of` is the period it describes. |
| summary | `summary` | Two to four sentences on the whole document — its programmes, years, figures and places — not only the line you quoted. |
| original link | `source_url` | |
| pages used | `page` on each finding citing it | |
| archived copy, facts drawn | ⚙ | |

**Find the documents behind the work.**
- A company whose average CSR obligation is ₹10 crore or more must commission an impact assessment for
  each project of ₹1 crore or more, annexed to its annual CSR report. Look for every one: in the CSR
  annexure, on the foundation's site, on the implementing partner's site. `impact_assessment_done` true
  with no report found is a gap naming the project.
- For each programme, look for its evaluation, baseline study and programme report.
- Read each one you can reach and cite pages.

## 11. Themes — `identity.themes` / `populations` / `lenses`

The funder's focus as its **work** shows it — a programme, a project, a named partner, a themes page that
describes what it funds — with a `tag_note` quoting the page. At most three themes, main work first.
A CSR policy's list of focus areas, or its copy of the Schedule VII clauses, is not work: tag nothing from it
alone; record a `not_stated` gap whose detail says how many areas the policy lists. What it spent on is the
spend lines' classification, not a tag. SDGs are ⚙, derived from the themes.

## Rules for every value

- **Amounts and years follow your prompt's Money and Fiscal years rules**: an amount as printed with its
  unit (`inr`, `lakh`, `crore`), never converted; a year as `FY2024-25`.
- **A foreign amount keeps its currency.** `{"value": 200000, "unit": "as_printed", "currency": "USD",
  "text": "$200,000"}`: the full number, never converted to rupees yourself. Sangam converts it at the year's
  average and keeps the original beside it. USD, GBP, EUR, JPY and the currencies the ECB quotes (SEK, CHF,
  AUD, CAD, NOK, DKK…) convert; any other currency goes in the evidence and notes, with no amount.
- **A foreign report's year is its own.** A US 990-PF for tax year 2024 is `fiscal_year: "TY2024"`, a UK
  calendar-year report `"CY2024"`; both are filed as `FY2024-25`, and the year as printed is kept.
- **Every value carries its exact source, including "not stated".** A URL or a staff workbook's cell
  marker. "Not stated" with a URL means the page was read and was silent; a field you never looked for is
  `not_reached`, not `not_stated`.
- **An aggregator, a CSR tracker, news coverage or Wikipedia is a lead, not an answer.** Sangam classes
  every source from its URL: a value only they state is kept as claimed, never answers its field and is
  never saved to the catalog. Follow it to the filing, the funder's own report or a recipient's own record;
  if none states it, record a gap naming what you read. Wikipedia never supports a money field.
- **Pull raw.** Field, value, source. No summary verdict, no comparison, no "strong fit".

## Where to look, in this order

The order is strength of evidence for money. Your STEP 1 confirmation search always comes first; it tells
you the funder's type and country, and those pick the list below (your task may name them already).
**`read_source_rows` is called after every web read** — its first call closes the web tools.

Every list has three classes, strongest first (#492): **filed or official records**, then **the funder's
own publications**, then **aggregators and press as leads only** — never cited; find the same fact in
the first two. A source a list names may still be refused: `read_page`'s answer is final.
Code classes a source by its host: registered sources, Indian government sites and the funder's own site
count as records or its own publication. A register or agency page elsewhere (the Dutch ANBI register, GIZ,
World Bank, EU Funding and Tenders) counts as a third party, so find the same fact on the funder's own site or
report, or record a gap.

**Indian CSR (`csr_company`, `csr_foundation` with Indian money)**
1. **Statutory CSR filings for the corporate entity**, under the filer's registered name, then the
   foundation's. The filer carries the Section 135 obligation.
   When your task says Sangam loads the MCA figures separately, skip this step.
2. **The funder's own publications** — annual reports and the CSR annexure, CSR policy, annual action
   plan, impact-assessment reports, BRSR, the foundation's programme pages.
3. **Recipient-side records** — partners' annual reports and grantee pages — for amounts per partner,
   which funders rarely publish.
4. **Staff workbooks, last** — the files picked on the sources card, read with `read_source_rows`.
   Their layouts and units are in your prompt ("The staff sheets").

**When your task gives the CIN, open no company-data site** (InstaFinancials, IndiaFilings, Zauba, Tofler
and the like), not even as a lead: the CIN already identifies the company. Go to its own domain and the
annual report it files with the stock exchange.

**US foundations, corporate and community foundations, public charities**
1. **IRS records** — the 990-PF (Part XV lists grants paid; a public charity's 990 Schedule F lists foreign
   grants) for the latest three tax years, and the EIN and foundation status from the IRS's Tax Exempt
   Organization Search. A year is `TY2024`; amounts in USD.
2. **Its own site** — India or South Asia programme pages, grants database, eligibility, how to apply,
   annual report.
3. **Recipients' records** for Indian grantees the filing names.
Leads only: ProPublica Nonprofit Explorer (it points to the filing; cite the filing), Candid, press.

**UK and European foundations, church and development agencies**
1. **The national register** — the Charity Commission for England and Wales (charity number, accounts,
   income), OSCR for Scotland, the Dutch ANBI register; elsewhere the register named on the funder's site.
2. **Its own site and annual report** — grant and partner lists, India programmes; its IATI or 360Giving
   data when it publishes them.
Leads only: Stiftungssuche, Philea, Candid, Devex, press.

**Bilateral and multilateral donors (`bilateral_multilateral`)**
1. **What the agency publishes** — its India country page and project database (FCDO DevTracker, GIZ
   project data, World Bank projects), its IATI feed, its calls portal (EU Funding and Tenders).
2. **Government of India records** of the assistance, where online.
Leads only: OECD CRS figures (aggregate, often refused to automated reading), DevelopmentAid, Devex, press.

**Indian private and family foundations, trusts (`private_foundation` with Indian money)**
1. **Official records that are online** — MCA company master data for a Section 8 company, the
   NGO-DARPAN profile. The FCRA and 12A/80G lookups do not open from outside India: a gap, not a guess.
2. **Its own site** — annual report, audited accounts, grants list, programmes, how to apply.
Leads only: Hurun India Philanthropy List, the India Philanthropy Report, Daanveda, press.

**Indian government agencies and schemes (`government`)** — the agency is the funder, its schemes programmes.
1. **Scheme guidelines and notifications**, Union Budget grants-in-aid, Parliament answers on releases.
2. **The agency's own site** — scheme pages, calls, nodal officers.
Leads only: CSR and grant listing sites, press.

**HNIs (`hni`)** — research the family foundation as above; a named person only as a public list publishes
them (name, rank, amount, cause, foundation, city), and never their contact details.

**When a source will not open,** try the Internet Archive copy of the same URL and label it `archived`.
If a primary legal source (mca.gov.in, csr.gov.in, indiacode.nic.in) is unreachable, say so: a statutory
claim corroborated from commentary instead is weaker, and labelled so.

## Access state

A source that will not open is a gap, and its kind matters, because only one licenses an absence:
- **readable** — real text;
- **scanned** — a PDF with no text layer: the content is unread, never report an absence from it;
- **soft-404** — HTTP 200 but boilerplate: treat as not found;
- **archived** — read from web.archive.org because the live site refused: it may be stale.

Say which in the gap's `detail`.

## Classifying a spend line: domain and theme

Every domain and theme on a line is an **inference**.
- Classify by the project name and the named partner, not the Schedule VII sector filed; filings
  misfile often.
- A **domain**, always: livelihoods, health, education, **environment** (sustainability, conservation,
  animal welfare that is not a livelihood programme), **others** (relief, sports, administration,
  unlabelled lines, lines listing several sectors).
- A **theme** only as far as the evidence goes: a sub-theme when the project or partner points to one, a
  theme when only the broad area is clear, none otherwise.
- `classified_by` (`filed_sector` only where unambiguous, `project_name`, `partner`, `report`) and a
  one-line `classification_note` quoting the evidence.

## What this skill does not do

No fit, no score, no ranking, no comparison, no catalog write. It produces every field of the brief,
cited or gapped, and stops.
