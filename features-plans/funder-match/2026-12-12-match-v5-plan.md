# match-v5 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Score funders with no filing on where they are seen, flag theme-fit funders with no place, and replace
Funder Match's Low card with a "Place unknown" card.

**Architecture:** A `filed` bit on `FunderProfile` (loaded in `repositories/matching.py`) picks the geography rule in
`rules.geography`. `match()` sets `Match.look`; `service.rows` saves it in `card` jsonb, the REST schema passes it
through, and `FunderMatchView` buckets on it. No migration.

**Tech Stack:** Python 3.12, psycopg, Pydantic; Next.js/React, Vitest.

**Spec:** `features-plans/funder-match/2026-12-12-match-v5-non-filed-funders.md`; mock
https://claude.ai/artifact/Rbhx3cYPBSEhPRETYBDAn9

## Global Constraints

- Filed = a spend line with `source_key IN ('mca_csr', 'iati_d_portal')`, checked without `ONE_SOURCE`.
- Filed funders score exactly as v4. No funder scores lower than v4 (presence is one more candidate; the best wins).
- Breadth only: `STATED_BREADTH` / `STATED_BREADTH_WIDE` on the count of non-priority states; no `STATED_ONLY`.
- Flag value is the string `"place_unknown"`; field name `look`. It never changes score or tier.
- `RUBRIC_VERSION = "match-v5"`. Saved v4 rows have no `look` and read as `null`.
- Copy, verbatim: card label `Place unknown`, sub `Theme fits; where they fund isn't recorded`; under-card line
  `{n} more funders score under 55. Search by name to see why one doesn't fit.`; empty text
  `Every funder whose theme fits has a place recorded.`; row reason `Place not recorded — check their site`.
- No new token or colour in `globals.css`; the under-card line uses the existing `muted` class.
- Synthetic names only in tests. Comments one or two lines.

## Review Focus

1. A non-filed funder with **only priority places**: presence must not double-count them; priority stays full points.
   Test in Task 2.
2. A non-filed funder whose places are **all PAN India**: presence must not score India as a shared state any more
   than v4 does. Test in Task 2.
3. A **scanned** funder (quick scan, `filed=False`, `scanned=True`) with no place: geography stays unknown and no flag.
   Test in Task 3.
4. A search typed while on **Hidden**: hidden rows stay out of the all-tier search. Test in Task 5.
5. A **v4 saved run** (no `look` in `card`): the page renders, the Place unknown card counts 0 and shows the empty
   text. Test in Task 5.

---

### Task 1: Load `filed`

**Files:**
- Modify: `backend/app/matching/rules.py:113-140` (`FunderProfile`)
- Modify: `backend/app/repositories/matching.py` (`_funders`, after the spend-lines loop ~line 305)
- Test: `backend/tests/test_cov_matching_repo.py` (integration-marked SQL check if the file has one; else
  `backend/tests/test_sql_integration.py`)

**Interfaces:**
- Produces: `FunderProfile.filed: bool = False`.

- [ ] **Step 1:** Write `test_filed_is_set_only_by_mca_or_iati_spend`: three synthetic funders, one with an
  `mca_csr` spend line, one with an `iati_d_portal` line, one with only a `research` line → `filed` is
  `True, True, False`. Follow the file's existing fixture style.
- [ ] **Step 2:** Run it; expect FAIL (`FunderProfile` has no `filed`).
- [ ] **Step 3:** Add the field (comment: "has MCA or IATI spend: its spend lines are complete enough to share
  out"). In `_funders`, one query
  `SELECT DISTINCT funder_id FROM funder_activity WHERE kind = 'spend' AND source_key IN ('mca_csr','iati_d_portal') AND {where}`
  and set `filed = True` on each.
- [ ] **Step 4:** Run `pytest tests/test_cov_matching_repo.py -k filed` (with the compose Postgres up); PASS.
- [ ] **Step 5:** Commit `feat(match): load whether a funder has filed spend`.

### Task 2: Presence rule in `geography`

**Files:**
- Modify: `backend/app/matching/rules.py:323-358` (`geography`)
- Modify: `backend/app/matching/rubric.py` (add `breadth(n_states) -> float`, make `stated_only` use it)
- Test: `backend/tests/test_matching_rules.py`

**Interfaces:**
- Consumes: `FunderProfile.filed`.
- Produces: `rubric.breadth(n_states: int) -> float`.

- [ ] **Step 1:** Mark every existing geography test that expects v4 numbers with `filed=True` on its `funder(...)`,
  so they keep pinning v4. Then write, in a `TestPresence` class:
  - `test_a_non_filed_funder_naming_a_shared_district_scores_full`: stated district shared → points `30`.
  - `test_a_non_filed_funder_naming_five_states_is_discounted_for_breadth_only`: 5 stated states, one shared →
    `round(state_points(n) * 0.6)`, not `* 0.6 * 0.6`.
  - `test_a_non_filed_funders_spend_line_counts_as_presence_not_share`: one spend line of 1% in a shared district
    and 99% elsewhere → `30` (v4 would give 0).
  - `test_a_filed_funder_with_the_same_places_scores_as_v4`: same inputs with `filed=True` → v4's points.
  - `test_presence_never_scores_below_v4`: a non-filed funder whose v4 result beats presence keeps v4's points.
  - `test_priority_only_is_full_points_once` (Review Focus 1) and `test_pan_india_only_scores_as_v4` (Review Focus 2).
- [ ] **Step 2:** Run `pytest tests/test_matching_rules.py -k "Presence or geography"`; the new ones FAIL.
- [ ] **Step 3:** In `geography`, when `not funder.filed`, add one candidate to `found`:
  `ids = funder.location_ids | spent_in`; `hit = _by_place(org, ids, places)`; points
  `round(hit[0] * rubric.breadth(len(places.states(ids - funder.priority_ids))))`; note
  `f"seen in {hit[1]}"`; line `hit[2]`. The existing `max(found)` picks the winner. Extract `breadth()` from
  `stated_only` in `rubric.py`. Set `RUBRIC_VERSION = "match-v5"`.
- [ ] **Step 4:** Run `pytest tests/test_matching_rules.py tests/test_matching_rubric.py`; PASS.
- [ ] **Step 5:** Commit `feat(match): match-v5, funders without filings scored on presence`.

### Task 3: The flag on `Match`, saved in the card

**Files:**
- Modify: `backend/app/matching/assessment.py:73-93` (`Match.look`)
- Modify: `backend/app/matching/match.py:55-70` (`match`)
- Modify: `backend/app/matching/service.py:25` (`rows`: `card["look"]`)
- Modify: `backend/app/schemas/funder_matches.py:54` (`MatchCard.look`)
- Test: `backend/tests/test_matching_rules.py` (or the file holding `match()` tests), `backend/tests/test_funder_match_runs.py`

**Interfaces:**
- Produces: `Match.look: Literal["place_unknown"] | None = None`; `card.look` in saved rows and in
  `GET /api/funder-matches` responses.

- [ ] **Step 1:** Tests:
  - `test_flag_set_for_non_filed_no_place_theme_met` → `m.look == "place_unknown"`, score unchanged from a
    same-input match without the rule.
  - `test_no_flag_when_filed` / `_when_a_place_exists` (stated or spend) / `_when_theme_partial` /
    `_when_scanned` (Review Focus 3; geography status stays `unknown`).
  - In `test_funder_match_runs.py`: `rows([m])[0]["card"]["look"] == "place_unknown"`, and a stored card without
    `look` reads back as `look is None`.
- [ ] **Step 2:** Run them; FAIL.
- [ ] **Step 3:** In `match()`, after building `criteria`: flag when `not funder.filed and not funder.scanned and
  not funder.location_ids and not funder.spend_places` and the theme criterion's `status == "met"`. Add
  `"look": m.look` to `rows()`'s card; `MatchCard.look: str | None = None`.
- [ ] **Step 4:** Run `pytest tests/test_matching_rules.py tests/test_funder_match_runs.py tests/test_funder_match_insert.py`; PASS.
- [ ] **Step 5:** Commit `feat(match): flag theme-fit funders with no recorded place`.

### Task 4: Row reason for a flagged funder

**Files:**
- Modify: the `MatchCard`/`Row` component that renders `card.reasons` (find via `FunderMatchView.tsx` imports)
- Modify: `frontend/lib/api/types.ts:132` (`card.look?: "place_unknown" | null`)
- Test: that component's test, or `frontend/features/ask/views/__tests__/FunderMatchView.test.tsx`

- [ ] **Step 1:** Test `shows "Place not recorded — check their site" for a flagged row` and that an unflagged
  row with geography 0 still shows its own reason.
- [ ] **Step 2:** `npm test -- FunderMatchView`; FAIL.
- [ ] **Step 3:** When `card.look === "place_unknown"`, the geography reason's text is replaced by the copy above.
- [ ] **Step 4:** `npm test -- FunderMatchView`; PASS.
- [ ] **Step 5:** Commit `feat(funder-match): say where a flagged funder's place is missing`.

### Task 5: Buckets — drop Low, add Place unknown, search across tiers

**Files:**
- Modify: `frontend/features/ask/views/FunderMatchView.tsx:20,112-135,210-260`
- Test: `frontend/features/ask/views/__tests__/FunderMatchView.test.tsx`

**Interfaces:**
- Consumes: `MatchRow.card.look`.
- `type Bucket = "shortlist" | "strong" | "medium" | "unknown" | "hidden"`.

- [ ] **Step 1:** Replace the test at line 85 and add:
  - `has no Low card and counts the Place unknown card from every tier`.
  - `shows "{n} more funders score under 55…" with n = weak + not_scored visible rows`.
  - `a typed search lists matching funders from every tier, including under 55` — a weak row's name is found while
    `shortlist` is selected.
  - `a typed search leaves hidden rows out` (Review Focus 4).
  - `Place unknown with no flagged rows shows "Every funder whose theme fits has a place recorded."`, including a
    v4 fixture with no `look` (Review Focus 5).
- [ ] **Step 2:** `npm test -- FunderMatchView`; FAIL.
- [ ] **Step 3:** `inBucket.unknown = narrowed.filter((m) => m.card.look === "place_unknown")`; drop `weak`.
  `shown = q ? narrowed : inBucket[bucket]`. Card entry `{ key: "unknown", label: "Place unknown", ... }` after
  Medium. The under-55 line renders with `className="muted"` when n > 0. The empty text applies when
  `bucket === "unknown"` and the list is empty with no query; other empties keep today's text.
- [ ] **Step 4:** `npm test`, `npm run lint`, `npm run build`; all PASS.
- [ ] **Step 5:** Commit `feat(funder-match): Place unknown card in place of Low; search spans every tier`.

### Task 6: Docs, design system, and the what-if check

**Files:**
- Modify: `docs/ARCHITECTURE.md` (Funder Match geography section), `docs/CHANGELOG.md`, `CLAUDE.md` (the
  "match-v4 rubric" paragraph), the three Ask skills naming `match-v4`, `backend/app/ask/tools/matching_tools.py`
  docstring if it names the version.
- Design system "Sangam Design System v2" (artifact `DbvyXkhouc8YSvr3tfEE55`): the Funder Match page of
  `ui_kits/sangam-web/`, per `docs/DESIGN_SYSTEM.md`.

- [ ] **Step 1:** Replace "match-v4" with "match-v5" where it names the current rubric (not history), and add to
  CLAUDE.md/ARCHITECTURE: a funder without MCA/IATI spend is scored on presence, discounted for breadth only;
  a theme-fit funder with no place carries `look: place_unknown` and shows under Place unknown.
- [ ] **Step 2:** CHANGELOG line under Funder Match: match-v5, presence rule, flag, Low card dropped.
- [ ] **Step 3:** Update the design system's Funder Match kit page: five cards as in the mock, the under-55 line,
  and the flagged row reason. Publish via Artifact to the DS URL after reading it.
- [ ] **Step 4:** Re-run the read-only what-if (`scratchpad/whatif_noncsr.py`, mode A only, with the real rule
  now in place) against production; expect about 265 non-filed strong / 1,431 non-filed medium and 2,048 flagged.
  Note the numbers in the PR body.
- [ ] **Step 5:** `cd backend && pytest -m "not integration" && ruff check .`; PASS. Commit
  `docs(match): match-v5`.

## After merge (deploy order)

1. Deploy (no migration).
2. `make match ENV=staging` reruns every org, so saved runs carry v5 and `look`. Until then the page shows v4 runs
   with an empty Place unknown card, which is correct but not useful. Ask before running it: it writes production.
