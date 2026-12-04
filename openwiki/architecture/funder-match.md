---
type: architecture
title: Funder Match
description: How the in-code match-v3 rubric scores one organisation against funders with no model involved, covering profile loading, the six scored criteria and the unscored checks, tiers and the strong floor, saved runs and their RLS, hiding, the places it is consumed (compare_fit, REST, make match, the UI), and how a match card starts a proposal.
tags: [funder-match, match-v3, rubric, rls, compare_fit, saved-runs, hidden-funders]
verified:
  - by: openwiki/0.7.2
    at: 2026-12-04T09:10:24.969Z
sources:
  - id: openwiki-source-3bce7721dfe72764acead2da
    resource: repo://backend/app/api/routes/funder_matches.py
  - id: openwiki-source-e0103e1ba2cbec5a0f421c56
    resource: repo://backend/app/api/routes/proposals.py
  - id: openwiki-source-62856e43366ce312d8fa652f
    resource: repo://backend/app/api/routes/scores.py
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-f675a01c36b7a806924914b8
    resource: repo://backend/app/ask/middleware.py
  - id: openwiki-source-4c1427c2f37a53fce3022d75
    resource: repo://backend/app/ask/skills/funder-matching/SKILL.md
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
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
  - id: openwiki-source-0d66a555db38957a5df266b0
    resource: repo://backend/app/repositories/scores.py
  - id: openwiki-source-32973df7d69d78ccef1499ff
    resource: repo://backend/tests/test_ask_budgets.py
  - id: openwiki-source-d642d26fca955a56c4af2c1a
    resource: repo://backend/tests/test_compare_fit.py
  - id: openwiki-source-51f4392f2fa38bb658665986
    resource: repo://backend/tests/test_funder_match_runs.py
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
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-a8e86de9db091e4489b95699
    resource: repo://docs/features/2026-10-11-funder-match-v2-themes.md
  - id: openwiki-source-a1075fa0a186180c917e5e05
    resource: repo://docs/features/2026-11-30-funder-match-v3.md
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
generated: { by: "openwiki/0.7.2", at: "2026-12-04T09:10:24.969Z" }
---

# Funder Match

Funder Match scores one organisation against funders under the **match-v3** rubric (`RUBRIC_VERSION = "match-v3"`). **No model is involved in judging.** The same recorded rows always give the same score. A model's only job, in Ask, is to repeat what the tool returns. The rubric is pure Python over two in-memory profiles, and the result is saved or returned as JSON.

The code lives in `backend/app/matching/`. The SQL that fills the profiles is in `backend/app/repositories/matching.py`. Saved-run persistence and hiding are in `backend/app/repositories/funder_matches.py`.

## Where to change what

| You want to change | Edit | Why |
|---|---|---|
| How a criterion or check is judged (what counts as a shared theme, a held credential, a fit of grant size) | `matching/rules.py` | `rules.py` judges, and it also holds the spelling sets (`AUDIT_DOC_TYPES`, `HELD`, `LAPSED`, `CSR_POSSIBLE`, `CATCH_ALL_DOMAIN`) and the check labels (`ITEMS`). A new spelling seen in data is a one-line change there. |
| A point value, a maximum, a tier threshold, the strong floor, a fiscal-year window | `matching/rubric.py` | `rubric.py` only counts: `CRITERIA`, `THEME`, `FOCUS`, `BREADTH`, `GEOGRAPHY`, `GEOGRAPHY_STATE`, `STRONG`/`MEDIUM`, `STRONG_MIN_JUDGED`, `FUNDING_*`, `CAPACITY_*`. It has no pool, no async and no pydantic. |
| Card wording, the summary, tier words | `matching/match.py` | The write-up is built from templates, not generated text. |
| Which rows are read, and which funder money counts | `repositories/matching.py` | `rules.py` does no I/O. |

`matching/CLAUDE.md` is a short pointer: facts (criteria, points, tiers, saved runs) live on this wiki page, rules and decisions live in `docs/ARCHITECTURE.md` §5, a rule change goes in `rules.py`, a point value or tier in `rubric.py`, and `make wiki-update` should be run afterwards. If you change the arithmetic in a way that alters scores, change `RUBRIC_VERSION`, because saved runs record the version they were made under and the UI compares like with like.

## The pipeline

```mermaid
flowchart TD
    A["repositories/matching.load()"] --> B["OrgProfile, FunderProfile list, Places"]
    B --> C["rules.judge(): 6 Findings"]
    B --> K["rules.checks(): Check list + bars"]
    C --> D["rubric.score(): earned, judged_max, of_100"]
    D --> E["rubric.tier(): strong floor"]
    C --> F["match.py: card, summary, improve, not_judged"]
    K --> F
    E --> G["assessment.Match"]
    F --> G
    G --> H["compare_fit text reply"]
    G --> I["service.rows() then insert_run()"]
```

One `match()` call per org and funder pair, shown from profile loading to the two outputs.

### 1. Profile loading

`matching.load(pool, org_id, funder_ids, timeout_ms=5000)` reads everything in one read-only transaction: `SET TRANSACTION READ ONLY` plus `SET LOCAL statement_timeout`. These are the same guards as the SQL tools, because the pool is shared with the checkpointer, which writes. It returns `(OrgProfile | None, list[FunderProfile], Places)`.

- **Funder scope.** `funder_ids=None` means every funder. The same `(%(ids)s::bigint[] IS NULL OR col = ANY(%(ids)s))` plan serves one pair or the whole registry, so the query count is fixed.
- **Taxonomy.** A `Taxonomy` is built from `tags` of kind `domain`, `theme`, `sub_theme` and `csr_sector`, plus `tag_links` to Schedule VII clauses. A tag brings its ancestors (sub-theme, theme, domain). A sub-theme brings only its own clauses. A theme reaches every clause its sub-themes do. Darpan `sector` tags are left in the database and never read.
- **Org side.** It reads its own tags and every programme's tags, locations, identifiers (`org_identifiers`), financials, document types, and the `funder_activity` lines naming it as `partner_org_id` (India or unspecified recipient country only).
- **Funder side.** Its own tags, plus the domain, theme and clause classification of each of its India grant `funder_activity` lines, so a classified spend line says what the funder funds. Places come from `funder_locations` plus `footprint` activity lines. The `registered` role goes to `registered_ids`, because where a funder is registered is not where it gives. The "Its own bar" and "Disqualifiers" paragraphs of its `funder_eligibility` document become `bars`. `money_origin`, `grant_size_min/max` and `india_csr` come from the funder row.
- **Which money counts.** Spend and capacity lines use `INDIA_GRANTS` (a grant or unspecified flow type, India-only or India-share basis, India or unspecified recipient country, not a duplicate of a filed grant). Theme-focus spend lines also apply `ONE_SOURCE`: for each funder and year, IATI projects when it counts any, else what research found, never both. `tagged_spend` and `spend_lines` (amount plus where the line sits in the theme tree) feed the theme focus multiplier, and `sub_theme_count` feeds the breadth fallback.
- **`may_run(pool, user_id, org_id)`.** It returns true for staff, or an `admin` or `steward` of that org, and false when there is no user. It mirrors the RLS insert rule below.

### 2. Rules (`rules.py`)

`judge()` returns one `Finding` per scored criterion in the rubric's fixed order. Each wraps a `Criterion` (code, points, note, cites) with the card line, `improve` actions and `not_judged` text. Six criteria add to 100:

| Criterion | Max | How it is judged |
|---|---|---|
| theme | 35 | Finest grain both sides share, finest first: sub-theme 35, theme 17, Schedule VII clause 11, domain 5. `domain-others` is excluded from the domain grain. The funder's **focus** then scales the points: the share of its tagged spend that falls on what both sides share (each line counted at the shared grain, or at its own finest grain when tagged more coarsely): 20% or more x1.0, 5% or more x0.6, else x0.3. With no tagged spend, breadth decides: up to 5 sub-themes x1.0, up to 12 x0.8, more x0.6. If no programme carries the shared grain, the grain's points are capped at `THEME_NO_PROGRAMME` (21) before scaling, and an action says how many points a recorded programme would add. Zero when both sides have themes and none are shared; unknown when a side has none. |
| geography | 30 | Shared district 30; shared state 24, 18 or 12 depending on how many states the org works in (up to 3, up to 8, more); funder gives across India 5 (only when the org has places); funder region containing an org state 5. A district's state is its parent. Zero when both sides have places and none are shared, and also zero ("Location not recorded") when the org has places but the funder has none. Unknown when the org has none, or when a funder region has no recorded member states, because it can neither match nor rule out. |
| population | 5 | All or nothing: any shared population tag gets 5, both sides recorded with none shared gets 0, otherwise unknown. |
| relationship | 10 | A confirmed partner line from this funder gets 10. A line with status `unconfirmed` gets 5. No line gets 0, with an action to record contact. |
| funding_size | 15 | Needs a funder grant range and the org's latest `total_income`, else unknown. The smallest grant at or below income gets 15, up to `FUNDING_STRETCH` (2x) income gets `FUNDING_PARTIAL` (8), above that 0. |
| capacity | 5 | Spend recorded in the last three completed Indian fiscal years (April start): 5 for all three years, 3 for some, unknown for none. |

#### Checks: eligibility earns nothing

match-v2's 20-point eligibility criterion is gone. `rules.checks()` returns a list of `Check` objects (`12a`, `80g`, `audits`, `csr1`, `fcra`) and a list of `not_judged` lines. A check has a `state` of `held`, `short`, `not_recorded` or `unreadable`, a note, and an action when not held. **Checks never change the score or tier.** They appear as chips on the card.

- `12a` and `80g` come from `org_identifiers` rows. Lapsed or expired rows count as short; a held row alongside a lapsed one, or `check_blocked`, is `unreadable`; a "claimed" credential counts as held and says so. `audits` is held at three audited years or three audit documents.
- `csr1` is checked when the funder's `india_csr` is true. When it is unrecorded and the funder type could be CSR (`CSR_POSSIBLE`), a `not_judged` line says whether the money counts as Indian CSR isn't recorded.
- `fcra` is checked only when `money_origin` is `foreign` or `mixed`. An unknown origin adds a `not_judged` line instead of a chip, since most funders' origin is unrecorded.
- The funder's own free-text bars are listed in `not_judged` for human review and never scored.

Two invariants make the results trustworthy:

- **Unknown is never zero.** A criterion with `points=None` is excluded from both earned and possible points. The summary says it was "left out rather than scored as zero". Absent data is `None`, and only a recorded mismatch is `0`.
- **A judged verdict must cite its rows.** `Criterion` validates that points are within `0..max`. It also requires `cites` markers such as `[org:9]`, `[funder:7]` or `[activity:3]` whenever points are set. The only exception is a zero for relationship, where the finding is that nothing is recorded. `status` (`met` at 80% of max, `partial`, `fail`, `unknown`) is a computed field of points, so it cannot disagree with the arithmetic.

### 3. Rubric, score and tiers (`rubric.py`)

`score()` returns `None` when neither `theme` nor `geography` earned any points. With no shared place or theme there is nothing to score on, and the pair is **not scored**. Otherwise `of_100 = round(100 * earned / judged_max)` over the criteria that were judged.

Tiers: `strong` at 75 or more, `medium` at 55 or more, `weak` below, `not_scored` when there is no score. **The strong floor:** a score of 75 or more on fewer than `STRONG_MIN_JUDGED` (65) judged points is held back to `medium`, because too little is recorded to call it strong (`held_back()`). A judged_max of `None` (a v2 row) is never held back. Summaries add "Judged on N of 100 points: too little recorded to call it strong".

`assessment.Match` computes `score` and `tier` from its criteria and rejects a criteria list that is not every rubric criterion, once, in rubric order. `match.py` builds the rest from templates: a not-scored match gets a single card line ("No shared place or theme recorded") and no `improve` actions; otherwise the card has up to two best "fit" lines (a met criterion, or any shared theme or place) and up to two gap lines. `not_judged` lists each unknown criterion, the criteria's own lines and the funder's bars, and `improve` also lists what to record so an unknown criterion can be judged.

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
    S->>W: insert_run(writer, run_id, run_by, rubric_version)
    W->>W: advisory lock, one transaction, rows plus details
    R-->>UI: 201 run id, tiers, funders_checked
```

A run is read as the owner and written as the caller, under that caller's RLS.

`service.run_and_save(reader, writer, org_id, run_by)` reads as the owner, so every runner judges identical inputs regardless of who they are. It writes as `writer`, under that writer's RLS, with one fresh `run_id` per call. It returns the run id, time, rubric version, funders checked and a tier count over `strong`, `medium`, `weak` and `not_scored`. It raises `LookupError` for an unknown org.

`rows()` turns each match into a `funder_matches` row and a `funder_match_details` payload. The row has a nullable `score` and a `card` JSON holding the reasons, `judged` (judged points, null when unscored) and each check's key and state. The detail holds the summary, criteria, score, `not_judged`, `improve` and the full `checks`. Not-scored rows carry empty criteria and empty `not_judged`.

`funder_matches.insert_run` writes all rows of one run in one transaction. It first takes `pg_advisory_xact_lock(4104, org_id)`, so only one run per org is written at a time. Every row shares one `run_at`, which is the transaction's `now()`. Rows go in batches of 1000 (`BATCH`) with a few statements per batch, not two per funder. A rerun adds a new `run_id` and never edits old rows.

### Schema and RLS (`db/migrations/0042_funder_matches.sql`)

- `funder_matches` has one row per org, funder and run (`UNIQUE (run_id, funder_id)`) and an index on `(org_id, run_at DESC)`. `score` is `smallint` 0-100, with NULL meaning "checked, nothing to score on". `run_by` is NULL for `make match`. `rubric_version` is stored per row. `funder_match_details` is keyed by `match_id` and holds the `detail` JSON.
- **Append-only.** `authenticated` gets only `SELECT, INSERT`. There is no `UPDATE` or `DELETE` grant, so a saved run cannot be edited by any role.
- **Read policy.** A row is readable when `org_id IN app.my_org_ids()` or the caller is staff. A detail row is readable exactly when its match is visible.
- **Insert policy.** `org_id IN app.my_match_org_ids()` (the `SECURITY DEFINER` function listing orgs where the user is `admin` or `steward`) or staff, and `run_by = app.user_id()`. A detail insert is allowed only beside a match the caller wrote. So a plain member reads results but cannot run. A caller cannot forge another user's `run_by`.
- `make match` connects as the owner and passes `run_by=None`, which bypasses RLS and so is not subject to these policies.

See [Auth, roles and RLS](auth-roles-rls.md) for `app.my_org_ids()`, `app.is_staff()` and the caller pool, and [Data and migrations](data-and-migrations.md) for migration numbering.

### Hiding a funder (`0067_funder_match_hidden.sql`)

Hiding is a team-wide, reasonless setting keyed by **org and funder, not by run**, in the `funder_match_hidden` table, so a rerun never undoes it. The row records `hidden_by` and a `hidden_by_name` stored at hide time (a member cannot read a teammate's `users` row) and `hidden_at`. `authenticated` has `SELECT, INSERT, DELETE`; read follows org membership or staff, while insert and delete require `app.my_match_org_ids()` or staff (and insert requires `hidden_by = app.user_id()`). The list query left-joins this table, so each row carries `hidden`, `hidden_at` and `hidden_by`.

## Stored fit scores: the separate `/scores` API

Do not confuse saved Funder Match runs with the older `fit_scores` tables. They are two different stores:

| | Funder Match runs | Stored fit scores |
|---|---|---|
| Tables | `funder_matches`, `funder_match_details`, `funder_match_hidden` | `fit_scores`, `fit_score_items`, `rubrics`, `rubric_criteria`, `score_adjustments` |
| Written by | `matching.service.run_and_save` (code, `match-v3`) | Seed data (`seed/seed.py` loads rubrics, KABIL fit scores and adjustments) and manual scoring (`scored_by` defaults to `'manual'`) |
| Routes | `/funder-matches` | `/scores` (`api/routes/scores.py`) |
| Mutability | Append-only runs, no UPDATE or DELETE grant (hidden rows can be inserted and deleted) | Rows are read-only through the API, but a manual adjustment log can be appended |

`api/routes/scores.py` (prefix `/scores`) exposes three routes, all backed by `repositories/scores.py`:

- `GET /scores` returns a `Page[FitScoreOut]` (`items`, `total`, `limit`, `offset`) filtered by `org`, `funder` (each matched against slug or numeric id) and `rubric` (a `rubrics.version`). Rows are ordered by rubric version, then `total_score` descending, then id. Paging goes through `fetch_page`, and a `limit` over the maximum is rejected with 422, not silently clamped. The Ask page fetches `/api/scores?limit=100` server-side to build its index.
- `GET /scores/{id}` returns `FitScoreDetail`: the score, its `items` (one per rubric criterion, joined to `rubric_criteria`, ordered by code, with justification) and its `adjustments` log in time order. It returns 404 when the id is unknown.
- `POST /scores/{id}/adjustments` records a manual adjustment (`criterion_id`, optional `old_score`, `new_score >= 0`, non-empty `reason`) and returns 201. The route stamps `adjusted_by` from the signed-in user (`require_user`), so a caller cannot choose it. It returns 404 if the score does not exist, and 422 for an empty reason. The adjustment is an audit row: it never changes `fit_scores.total_score` or the item scores. RLS (`score_adjustments_insert` in migration `0027_rls.sql`) allows the insert only for a score whose org the caller may write to, or for staff.

Nothing in `matching/` reads or writes these tables. The Ask agent rule that a computed `compare_fit` score is never merged with a stored `fit_scores` row follows from this split. See [Ask Sangam](ask-sangam.md) and [Data and migrations](data-and-migrations.md).

## Where it is consumed

- **Ask: `compare_fit(org_id, funder_ids=None)`** (`ask/tools/matching_tools.py`). It checks `matching.may_run` for the chat user (`chat_user_id`) before reading anything. A caller who may not run gets the text "compare_fit refused", and the tool description tells the agent to report that plainly and never rebuild a match from `db_query`. It loads, then `compare()` runs `match()` per funder and builds a result dict (`org`, `rubric`, `funders_checked`, ranked `matches` by tier then score then name, and `not_scored`). `render()` turns that dict into **plain text, one fact per line**, which is what the tool returns. The text is used instead of one JSON line so that a reply the harness evicts to a file (deepagents moves any tool reply over 20k tokens) still pages cleanly.
  - **Header.** `compare_fit · <org> · rubric match-v3 · N funders checked`, then `scored N: <per-tier counts> · not scored M`, then an `unknown across the N scored: …` line counting, per criterion, how many scored funders left it unknown.
  - **Shortlist (`funder_ids` omitted).** Only scored funders are listed. The top strong and medium fits, up to `FULL_DETAIL_MAX` (10), are written in full: headline with "judged on N of 100 points", card lines, one line per criterion (`- label points status: note cites`), a `checks (no points)` line, `not judged` and `to raise the score` lines. Every other scored funder is one line: funder, type, score, tier and its first gap (`!`) line. The shortlist omits the per-funder summary to stay inside the budget.
  - **Named funders (`funder_ids` given).** Every funder named is in full, with its summary, including a funder that scored nothing (null score, counted as not scored). An id that does not exist returns `compare_fit failed: no funder with id …`.
  - **Not scored.** Funders with no score are split in two lines: `nothing in common recorded` is a real non-fit (both sides have places or themes, none shared), while `the funder has nothing recorded` (`has_places_or_themes` false) is unknown, never a non-fit.
  - **Errors** (unknown org, missing funder, any exception) are returned as `compare_fit failed: …` strings, because a raise would abort the agent run.
  - `ask/agent.py` lists it in `TOOLS` beside the `db_*` tools and `search_graph`, and its comment calls it the one exception to the rule that the agent reaches the database one way (discover the schema, then `db_query`), because the checklist is fixed and so the queries are.
  - **Call budget.** `build_agent` (`ask/agent.py`) also puts a `CompareFitBudget` middleware in the Ask stack (`ask/middleware.py`). In code, it refuses a `compare_fit` call with the same `(org_id, sorted funder_ids)` as an earlier one in the current turn ("refused a repeat: … Answer from that result"), and a call beyond `MAX_COMPARE_FIT_CALLS` (3) per question. The refusal comes back as an error `ToolMessage` and the tool does not run. A call with different `funder_ids` is a distinct call, so the whole-catalog call plus one detail call for named funders is allowed, and a new human message starts the count again (`test_ask_budgets.py`).
  - The `funder-matching` skill (`ask/skills/funder-matching/SKILL.md`) tells the agent to resolve the organisation with one `db_query`, call `compare_fit(org_id)` once, call it again only as `compare_fit(org_id, [id])` for a one-line funder the user wants in detail, never judge funders itself after a refusal or failure, and then hand the single reply to the `funder-shortlist-brief` skill. When the user names the funders, `funder-comparison` is used instead. See [Ask Sangam](ask-sangam.md).
- **REST** (`api/routes/funder_matches.py`, prefix `/funder-matches`):
  - `GET ?org=` returns the org's latest run with tier counts and each funder's `prev_score` from the run before. It returns 404 when the org is unknown or unreadable, so a stranger cannot tell an unrun org from a hidden one. Without `org` it uses the caller's first organisation by name. The route **recomputes each row's tier at read time** from the stored score and `card.judged`, so the strong floor applies to v3 rows while a v2 row (no `judged`) gets no floor, and it sets `held_back`. Rows are ordered by tier, then score descending, then funder name. `counts` per tier exclude hidden funders; hidden ones are counted under `hidden`. The "run before" is the previous run saved under the **same** `rubric_version`, so a v2-to-v3 change is not shown as a score change; `earlier_runs` counts all earlier runs.
  - `GET /{match_id}/detail` returns one match's full reasoning, and 404 when RLS hides it.
  - `POST /runs?org=` returns 201 with a run summary. It returns 404 for an unseen org and 403 for someone who can read but not run. It calls `service.run_and_save(owner, pool, …, principal.id)`.
  - `PUT /hidden/{funder_id}?org=` hides a funder (204; hiding twice keeps the first row) and `DELETE /hidden/{funder_id}?org=` restores it (204). Both check in the route first (`_hide_gate`), because under RLS a refused DELETE matches no rows instead of raising: 404 when the org is unreadable, 403 when the caller may read but not run. An unknown funder id is a 404.
- **`make match [ORG=<slug>]`** runs `python -m app.matching.run` (`matching/run.py`) in the backend container. It saves a run for every org (ordered by id), or one by slug or id, as the owner with `run_by` NULL, and prints funders checked, tiers and run id per org. A save is retried once after 5 seconds on a `psycopg.OperationalError` (dropped connection, timeout or deadlock), never on a bug. One org failing does not stop the rest, and the command exits non-zero at the end naming the orgs to rerun.
- **UI.** The Ask workspace's Funder Match view is split between `frontend/features/ask/views/FunderMatchView.tsx` (the list), `funder-match/MatchRow.tsx` (a compact row), `funder-match/CheckChips.tsx` and `funder-match/MatchCard.tsx` (the opened row's body). `funder-match/api.ts` is a thin wrapper over the shared `call` helper in `@/lib/api/rest`: `getMatches` (`GET /api/funder-matches?org=`, with the slug URL-encoded), `getDetail` (`GET /api/funder-matches/{id}/detail`), `runMatch` (`POST /api/funder-matches/runs?org=`), `hideMatch` and `restoreMatch` (`PUT`/`DELETE /api/funder-matches/hidden/{funderId}?org=`) and the `RunSummary` type. It does not call `/api/scores`. The backend, not the client, refuses run, hide and restore for anyone but staff and the org's stewards and admins.
  - **List (`FunderMatchView`).** It picks an organisation (the `org` URL parameter if it is one of yours, else the first; one fixed name if the user has only one), fetches its latest saved run, and shows the run date, funders checked and earlier-run count, or "Not run yet". Buckets are Shortlist (the top 15 visible rows, best first), Strong, Medium, Low (weak plus not-scored) and Hidden. Filters are funder type, Checks (all held, or something short or not recorded, read from `card.checks`) and Proposal (has or none); search reads the funder name, type and every card reason. The rank number is the position among the visible (non-hidden) rows in the order the route sent them. A change of bucket, filter or search closes the open row, and lists grow in pages of 15.
  - **Rerun.** A "Rerun match" (or "Run the first match") button is shown only when the list's `may_run` is true. It posts a run, shows a `Saved · N funders checked · X strong, Y medium` status, and bumps a counter that reloads the list. Without a saved run, a card explains who can run the first one.
  - **Row (`MatchRow`).** Rank, funder mark, name and type, a "Proposal" tag if one is started for this funder, a "Judged on N of 100" tag when the row is `held_back`, the tier word and score, and the check chips (or "Hidden by …" for a hidden row).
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
3. **A saved match is required.** `repositories/proposals.match_for` reads the funder's row, with its full detail and the funder's `india_csr` and type, from the org's **latest** saved run only. If the funder is not in it, the route returns 409 "Run Funder Match first". A proposal therefore always rests on a stored, cited judgement, and not on a live recomputation. (The `proposals` table does have backend readers and writers: `repositories/proposals.py` and `api/routes/proposals.py` list, read, create and save it under the caller's RLS.)
4. **Step 1 comes from the match detail.** `proposals/gates.build` is pure. Under match-v3 the registrations are saved as `checks`, so it takes the on-record text from each check's note (plus `not_judged`), falling back to the `eligibility` criterion for a saved v2 run. It builds requirements for 12A, 80G and audited accounts, plus CSR Form 1 when the funder's `india_csr` is true, or unrecorded with a type in `CSR_POSSIBLE`, plus FCRA when the match has an `fcra` check (foreign or mixed money). `csr1` and `fcra` are `hard` (CSR Form 1 only when `india_csr` is surely true), and `steps.exit_check` reports a hard requirement answered No as "needed by the funder", so that answer stops the step. Each "The funder's own bar" line becomes a free-text requirement of 240 characters at most that Sangam does not check. `earlier_phase` is true when the `relationship` criterion earned points.
5. **The record.** `new_work` (in `api/routes/proposals.py`) stores the requirements and their cites, an empty `gates` map, `earlier_phase`, the match id, score and `run_at`, the proposals rubric version, the funder's newest `proposal_template` document (found by `repo.funder_form`) when Sangam holds one, a default style, and `stage: 1`, plus empty containers for later steps. `readiness.summary` gives the initial summary, and `repositories/proposals.create` inserts the row.

After creation the proposal is edited through code-checked steps, which this page does not cover. See [Proposal Copilot](proposal-copilot.md) and [Proposal lifecycle](../workflows/proposal-lifecycle.md).

Rerunning Funder Match later does not change a started proposal. The proposal keeps the match id, score, `run_at` and requirements it was created with, and `fit_score` in the list reads that stored score from `work.match`.

## Version history

match-v1 (earlier) judged theme on Darpan `sector` tags. match-v2 (2026-10-11, #161) compares the theme taxonomy tree. Only the theme criterion and the version changed, and old saved runs keep their stored `rubric_version`.

match-v3 (2026-11-30, #514, `docs/features/2026-11-30-funder-match-v3.md`) changed the arithmetic and the screen: six criteria totalling 100 (theme 35, geography 30, population 5, relationship 10, funding size 15, capacity 5); eligibility became unscored checks; theme is scaled by the funder's focus; geography rewards a shared district far above a shared state; and strong requires at least 65 judged points. The screen became one compact row per funder with buckets and team-wide hiding. Saved v2 runs stay readable: their card has no `judged` or `checks`, so no floor applies. After deploying v3, `make migrate` then `make match` for every org, since an org's latest run is still v2 until then. `docs/features/2026-10-07-funder-matching-in-code.md` describes the original design and is partly superseded.

## Tests that matter

- `backend/tests/test_matching_rules.py` covers each rule's met, partial, fail and unknown path with pure fixtures (theme grains and focus, geography levels, credential edge cases, funding size, the three-fiscal-year capacity window, taxonomy ancestor and clause rules). `test_matching_rubric.py` pins the arithmetic: maxima and score, tier and `held_back`, status and state points, focus, fiscal years, and the cite rule.
- `backend/tests/test_funder_match_runs.py` covers the saved-run row shape (scored and unscored), the run route's 201, 403, 404 and 401 cases, the list route's ordering, tiers, `prev_score` and hidden counts, the hide and restore gates, and that `compare_fit` refuses before it reads any data (`TestCompareFitGate`; a caller with no chat user is also refused). `test_funder_match_insert.py` covers the insert against a database: rows and details land together, a member cannot save a run, an empty run writes nothing, `make match` saves with no runner, and a run bigger than one batch keeps every detail with its row.
- `backend/tests/test_scores.py` covers the separate `/scores` API: the adjustment route stamps the signed-in user as `adjusted_by`, returns 404 for an unknown score and 422 for an empty reason, the list uses the `items/total/limit/offset` envelope and rejects an oversized `limit` with 422.
- `frontend/features/ask/views/funder-match/__tests__/MatchCard.test.tsx` mocks `call` and the proposals store. It checks the score, criteria, "Judged on" line, check chips and "▼ 12 since the last run" delta, that the detail loads from `/api/funder-matches/5/detail`, that a v2 detail still renders, that a failed load shows its error, that a member sees no start or Hide button, naming and starting a proposal (`nav.open` with the new id, failures keep the form open), the open-proposal variants, and Hide and Restore. `views/__tests__/FunderMatchView.test.tsx` covers the list fetch, the rerun `POST` and the reload that follows, and `lib/__tests__/rest.test.ts` pins the URL shapes.
- `backend/tests/test_compare_fit.py` covers the text reply of `compare()` plus `render()` with prepared matches. The worst-case shortlist stays under a 60,000-character budget (the share of deepagents' 20k-token eviction limit) and spans many lines. Only the top `FULL_DETAIL_MAX` funders appear in full, with no `summary:` lines, and the rest are one-liners that end in their first gap. Named funders carry every field. The two not-scored lines keep "nothing in common" apart from "nothing recorded".
