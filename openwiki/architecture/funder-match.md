---
type: architecture
title: Funder Match
description: How the in-code match-v5 rubric scores one organisation against funders with no model involved, covering profile loading (recorded, described in chat, or read from the web by a quick scan), the six scored criteria (spend-share geography, presence for unfiled funders) and the unscored checks, tiers and the strong floor, saved runs that keep only fits and prune old runs, hiding, the places it is consumed (compare_fit, quick_scan_funder, quick_scan_org, REST, make match, the UI), how a match card starts a proposal, and which v4/v5 plans are built.
tags: [funder-match, match-v5, match-v4, rubric, rls, compare_fit, quick-scan, profile-mode, saved-runs, hidden-funders, place-unknown]
sources:
  - id: openwiki-source-3bce7721dfe72764acead2da
    resource: repo://backend/app/api/routes/funder_matches.py
  - id: openwiki-source-e0103e1ba2cbec5a0f421c56
    resource: repo://backend/app/api/routes/proposals.py
  - id: openwiki-source-62856e43366ce312d8fa652f
    resource: repo://backend/app/api/routes/scores.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-370cd3ccfbb7741962accf45
    resource: repo://backend/app/ask/instructions.md
  - id: openwiki-source-f675a01c36b7a806924914b8
    resource: repo://backend/app/ask/middleware.py
  - id: openwiki-source-4c1427c2f37a53fce3022d75
    resource: repo://backend/app/ask/skills/funder-matching/SKILL.md
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-1e8ec9e14fbff85f6151dc94
    resource: repo://backend/app/matching/assessment.py
  - id: openwiki-source-36ea5281072d37df20fefc14
    resource: repo://backend/app/matching/CLAUDE.md
  - id: openwiki-source-4a9e335e3ac55770d9f69916
    resource: repo://backend/app/matching/match.py
  - id: openwiki-source-7f2192e491042fd86e3a3961
    resource: repo://backend/app/matching/rubric.py
  - id: openwiki-source-9c151c8fdf975922e6aee5db
    resource: repo://backend/app/matching/rules.py
  - id: openwiki-source-0fc683b5c9f0801e9edbf645
    resource: repo://backend/app/matching/run.py
  - id: openwiki-source-6e2be601e9e04cad9075026f
    resource: repo://backend/app/matching/scan_org.py
  - id: openwiki-source-2cb600e0a4ffc003c561ea67
    resource: repo://backend/app/matching/scan.py
  - id: openwiki-source-db330c163e3ee3c3a53be7d2
    resource: repo://backend/app/matching/service.py
  - id: openwiki-source-36ac392450d467930fbb7994
    resource: repo://backend/app/proposals/gates.py
  - id: openwiki-source-30727b5305cff883c087a7d1
    resource: repo://backend/app/proposals/steps.py
  - id: openwiki-source-92830c579a4b35108978ae40
    resource: repo://backend/app/repositories/funder_matches.py
  - id: openwiki-source-3abf34cc8ec9bdd9fd5c27d3
    resource: repo://backend/app/repositories/matching.py
  - id: openwiki-source-1157f5d2ae5aa2bccc1057d0
    resource: repo://backend/app/repositories/proposals.py
  - id: openwiki-source-6c853d7643eecb670c3a6a74
    resource: repo://backend/app/repositories/quick_scan.py
  - id: openwiki-source-0d66a555db38957a5df266b0
    resource: repo://backend/app/repositories/scores.py
  - id: openwiki-source-0245f491bf2997c3188f95b7
    resource: repo://backend/app/schemas/funder_matches.py
  - id: openwiki-source-32973df7d69d78ccef1499ff
    resource: repo://backend/tests/test_ask_budgets.py
  - id: openwiki-source-178287969355d67b37d10536
    resource: repo://backend/tests/test_compare_fit_profile.py
  - id: openwiki-source-d642d26fca955a56c4af2c1a
    resource: repo://backend/tests/test_compare_fit.py
  - id: openwiki-source-b2980dde153bcf97cac42460
    resource: repo://backend/tests/test_funder_match_keep.py
  - id: openwiki-source-51f4392f2fa38bb658665986
    resource: repo://backend/tests/test_funder_match_runs.py
  - id: openwiki-source-648a36c2ae818b688f4b64b2
    resource: repo://backend/tests/test_matching_sql_parity.py
  - id: openwiki-source-85bc8ccbe5cdff4e3066b43e
    resource: repo://backend/tests/test_quick_scan.py
  - id: openwiki-source-b452c5f471e2aef0e36fb392
    resource: repo://backend/tests/test_scores.py
  - id: openwiki-source-ae9507c4a442eab54c70e7da
    resource: repo://db/init/02_schema.sql
  - id: openwiki-source-a51b4e8aa8968bfd9e155474
    resource: repo://db/migrations/0027_rls.sql
  - id: openwiki-source-2939d404ec1a27d9be23ffd5
    resource: repo://db/migrations/0042_funder_matches.sql
  - id: openwiki-source-3d121c1ca466c424ca2b4936
    resource: repo://db/migrations/0048_proposal_work.sql
  - id: openwiki-source-3fcfa5ed1e1de827faefb3d9
    resource: repo://db/migrations/0067_funder_match_hidden.sql
  - id: openwiki-source-bcb2daef0ad777f73c92a03f
    resource: repo://db/migrations/0081_funder_tags_stated.sql
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-a8e86de9db091e4489b95699
    resource: repo://docs/features/2026-10-11-funder-match-v2-themes.md
  - id: openwiki-source-2d7f19d79fb36227ca5af06e
    resource: repo://docs/features/2026-11-19-funder-quick-scan.md
  - id: openwiki-source-a1075fa0a186180c917e5e05
    resource: repo://docs/features/2026-11-30-funder-match-v3.md
  - id: openwiki-source-c360db9867cf549bca8a5826
    resource: repo://features-plans/funder-match/2026-12-11-match-v4-spend-places.md
  - id: openwiki-source-b4836b26229a564f702c1812
    resource: repo://features-plans/funder-match/2026-12-12-match-v5-non-filed-funders.md
  - id: openwiki-source-01219f159a41a459f7bc86a0
    resource: repo://features-plans/funder-match/2026-12-12-match-v5-plan.md
  - id: openwiki-source-41432980f1f035515660e84d
    resource: repo://features-plans/funder-match/2026-12-12-spend-first-tags.md
  - id: openwiki-source-24408c4513e55a7d3b655c58
    resource: repo://frontend/features/ask/AskWorkspace.tsx
  - id: openwiki-source-5f1c5aeea988fa7c1bfcd4ea
    resource: repo://frontend/features/ask/lib/comingSoon.ts
  - id: openwiki-source-c70a91b754d3b0e7d7978e44
    resource: repo://frontend/features/ask/views/funder-match/__tests__/MatchCard.test.tsx
  - id: openwiki-source-6f60a62e50bf4cca50bd6002
    resource: repo://frontend/features/ask/views/funder-match/api.ts
  - id: openwiki-source-14705a3866e29a5d7c9df8ee
    resource: repo://frontend/features/ask/views/funder-match/MatchCard.tsx
  - id: openwiki-source-e5e8d90d6aaf511d1d880bfb
    resource: repo://frontend/features/ask/views/funder-match/MatchRow.tsx
  - id: openwiki-source-46b81f1c20a0d436a481779f
    resource: repo://frontend/features/ask/views/FunderMatchView.tsx
  - id: openwiki-source-a6acd51674a7bb40ec0a9785
    resource: repo://frontend/features/ask/views/proposals/api.ts
  - id: openwiki-source-7c561c5775ee50c3cc569d22
    resource: repo://frontend/lib/__tests__/rest.test.ts
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Funder Match

Funder Match scores one organisation against funders under the **match-v5** rubric (`RUBRIC_VERSION = "match-v5"`; the six criteria and their maxima are unchanged since match-v3, and v4 and v5 changed how geography is read, see [Version history](#version-history)). **No model is involved in judging.** The same recorded rows always give the same score. A model's only job, in Ask, is to repeat what the tool returns. The rubric is pure Python over two in-memory profiles, and the result is saved or returned as text or JSON.

The two profiles can come from three places. Recorded rows are the normal case (`repositories/matching.load`). An organisation can instead be **described in chat** as location and tag ids (`load_described`, `compare_fit` "profile mode"), and a funder Sangam does not hold can be **read from the web** by a quick scan (`matching/scan.py`). In the last two cases a model is used only to read pages into cited facts, before and apart from the judging, and the profile is flagged (`OrgProfile.described`, `FunderProfile.scanned`) so the rules treat what was never asked as unknown, not as missing.

The code lives in `backend/app/matching/`. The SQL that fills the profiles is in `backend/app/repositories/matching.py`. Saved-run persistence and hiding are in `backend/app/repositories/funder_matches.py`. The quick scans' search, read and brief keeping are `matching/scan.py`, `matching/scan_org.py` and `repositories/quick_scan.py`, and Ask reaches all of it through `ask/tools/matching_tools.py`.

## Where to change what

| You want to change | Edit | Why |
|---|---|---|
| How a criterion or check is judged (what counts as a shared theme, a held credential, a fit of grant size) | `matching/rules.py` | `rules.py` judges, and it also holds the spelling sets (`AUDIT_DOC_TYPES`, `HELD`, `LAPSED`, `CSR_POSSIBLE`, `CATCH_ALL_DOMAIN`) and the check labels (`ITEMS`). A new spelling seen in data is a one-line change there. |
| A point value, a maximum, a tier threshold, the strong floor, a fiscal-year window | `matching/rubric.py` | `rubric.py` only counts: `CRITERIA`, `THEME`, `FOCUS`, `BREADTH`, `GEOGRAPHY`, `GEOGRAPHY_STATE`, the spend-share cut-offs `GEO_DISTRICT_SHARE`, `GEO_STATE_SHARE` and `PAN_INDIA_SHARE`, the unfiled-funder discounts `STATED_*`, `STRONG`/`MEDIUM`, `STRONG_MIN_JUDGED`, `FUNDING_*`, `CAPACITY_*`. It has no pool, no async and no pydantic. |
| Which saved rows a run keeps, and run pruning | `matching/service.py` (`rows`, `_kept`), `repositories/funder_matches.py` (`prune_runs`) | A run stores only fits, Place unknown rows and hidden funders (see Saved runs). |
| Card wording, the summary, tier words | `matching/match.py` | The write-up is built from templates, not generated text. |
| Which rows are read, and which funder money counts | `repositories/matching.py` | `rules.py` does no I/O. |
| What a quick scan searches for, reads and trusts, or how its findings become a profile | `matching/scan.py` (funder), `matching/scan_org.py` (organisation) | They own the queries, the page caps, the read schema, the money-trust rule and the findings-to-profile mapping. |
| Which scans are reused, claimed or counted toward the daily cap | `repositories/quick_scan.py` | It owns the `entity_research` reads and writes a scan makes. |
| How Ask words and gates a reply | `ask/tools/matching_tools.py`, `ask/middleware.py` | `render()`, `render_described()`, the two scan tools and the per-question refusals. |

`matching/CLAUDE.md` is a short pointer: facts (criteria, points, tiers, saved runs) live on this wiki page, rules and decisions live in `docs/ARCHITECTURE.md` §5, a rule change goes in `rules.py`, a point value or tier in `rubric.py`, and `make wiki-update` should be run afterwards. If you change the arithmetic in a way that alters scores, change `RUBRIC_VERSION`, because saved runs record the version they were made under and the UI compares like with like.

## The pipeline

```mermaid
flowchart TD
    A["load() | load_described() | scan.profile()"] --> B["OrgProfile, FunderProfile list, Places"]
    B --> C["rules.judge(): 6 Findings"]
    B --> K["rules.checks(): Check list + bars"]
    C --> D["rubric.score(): earned, judged_max, of_100"]
    D --> E["rubric.tier(): strong floor"]
    C --> F["match.py: card, summary, improve, not_judged, look"]
    K --> F
    E --> G["assessment.Match"]
    F --> G
    G --> H["compare_fit text reply"]
    G --> I["service.rows(): keep fits, insert_run(), prune_runs()"]
```

One `match()` call per org and funder pair, shown from profile loading to the two outputs.

### 1. Profile loading

`matching.load(pool, org_id, funder_ids, timeout_ms=5000, caller=None)` reads everything in one read-only transaction: `SET TRANSACTION READ ONLY` plus `SET LOCAL statement_timeout`. These are the same guards as the SQL tools, because the pool is shared with the checkpointer, which writes. It returns `(OrgProfile | None, list[FunderProfile], Places)`. With `caller` it reads **under that caller's RLS** (`set_caller`), so hidden funders and internal lines stay out; if the caller is neither staff nor a member of the org, `OrgProfile.restricted` is set so a paper held privately is unseen rather than missing.

- **Funder scope.** `funder_ids=None` means every funder. The same `(%(ids)s::bigint[] IS NULL OR col = ANY(%(ids)s))` plan serves one pair or the whole registry, so the query count is fixed.
- **Taxonomy.** A `Taxonomy` is built from `tags` of kind `domain`, `theme`, `sub_theme` and `csr_sector`, plus `tag_links` to Schedule VII clauses. A tag brings its ancestors (sub-theme, theme, domain). A sub-theme brings only its own clauses. A theme reaches every clause its sub-themes do. Darpan `sector` tags are left in the database and never read.
- **Org side.** It reads its own tags and every programme's tags, locations, identifiers (`org_identifiers`), financials, document types, and the `funder_activity` lines naming it as `partner_org_id` (India or unspecified recipient country only).
- **Funder side.** Its own tags, plus the domain, theme and clause classification of each of its India grant `funder_activity` lines, so a classified spend line says what the funder funds. A research tag whose `funder_tags.role` is `stated` (one the funder's filings contradict, migration `0081`) is read by neither the theme set nor the sub-theme breadth. Places come from `funder_locations` plus `footprint` activity lines; the `priority` role also goes to `priority_ids`. The `registered` role goes to `registered_ids`, because where a funder is registered is not where it gives. The "Its own bar" and "Disqualifiers" paragraphs of its `funder_eligibility` document become `bars`. `money_origin`, `grant_size_min/max` and `india_csr` come from the funder row.
- **Which money counts.** Spend and capacity lines use `INDIA_GRANTS` (a grant or unspecified flow type, India-only or India-share basis, India or unspecified recipient country, not a duplicate of a filed grant). Spend lines are ranked **one source per funder and year** (`RANK` over `FILED_SOURCES` = `iati_d_portal`, `mca_csr`, `irs990pf`, then research), so a filing outranks what research found for the same year and is never mixed with it. For tags, research lines count only in a year the funder filed no *complete* record (`COMPLETE_SOURCES` = MCA alone). `tagged_spend` and `spend_lines` (amount plus where the line sits in the theme tree) feed the theme focus multiplier, and `sub_theme_count` feeds the breadth fallback. Every placed line (a district or state, whether or not it has a theme tag) goes into `spend_places` as `(amount, district id, state id)`; a PAN India line carries India's location id. `filed` is true when the funder has any MCA or IATI spend line. Where the funder's spend sits is read per share (below).
- **Query shape.** `TAGS`, `BREADTH` and `SPEND` are three set-based queries. The best source of each funder and year, and the years with a complete MCA filing, are found once and joined, where an earlier version ran a `NOT EXISTS` for every line (which timed out against `compare_fit`'s 5 s limit on production). `tests/test_matching_sql_parity.py` (integration-marked) pins the rewrite: it builds edge funders (loans, a 990-PF year, non-India rows, duplicates, internal lines, a `stated` tag), then asserts the new queries return the same row bag as the replaced per-line queries kept in `scripts/bench_match_load.py`, for the owner, a member and staff and for one funder, several or all. `make bench-match` runs the same comparison read-only on a real database.
- **`saved_run(pool, caller, org_id, rubric_version, funder_ids)`** reads the org's latest run under this rubric as the caller (see compare_fit below). It returns `None` for a run saved before rows carried `recorded`, and returns an unscored row as its `recorded` flag alone.
- **`may_run(pool, user_id, org_id)`.** It returns true for staff, or an `admin` or `steward` of that org, and false when there is no user. It mirrors the RLS insert rule below. **`may_scan(pool, user_id)`** is the org-less version for quick scans: staff, or an admin or steward of *any* organisation.
- **`load_described(pool, caller, funder_ids, place_ids, theme_ids, population_ids)`.** It builds an `OrgProfile` for an organisation described in chat (`id=0`, name "the organisation as described", one stand-in programme carrying its themes, `described=True`). It also returns `unknown` (ids that do not exist or are the wrong kind: places must be in `locations`, themes of kind domain, theme, sub_theme or csr_sector, populations of kind population) and `read_as`, a text echo of what the ids were read as so a wrong lookup shows in the reply. With no org to check a steward against, it sets the caller (`set_caller`) so the funders are read **under that caller's RLS**, not as the owner, and any unknown id means no funders are read at all.
- **`taxonomy()` and `scan_reference()`.** Read-only loads of the theme tree, and of the tree plus `locations` plus population tag ids, that a quick scan resolves its findings against.

### 2. Rules (`rules.py`)

`judge()` returns one `Finding` per scored criterion in the rubric's fixed order. Each wraps a `Criterion` (code, points, note, cites) with the card line, `improve` actions and `not_judged` text. Six criteria add to 100:

| Criterion | Max | How it is judged |
|---|---|---|
| theme | 35 | Finest grain both sides share, finest first: sub-theme 35, theme 17, Schedule VII clause 11, domain 5. `domain-others` is excluded from the domain grain. The funder's **focus** then scales the points: the share of its tagged spend that falls on what both sides share (each line counted at the shared grain, or at its own finest grain when tagged more coarsely): 20% or more x1.0, 5% or more x0.6, else x0.3. With no tagged spend, breadth decides: up to 5 sub-themes x1.0, up to 12 x0.8, more x0.6. If no programme carries the shared grain, the grain's points are capped at `THEME_NO_PROGRAMME` (21) before scaling, and an action says how many points a recorded programme would add. Zero when both sides have themes and none are shared; unknown when a side has none. |
| geography | 30 | Every candidate reading is scored and the best wins. The point scale of `_by_place` is: shared district 30; shared state 24, 18 or 12 depending on how many states the org works in (up to 3, up to 8, more); funder gives across India 5 (only when the org has places); funder region containing an org state 5; a district's state is its parent. It is applied three ways. (1) **Stated priority places** score at full points for every funder, because a priority is a deliberate statement. (2) **Where the funder spent** (v4, when it has `spend_places`): a shared district scores by its share of the funder's placed spend (25% or more 30, 10% or more 18, 2% or more 9, else 0); a shared state scores the state points times 1.0, 0.6 or 0.3 at 50%, 20% and 5% of placed spend (else 0); PAN India earns 5 when it is at least 20% of placed spend and nothing else is shared. A shared place under the lowest cut-off scores 0 but is still named ("under 2% of its recorded spend"). (3) **Presence, for an unfiled funder** (v5, `not funder.filed and not scanned`): any place it names or spent in (PAN India excluded) scores `_by_place` points times a breadth factor only (up to 3 states x1.0, up to 8 x0.6, wider x0.3; priority places do not count toward the breadth). A funder with no spend tied to a state (none placed, or all PAN India) is also read from its other stated places at `STATED_ONLY` 0.6 x breadth, a candidate that only matters for filed and scanned funders, since presence is never lower for an unfiled one (a quick-scanned funder has no spend lines and keeps this discount, because a scan reads a page, not a deliberate statement). Zero when both sides have places and none are shared, and also zero ("Location not recorded") when the org has places but the funder has none. Unknown when the org has none, or when a funder region has no recorded member states, because it can neither match nor rule out. Unknown too when the funder was read by a quick scan (`scanned`) and the scan found no place: a place not found is not a place it lacks. |
| population | 5 | All or nothing: any shared population tag gets 5, both sides recorded with none shared gets 0, otherwise unknown. |
| relationship | 10 | A confirmed partner line from this funder gets 10. A line with status `unconfirmed` gets 5. No line gets 0, with an action to record contact. |
| funding_size | 15 | Needs a funder grant range and the org's latest `total_income`, else unknown. The smallest grant at or below income gets 15, up to `FUNDING_STRETCH` (2x) income gets `FUNDING_PARTIAL` (8), above that 0. |
| capacity | 5 | Spend recorded in the last three completed Indian fiscal years (April start): 5 for all three years, 3 for some, unknown for none. |

#### Checks: eligibility earns nothing

match-v2's 20-point eligibility criterion is gone. `rules.checks()` returns a list of `Check` objects (`12a`, `80g`, `audits`, `csr1`, `fcra`) and a list of `not_judged` lines. A check has a `state` of `held`, `short`, `not_recorded` or `unreadable`, a note, and an action when not held. **Checks never change the score or tier.** They appear as chips on the card.

- `12a` and `80g` come from `org_identifiers` rows. Lapsed or expired rows count as short; a held row alongside a lapsed one, or `check_blocked`, is `unreadable`; a "claimed" credential counts as held and says so. `audits` is held at three audited years or three audit documents.
- `csr1` is checked when the funder's `india_csr` is true. When it is unrecorded and the funder type could be CSR (`CSR_POSSIBLE`), a `not_judged` line says whether the money counts as Indian CSR isn't recorded.
- `fcra` is checked only when `money_origin` is `foreign` or `mixed`. An unrecorded or `unknown` origin adds a `not_judged` line instead of a chip, since most funders' origin is unrecorded.
- A described organisation gets no checks (see above); only the funder's bars are listed.
- When the org was read by someone outside it (`OrgProfile.restricted`), a `not_recorded` check is dropped (a private paper may exist) and a shortfall is worded as read from the papers the caller can see, with no action offered.
- The funder's own free-text bars are listed in `not_judged` for human review and never scored.

#### Described organisations and scanned funders

Two flags change what "unknown" says, not how points are added:

- `OrgProfile.described` is true for an organisation typed in chat. `relationship` is unknown ("not asked: the organisation was described, not looked up"), and population, funding size and geography report the same "not asked" wording instead of "not recorded", because Sangam never held a record to look in. `checks()` returns no checks at all for it, only the funder's own bars, and the summary then names no checks.
- `FunderProfile.scanned` is true for a quick-scanned funder, so geography with no place is unknown rather than 0 of 30 (above), and it is never given the `place_unknown` flag.

Two invariants make the results trustworthy:

- **Unknown is never zero.** A criterion with `points=None` is excluded from both earned and possible points. The summary says it was "left out rather than scored as zero". Absent data is `None`, and only a recorded mismatch is `0`.
- **A judged verdict must cite its rows.** `Criterion` validates that points are within `0..max`. It also requires `cites` markers such as `[org:9]`, `[funder:7]` or `[activity:3]` whenever points are set. The only exception is a zero for relationship, where the finding is that nothing is recorded. `status` (`met` at 80% of max, `partial`, `fail`, `unknown`) is a computed field of points, so it cannot disagree with the arithmetic.

### 3. Rubric, score and tiers (`rubric.py`)

`score()` returns `None` when neither `theme` nor `geography` earned any points. With no shared place or theme there is nothing to score on, and the pair is **not scored**. Otherwise `of_100 = round(100 * earned / judged_max)` over the criteria that were judged.

Tiers: `strong` at 75 or more, `medium` at 55 or more, `weak` below, `not_scored` when there is no score. **The strong floor:** a score of 75 or more on fewer than `STRONG_MIN_JUDGED` (65) judged points is held back to `medium`, because too little is recorded to call it strong (`held_back()`). A judged_max of `None` (a v2 row) is never held back. Summaries add "Judged on N of 100 points: too little recorded to call it strong".

`assessment.Match` computes `score` and `tier` from its criteria and rejects a criteria list that is not every rubric criterion, once, in rubric order. `match.py` builds the rest from templates: a not-scored match gets a single card line ("No shared place or theme earns points") and no `improve` actions; otherwise the card has up to two best "fit" lines (a met criterion, or any shared theme or place) and up to two gap lines. `not_judged` lists each unknown criterion, the criteria's own lines and the funder's bars, and `improve` also lists what to record so an unknown criterion can be judged.

#### The Place unknown flag (match-v5)

`match()` sets `Match.look = "place_unknown"` for a funder that has **not filed** (no MCA or IATI spend), is not `scanned`, has no stated place and no placed spend, and whose theme criterion is `met`. Geography stays 0 ("Location not recorded") and the score and tier are unchanged: the flag is a pointer to check the funder's site, never points. It is stored in `card.look`; a card saved before v5 has no `look` and reads back as `null`. A quick-scanned funder with no place is unknown on geography and is never flagged.

## Saved runs

```mermaid
sequenceDiagram
    participant UI as Funder Match view
    participant R as POST /funder-matches/runs
    participant S as service.run_and_save
    participant M as repositories/matching
    participant W as funder_matches repo
    UI->>R: Rerun for org
    R->>R: find_org, may_run check
    R->>S: owner pool as reader, caller pool as writer
    S->>M: load(owner pool, org, all funders)
    S->>S: match() for each funder
    S->>S: rows(): keep fits, Place unknown, hidden
    S->>W: insert_run(writer, run_id, run_by, rubric_version)
    W->>W: advisory lock, one transaction, rows plus details
    S->>W: prune_runs(owner): latest 2 runs per rubric
    R-->>UI: 201 run id, tiers, funders_checked
```

A run is read as the owner and written as the caller, under that caller's RLS.

`service.run_and_save(reader, writer, org_id, run_by)` reads as the owner, so every runner judges identical inputs regardless of who they are. It writes as `writer`, under that writer's RLS, with one fresh `run_id` per call. It returns the run id, time, rubric version, funders checked and a tier count over `strong`, `medium`, `weak` and `not_scored` for **every** funder judged. It raises `LookupError` for an unknown org.

**A run keeps only its fits.** Weak and unscored rows were about 80% of `funder_matches` (about 17 GB) and no screen listed them, so `rows(matches, funders, keep)` stores only strong and medium matches, `place_unknown` rows, and any funder in `keep` (the org's hidden funders, read as the owner, so a hidden weak funder stays restorable). A run with no fit still keeps its single best row so its date and totals are saved. Every kept row's `card.run` carries the whole run's totals (`checked`, `strong`, `medium`, `weak`, `not_scored`), which is how the page and Ask still report "funders checked" and the tier counts. The tier of a kept row is computed at read time, so what it shows is the stored score plus the strong floor.

`rows()` turns each kept match into a `funder_matches` row and a `funder_match_details` payload. The row has a nullable `score` and a `card` JSON holding the reasons, `judged` (judged points, null when unscored), each check's key and state, `look` and `run`. The detail holds the summary, criteria, score, `not_judged`, `improve`, the full `checks` and `recorded` (whether the funder has any place or theme, so a saved unscored row reads as a non-fit or as unknown). Not-scored rows carry empty criteria and empty `not_judged`.

`funder_matches.insert_run` writes all rows of one run in one transaction. It first takes `pg_advisory_xact_lock(4104, org_id)`, so only one run per org is written at a time. Every row shares one `run_at`, which is the transaction's `now()`. Rows go in batches of 1000 (`BATCH`) with a few statements per batch, not two per funder. A rerun adds a new `run_id` and never edits old rows.

After the insert, `run_and_save` calls `funder_matches.prune_runs(reader, org_id, RUBRIC_VERSION)`, which deletes all but the org's latest two runs under that rubric (details go by cascade). It runs as the owner, because no role may delete a run under RLS, and a failure is logged and ignored: the run is saved and the next one prunes again. So the **append-only** property holds for every role but this owner-side prune, and the "run before" the UI compares with (`prev_score`) is the one retained previous run.

### Schema and RLS (`db/migrations/0042_funder_matches.sql`)

- `funder_matches` has one row per org, funder and run (`UNIQUE (run_id, funder_id)`) and an index on `(org_id, run_at DESC)`. `score` is `smallint` 0-100, with NULL meaning "checked, nothing to score on". `run_by` is NULL for `make match`. `rubric_version` is stored per row. `funder_match_details` is keyed by `match_id` and holds the `detail` JSON.
- **Append-only for callers.** `authenticated` gets only `SELECT, INSERT`. There is no `UPDATE` or `DELETE` grant, so a saved run cannot be edited or deleted by a signed-in role; only the owner connection's `prune_runs` removes old runs.
- **Read policy.** A row is readable when `org_id IN app.my_org_ids()` or the caller is staff. A detail row is readable exactly when its match is visible.
- **Insert policy.** `org_id IN app.my_match_org_ids()` (the `SECURITY DEFINER` function listing orgs where the user is `admin` or `steward`) or staff, and `run_by = app.user_id()`. A detail insert is allowed only beside a match the caller wrote. So a plain member reads results but cannot run. A caller cannot forge another user's `run_by`.
- `make match` connects as the owner and passes `run_by=None`, which bypasses RLS and so is not subject to these policies.

See [Auth, roles and RLS](auth-roles-rls.md) for `app.my_org_ids()`, `app.is_staff()` and the caller pool, and [Data and migrations](data-and-migrations.md) for migration numbering.

### Hiding a funder (`0067_funder_match_hidden.sql`)

Hiding is a team-wide, reasonless setting keyed by **org and funder, not by run**, in the `funder_match_hidden` table, so a rerun never undoes it. The row records `hidden_by` and a `hidden_by_name` stored at hide time (a member cannot read a teammate's `users` row) and `hidden_at`. `authenticated` has `SELECT, INSERT, DELETE`; read follows org membership or staff, while insert and delete require `app.my_match_org_ids()` or staff (and insert requires `hidden_by = app.user_id()`). The list query left-joins this table, so each row carries `hidden`, `hidden_at` and `hidden_by`. `run_and_save` reads the hidden ids and keeps those funders' rows in the run whatever they score.

## Stored fit scores: the separate `/scores` API

Do not confuse saved Funder Match runs with the older `fit_scores` tables. They are two different stores:

| | Funder Match runs | Stored fit scores |
|---|---|---|
| Tables | `funder_matches`, `funder_match_details`, `funder_match_hidden` | `fit_scores`, `fit_score_items`, `rubrics`, `rubric_criteria`, `score_adjustments` |
| Written by | `matching.service.run_and_save` (code, `match-v5`) | Seed data (`seed/seed.py` loads rubrics, KABIL fit scores and adjustments) and manual scoring (`scored_by` defaults to `'manual'`) |
| Routes | `/funder-matches` | `/scores` (`api/routes/scores.py`) |
| Mutability | Append-only runs for callers (no UPDATE or DELETE grant; hidden rows can be inserted and deleted), with the owner pruning all but the latest two runs per rubric | Rows are read-only through the API, but a manual adjustment log can be appended |

`api/routes/scores.py` (prefix `/scores`) exposes three routes, all backed by `repositories/scores.py`:

- `GET /scores` returns a `Page[FitScoreOut]` (`items`, `total`, `limit`, `offset`) filtered by `org`, `funder` (each matched against slug or numeric id) and `rubric` (a `rubrics.version`). Rows are ordered by rubric version, then `total_score` descending, then id. Paging goes through `fetch_page`, and a `limit` over the maximum is rejected with 422, not silently clamped. The Ask page fetches `/api/scores?limit=100` server-side to build its index.
- `GET /scores/{id}` returns `FitScoreDetail`: the score, its `items` (one per rubric criterion, joined to `rubric_criteria`, ordered by code, with justification) and its `adjustments` log in time order. It returns 404 when the id is unknown.
- `POST /scores/{id}/adjustments` records a manual adjustment (`criterion_id`, optional `old_score`, `new_score >= 0`, non-empty `reason`) and returns 201. The route stamps `adjusted_by` from the signed-in user (`require_user`), so a caller cannot choose it. It returns 404 if the score does not exist, and 422 for an empty reason. The adjustment is an audit row: it never changes `fit_scores.total_score` or the item scores. RLS (`score_adjustments_insert` in migration `0027_rls.sql`) allows the insert only for a score whose org the caller may write to, or for staff.

Nothing in `matching/` reads or writes these tables. The Ask agent rule that a computed `compare_fit` score is never merged with a stored `fit_scores` row follows from this split. See [Ask Sangam](ask-sangam.md) and [Data and migrations](data-and-migrations.md).

## Where it is consumed

- **Ask: `compare_fit(org_id, funder_ids=None, places=None, themes=None, populations=None)`** (`ask/tools/matching_tools.py`). Arguments are checked first (`_profile_problem`): either `org_id`, or places and themes for a described organisation, never both, at most 20 ids per list, and no database read happens until the check passes. With an `org_id`, **any signed-in user may run it**; a caller who is signed out (no chat user, or an `anon` caller) gets "compare_fit refused" before anything is read, and the tool description tells the agent to report that plainly and never rebuild a match from `db_query`. What differs is whose rows are read. `matching.may_run` (staff, or an admin or steward of that org) reads as the owner, so every record counts. Anyone else reads **under their own RLS** (`load(..., caller=...)`), so hidden funders and Sangam-internal lines stay out, their score can differ, and the reply's header says so (`as_caller`; a `restricted` org also adds a note that private papers were not checked). `compare()` runs `match()` per funder and builds a result dict (`org`, `funders_checked`, ranked `matches` by tier then score then name, and `not_scored`). `render()` turns that dict into **plain text, one fact per line**, which is what the tool returns. The text is used instead of one JSON line so that a reply the harness evicts to a file (deepagents moves any tool reply over 20k tokens) still pages cleanly.
  - **Saved run first.** For a caller who may run, `_usable_run` answers from the org's **latest saved run under the current rubric** (`matching.saved_run`, read under that caller) and the reply opens "From the saved Funder Match run of <date>", the date in IST, which the agent must tell the person. It falls back to a live judgement when the caller is anyone else (a saved run was judged on every record), there is no run under this rubric or it predates `recorded`, a named `funder_id` is missing from the run or unscored in it (a saved unscored row keeps no criteria), or the read fails. `compare_saved` renders a saved row through the same `_entry` shape as a live one, and the Langfuse span records `source` (`saved_run` or `live`), `seconds` and `funders`. Because a run keeps only its fits, a saved shortlist takes its counts from `card.run` and adds "funders under 55 and those not scored are not saved with the run; compare_fit(org_id, funder_ids) judges any of them by name".
  - **Profile mode (no `org_id`).** `_described` refuses an anonymous or missing caller ("needs a signed-in user"), loads with `load_described` (funders read as the caller under RLS, so a funder the caller may not see is reported as missing, like one that does not exist) and replies through `render_described()`. That reply opens with the `read as:` line, then says there is **no score or tier** (what was described is not a record, so each criterion gives its status only and relationship and credential checks were not asked), counts the funders that share a place or theme, and lists each funder with its card lines and one line per criterion. Without `funder_ids` the top 10 (`FULL_DETAIL_MAX`) are in full and up to `ONE_LINE_MAX` (40) more are one-liners, then "and N more; a place or a narrower theme would rank them", because a theme with no place can share a broad tag with most of the catalog. It never calls `may_run`.
  - **Header.** `Funder comparison · <org> · N funders checked` (the rubric version is no longer printed), then `scored N: <per-tier counts> · not scored M`, then an `unknown across the N scored: …` line counting, per criterion, how many scored (for a saved run, listed) funders left it unknown.
  - **Shortlist (`funder_ids` omitted).** Only scored funders are listed. The top strong and medium fits, up to `FULL_DETAIL_MAX` (10), are written in full: headline with "judged on N of 100 points", card lines, one line per criterion (`- label points status: note cites`), a `checks (no points)` line, `not judged` and `to raise the score` lines. Every other scored funder is one line: funder, type, score, tier and its first gap (`!`) line. The shortlist omits the per-funder summary to stay inside the budget. A saved run lists only the funders it kept, so its one-liners are the kept strong or medium funders past the first ten plus any kept weak ones (Place unknown or hidden by the team).
  - **Named funders (`funder_ids` given).** Every funder named is in full, with its summary, including a funder that scored nothing (null score, counted as not scored). An id that does not exist returns `compare_fit failed: no funder with id …`.
  - **Not scored.** Funders with no score are split in two lines: `nothing in common recorded` is a real non-fit (both sides have places or themes, none shared), while `the funder has nothing recorded` (`has_places_or_themes` false) is unknown, never a non-fit.
  - **Errors** (unknown org, missing funder, any exception) are returned as `compare_fit failed: …` strings, because a raise would abort the agent run.
  - `ask/agent.py` lists it in `TOOLS` beside the `db_*` tools and `search_graph`, and its comment calls it the one exception to the rule that the agent reaches the database one way (discover the schema, then `db_query`), because the checklist is fixed and so the queries are. `quick_scan_funder` and `quick_scan_org` sit next to it in the same list (next section).
  - **Call budget.** `build_agent` (`ask/agent.py`) also puts a `CompareFitBudget` middleware in the Ask stack (`ask/middleware.py`), after the model-call cap. In code, it refuses a `compare_fit` call whose arguments (`org_id` and the sorted `funder_ids`, `places`, `themes` and `populations`) match an earlier one in the current turn ("refused a repeat: … Answer from that result"), and a call beyond `MAX_COMPARE_FIT_CALLS` (3) per question. The refusal comes back as an error `ToolMessage` and the tool does not run. A call with different arguments is a distinct call, so the whole-catalog call plus one detail call for named funders is allowed, as are two profile calls with different places, and a new human message starts the count again (`test_ask_budgets.py`, `test_compare_fit_profile.py`).
  - The `funder-matching` skill (`ask/skills/funder-matching/SKILL.md`) tells the agent to resolve the organisation with one `db_query`, or, when Sangam does not hold it or the person describes their own work, to look up `locations` and `tags` ids and call `compare_fit(places=, themes=, populations=)` and write the result up as alignment, never a ranking out of 100. It then says to call `compare_fit(org_id)` once, call it again only as `compare_fit(org_id, [id])` for a one-line funder the user wants in detail, never judge funders itself after a refusal or failure, and then hand the single reply to the `funder-shortlist-brief` skill. When the user names the funders, `funder-comparison` is used instead. It also explains the saved-run reply (the "From the saved Funder Match run" line and that funders under 55 are not saved, so `compare_fit(org_id, [id])` judges them by name). The skill does not mention the quick-scan tools; the quick-scan rules in `ask/instructions.md` carry them. See [Ask Sangam](ask-sangam.md).
- **REST** (`api/routes/funder_matches.py`, prefix `/funder-matches`):
  - `GET ?org=` returns the org's latest run with tier counts and each funder's `prev_score` from the run before. It returns 404 when the org is unknown or unreadable, so a stranger cannot tell an unrun org from a hidden one. Without `org` it uses the caller's first organisation by name. The route **recomputes each row's tier at read time** from the stored score and `card.judged`, so the strong floor applies to v3-and-later rows while a v2 row (no `judged`) gets no floor, and it sets `held_back`. Rows are ordered by tier, then score descending, then funder name. `counts` exclude hidden funders for strong and medium (hidden ones are counted under `hidden`); because a run keeps only its fits, `weak` and `not_scored` come from the totals stored in `card.run` minus the hidden rows of that tier. `funders_checked` is likewise the stored `checked` total, falling back to a row count for runs that kept every row. The "run before" is the previous run saved under the **same** `rubric_version`, so a version change is not shown as a score change; `earlier_runs` counts the earlier runs still held (the prune keeps two per rubric).
  - `GET /{match_id}/detail` returns one match's full reasoning, and 404 when RLS hides it.
  - `POST /runs?org=` returns 201 with a run summary. It returns 404 for an unseen org and 403 for someone who can read but not run. It calls `service.run_and_save(owner, pool, …, principal.id)`.
  - `PUT /hidden/{funder_id}?org=` hides a funder (204; hiding twice keeps the first row) and `DELETE /hidden/{funder_id}?org=` restores it (204). Both check in the route first (`_hide_gate`), because under RLS a refused DELETE matches no rows instead of raising: 404 when the org is unreadable, 403 when the caller may read but not run. An unknown funder id is a 404.
- **`make match [ORG=<slug>]`** runs `python -m app.matching.run` (`matching/run.py`) in the backend container. It saves a run for every org (ordered by id), or one by slug or id, as the owner with `run_by` NULL, and prints funders checked, tiers and run id per org. A save is retried once after 5 seconds on a `psycopg.OperationalError` (dropped connection, timeout or deadlock), never on a bug. One org failing does not stop the rest, and the command exits non-zero at the end naming the orgs to rerun.
- **UI.** The Ask workspace's Funder Match view is split between `frontend/features/ask/views/FunderMatchView.tsx` (the list), `funder-match/MatchRow.tsx` (a compact row), `funder-match/CheckChips.tsx` and `funder-match/MatchCard.tsx` (the opened row's body). `funder-match/api.ts` is a thin wrapper over the shared `call` helper in `@/lib/api/rest`: `getMatches` (`GET /api/funder-matches?org=`, with the slug URL-encoded), `getDetail` (`GET /api/funder-matches/{id}/detail`), `runMatch` (`POST /api/funder-matches/runs?org=`), `hideMatch` and `restoreMatch` (`PUT`/`DELETE /api/funder-matches/hidden/{funderId}?org=`) and the `RunSummary` type. It does not call `/api/scores`. The backend, not the client, refuses run, hide and restore for anyone but staff and the org's stewards and admins.
  - **List (`FunderMatchView`).** It picks an organisation (the `org` URL parameter if it is one of yours, else the first; one fixed name if the user has only one), fetches its latest saved run, and shows the run date, funders checked and earlier-run count, or "Not run yet". Buckets are Shortlist (the top 15 visible rows, best first), Strong, Medium, **Place unknown** (rows whose `card.look` is `place_unknown`, from any tier: "Theme fits; where they fund isn't recorded") and Hidden. There is no Low bucket any more; a line under the cards says "Funders scoring under 55 aren't kept. Ask Sangam can tell you why any one of them doesn't fit." An empty Place unknown bucket reads "Every funder whose theme fits has a place recorded.", or "Run the match again to see funders whose place isn't recorded." when the saved run predates match-v5. Filters are funder type, Checks (all held, or something short or not recorded, read from `card.checks`) and Proposal (has or none); search reads the funder name, type, every card reason and the Place unknown wording, and **typed text looks across every visible bucket** so any funder the run kept is found by name (hidden rows only in the Hidden bucket). The rank number is the position among the visible (non-hidden) rows in the order the route sent them. A change of bucket, filter or search closes the open row, and lists grow in pages of 15.
  - **Rerun.** A "Rerun match" (or "Run the first match") button is shown only when the list's `may_run` is true. It posts a run, shows a `Saved · N funders checked · X strong, Y medium` status, and bumps a counter that reloads the list. Without a saved run, a card explains who can run the first one.
  - **Row (`MatchRow`).** Rank, funder mark, name and type, a "Proposal" tag if one is started for this funder, a "Judged on N of 100" tag when the row is `held_back`, the line "Place not recorded — check their site" for a `place_unknown` row, the tier word (a weak row reads "Low") and score, and the check chips (or "Hidden by …" for a hidden row).
  - **Card (`MatchCard`).** It is mounted only while its row is open, and fetches the detail when it mounts (a failed load shows the error in place). It shows "Checks on record" (each check chip with its note and action, plus the funder's own bars and other `not_judged` lines; the lines already shown beside a blank criterion are filtered out; the text says checks do not change the score), the fit score out of 100 with a bar and a `Delta` ("▲/▼ n since the last run") only when both the score and `prev_score` exist and differ, each criterion as `points/max` with its note and cites (a null criterion reads "Not recorded, left out of the score"), "Judged on N of 100 points" when `card.judged` exists, and "What would make this match stronger" from `improve`. It still renders a saved match-v2 detail (an `eligibility` criterion, no `checks`, no `judged`). Actions: the proposal action, "Open funder profile" and, for those who may run, Hide or Restore (a failure keeps the row and shows the reason).
  - **Proposal action.** The card's `ProposalAction` is described in the next section. If the `proposals` view were in `COMING_SOON` (`frontend/features/ask/lib/comingSoon.ts`), the card would show a disabled "Start a proposal brief" with a "Coming soon" tag and the list would drop the proposal filter. The set is currently empty, so both are live.

  See [Frontend](frontend.md).

## From a match card to a proposal

A match card is the only way a proposal begins. The card's `ProposalAction` (in `MatchCard.tsx`) shows what is already started for that org and funder: one proposal gives "Open proposal →" opening it, several give the same button opening the Proposals view filtered to that funder. These are shown to anyone. Only when the list's `may_run` is true (passed down as `mayRun`) and nothing is started does it show "Start a proposal brief". A member who may not run therefore sees only the open action, never a start button.

```mermaid
sequenceDiagram
    participant C as MatchCard
    participant A as POST /api/proposals
    participant M as repositories/proposals.match_for
    participant G as proposals/gates.build
    participant DB as proposals table
    C->>A: org slug, funder_id, title
    A->>A: find_org, may_read then may_run
    A->>M: this funder in the latest saved run
    M-->>A: score, run_at, full detail
    A->>G: detail, india_csr, funder_type
    G-->>A: step 1 requirements
    A->>DB: insert work at stage 1, summary
    A-->>C: 201 id
    C->>C: nav.open(id), list reloads
```

1. **Naming.** The card opens an inline form prefilled with `"<funder> proposal"`. `startProposal(org.slug, funder.id, title)` in `proposals/api.ts` posts `{org, funder_id, title}` (title 1-200 characters) and refreshes the shared proposals store (`useProposals`) that also feeds the sidebar count and the "Has a proposal" filter. On success, `nav.open(id)` calls `AskWorkspace`'s `openProposals`, which sets the URL to `view=proposals&proposal=<id>` and so opens the Proposals view on that proposal. A failure is shown beside the form.
2. **Permission.** `create_proposal` uses `funder_matches.find_org` on the caller's pool: 404 when the org is unseen or unreadable, 403 ("for the organisation's admins and stewards") when the caller can read but not run. This is the same `may_run` rule that guards saving a run, and migration `0048_proposal_work.sql` aligned the `proposals` insert and update policies to `app.my_match_org_ids()` or staff, so RLS enforces it again. Members still read.
3. **A saved match is required.** `repositories/proposals.match_for` reads the funder's row, with its full detail and the funder's `india_csr` and type, from the org's **latest** saved run only. If the funder is not in it, the route returns 409 "This funder isn't on the latest Funder Match run's list." Because a run keeps only strong, medium, Place unknown and hidden funders, a funder that scored under 55 cannot start a proposal until a later run keeps it. A proposal therefore always rests on a stored, cited judgement, and not on a live recomputation. (The `proposals` table does have backend readers and writers: `repositories/proposals.py` and `api/routes/proposals.py` list, read, create and save it under the caller's RLS.)
4. **Step 1 comes from the match detail.** `proposals/gates.build` is pure. From match-v3 on the registrations are saved as `checks`, so it takes the on-record text from each check's note (plus `not_judged`), falling back to the `eligibility` criterion for a saved v2 run. It builds requirements for 12A, 80G and audited accounts, plus CSR Form 1 when the funder's `india_csr` is true, or unrecorded with a type in `CSR_POSSIBLE`, plus FCRA when the match has an `fcra` check (foreign or mixed money). `csr1` and `fcra` are `hard` (CSR Form 1 only when `india_csr` is surely true), and `steps.exit_check` reports a hard requirement answered No as "needed by the funder", so that answer stops the step. Each "The funder's own bar" line becomes a free-text requirement of 240 characters at most that Sangam does not check. `earlier_phase` is true when the `relationship` criterion earned points.
5. **The record.** `new_work` (in `api/routes/proposals.py`) stores the requirements and their cites, an empty `gates` map, `earlier_phase`, the match id, score and `run_at`, the proposals rubric version, the funder's newest `proposal_template` document (found by `repo.funder_form`) when Sangam holds one, a default style, and `stage: 1`, plus empty containers for later steps. `readiness.summary` gives the initial summary, and `repositories/proposals.create` inserts the row.

After creation the proposal is edited through code-checked steps, which this page does not cover. See [Proposal Copilot](proposal-copilot.md) and [Proposal lifecycle](../workflows/proposal-lifecycle.md).

Rerunning Funder Match later does not change a started proposal. The proposal keeps the match id, score, `run_at` and requirements it was created with, and `fit_score` in the list reads that stored score from `work.match`.

## Quick scans: a funder or organisation Sangam does not hold

Ask has two tools that read the web for an entity with no row, then hand the result to the same code-judged rubric. A quick scan is the one place where a model sits in front of the matching, and it only turns pages into cited facts. Whatever it returns is headed "Quick scan · <name> · not in Sangam", never presented as a Sangam record.

- **`quick_scan_funder(funder_name, org_id=None, places=None, themes=None, populations=None)`** scores an organisation (recorded, or described with the same ids `compare_fit` takes) against a funder found on the web. The reply is a "Quick scan" header, the fit in `compare_fit`'s layout (statuses only, no score, for a described organisation) and a `facts the fit rests on:` list.
- **`quick_scan_org(org_name)`** reads where an organisation works, on what and for whom, and returns the ids to pass to `compare_fit(places=, themes=, populations=)` next. It scores nothing itself. If it finds neither a place nor a theme Sangam knows, it says `compare_fit` cannot match it.

```mermaid
flowchart TD
    N["name_problem: at most 120 chars, no URL or email"] --> W["may_run for org_id, else may_scan"]
    W --> H{"held_funder / held_org"}
    H -- "Sangam holds it" --> P["point to compare_fit with the id"]
    H -- "no" --> R{"recent_brief: 30 days, or today's row"}
    R -- "usable" --> F["findings from the saved brief, no search"]
    R -- "no" --> K["daily cap, Tavily key, then claim a row"]
    K --> S["2 searches, 8 pages, 15 s, one utility-model read"]
    S --> J["findings kept only from searched URLs"]
    J --> B["partial brief saved to entity_research"]
    F --> M["scan.profile() or scan_org.ids()"]
    B --> M
    M --> C["compare() under match-v5"]
```

### Guards before any search

- **Name.** `scan.name_problem` refuses an empty name, one over `MAX_NAME` (120) characters, or one containing `://`, `www.` or `@`. The name is the only thing a scan sends out.
- **Who.** With `org_id`, `matching.may_run` (steward, admin or staff of that org). Without it, the user must be signed in and pass `may_scan` (staff, or admin or steward of any organisation). `quick_scan_org` always uses `may_scan`. Anyone else gets `quick scan refused: quick scans are for Sangam staff and organisations' stewards and admins.`
- **Already held.** `quick_scan.held_funder` and `held_org` use Scout's catalog matchers (`resolve_funder`, `resolve_org`) and ignore anything whose `registry_status` is `hidden`, so a hidden record is never named. A hit refuses the scan and points to `compare_fit` (the reply says "is likely" for a trigram match). `held_org` ignores a website on a shared host such as Facebook or LinkedIn. The check runs again after the read against the name and website the pages gave, so a funder found only by the name on its own site still goes to `compare_fit`.
- **One scan per kind per question.** In `ask/middleware.py`, `quick_scan_refusal` (wired through `CompareFitBudget` and its `REFUSALS` map) refuses a second `quick_scan_funder` or `quick_scan_org` in the same turn. After any web result in the thread (an earlier scan, or Anthropic's native web search or fetch), a scan runs only on a name that appears in the user's latest message, so page text cannot steer the name to carry data out. `test_quick_scan.py::TestOneScanPerQuestion` covers the one-per-turn rule.

### Reuse, claim and the daily cap

`repositories/quick_scan.py` keeps the scan's state in `entity_research`, the same table Scout's researchers use. `recent_brief` returns the newest brief of the same kind and scan reason that is `complete` or `partial` and under `REUSE_DAYS` (30) old, or any row dated today, ignoring rows still holding the `PENDING` summary. A reused brief costs no search or model call, and the reply gives its date. A `wrong_entity` or `not_found` row from today stops a repeat ("found no usable facts"), unless the `not_found` row recorded a canonical name that Sangam now holds, in which case the pointer to `compare_fit` is returned.

Before searching, `_may_search` checks `scans_today(ALL_SCANS)` against `quick_scan_daily_cap` (default 200; funder and organisation scans share one count) and that `tavily_api_key` is set. `claim` then inserts the day's row *before* the search runs, so a scan that times out or fails still counts. `ON CONFLICT (slug, researched_on)` takes over only the scan's own unfinished row and returns nothing when a researcher's row holds the name, and the tool then refuses to search ("already on file and is not a quick scan"). The key is `scan.slug`, which hashes the name (`scan-` plus a SHA-1 prefix) when slugify would drop letters, the name mixes scripts or it is too long to keep whole. `finish` fills the claimed row and leaves a row a researcher has replaced alone; `keep_brief` is `finish` with a failed save logged rather than raised, so the answer still reaches Ask.

### Search, read and findings

- **Search** (`scan.search`): two Tavily `basic` searches run at once (`QUERIES`: focus, states and eligibility; CSR spend and grant size, or for an organisation its programmes, states and beneficiaries), up to 5 results each, de-duplicated by URL, capped at `PAGES` (8) pages of `PAGE_CHARS` (4,000) characters.
- **Read** (`scan.read`, `scan_org.read`): one structured-output call on `utility_model` with `function_calling`, run quietly so it is not streamed to the chat. The schema (`Scan`, `OrgScan`) demands a verbatim quote and a URL for every fact and offers the taxonomy's theme and population codes (at most three themes). If the whole reply fails validation, `lenient` validates each field alone so one bad field (or one bad `Place`) drops itself, not the read. Search and read together stop at `SCAN_SECONDS` (15); on timeout the tool says it did not finish and saves nothing, though the claimed row still counts.
- **Findings** (`scan.findings`, `scan_org.findings`): the read becomes Scout's own finding types (`IdentityFinding`, `CsrSpendFinding`, `StatedGeographyFinding`, `EligibilityGuidelineFinding`), each at `confidence="medium"`. A finding whose `source_url` is not among the pages searched is dropped, and one Scout's model refuses is dropped alone. Money is kept only when `trusted_money` says so: the funder's own site, or a page that is neither a manual aggregator nor media in the access registry. A yearly total also needs a stated fiscal year and is stored with domain `others`. An organisation's places carry the role `operates`, a funder's `priority`.
- **Brief** (`scan.brief`, `scan_org.brief`): an `EntityResearch` with `status="partial"`, `stopped_reason` set to the scan's fixed reason text (which is also how the cap and reuse find it) and every concept the scan did not reach as a gap, so Scout's pool, change check and top-up treat it as a researcher that stopped early. A read that found nothing is saved too (`not_found`, or `wrong_entity` when the pages were about another organisation), for the cap and to stop repeats.

### From findings to a profile

`scan.profile(name, found, tax, places)` builds the `FunderProfile` that `_funders` would have loaded for a held funder, with `id=0` and `scanned=True`: type, `india_csr` and grant band converted to rupees (`to_inr`), themes through `TAG_SLUGS` into the taxonomy (unknown codes dropped), populations, one `spend` entry per stated year (so capacity can be judged) and places. Places go through `place_id` against the existing `locations` rows (a country "India", a state by `canonical_state`, a district by `district_key` under that state); **a scan never inserts a place**, and a name that does not resolve is listed as "places not in Sangam's location list, left out of geography". The funder's own bars stay empty, so eligibility is shown as a sourced fact and is never scored. `scan_org.ids` does the equivalent for an organisation, returning sorted location, theme and population ids plus the unplaced names, and only `stated_geography` findings count as its places.

`quick_scan_funder` then runs `compare([funder], shortlist=False)`, strips the `[funder:0]` and `[activity:0]` markers that would cite no row (`NO_ROW`), and appends `scan.facts`: one line per fact with the value, the source site and the quote capped at `SHOWN_CHARS` (200), with the quote omitted for eligibility. Every failure is returned as a `quick_scan_… failed:` or `refused:` string, never raised.

### Status of the design

`docs/features/2026-11-19-funder-quick-scan.md` is the design. Its header still reads "Draft v2, 2026-12-04 … Nothing built yet", its milestone checklists are unticked, and `docs/CHANGELOG.md` has no entry for the quick-scan feature itself (it only mentions quick scans in passing, in a plain-language step-label entry and the `compare_fit` access entry), so the document and the changelog do not yet record this as shipped. The code is in the tree and the pieces this page describes are present: both tools in `TOOLS`, quick-scan rules in `ask/instructions.md` and a tool label registered with `label()` at the foot of `ask/tools/matching_tools.py` (the generated `frontend/lib/toolLabels.json` carries it to the UI). The code has moved past the draft in places: the draft says "Funders only" and the organisation must already be in Sangam, where the code adds `quick_scan_org` and lets an organisation be described in chat; its settings section names a `QUICK_SCAN_MODEL` setting, where the code reads `utility_model` and only `quick_scan_daily_cap` is a quick-scan setting. Treat the milestone-two items as unfinished: the `funder-matching` skill does not mention the scan tools, and this page has not verified the evaluation golden case or an acceptance run.

## Version history

match-v1 (earlier) judged theme on Darpan `sector` tags. match-v2 (2026-10-11, #161) compares the theme taxonomy tree. Only the theme criterion and the version changed, and old saved runs keep their stored `rubric_version`.

match-v3 (2026-11-30, #514, `docs/features/2026-11-30-funder-match-v3.md`) changed the arithmetic and the screen: six criteria totalling 100 (theme 35, geography 30, population 5, relationship 10, funding size 15, capacity 5); eligibility became unscored checks; theme is scaled by the funder's focus; geography rewards a shared district far above a shared state; and strong requires at least 65 judged points. The screen became one compact row per funder with buckets and team-wide hiding. Saved v2 runs stay readable: their card has no `judged` or `checks`, so no floor applies. After deploying v3, `make migrate` then `make match` for every org, since an org's latest run is still v2 until then. `docs/features/2026-10-07-funder-matching-in-code.md` describes the original design and is partly superseded.

match-v4 (2026-12-11, #559/#621, `features-plans/funder-match/2026-12-11-match-v4-spend-places.md`, status "approved") made geography follow the money: a shared district or state scores by its share of the funder's placed India grant spend, a token share scores 0 yet is still named as shared, PAN India earns 5 at 20% of placed spend, stated `priority` places keep full points, and other stated places are read only when no spend is tied to a state. The MCA loader (`ingest/funder_data/mca.py`) writes India's location id on a line filed as PAN India. The changelog records it as merged. The plan's deploy order (rerun the MCA load, delete the redundant activity-backfill `funder_locations` rows on production after a backup, then `make match` and compare v3 and v4 runs) is a set of operator steps; this page does not verify that they were done.

match-v5 (2026-12-12, `features-plans/funder-match/2026-12-12-match-v5-non-filed-funders.md` and `…-match-v5-plan.md`; both plan documents still read "draft"/an implementation checklist, and the changelog marks the work "unmerged") is **built in the tree**: the `filed` bit, the presence rule for unfiled funders (never below v4), `Match.look = "place_unknown"` saved in `card.look`, and the Funder Match screen with a Place unknown bucket in place of Low, with typed search spanning every visible bucket. No migration; `make match` after deploy re-saves runs under v5, and until then the page shows v4 runs with an empty Place unknown bucket (it says to run the match again). It differs from the plan in one visible way: the plan's "N more funders score under 55" line is a static sentence ("Funders scoring under 55 aren't kept…") because runs no longer store those rows (below). The plan's documentation and design-system tasks (ARCHITECTURE and CLAUDE.md wording, the design-system kit page, a production what-if) are not verifiable from the code and are **not confirmed done**. The plan's what-if figures (about 265 unfiled strong and 1,431 unfiled medium, 2,048 flagged pairs on production) are estimates from a read-only run, not repo-checked.

Three changes follow from later work and are also marked "unmerged" in the changelog:

- **Runs keep only fits and are pruned (2026-12-18).** See Saved runs above. The changelog's deploy note is a one-off SQL trim of existing runs, then `make match`.
- **Saved-run answers and wider `compare_fit` access (2026-12-15, #616 and #637).** `compare_fit(org_id)` runs for any signed-in user (reading under RLS unless the caller may run), answers from the latest saved run for those who may run, and the funder reads were rewritten as three set-based queries (the SQL parity test above).
- **Spend-first funder tags (2026-12-12, #590, `features-plans/funder-match/2026-12-12-spend-first-tags.md`, status "draft").** Partly built: migration `0081_funder_tags_stated.sql` adds the `stated` role, the retag in `ingest/funder_data/themes.py` can mark a research tag a filing contradicts as `stated` (earlier role kept in `note`), and Funder Match ignores `stated` tags and ranks `irs990pf` as a filed source. The plan's one-off re-classification of 990-PF "no fit" lines and the production dry run and apply are operator steps this page cannot confirm. See [Funder data pipelines](funder-data-pipelines.md).

## Tests that matter

- `backend/tests/test_matching_rules.py` covers each rule's met, partial, fail and unknown path with pure fixtures (theme grains and focus, geography levels, credential edge cases, funding size, the three-fiscal-year capacity window, taxonomy ancestor and clause rules). `test_matching_rubric.py` pins the arithmetic: maxima and score, tier and `held_back`, status and state points, focus, fiscal years, and the cite rule.
- `backend/tests/test_matching_sql_parity.py` (integration-marked) is the SQL parity test: for `TAGS`, `BREADTH` and `SPEND` it asserts that the set-based queries in `repositories/matching.py` return the same row bag as the per-line queries they replaced (kept in `scripts/bench_match_load.py`), as owner, member and staff, on edge funders. Any change to those queries or to `INDIA_GRANTS`, `RANK` or the stated-tag filter should keep it green. The rules themselves are pure Python and are covered by `test_matching_rules.py`, so SQL decides which rows the profile holds and Python decides what they score.
- `backend/tests/test_funder_match_keep.py` covers what a run keeps: only strong, medium and `place_unknown` rows, every kept row carrying the run's totals in `card.run`, a hidden funder kept whatever it scores, a run with no fit still keeping its best row, and `run_and_save` reading hidden ids and pruning as the owner while writing as the caller, with a failed prune logged and never failing the save.
- `backend/tests/test_funder_match_runs.py` covers the saved-run row shape (scored and unscored) including the `look` flag and `recorded`, the run route's 201, 403, 404 and 401 cases, the list route's ordering, tiers, `prev_score`, hidden counts and stored-totals counts (a hidden weak funder counts only as hidden), a v2 row with no floor and a pre-v5 card reading back with no `look`, the hide and restore gates, and the `compare_fit` gate (`TestCompareFitGate`: a steward reads as the owner, a member without a role reads as themselves under RLS, and a signed-out caller is refused before anything is read). `test_funder_match_insert.py` covers the insert against a database: rows and details land together, a member cannot save a run, an empty run writes nothing, `make match` saves with no runner, and a run bigger than one batch keeps every detail with its row.
- `backend/tests/test_scores.py` covers the separate `/scores` API: the adjustment route stamps the signed-in user as `adjusted_by`, returns 404 for an unknown score and 422 for an empty reason, the list uses the `items/total/limit/offset` envelope and rejects an oversized `limit` with 422.
- `frontend/features/ask/views/funder-match/__tests__/MatchCard.test.tsx` mocks `call` and the proposals store. It checks the score, criteria, "Judged on" line, check chips and "▼ 12 since the last run" delta, that the detail loads from `/api/funder-matches/5/detail`, that a v2 detail still renders, that a failed load shows its error, that a member sees no start or Hide button, naming and starting a proposal (`nav.open` with the new id, failures keep the form open), the open-proposal variants, and Hide and Restore. `views/__tests__/FunderMatchView.test.tsx` covers the list fetch, the rerun `POST` and the reload that follows, and `lib/__tests__/rest.test.ts` pins the URL shapes.
- `backend/tests/test_compare_fit_profile.py` covers profile mode: a described organisation leaves relationship unknown and gets no credential checks, the reply carries `read as:` and no score, tier or `[org:0]` marker, bad arguments fail before anything is read, an anonymous caller is refused, funders are read as the caller and `may_run` is never asked, unknown ids and unseen funders fail without a reply, two profile calls with different places are not a repeat for the budget, and a description shared with the whole catalog stays under the size budget with the "and N more" tail.
- `backend/tests/test_quick_scan.py` covers the quick scans with search, model and repositories mocked: name refusal, findings becoming Scout's finding types (a fact from an unsearched page, or one Scout would refuse, is dropped alone), the partial brief's gaps, the profile matching a held funder's, unknowns staying unknown (a scanned funder with no place is unknown on geography), money from a directory or the press left out but the funder's own site trusted, a scan never adding a place, both searches running with each page read once, field-by-field recovery of a malformed read, and the tool paths (reuse with no search, a held funder pointed to `compare_fit`, refusals without searching, a find-nothing search or a timeout still counting toward the cap, hashed slugs for non-Latin names, no placeholder id leaking to Ask, and no raise).
- `backend/tests/test_compare_fit.py` covers the text reply of `compare()` plus `render()` with prepared matches. The worst-case shortlist stays under a 60,000-character budget (the share of deepagents' 20k-token eviction limit) and spans many lines. Only the top `FULL_DETAIL_MAX` funders appear in full, with no `summary:` lines, and the rest are one-liners that end in their first gap. Named funders carry every field. The two not-scored lines keep "nothing in common" apart from "nothing recorded".
