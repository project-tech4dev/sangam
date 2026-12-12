# match-v5: funders without filings are judged on where they are seen

Status: draft, 2026-12-12, for sign-off. Follows #599 (closed) and #612.

## Why

match-v4 scores geography by a funder's share of placed spend. That works for the 3,409 of 4,077 funders with filed
spend (MCA CSR or IATI lines): their amounts are complete enough for a share to mean something. The other 668 —
foreign foundations, private Indian foundations, family offices and HNIs — have no filing. What Sangam holds for them
is research: places named on their site or in a report, and a few grant lines found on the web. v4 reads those as
"stated places" at a flat 0.6 discount, or as spend shares of a handful of lines that are not their whole spend. Both
under-score them for a gap in our data, not in their fit.

A second group has no place at all: 2,048 org–funder pairs where the theme fits and nothing records where the funder
works. v4 gives them 0 on geography, which is right for the score, but they vanish into Low. A person would want to
look at them.

## What changes

1. **Who has filed.** `repositories/matching.py::_funders` sets `FunderProfile.filed: bool`, true when the funder has
   a spend line with `source_key IN ('mca_csr', 'iati_d_portal')`. Filed funders keep v4's rule unchanged.
2. **Presence rule for the rest.** For a funder that has not filed, every place it names (`funder_locations`, any
   role) or was seen spending in (its spend lines' district and state) counts as presence. A shared place scores
   v3's points through `_by_place` (district 30, state by the org's states), discounted only for breadth
   (`STATED_BREADTH`: up to 3 states ×1.0, up to 8 ×0.6, wider ×0.3). Priority places stay at full points. The
   flat `STATED_ONLY` 0.6 discount goes, for these funders only. The better of v4's result and the presence result
   wins, so no funder scores lower than under v4.
3. **The flag.** A funder that has not filed, with no place recorded and theme status `met`, gets
   `look: "place_unknown"` on the match. Geography stays 0 and the score and tier are unchanged: the flag is a
   pointer, not points. A funder found by a quick scan is already unknown on geography and is not flagged.
4. **Saved runs.** The flag goes in `card` jsonb (`card.look`), so no migration. `RUBRIC_VERSION = "match-v5"`.
5. **Funder Match.** A new bucket card, "Place unknown": "Theme fits; where they fund isn't recorded".
   It lists flagged funders from every tier, like Shortlist does. Each card says "Place not recorded — check their
   site" in place of the geography line. When the bucket is empty it says why: "Every funder whose theme fits has
   a place recorded."
6. **Low is dropped.** About 3,500 funders per org score under 55; nobody works through that list. The cards become
   Shortlist, Strong, Medium, Place unknown, Hidden. A line under them says "N more funders score under 55. Search
   by name to see why one doesn't fit." A search with text looks across every tier, so a named funder is always
   found with its score and reasons. Saved runs still store every funder; Ask can still explain any of them.
7. After deploy, `make match` reruns every org so saved runs carry v5 and the flag.

## What-if, production data, 60 orgs × 4,077 funders (read-only, 2026-12-12)

| rule | pairs 70+ | median 70+ per org | orgs under 10 | strong | medium | non-filed strong | non-filed medium |
|---|---|---|---|---|---|---|---|
| v4 today | 6,155 | 37 | 15 | 3,798 | 26,990 | 143 | 956 |
| **v5 presence rule** | 6,407 | 39 | 15 | 3,920 | 27,465 | 265 | 1,431 |
| v5 + no place = unknown (rejected) | 7,947 | 71.5 | 7 | 3,920 | 29,508 | 265 | 3,474 |

- The presence rule moves only non-filed funders: +122 strong, +475 medium. Filed funders are untouched.
- **Flag:** 2,048 pairs; median 32.5 per org, most 87, 7 orgs with none.
- The third row (treat a missing place as unknown, leaving it out of the score) adds 2,043 mediums, almost exactly
  the flagged group, ranked on theme alone. That is the rule CLAUDE.md already refuses ("a funder known only by theme
  cannot rank on theme alone"). The flag shows the same funders without calling them medium matches.

## Approaches

1. *Picked:* presence rule for non-filed funders, plus a flag for theme-fit funders with no place.
2. Treat no place as unknown for non-filed funders (row 3). Lifts the orgs with few matches most, but fills Medium
   with funders judged on theme alone.
3. Leave v4 as it is and fix the data: research places for the 668. Right in the long run and still wanted, but
   slow, and the score should not punish a gap we can name.

## Tests

- A non-filed funder naming a shared district scores 30; one naming 5 states scores the state points × 0.6.
- A non-filed funder's spend line in a shared district counts as presence, not as a share.
- A filed funder with the same places scores exactly as v4.
- No funder scores lower than under v4.
- The flag: set for non-filed + no place + theme met; not set when filed, when a place exists, when theme is
  partial, or when the funder came from a quick scan.
- `card.look` is saved and read back; the frontend bucket counts flagged rows across tiers and shows the empty text.
- No Low card; the under-55 count line shows; a search for a weak funder's name finds it from any bucket.

## Not doing

- Option 2 above.
- Any change for filed funders.
- Researching places for the 668 (a data task; worth an issue of its own if wanted).
- The spend-map view (#626) and funding size (#561).
