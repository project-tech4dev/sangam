# match-v4: geography reads where a funder spent

Status: approved, 2026-12-11. Folds into #559.

## Why

Funder Match reads a funder's places from `funder_locations` and `kind='footprint'` lines, never from its spend
lines. The MCA load (#618) put a state on 184k spend lines and a district on 126k of them, but none of that reaches
geography. Meanwhile a funder with one project in a district earns the same 30 points as one that spends most of its
money there, so 70+ scores are inflated. Theme already scales by share of spend (`FOCUS`); geography does not.

## What changes

1. **Read spend places.** The spend-lines query in `repositories/matching.py::_funders` (same `INDIA_GRANTS` and
   `ONE_SOURCE` filters) also returns `location_id` and `state_location_id`. Each placed line goes into a new
   `FunderProfile.spend_places: list[(amount, district_id | None, state_id)]`, whether or not it has a theme tag, and
   its amount into `placed_spend`. A line with no state is left out of both.
2. **Scale by share.** When the org shares a district with the funder's spend, points are
   `30 × geo_focus(share)`, where share is the funder's spend in the shared districts over `placed_spend`. On a
   shared state, `state_points(org states) × geo_focus(share)`, share being spend in the shared states (district
   lines count through their state).
3. **Who decides.** A funder with placed spend is judged on its spend, plus its `priority` places at full points (a
   stated priority is intent, not history); the better of the two wins. Its `operates`, `funds` and `footprint`
   places are not read: they restate where the money went without the amounts. A funder with no spend tied to a state
   (none placed, or all of it PAN India) is judged on its stated places at a discount (below). Every candidate is scored and the best one wins, so a PAN India
   5 can beat a shared state whose share earns 0.
4. `RUBRIC_VERSION = "match-v4"`. Nothing branches on the string; saved v3 runs stay as they were.

## Cut-offs, from production (3,315 funders with placed spend)

| per funder | p25 | median | p75 |
|---|---|---|---|
| largest district's share of placed spend | 20% | 37% | 60% |
| largest state's share | 55% | 79% | 98% |
| states / districts | 2 / 3 | 4 / 6 | 7 / 11 |

Across the 21,396 org–funder pairs that share a district through spend (58 orgs), the shared district's median share
of the funder's placed spend is 4.8% (p25 1.1%, p75 17%). Most strong and medium matches already exist, so a token
project must earn nothing:

- district: `≥25% → 30`, `≥10% → 18`, `≥2% → 9`, else `0`
- state: `≥50% → 1.0`, `≥20% → 0.6`, `≥5% → 0.3`, else `0`, of `state_points(org states)`

A shared place under the last cut-off scores 0 but is still reported as shared, with the line "Both work in X; under
2% of its recorded spend", so the overlap stays visible without lifting the score. Its status stays `fail`: status is
computed from points everywhere, and a 0 that reads `partial` would be the one exception. When nothing else is
shared, the pair is not scored, and the card reads "No shared place or theme earns points". Under these
cut-offs 19% of district pairs earn full points (35% under theme's `FOCUS` numbers, with a 0.3 floor for the rest).
The cut-offs are constants in `rubric.py`; they are revisited once, after comparing the v3 and v4 runs.

## PAN India

Almost every held MCA line with no state was filed as "PAN India" (19,447 of ~19,550); the rest say "not mentioned"
or name a state that did not resolve. A filed PAN India is a choice not to tie money to a state, so it is kept apart
from unknown:

- **Loader.** `ingest/funder_data/mca.py::place` writes India's `locations` id as `location_id` (state NULL) on a
  "PAN India" or "PAN India (other centralized funds)" line; "not mentioned" and an unresolved state stay NULL. A
  rerun updates the held lines in place (the upsert keys on `external_ref`).
- **Match.** A PAN India line is placed spend: it counts in `placed_spend`, so a funder that mostly gives across India
  has a small share in any one state. When no district or state is shared, the funder earns `GEOGRAPHY["india"]` (5)
  only if PAN India is at least 20% of its placed spend, with the line "Gives across India: N% of its recorded spend
  is not tied to a state". A line with no place at all stays out.

## Funders with no spend figures

421 funders have stated places (`operates`, `funds`, `footprint`) but no placed spend. Their places still count, at a
discount, and the card says why:

- points × `0.6` (so never `met`) × breadth: `≤3 states → 1.0`, `≤8 → 0.6`, else `0.3`. A shared district earns 18,
  11 or 5.
- the line adds "no spend figures recorded; read from N stated place(s)", or "no spend tied to a state; …" when all
  its placed spend is PAN India ("judged on" is a phrase the described-org reply may not use). N and the breadth
  count the stated places other than priorities.
- a quick-scanned funder has no spend lines either, so its places get the same discount, priorities included: a scan
  reads a page, not a deliberate statement on record.
- a stated `priority` place keeps full points for every funder (89 of the 421 have one): it is a deliberate statement.

## Not in this PR

- **The 3,388 "activity backfill" `funder_locations` rows.** After v4 is deployed and before `make match`, the 2,637
  that repeat a spend line's place are deleted on production (rows backed up to a CSV first, outside the repo). The
  751 that repeat no spend line stay: for some funders they are the only record of a place. Run before v4 is live,
  the delete would drop those 638 funders' places from v3, which cannot read spend places.

## Tests (synthetic)

- One shared district holding 1% of spend → 0, fail, with the shared line; 5% → 9; 15% → 18; 40% → 30.
- Shared state only, 3 org states: 60% of spend there → 24; 30% → 14; 3% → 0, fail.
- Priority place shared, spend elsewhere → full points from the priority.
- Funder with placed spend and an `operates` row in the org's district, no spend there → not shared.
- Funder with only unplaced spend → "no recorded place", 0.
- PAN India 30% of placed spend, no shared state → 5; 10% → not shared; a shared state's share counts PAN India in
  the total.
- No spend, 2 stated states, shared district → 18 with the "no spend figures" line; 12 stated states → 5.
- Repository: a placed spend line with no theme tag still lands in `spend_places`; a non-India or loan line does not.
- Loader: "PAN India" → India's id; "NEC/ Not Mentioned" → NULL.

## Deploy

No migration. After deploy, each step with the owner's go-ahead, against production (`ENV=staging`):

1. Rerun the MCA load, so PAN India lines get India's id.
2. Back up, then delete the 2,637 backfill rows that repeat a spend line's place.
3. `make match`, then compare the v3 and v4 runs: 70+ scores per organisation and geography statuses.

Skipping 1 leaves PAN India unread (no wrong points). Skipping 2 changes nothing for funders with placed spend
(rule 3), and leaves the 751 kept rows as they are. Rollback is a redeploy of the previous build; v3 runs stay saved.
