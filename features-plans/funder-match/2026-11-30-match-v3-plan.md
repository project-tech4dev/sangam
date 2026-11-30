# Funder Match match-v3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the match-v2 rubric with match-v3 and replace the Funder Match cards with a compact list you can hide funders from. In v3, eligibility becomes a check worth 0 points, theme is scored by grain and the funder's focus, geography is worth up to 20 with state bands, and a strong tier requires enough judged points.

**Architecture:** The rubric stays pure code:
- `rubric.py` holds the numbers.
- `rules.py` judges each criterion.
- `match.py` writes the card.
- `repositories/matching.py` loads the inputs.

Eligibility leaves `CRITERIA` and becomes `Match.checks`. The saved run's `card` jsonb carries `judged` and the check states, so the list route can apply the floor without changing the `funder_matches` schema. Hide is a new table beside the run.

**Tech Stack:** Python 3.12, FastAPI, psycopg, pydantic v2, pytest; Next.js, React, Vitest; Postgres with RLS.

**Spec:** GitHub issue #514 (`gh issue view 514`). Read it before Task 1; this plan argues from it.

## Global Constraints

- `RUBRIC_VERSION = "match-v3"`. Saved v2 runs stay readable as they are: the list and detail must still render a run whose card has no `judged` or `checks`.
- Criteria maxima: theme 35, geography 30, population 5, relationship 10, funding_size 15, capacity 5, for a total of 100 (first drafted at 75 and rescaled on 30 Nov). Eligibility earns no points.
- Tiers: strong ≥ 75, medium ≥ 55, else weak. Strong also needs `judged_max ≥ 65` (`STRONG_MIN_JUDGED`); a pair under that is medium at most. A pair sharing neither a theme nor a place is `not_scored`.
- The stored tier name stays `weak`; the screen says "Low".
- Order everywhere: tier (strong, medium, weak, not_scored), then score descending, then funder name.
- Focus share counts each spend line once. The 30 Nov re-run with this denominator (`sim_v3.py`) gave 170 strong / 539 medium / 3,390 weak, where #514's run 5 gave 145 / 528 / 3,426. The user signs off on these numbers before Task 1.
- Work in `/Users/vinod/GitHub/sangam-match-v3` on `feat/match-v3`. Show the diff and wait for approval before every commit. No push, no PR, no staging migration, no model spend (`make wiki-update`, evals) without asking.
- **Keep the code as simple as possible.** Prefer plain functions and data over new abstractions, layers, base classes or config. Extend the existing modules instead of adding new ones where that stays readable. Choose the shortest straightforward code that passes the tests.
- Comments stay to one or two lines (`.claude/rules/comments.md`). No file over 800 lines. No dead code (R6): a function that is no longer called is deleted together with its tests.
- Each task ends with `cd backend && .venv/bin/pytest -m "not integration"` and `.venv/bin/ruff check .` green (plus `npm test` for frontend tasks). A task that changes expected values updates the existing tests that pin them.
- The migration is numbered `0067_` because `0066_` is taken by the unmerged `feat/pool-auto-promote`. Renumber it if that changes before merge.
- Frontend:
  - Styles go in `globals.css` classes built from design-system tokens; icons come from Lucide; lists use the `ListPage` pieces.
  - Tasks 7–8 start only after the user signs off the mock (`Proposed.dc.html`, `ProposalStates.dc.html`).
  - The PR syncs Sangam Design System v2.

## Review Focus

1. **A v2 run on screen after deploy.** Until `make match` re-runs an org, its latest run is v2: its card has no `judged` or `checks`, and its detail has an eligibility criterion. The list must show it with no floor and no chips, and must not crash. Covered by Task 5 and Task 8.
2. **A funder with no recorded place but a shared theme.** Geography is 0 and counted, and the card says "Location not recorded". Covered by Task 4.
3. **A funder with spend lines but none tagged** (no theme tag and no clause). This counts as "no tagged spend": the breadth fallback applies, never a 0% share. Covered by Task 3.
4. **A hidden funder in a later run.** Hide is keyed by org and funder, not by run, so the funder stays hidden after `make match`; restoring it puts it back in its tier. Covered by Task 6.
5. **A member (not a steward or admin).** They see no Start button and no Hide. Open proposal still shows and opens read-only. Both Hide routes return 403: a refused DELETE removes 0 rows silently under RLS, so the routes check `may_run` first. Covered by Task 6 and Task 8.

---

### Task 1: Rubric maxima, the judged floor, eligibility as checks

**Files:**
- Modify: `backend/app/matching/rubric.py`, `assessment.py`, `rules.py` (`eligibility` → `checks`, `_credential`, `_audits`, `judge`), `match.py`, `service.py::rows`
- Modify: `backend/app/ask/tools/matching_tools.py` (output and its `@tool` docstring)
- Test: `backend/tests/test_matching_rubric.py`, `test_matching_rules.py`, `test_cov_matching_run.py`, and the `matching_tools` test

`THEME` and `GEOGRAPHY` keep their v2 dicts here; Tasks 3 and 4 replace them. Both fit under the new maxima (theme 25, district 15 ≤ 20).

**Interfaces:**
- Produces:
  - `rubric.RUBRIC_VERSION = "match-v3"`; `rubric.CRITERIA` with the maxima above and no eligibility entry; `rubric.TOTAL = 100`.
  - `rubric.STRONG_MIN_JUDGED = 65`.
  - `rubric.tier(of_100: int | None, judged_max: int | None = None) -> Tier`. `judged_max=None` means no floor, as for a v2 row.
  - `rubric.held_back(of_100: int | None, judged_max: int | None) -> bool`: true when the score is ≥ 75 and judged_max < 65.
  - `assessment.Code` without `"eligibility"`; `Match.tier` passes `score["judged_max"]`.
  - `assessment.Check(BaseModel)` with these fields:
    - `key: Literal["12a","80g","audits","csr1","fcra"]`
    - `label: str`
    - `state: Literal["held","short","not_recorded","unreadable"]`
    - `note: str`
    - `action: str | None`
  - `Match.checks: list[Check] = []`.
  - `rules.checks(org, funder, *, today) -> tuple[list[Check], list[str]]` returns the checks plus the `not_judged` lines (the funder's own bars, and "type not recorded, Section 135 unknown").
    - Items: 12A, 80G and audits always; CSR-1 when `funder_type in SECTION_135_TYPES or section_135_bound`. FCRA is added in Task 2.
    - States:
      - `held`.
      - `short`: lapsed, applied for, searched and not found, or 1–2 audited years.
      - `not_recorded`: no row, or 0 audited years.
      - `unreadable`: conflicting rows, or the registry could not be read.
    - `action` is today's `ITEMS` text without "(up to N points)", and `None` when held.
  - `rules.judge()` returns six findings in `CRITERIA` order. `match()` fills `Match.checks`.
    - The summary adds "Checks on record: …; these do not change the score."
    - When `held_back`, it also adds "Judged on N of 100 points: too little recorded to call it strong."
  - `service.rows()` card is `{"reasons": [...], "judged": judged_max | None, "checks": [{"key", "state"}]}`; the detail adds `"checks"`.
  - `compare_fit` output:
    - Each funder gets a `checks` string ("12A held; 80G not recorded; …").
    - The docstring lists the six criteria with their v3 maxima and names eligibility as a check that earns nothing.

- [ ] **Step 1: Write the failing tests**

```python
def test_v3_maxima_total_75():
    assert {c: m for c, (_, m) in rubric.CRITERIA.items()} == {
        "theme": 25, "geography": 20, "population": 5, "relationship": 10, "funding_size": 10, "capacity": 5}
    assert rubric.TOTAL == 100 and rubric.RUBRIC_VERSION == "match-v3"

@pytest.mark.parametrize("of_100,judged,tier", [
    (88, 60, "strong"), (88, 50, "strong"), (88, 49, "medium"), (88, None, "strong"),
    (60, 30, "medium"), (54, 70, "weak"), (None, None, "not_scored")])
def test_tier_floor(of_100, judged, tier):
    assert rubric.tier(of_100, judged) == tier
```

Rules and match tests:
- An org with a held 12A and no 80G row, against a `csr_company`:
  - checks are `12a held`, `80g not_recorded`, `audits not_recorded`, `csr1 not_recorded`;
  - a lapsed 80G is `short`.
- `[f.criterion.code for f in judge(...)] == list(rubric.CRITERIA)`.
- A match with 30 judged points scoring 86:
  - `tier == "medium"`;
  - the summary contains "Judged on 30 of 100 points".
- The `rows()` card carries `judged` and `checks`.

Also update the existing tests that pinned eligibility points or v2 maxima.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_matching_rubric.py tests/test_matching_rules.py -v` and expect the new tests to fail.
- [ ] **Step 3: Implement.** Delete `eligibility()` itself, so R6 stays green.
- [ ] **Step 4: Run** the full unit suite and ruff, and expect green.
- [ ] **Step 5: Commit** (after showing the diff) with `feat(match): match-v3 maxima, judged floor, eligibility as checks`.

---

### Task 2: Load sub-themes, funder spend by tag, breadth, money origin (and FCRA)

**Files:**
- Modify: `backend/app/matching/rules.py` (`Themes`, `FunderProfile`, `checks`)
- Modify: `backend/app/repositories/matching.py` (`Taxonomy.themes`, `_funders`)
- Test: `backend/tests/test_cov_matching_repo.py` (pure `Taxonomy`), one integration case for `load()`, `test_matching_rules.py` (FCRA)

**Interfaces:**
- Produces:
  - `Themes.sub_themes: frozenset[str]`.
    - `Themes.themes` now holds `theme`-kind slugs only.
    - `grain("sub_theme")` returns `sub_themes` through the existing `f"{name}s"` lookup.
    - `__bool__` and `__or__` include it.
  - `FunderProfile.theme_spend: dict[str, Decimal]`: spend per theme or sub-theme slug, with a sub-theme line also counted under its parent theme.
  - `FunderProfile.clause_spend: dict[str, Decimal]`: spend per clause slug, from lines with no `theme_tag_id` only.
  - `FunderProfile.tagged_spend: Decimal`: the total of the lines that have a theme tag or a clause, each line counted once.
  - `FunderProfile.sub_theme_count: int`: the `funder_tags` rows whose tag kind is `sub_theme`.
  - `FunderProfile.money_origin: str | None`, from `funders.money_origin`.
  - `rules.checks` adds FCRA (`id_type 'fcra'`) when `money_origin in {"foreign", "mixed"}`.
- Spend lines are `funder_activity` rows with `kind = 'spend' AND amount > 0`, from any fiscal year. They come from one more query in `_funders`, under the same `where` filter.
- Every new field gets an empty default, so existing `FunderProfile(...)` calls and Task 1's theme rule keep working.

- [ ] **Step 1: Write the failing tests.**
  - Taxonomy: sub-theme `s1` sits under theme `t1`, which sits under domain `d1`, and `s1` links to clause `c1`.
    - `tax.themes([s1]) == Themes(sub_themes={"s1"}, themes={"t1"}, clauses={"c1"}, domains={"d1"})`.
    - `tax.themes([t1]).sub_themes == frozenset()`.
  - Integration: a funder with three spend lines: 60 on `s1`; 40 on clause `c2` with no theme tag; 10 with neither. Expect:
    - `theme_spend == {"s1": 60, "t1": 60}`;
    - `clause_spend == {"c2": 40}`;
    - `tagged_spend == 100`;
    - `money_origin` is loaded.
  - FCRA: the funder has `money_origin="foreign"` → an `fcra` check is present; `"domestic"` → it is absent.
- [ ] **Step 2: Run the tests and expect them to fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the unit suite, plus `pytest -m integration -k matching` against the compose Postgres, and expect green.
- [ ] **Step 5: Commit** with `feat(match): load sub-themes, spend by theme and clause, breadth, FCRA check`.

---

### Task 3: Theme by grain, programme cap and focus

**Files:**
- Modify: `backend/app/matching/rubric.py`, `backend/app/matching/rules.py::theme`
- Test: `backend/tests/test_matching_rubric.py`, `test_matching_rules.py`

**Interfaces:**
- Consumes: the Task 2 fields.
- Produces:
  - `rubric.THEME = {"sub_theme": 25, "theme": 12, "clause": 8, "domain": 4}`, ordered finest first; `THEME_NO_PROGRAMME = 15` is unchanged.
  - `rubric.FOCUS = ((0.20, 1.0), (0.05, 0.6))`, `FOCUS_LOW = 0.3`; `rubric.BREADTH = ((5, 1.0), (12, 0.8))`, `BREADTH_WIDE = 0.6`.
  - `rubric.focus(share: float | None, sub_themes: int) -> tuple[float, str]` returns the multiplier and the words for the note, for example "34% of its recorded spend" or "tagged with 9 sub-themes". When `share` is `None`, breadth decides.
  - `theme(org, funder) -> Finding` scores `round(min(grain_pts, THEME_NO_PROGRAMME if no programme is in the grain) × multiplier)`.

The share, when `tagged_spend > 0`:
- Add up `theme_spend` over the shared slugs of the chosen grain. For a clause or domain grain this part is 0.
- Add `clause_spend` over `org.clauses & funder.clauses`.
- Divide the total by `tagged_spend`.

When `tagged_spend == 0`, the share is `None` and breadth applies.

The note names the grain, what is shared, the programme finding (as today) and the focus words. The card line reads "Shared sub-theme: X", "Shared theme: X", "Same Schedule VII clause: X" or "Same broad area: X".

- [ ] **Step 1: Write the failing tests.**
  - `test_focus_bands` (share, sub-themes → multiplier): (0.20, 99) → 1.0; (0.19, 0) → 0.6; (0.05, 0) → 0.6; (0.049, 0) → 0.3; (None, 5) → 1.0; (None, 6) → 0.8; (None, 12) → 0.8; (None, 13) → 0.6; (None, 0) → 1.0.
  - `test_theme_v3_*`. Each case has a programme in the shared grain unless it says otherwise.

    | Case | Expected points |
    |---|---|
    | Shared sub-theme; funder with no tagged spend and 3 sub-themes | 25 |
    | Shared parent theme only; same funder | 12 |
    | Shared clause only | 8 |
    | Shared domain only, not `domain-others` | 4 |
    | Shared sub-theme; share 10% | 15; note has "10% of its recorded spend" |
    | Shared sub-theme; share 2% | 8 |
    | Shared sub-theme; no tagged spend; 13 sub-themes | 15; note has "13 sub-themes" |
    | Programmes recorded, none in the shared sub-theme; share 30% | 15 (cap), plus the "Record a programme in …" improve line |
    | Spend lines recorded, `tagged_spend == 0` (Review Focus 3) | breadth decides, not 0.3 |
    | Both sides tagged, nothing shared | 0 |
    | One side untagged | `None` |
- [ ] **Step 2: Run the tests and expect them to fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the unit suite and expect green.
- [ ] **Step 5: Commit** with `feat(match): theme by grain and funder focus`.

---

### Task 4: Geography bands and a funder with no place

**Files:**
- Modify: `backend/app/matching/rubric.py`, `backend/app/matching/rules.py::geography`
- Test: `backend/tests/test_matching_rubric.py`, `test_matching_rules.py`

**Interfaces:**
- Produces:
  - `rubric.GEOGRAPHY = {"district": 20, "india": 3, "region": 3}`.
  - `rubric.GEOGRAPHY_STATE = ((3, 16), (8, 12))` and `GEOGRAPHY_STATE_WIDE = 8`.
  - `rubric.state_points(n_states: int) -> int`.

The order of checks is unchanged:
1. A shared district.
2. A shared state, worth `state_points(len(places.states(org.location_ids)))`.
3. A pan-India funder.
4. A region containing one of the org's states.

After those:
- An org with no places scores `None`, as today.
- **A funder with no places, when the org has some, scores 0.** It cites `[org:N]` and `[funder:N]`, with the note "the funder has no recorded place" and the line "Location not recorded".
- A region whose member states are unknown stays `None`.

- [ ] **Step 1: Write the failing tests.**
  - `test_state_points`: 1 → 16, 3 → 16, 4 → 12, 8 → 12, 9 → 8.
  - `test_geography_v3_*`:

    | Case | Expected |
    |---|---|
    | Shared district | 20 |
    | Shared state, org in 2 states | 16 |
    | Shared state, org in 5 states | 12 |
    | Shared state, org in 9 states, counting states reached through its districts | 8 |
    | Pan-India funder | 3 |
    | Region containing the org's state | 3 |
    | Funder with no place, org with one (Review Focus 2) | 0, line "Location not recorded" |
    | Org with no place | `None` |
- [ ] **Step 2: Run the tests and expect them to fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the unit suite and expect green.
- [ ] **Step 5: Commit** with `feat(match): geography up to 20, state credit by the org's spread`.

---

### Task 5: The list route: floor, order, checks

**Files:**
- Modify: `backend/app/api/routes/funder_matches.py::list_matches`, `backend/app/schemas/funder_matches.py`
- Modify: `frontend/lib/api/types.ts` (`MatchRow`, `MatchList`)
- Test: `backend/tests/test_funder_match_runs.py`

**Interfaces:**
- Produces:
  - `MatchCard` gains `judged: int | None = None` and `checks: list[MatchCheck] = []`, where `MatchCheck` has `key` and `state`.
  - `MatchOut` gains `held_back: bool`.
  - The route sets `tier = rubric.tier(score, card.judged)` and `held_back = rubric.held_back(score, card.judged)`.
  - It sorts by `TIER_ORDER = ("strong", "medium", "weak", "not_scored")`, then score descending, then name.

- [ ] **Step 1: Write the failing tests**, with the repository function monkeypatched.
  - Rows (score 86, judged 30), (score 78, judged 60) and (score 70, judged 70) come back in this order: 78 strong, then 86 medium with `held_back`, then 70 medium.
  - A v2 row with `card={"reasons": []}` gets `judged None`, `checks []` and its tier from the score alone (Review Focus 1).
- [ ] **Step 2: Run the tests and expect them to fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the tests and expect them to pass.
- [ ] **Step 5: Commit** with `feat(match): list ordered by tier then score, with the judged floor`.

---

### Task 6: Hide a funder for an org

**Files:**
- Create: `db/migrations/0067_funder_match_hidden.sql`
- Modify: `backend/app/repositories/funder_matches.py` (`hide`, `restore`, and `hidden` in `_list_matches`)
- Modify: `backend/app/api/routes/funder_matches.py`, `backend/app/schemas/funder_matches.py`
- Modify: `backend/app/ask/tools/sql/catalog.py` (`KNOWN_EXCLUDED`, next to `funder_matches`)
- Test: `backend/tests/test_funder_match_runs.py`, plus an integration case for RLS

**Decided:** a hide applies to the whole org team, and there is no reason field. The Hidden bucket shows who hid each funder and when (`hidden_by`, `hidden_at`), so the team can see hidden matches and restore them.

**Interfaces:**
- The table:
  ```sql
  funder_match_hidden(
    org_id    bigint REFERENCES orgs ON DELETE CASCADE,
    funder_id bigint REFERENCES funders ON DELETE CASCADE,
    hidden_by uuid REFERENCES users ON DELETE SET NULL,
    hidden_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (org_id, funder_id))
  ```
- RLS is on, with three policies for `authenticated`:
  - `SELECT` where `org_id IN (SELECT app.my_org_ids()) OR (SELECT app.is_staff())`.
  - `INSERT` where `(org_id IN (SELECT app.my_match_org_ids()) OR (SELECT app.is_staff())) AND hidden_by = (SELECT app.user_id())`.
  - `DELETE` where `org_id IN (SELECT app.my_match_org_ids()) OR (SELECT app.is_staff())`.
- Grants: `SELECT, INSERT, DELETE` to authenticated only.
- Routes (`require_user`, run as the caller through `PoolDep`):
  - `PUT /api/funder-matches/hidden/{funder_id}?org=` returns 204. It is idempotent (`ON CONFLICT DO NOTHING`).
  - `DELETE /api/funder-matches/hidden/{funder_id}?org=` returns 204.
  - Both first call `funder_matches.find_org` and return 403 unless `may_run`, the same gate `create_proposal` uses, because a refused DELETE under RLS matches 0 rows instead of raising.
- `MatchOut.hidden_by: str | None` (the hider's name) and `MatchOut.hidden_at: datetime | None`.
- `MatchOut.hidden: bool` comes from a `LEFT JOIN funder_match_hidden` on `(org_id, funder_id)`. `counts["hidden"]` is added, and a hidden match is left out of the tier counts.

- [ ] **Step 1: Write the failing tests.**
  - Route unit tests:
    - a steward's PUT and DELETE return 204;
    - a member's PUT and DELETE each return 403;
    - the list marks `hidden` and leaves the funder out of `counts["strong"]`.
  - Integration:
    - a member's direct insert is refused by RLS;
    - a hidden row survives a second `insert_run` for the org (Review Focus 4).
- [ ] **Step 2: Run the tests and expect them to fail.**
- [ ] **Step 3: Implement.** Write the migration first, then the repository, the routes and the catalog exclusion.
- [ ] **Step 4: Run** `make migrate`, the unit suite and `pytest -m integration -k "hidden or migration"`, and expect green. Boot must log no uncatalogued table.
- [ ] **Step 5: Commit** with `feat(match): hide a funder for an org`.

---

### Task 7: The compact list (frontend)

This task starts only after the user signs off the mock.

**Files:**
- Create: `frontend/features/ask/views/funder-match/MatchRow.tsx`, `CheckChips.tsx`
- Modify: `frontend/features/ask/views/FunderMatchView.tsx`, `frontend/app/globals.css` (`.match-row*`, `.check-chip*`)
- Test: `frontend/features/ask/views/funder-match/__tests__/MatchRow.test.tsx`, and the `FunderMatchView` test

**Interfaces:**
- Consumes: the `MatchRow` type with `held_back`, `hidden` and `card.checks` (Tasks 5–6), and `useProposals` (existing).
- Produces: `MatchRow({ match, rank, open, onToggle, proposals })` and `CheckChips({ checks })`.

The screen:
- **Buckets** (`BucketCards`):
  - `shortlist`, the default: the first 15 non-hidden rows, in route order;
  - `strong`;
  - `medium`;
  - `weak`, labelled **Low**;
  - `hidden`, always shown with its count. Its rows read "Hidden by {name}, {date}" and have Restore.
- **Filters** (`FilterRow`): funder type, check state, and **Has a proposal** (any / yes / no).
- **Search**: `SearchBox`.
- **Long buckets**: `ListMore` / `useShowMore`.
- **A row** shows, left to right:
  1. the rank;
  2. the initials mark;
  3. the funder's name and type;
  4. the tier word with the score muted beside it ("Strong 88");
  5. the check chips;
  6. a **Proposal** tag when `proposals` holds one for this funder;
  7. a dashed "Judged on N of 100" tag when `held_back`;
  8. a chevron.
- One row is open at a time.
- A v2 row has no checks, so it shows no chips.

- [ ] **Step 1: Write the failing tests.**
  - With 20 rows, Shortlist shows 15 and "show more".
  - The Low bucket counts `weak` rows.
  - A `held_back` row shows "Judged on 30 of 100".
  - A v2 row renders with no chips.
  - Has a proposal = yes keeps only funders that have a proposal.
  - Opening a second row closes the first.
- [ ] **Step 2: Run the tests and expect them to fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `npm test -- funder-match` and `npm run lint`, and expect them to pass.
- [ ] **Step 5: Commit** with `feat(match): compact Funder Match list with a top-15 shortlist`.

---

### Task 8: The open row, the two-state proposal button, Hide

**Files:**
- Modify: `frontend/features/ask/views/funder-match/MatchCard.tsx`, which becomes the open row's body
- Modify: `frontend/features/ask/views/funder-match/api.ts` (`hideMatch`, `restoreMatch`)
- Test: `frontend/features/ask/views/funder-match/__tests__/MatchCard.test.tsx`

**Interfaces:**
- Consumes: `/api/funder-matches/hidden/{funder_id}` (Task 6), and `ProposalTarget` from `ProposalsView` (`{ id }` or `{ funderId }`, which already filters Proposals to one funder).
- Produces: `ProposalAction({ funderId, funderName, proposals, mayRun, onOpen })` with two states:
  - **No proposal:** **Start a proposal brief** when `mayRun`, nothing for a member. Start keeps today's title field, filled in with the funder's name (`ProposalCreateIn.title` is required, 1–200 characters).
  - **One or more proposals:** **Open proposal →** for everyone. With one proposal it calls `onOpen({ id })`; with several, `onOpen({ funderId })`.
  - Delete Continue, View, Proposals (n), Start another and the per-step tag.

The open row shows:
- the score out of 100, with its bar and the change since the last run;
- each criterion with its points and reason; an unknown criterion reads "not recorded, left out of the score";
- **"Judged on N of 100 points"**, with what is missing;
- the checks with their actions, headed as what Sangam holds rather than a verdict, and noting that they do not change the score;
- the actions: the proposal button, the funder profile, and **Hide** (**Restore** in the Hidden bucket). Hide and Restore appear only when `mayRun`.

- [ ] **Step 1: Write the failing tests.**
  - A member with no proposal sees no proposal button and no Hide.
  - A steward with no proposal sees "Start a proposal brief", with the title filled in with the funder's name.
  - One proposal → "Open proposal →", which calls `onOpen({id})`.
  - Two proposals → `onOpen({funderId})`.
  - Hide calls `hideMatch`, and the row moves to Hidden.
  - A v2 detail that has an eligibility criterion still renders.
- [ ] **Step 2: Run the tests and expect them to fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `npm test`, `npm run lint` and `npm run build`, and expect them to pass.
- [ ] **Step 5: Design system sync.** Update "Sangam Design System v2" by hand, following `docs/DESIGN_SYSTEM.md`: the list row, the check chip, the dashed judged tag, and the Funder Match page in `ui_kits/sangam-web/`.
- [ ] **Step 6: Commit** with `feat(match): open row, two-state proposal button and Hide`.

---

### Task 9: Ask's words, docs, and the numbers check

**Files:**
- Modify: `backend/app/ask/instructions.md` (rules 12–16 where they name points or eligibility), and the skills `funder-matching/SKILL.md` (line 37), `funder-comparison` and `funder-shortlist-brief`
- Create: `docs/features/2026-11-30-funder-match-v3.md`, a short design note on the why, the numbers and the decisions
- Modify: `docs/ARCHITECTURE.md` (the Funder Match section), `docs/CHANGELOG.md`, `CLAUDE.md` (the match-v2 paragraph that lists the seven criteria and their points)

- [ ] **Step 1: Edit the texts** to say:
  - there are six criteria, with their v3 points;
  - eligibility is a check that earns nothing and is never a verdict;
  - a score shows "judged on N of 100".
- [ ] **Step 2: Numbers check.** This is read-only on the local `sangam_sim` database. Write a scratchpad script that asserts `current_database() == 'sangam_sim'`, calls `matching.load` and `match()` for every org, and prints the tier totals. **Never `make match`**: that writes runs to the `ENV=local` database. Expect totals at or near 170 / 539 / 3,390 / 1,256 not scored, and report any difference with its cause.

  In the same script, add the real-funder guardrail. For orgs with partner lines, score with relationship points left out and report two figures: how many known funders land in the org's top 15, and the mean per-org chance that a known funder ranks above another funder. The 30 Nov figures are 12 / 65 and 0.71. This is a guardrail, not a selector: a regression gets reported, but no variant is chosen on it.
- [ ] **Step 3: Full checks.** Run the unit suite, `pytest -m integration`, ruff, `npm test` and `npm run build`, and expect all to pass.
- [ ] **Step 4: Commit** with `docs(match): match-v3 in Ask's rules, the design note and ARCHITECTURE`.

`make wiki-update` makes a model call, so it is not part of this plan. The wiki catch-up is its own PR, and only once the user asks for it.

---

## Out of scope here

- "Who can introduce you" waits on #342.
- After deploy, the user runs `make migrate ENV=staging`, then `make match` for every org.
