---
type: architecture
title: Funder Match
description: How the in-code match-v3 rubric scores one organisation against funders with no model involved, covering profile loading, the six scored criteria and the unscored eligibility checks, tiers and the judged-points floor, saved runs and their RLS, team-wide hidden matches, the places it is consumed (compare_fit, REST, make match, the UI), and how a match card starts a proposal.
tags: [funder-match, match-v3, rubric, rls, compare_fit, saved-runs, hidden-matches]
verified:
  - by: openwiki/0.7.2
    at: 2026-11-30T16:33:31.550Z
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
generated: { by: "openwiki/0.7.2", at: "2026-11-30T16:33:31.550Z" }
---

# Funder Match

Funder Match scores one organisation against funders under the **match-v3** rubric (`RUBRIC_VERSION = "match-v3"`). **No model is involved in judging.** The same recorded rows always give the same score. A model's only job, in Ask, is to repeat what the tool returns. The rubric is pure Python over two in-memory profiles, and the result is saved or returned as JSON.

The code lives in `backend/app/matching/`. The SQL that fills the profiles is in `backend/app/repositories/matching.py`. Saved-run persistence and the hidden-funder list are in `backend/app/repositories/funder_matches.py`.

## Where to change what

| You want to change | Edit | Why |
|---|---|---|
| How a criterion or check is judged (what counts as a shared theme, a held credential, a fit of grant size) | `matching/rules.py` | `rules.py` judges, and it also holds the spelling sets (`AUDIT_DOC_TYPES`, `HELD`, `LAPSED`, `SECTION_135_TYPES`). A new spelling seen in data is a one-line change there. |
| A point value, a maximum, a tier threshold, the judged-points floor, a fiscal-year window | `matching/rubric.py` | `rubric.py` only counts: `CRITERIA`, `THEME`, `FOCUS`, `BREADTH`, `GEOGRAPHY*`, `STRONG`/`MEDIUM`/`STRONG_MIN_JUDGED`, `FUNDING_*`, `CAPACITY_*`. It is pure: no pool, no async, no settings. |
| Card wording, the summary, tier words | `matching/match.py` | The write-up is built from templates, not generated text. |
| Which rows are read | `repositories/matching.py` | `rules.py` does not do I/O. |

`matching/CLAUDE.md` is a short pointer: facts (criteria, points, tiers, saved runs) live on this wiki page, rules and decisions live in `docs/ARCHITECTURE.md` §5, a rule change goes in `rules.py`, a point value or tier in `rubric.py`, and `make wiki-update` should be run afterwards. If a change alters scores, consider whether `RUBRIC_VERSION` should change, because saved runs record the version they were made under and the UI only shows a score change between runs of the same version.

## The pipeline

```mermaid
flowchart TD
    A["repositories/matching.load()"] --> B["OrgProfile, FunderProfile list, Places"]
    B --> C["rules.judge(): 6 Findings"]
    B --> K["rules.checks(): 12A, 80G, audits, CSR-1, FCRA"]
    C --> D["rubric.score(): earned, judged_max, of_100"]
    D --> E["rubric.tier() with judged floor"]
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
- **Taxonomy.** A `Taxonomy` is built from `tags` of kind `domain`, `theme`, `sub_theme` and `csr_sector`, plus `tag_links` to Schedule VII clauses. A tag brings its ancestors (sub-theme, theme, domain). A sub-theme brings only its own clauses, and a theme reaches every clause its sub-themes do. Darpan `sector` tags are left in the database and never read.
- **Org side.** Its own tags and every programme's tags, locations, identifiers (`org_identifiers`), financials, document types, and the `funder_activity` lines naming it as `partner_org_id`.
- **Funder side.** Its own tags, plus the domain, theme and clause classification of each of its `funder_activity` lines, so a classified spend line says what the funder funds. Places come from `funder_locations` plus `footprint` activity lines. The `registered` role goes to `registered_ids`, because where a funder is registered is not where it gives. It also reads `money_origin`, the grant range, the count of its own sub-theme tags, every positive `spend` line tagged with a theme (else a Schedule VII clause) as `spend_lines` with the running `tagged_spend`, and spend or programme lines with an amount and fiscal year for capacity. The "Its own bar" and "Disqualifiers" paragraphs of its `funder_eligibility` document become `bars`.
- **`may_run(pool, user_id, org_id)`.** True for staff, or an `admin` or `steward` of that org. It mirrors the RLS insert rule below.

### 2. Rules (`rules.py`) and the six criteria

`judge()` returns one `Finding` per criterion in the rubric's fixed order. Each wraps a `Criterion` (code, points, note, cites) with the card line, `improve` actions and `not_judged` text. Maxima total 100.

| Criterion | Max | How it is judged |
|---|---|---|
| theme | 35 | The finest grain both sides share sets the base: sub-theme 35, theme 17, Schedule VII clause 11, domain 5 (`domain-others` is excluded from the domain grain, so a side whose only theme is "Others" counts as not recorded). The funder's **focus** then scales it: the share of its tagged spend that lies on what both sides share (each spend line counted at the shared grain, or at its own finest grain when tagged more coarsely) gives 1.0 at 20% or more, 0.6 at 5% or more, else 0.3. With no tagged spend, breadth decides: up to 5 own sub-themes 1.0, up to 12 0.8, more 0.6. If no org programme carries the shared grain, the base is first capped at `THEME_NO_PROGRAMME` (21) and an action says how many points a programme would add. 0 when both sides have themes and share none, unknown when a side has none. |
| geography | 30 | Shared district 30. A shared state scores by how many states the org works in: 24 for up to 3, 18 for up to 8, else 12 (a district's state is its parent). A funder giving across India, or in a region containing an org state, scores 5. Unknown when the org has no places, or when the funder's region has no recorded member states (it can neither match nor rule out). **A funder with no recorded place scores 0** ("Location not recorded") and the 0 counts. Otherwise 0 when both sides have places and none are shared. |
| population | 5 | All or nothing: any shared population tag gets 5, both sides recorded with none shared gets 0, otherwise unknown. |
| relationship | 10 | A confirmed partner line from this funder gets 10. A line with status `unconfirmed` gets 5. No line gets 0, with an action to record contact. |
| funding_size | 15 | Needs a funder grant range and the org's latest `total_income`, else unknown. The smallest grant at or below income gets 15, up to `FUNDING_STRETCH` (2x) income gets 8, above that 0. |
| capacity | 5 | Spend recorded in the last three completed Indian fiscal years (April start): 5 for all three years, 3 for some, unknown for none. |

Two invariants make the results trustworthy:

- **Unknown is never zero.** A criterion with `points=None` is excluded from both earned and possible points. The summary says it was "left out rather than scored as zero". Absent data is `None`, and only a recorded mismatch is `0`. The one deliberate exception is a funder with no recorded place, whose geography is 0.
- **A judged verdict must cite its rows.** `Criterion` validates that points are within `0..max`. It also requires `cites` markers such as `[org:9]`, `[funder:7]` or `[activity:3]` whenever points are set. The only exception is a zero for relationship, where the finding is that nothing is recorded. `status` (`met` at 80% of max, `partial`, `fail`, `unknown`) is a computed field of points, so it cannot disagree with the arithmetic.

### 3. Checks: eligibility earns nothing

Eligibility is no longer a scored criterion. `rules.checks()` produces `Match.checks`, a list of papers the funder may ask for, each with a `state` (`held`, `short`, `not_recorded`, `unreadable`), a note and an action when not held. A check **never changes the score or the tier**; the UI shows them as chips ("a fact, not a verdict").

- **Which checks.** 12A, 80G and audited accounts always. CSR Form 1 when the funder type is in `SECTION_135_TYPES` (`csr_company`, `csr_foundation`) or `section_135_bound` is true. If the funder's type is untyped and `section_135_bound` is unknown, a `not_judged` line says Section 135 applicability is unknown. FCRA only when `money_origin` is `foreign` or `mixed`: an unknown origin adds no line, because most funders' origin is not recorded yet and the line would sit on nearly every card.
- **Credential states.** Lapsed or expired credentials (status in `LAPSED`, or held with a past `valid_until`) are `short`, as are "applied for" and "searched for and not found". Conflicting rows (held and lapsed) or a registry that could not be read are `unreadable`. A "claimed" credential counts as held and says it is not evidenced. Audits are `held` with three audited years or three audit documents, `short` with some, `not_recorded` with none.
- **The funder's own bar.** Its free-text bar paragraphs are listed in `not_judged` for human review and never scored.

### 4. Rubric, score and tiers (`rubric.py`)

`score()` returns `None` when neither `theme` nor `geography` earned any points. With no shared place or theme there is nothing to score on, and the pair is **not scored**. Otherwise `of_100 = round(100 * earned / judged_max)`, and `judged_max` (the maxima of the criteria that were judged) travels with it as "judged on N of 100".

Tiers are `strong` at 75 or more, `medium` at 55 or more, `weak` below that, and `not_scored` when there is no score. **Strong also needs `STRONG_MIN_JUDGED` (65) judged points**: a score of 75 or more on fewer is `held_back` and is reported as `medium`. A `judged_max` of `None` (a saved v2 run) is never held back. The stored tier name stays `weak`; the screen says "Low".

`assessment.Match` computes `score` and `tier` from its criteria and rejects a criteria list that is not every rubric criterion, once, in rubric order.

`match.py` builds the write-up from templates. A not-scored match gets a single card line ("No shared place or theme recorded") and no `improve` actions. Otherwise the card has up to two best "fit" lines (a met criterion, or a theme or geography that earned something) and up to two "gap" lines (a fit's own gap line, then the biggest losses). The summary states the tier, points, what fits, where points are lost, what was not judged, the checks on record ("these do not change the score") and, when held back, "Judged on N of 100 points: too little recorded to call it strong". `not_judged` lists unknown criteria, finding-specific lines and the funder's bars; `improve` lists the actions plus one line per unjudged criterion.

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

`service.run_and_save(reader, writer, org_id, run_by)` reads as the owner, so every runner judges identical inputs regardless of who they are. It writes as `writer`, under that writer's RLS. It then returns the run id, time, rubric version, funders checked and a tier count.

`rows()` turns each match into a `funder_matches` row (nullable `score`, `card` JSON) and a `funder_match_details` payload. The **card** holds the reasons, `judged` (the judged points, null when unscored) and the check states (`key`, `state`). The **detail** holds the summary, criteria, score, `not_judged`, `improve` and the full `checks`. Not-scored rows carry empty criteria and empty `not_judged`. Putting `judged` and the check states in the existing `card` JSON meant no change to the `funder_matches` columns.

`funder_matches.insert_run` writes all rows of one run in one transaction. It first takes `pg_advisory_xact_lock(4104, org_id)`, so only one run per org is written at a time. Every row shares one `run_at`, which is the transaction's `now()`. A rerun adds a new `run_id` and never edits old rows.

### Schema and RLS (`db/migrations/0042_funder_matches.sql`)

- `funder_matches` has one row per org, funder and run (`UNIQUE (run_id, funder_id)`) and an index on `(org_id, run_at DESC)`. `score` is `smallint` 0-100, with NULL meaning "checked, nothing to score on". `run_by` is NULL for `make match`. `rubric_version` is stored per row. `funder_match_details` is keyed by `match_id` and holds the `detail` JSON.
- **Append-only.** `authenticated` gets only `SELECT, INSERT`. There is no `UPDATE` or `DELETE` grant, so a saved run cannot be edited by any role.
- **Read policy.** A row is readable when `org_id IN app.my_org_ids()` or the caller is staff. A detail row is readable exactly when its match is visible.
- **Insert policy.** `org_id IN app.my_match_org_ids()` (a `SECURITY DEFINER` function listing orgs where the user is `admin` or `steward`) or staff, and `run_by = app.user_id()`. A detail insert is allowed only beside a match the caller wrote. So a plain member reads results but cannot run, and a caller cannot forge another user's `run_by`.
- `make match` connects as the owner and passes `run_by=None`, which bypasses RLS and so is not subject to these policies.

See [Auth, roles and RLS](auth-roles-rls.md) for `app.my_org_ids()`, `app.is_staff()` and the caller pool, and [Data and migrations](data-and-migrations.md) for migration numbering.

### Hidden matches (migration `0067_funder_match_hidden.sql`)

A team can set a funder aside from an org's list. The table `funder_match_hidden` has one row per **org and funder** (primary key `(org_id, funder_id)`), not per run, so a hide survives every rerun and a restore puts the funder back in its tier. It stores `hidden_by`, a `hidden_by_name` captured at hide time (a member cannot read a teammate's `users` row) and `hidden_at`. There is no reason field.

- **RLS.** `authenticated` gets `SELECT, INSERT, DELETE` (no `UPDATE`). Read follows org membership or staff. Insert and delete need `app.my_match_org_ids()` or staff, and an insert must carry `hidden_by = app.user_id()`.
- **Routes.** `PUT /funder-matches/hidden/{funder_id}?org=` hides and `DELETE` restores, both returning 204. Both go through `_hide_gate`: 404 when the org is unseen, 403 for a member who can read but not run, checked in the route because under RLS a refused `DELETE` matches no rows instead of raising. Hiding twice keeps the first row (`ON CONFLICT DO NOTHING`), and an unknown funder (foreign-key violation) is a 404.
- **In the list.** `_list_matches` left-joins the hidden table, so each row carries `hidden`, `hidden_by` and `hidden_at`. Hidden rows are excluded from the per-tier counts and counted separately under `counts["hidden"]`.

## Stored fit scores: the separate `/scores` API

Do not confuse saved Funder Match runs with the older `fit_scores` tables. They are two different stores:

| | Funder Match runs | Stored fit scores |
|---|---|---|
| Tables | `funder_matches`, `funder_match_details`, `funder_match_hidden` | `fit_scores`, `fit_score_items`, `rubrics`, `rubric_criteria`, `score_adjustments` |
| Written by | `matching.service.run_and_save` (code, `match-v3`) | Seed data (`seed/seed.py` loads rubrics, KABIL fit scores and adjustments) and manual scoring (`scored_by` defaults to `'manual'`) |
| Routes | `/funder-matches` | `/scores` (`api/routes/scores.py`) |
| Mutability | Runs append-only, no UPDATE or DELETE grant (hides may be deleted) | Rows are read-only through the API, but a manual adjustment log can be appended |

`api/routes/scores.py` (prefix `/scores`) exposes three routes, all backed by `repositories/scores.py`:

- `GET /scores` returns a `Page[FitScoreOut]` (`items`, `total`, `limit`, `offset`) filtered by `org`, `funder` (each matched against slug or numeric id) and `rubric` (a `rubrics.version`). Rows are ordered by rubric version, then `total_score` descending, then id. Paging goes through `fetch_page`, and a `limit` over the maximum is rejected with 422, not silently clamped. The Ask page fetches `/api/scores?limit=100` server-side to build its index.
- `GET /scores/{id}` returns `FitScoreDetail`: the score, its `items` (one per rubric criterion, joined to `rubric_criteria`, ordered by code, with justification) and its `adjustments` log in time order. It returns 404 when the id is unknown.
- `POST /scores/{id}/adjustments` records a manual adjustment (`criterion_id`, optional `old_score`, `new_score >= 0`, non-empty `reason`) and returns 201. The route stamps `adjusted_by` from the signed-in user (`require_user`), so a caller cannot choose it. It returns 404 if the score does not exist, and 422 for an empty reason. The adjustment is an audit row: it never changes `fit_scores.total_score` or the item scores. RLS (`score_adjustments_insert` in migration `0027_rls.sql`) allows the insert only for a score whose org the caller may write to, or for staff.

Nothing in `matching/` reads or writes these tables. The Ask agent rule that a computed `compare_fit` score is never merged with a stored `fit_scores` row follows from this split. See [Ask Sangam](ask-sangam.md) and [Data and migrations](data-and-migrations.md).

## Where it is consumed

- **Ask: `compare_fit(org_id, funder_ids=None)`** (`ask/tools/matching_tools.py`). It checks `matching.may_run` for the chat user (`chat_user_id`) before reading anything. A caller who may not run gets the text "compare_fit refused", and the tool description tells the agent to report that plainly and never rebuild a match from `db_query`. It loads, then `compare()` runs `match()` per funder and builds a result dict (`org`, `rubric`, `funders_checked`, ranked `matches` with score descending, nulls last, and `not_scored`). `render()` turns that dict into **plain text, one fact per line**, which is what the tool returns. The text is used instead of one JSON line so that a reply the harness evicts to a file (deepagents moves any tool reply over 20k tokens) still pages cleanly. It does not look at hidden matches.
  - **Header.** `compare_fit · <org> · rubric match-v3 · N funders checked`, then `scored N: <per-tier counts> · not scored M`, then an `unknown across the N scored: …` line counting, per criterion, how many scored funders left it unknown.
  - **Shortlist (`funder_ids` omitted).** Only scored funders are listed. The top strong and medium fits, up to `FULL_DETAIL_MAX` (10), are written in full: headline with "judged on N of 100 points", card lines, one line per criterion (`- label points status: note cites`), a `checks (no points)` line, `not judged` and `to raise the score` lines. Every other scored funder is one line: funder, type, score, tier and its first gap (`!`) line. The shortlist omits the per-funder summary to stay inside the budget.
  - **Named funders (`funder_ids` given).** Every funder named is in full, with its summary, including a funder that scored nothing (null score, counted as not scored). An id that does not exist returns `compare_fit failed: no funder with id …`.
  - **Not scored.** Funders with no score are split in two lines: `nothing in common recorded` is a real non-fit (both sides have places or themes, none shared), while `the funder has nothing recorded` (`has_places_or_themes` false) is unknown, never a non-fit.
  - **Errors** (unknown org, missing funder, any exception) are returned as `compare_fit failed: …` strings, because a raise would abort the agent run.
  - `ask/agent.py` lists it in `TOOLS` beside the `db_*` tools and `search_graph`, and its comment calls it the one exception to the rule that the agent reaches the database one way (discover the schema, then `db_query`), because the checklist is fixed and so the queries are.
  - **Call budget.** `build_agent` (`ask/agent.py`) also puts a `CompareFitBudget` middleware in the Ask stack (`ask/middleware.py`). In code, it refuses a `compare_fit` call with the same `(org_id, sorted funder_ids)` as an earlier one in the current turn ("refused a repeat: … Answer from that result"), and a call beyond `MAX_COMPARE_FIT_CALLS` (3) per question. The refusal comes back as an error `ToolMessage` and the tool does not run. A call with different `funder_ids` is a distinct call, so the whole-catalog call plus one detail call for named funders is allowed, and a new human message starts the count again (`test_ask_budgets.py`).
  - The `funder-matching` skill (`ask/skills/funder-matching/SKILL.md`) tells the agent to resolve the organisation with one `db_query`, call `compare_fit(org_id)` once, call it again only as `compare_fit(org_id, [id])` for a one-line funder the user wants in detail, report eligibility as a recorded check and never a verdict, never judge funders itself after a refusal or failure, and then hand the single reply to the `funder-shortlist-brief` skill. When the user names the funders, `funder-comparison` is used instead. See [Ask Sangam](ask-sangam.md).
- **REST** (`api/routes/funder_matches.py`, prefix `/funder-matches`):
  - `GET ?org=` returns the org's latest run with tier counts and each funder's `prev_score`. `org` is optional (the caller's first organisation by name). It returns 404 when the org is unknown or unreadable, so a stranger cannot tell an unrun org from a hidden one. **The tier is recomputed on read** from the stored score and the card's `judged` (`rubric.tier(score, judged)`), and `held_back` is returned beside it, so a stored 75-plus score on thin evidence shows as medium. A v2 row has no `judged`, so no floor applies. Rows sort by tier, then score descending, then funder name. `prev_score` and `earlier_runs` compare like with like: the "previous run" is the next-newest run under the **same** `rubric_version`, so the first v3 run shows no delta against a v2 run.
  - `GET /{match_id}/detail` returns one match's full reasoning, and 404 when RLS hides it.
  - `POST /runs?org=` returns 201 with a run summary. It returns 404 for an unseen org and 403 for someone who can read but not run. It calls `service.run_and_save(owner, pool, …, principal.id)`.
  - `PUT` and `DELETE /hidden/{funder_id}?org=` hide and restore a funder (see above).
- **`make match [ORG=<slug>]`** runs `python -m app.matching.run` (`matching/run.py`) in the backend container. It saves a run for every org, or one by slug or id, as the owner with `run_by` NULL, and prints funders checked and tiers.
- **UI.** The Ask workspace's Funder Match view is split between `frontend/features/ask/views/FunderMatchView.tsx` (the list), `funder-match/MatchRow.tsx` (one compact row), `funder-match/MatchCard.tsx` (the opened detail and actions) and `funder-match/CheckChips.tsx`. `funder-match/api.ts` is a thin wrapper over the shared `call` helper in `@/lib/api/rest`: `getMatches` (`GET /api/funder-matches?org=`, with the slug URL-encoded), `getDetail` (`GET /api/funder-matches/{id}/detail`), `runMatch` (`POST /api/funder-matches/runs?org=`), `hideMatch` and `restoreMatch` (`PUT` and `DELETE /api/funder-matches/hidden/{funderId}?org=`) and the `RunSummary` type. It does not call `/api/scores`. The backend, not the client, refuses `runMatch` and hide for anyone but staff and the org's stewards and admins.
  - **List (`FunderMatchView`).** It picks an organisation (the first one until another is chosen, held in the `?org=` address; one fixed name if the user has only one), fetches its latest saved run, and shows the run date, funders checked and earlier-run count, or "Not run yet". One row per funder, one open at a time, in five buckets: **Shortlist** (the top 15 of the visible, filtered list), **Strong**, **Medium**, **Low** (weak and not-scored) and **Hidden** (set aside by the team). Rank is the position in the visible (non-hidden) list as the route ordered it. Filters narrow every bucket: funder type, a **Checks** filter (all held, or something short or not recorded; an `unreadable` check does not count as missing), and a proposal-status filter. Search reads the funder name, type and every card reason. Lists page 15 at a time. A row tagged "Judged on N of 100" marks a held-back score.
  - **Rerun.** A "Rerun match" (or "Run the first match") button is shown only when the list's `may_run` is true. It posts a run, shows a `Saved · N funders checked · X strong, Y medium` status, and bumps a counter that reloads the list. Without a saved run, a card explains who can run the first one.
  - **Row and card.** `MatchRow` shows rank, funder name and type, a Proposal tag when one exists, tier and score, check chips and, for a hidden row, who hid it and when. `MatchCard` mounts only while its row is open and loads its detail then (`getDetail`; a failure shows in place). It shows the checks box ("What Sangam holds for this organisation, not a verdict. Checks do not change the score"), the score out of 100 with a `Delta` ("▲/▼ n since the last run") only when both the score and `prev_score` exist and differ, each criterion with note, cites and `points / max` or "not recorded, left out of the score", "Judged on N of 100 points", "What would make this match stronger", and the actions: the proposal action, a link to the funder profile, and Hide or Restore for people who may run. The hide moves the row between the list and Hidden at once.
  - **v2 rows.** An org whose latest run is still v2 renders without chips or a judged figure (its detail has an eligibility criterion and no checks).
  - **Proposal action.** The card's `ProposalAction` is described in the next section. If the `proposals` view were in `COMING_SOON` (`frontend/features/ask/lib/comingSoon.ts`), the card would show a disabled "Start a proposal brief" with a "Coming soon" tag and the list would drop the proposal filter. The set is currently empty, so both are live.

  See [Frontend](frontend.md).

## From a match card to a proposal

A match card is the only way a proposal begins. The card's `ProposalAction` (in `MatchCard.tsx`) opens what is already started for that org and funder: with one proposal, "Open proposal →" opens it; with several it opens the proposals list for that funder. When none exists and the list's `may_run` is true (passed down as `mayRun`) it shows a "Start a proposal brief" button. A member who may not run therefore sees only the open action, and only when a proposal exists.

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
    A->>G: detail, funder_type, section_135_bound
    G-->>A: step 1 requirements
    A->>DB: insert work at stage 1, summary
    A-->>C: 201 id
    C->>C: nav.open(id), list reloads
```

1. **Naming.** The card opens an inline form prefilled with `"<funder> proposal"`. `startProposal(org.slug, funder.id, title)` in `proposals/api.ts` posts `{org, funder_id, title}` (title 1-200 characters) and refreshes the shared proposals store (`useProposals`) that also feeds the sidebar count and the "Has a proposal" filter. On success, `nav.open(id)` calls `AskWorkspace`'s `openProposals`, which sets the URL to `view=proposals&proposal=<id>` and so opens the Proposals view on that proposal. A failure is shown beside the form.
2. **Permission.** `create_proposal` uses `funder_matches.find_org` on the caller's pool: 404 when the org is unseen or unreadable, 403 ("for the organisation's admins and stewards") when the caller can read but not run. This is the same `may_run` rule that guards saving a run, and migration `0048_proposal_work.sql` aligned the `proposals` insert and update policies to `app.my_match_org_ids()` or staff, so RLS enforces it again. Members still read.
3. **A saved match is required.** `match_for` reads the funder's row, with its full detail, from the org's **latest** saved run only. If the funder is not in it, the route returns 409 "Run Funder Match first". A proposal therefore always rests on a stored, cited judgement, and not on a live recomputation.
4. **Step 1 comes from the match detail.** `proposals/gates.build` is pure. It turns the saved detail into the requirements the user answers in step 1: 12A, 80G and audited accounts, plus CSR Form 1 when the funder type is in `SECTION_135_TYPES` or the funder is `section_135_bound`, plus FCRA when the match carried an FCRA check (that is, the funder's money is foreign or mixed). On-record text is read from the v3 `checks` notes, and from the `eligibility` criterion's note when the saved run is v2, plus `not_judged`. CSR Form 1 and FCRA are `hard` (they are law for that money), and `steps.exit_check` reports a hard requirement answered No as "needed by the funder", so that answer stops the step. Each "The funder's own bar" line becomes a free-text requirement of 240 characters at most that Sangam does not check. `earlier_phase` is true when the `relationship` criterion earned points.
5. **The record.** `new_work` (in `api/routes/proposals.py`) stores the requirements and their cites, an empty `gates` map, `earlier_phase`, the match id, score and `run_at`, the proposal's `rubric_version`, the funder's newest `proposal_template` document (found by `repo.funder_form`) when Sangam holds one, a default style, and `stage: 1`, plus empty containers for later steps. `readiness.summary` gives the initial summary, and `repositories/proposals.create` inserts the row.

After creation the proposal is edited through code-checked steps, which this page does not cover. See [Proposal Copilot](proposal-copilot.md) and [Proposal lifecycle](../workflows/proposal-lifecycle.md).

Rerunning Funder Match later does not change a started proposal. The proposal keeps the match id, score, `run_at` and requirements it was created with, and `fit_score` in the list reads that stored score.

## Version history and rollout

- **match-v1** (earlier) judged theme on Darpan `sector` tags, with seven criteria including a 20-point eligibility.
- **match-v2** (2026-10-11, #161) compared the theme taxonomy tree. Only the theme criterion and `RUBRIC_VERSION` changed, and old saved runs keep their stored `rubric_version`. `docs/features/2026-10-07-funder-matching-in-code.md` describes the original design and is superseded (its `scoring.py`, gates and `readiness` were replaced by `rubric.py` and `match.py`).
- **match-v3** (2026-11-30, #514; design in `docs/features/2026-11-30-funder-match-v3.md`, plan in `features-plans/funder-match/2026-11-30-match-v3-plan.md`) answered match-v2 calling too many funders strong and scoring eligibility a thin record could not earn. It dropped to six criteria out of 100, made eligibility an unscored check, scaled theme by the grain shared and the funder's focus, added geography state bands, added the strong-tier floor of 65 judged points, and replaced the card stack with a compact list with a Shortlist and team-wide Hide (migration `0067`). The design's simulation over 68 orgs gave 201 strong, 848 medium, 3,113 low and 13,858 not scored pairs, with a guardrail that the real funders recorded for 18 orgs rank above other funders about 75% of the time; the guardrail is reported on a rubric change and no variant is chosen on it. The plan document's early drafts (a 75-point total, geography 20) were rescaled before shipping, so trust `rubric.py` over the plan.
- **Rollout.** After `make migrate`, `make match` re-runs every org. Until an org is re-run its latest run is still v2, and the list and detail render it with no floor, no chips and no score change.

The `docs/CHANGELOG.md` "Not finished" table has no Funder Match entry, so nothing in match-v3 is recorded as partial.

## Tests that matter

- `backend/tests/test_matching_rubric.py` and `backend/tests/test_matching_rules.py` cover the maxima, the judged floor and each rule's met, partial, fail and unknown path with pure fixtures: theme grains and focus, programme cap, Others handling, geography bands, credential check states (claimed, lapsed, unreadable, untyped funder), funding size, the three-fiscal-year capacity window, and the taxonomy ancestor and clause rules.
- `backend/tests/test_funder_match_runs.py` covers the saved-run row shape (scored and unscored, including `judged` and `checks`), the run route's 201, 403, 404 and 401 cases, the list route's ordering, tiers, `prev_score`, the judged floor that demotes a strong score and v2 rows with no floor, the hide and restore routes (steward 204, member 403 with nothing written, unknown funder 404) and hidden counts apart from tiers, the previous-run choice that skips a run under another rubric, and that `compare_fit` refuses before it reads any data (`TestCompareFitGate`; a caller with no chat user is also refused).
- `backend/tests/test_scores.py` covers the separate `/scores` API: the adjustment route stamps the signed-in user as `adjusted_by`, returns 404 for an unknown score and 422 for an empty reason, the list uses the `items/total/limit/offset` envelope and rejects an oversized `limit` with 422.
- `backend/tests/test_compare_fit.py` covers the text reply of `compare()` plus `render()` with prepared matches. The worst-case 37-funder shortlist stays under a 60,000-character budget (the 15k-token share of deepagents' 20k-token eviction limit). Only the top `FULL_DETAIL_MAX` funders appear in full, with no `summary:` lines, and the rest are one-liners that end in their first gap. Named funders carry every field. The two not-scored lines keep "nothing in common" apart from "nothing recorded". `test_ask_budgets.py` covers the `CompareFitBudget` refusals.
- Frontend: `funder-match/__tests__/MatchCard.test.tsx` mocks `call` and the proposals store and checks the score, criteria, judged figure and checks, a v2 detail with no checks, a failed detail load, naming and starting a proposal (title trimmed, `nav.open` with the new id, failures keep the form open), the open and member-only variants, and hide and restore with failures. `MatchRow.test.tsx` covers rank, tier, chips, the thin-score tag and the hidden row text. `views/__tests__/FunderMatchView.test.tsx` covers the shortlist and bucket counts, the 15-row cap, the type, search, check and proposal filters, the rerun `POST` and reload, and hidden moves. `lib/__tests__/rest.test.ts` pins the URL shapes.
