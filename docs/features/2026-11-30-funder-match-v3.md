# Funder Match match-v3

Issue #514. Builds on `2026-10-11-funder-match-v2-themes.md`. Counts only; no organisation or funder is named here.

## Why

match-v2 called too many funders strong, scored eligibility as 20 points that a thin record could not earn, and showed
one long card per funder. v3 changes the arithmetic and the screen.

## The rubric

Six criteria, out of 100: theme 35, geography 30, population 5, relationship 10, funding size 15, capacity 5.
The first draft totalled 75; it was rounded to 100 so the rows add up to the score's scale. Relationship stayed at 10,
since almost no pair has a recorded contact and a heavier 0 halved Strong; the spare 5 went to geography, the
best-recorded criterion, which kept the guardrail figures.

- **Eligibility earns nothing.** It is a check shown as a chip, never a verdict (`Match.checks`).
- **Theme** scores the finest grain both sides share (sub-theme 35, theme 17, clause 11, domain 5), then the funder's
  focus scales it: the share of its tagged spend on what both sides share, each line counted at the shared grain, or at
  its own finest grain when it is tagged more coarsely (20% or more full, 5% or more 0.6, else 0.3). With no tagged
  spend, breadth decides (up to 5 sub-themes full, 12 at 0.8, more 0.6).
- **Geography** is district 30, a shared state 24, 18 or 12 by how many states the org works in, and 5 for India-wide or region.
  A funder with no recorded place scores 0 and the card says so.
- **FCRA** is checked only when the funder's money is recorded as foreign or mixed; an unknown origin adds no line,
  since most funders' origin is not recorded yet and the line would sit on nearly every card.
- **Strong** needs 75 and at least 65 judged points (`STRONG_MIN_JUDGED`); a pair under that is medium at most.
- A score shows "judged on N of 100". Saved v2 runs stay readable: their card has no `judged` or `checks`, so no floor applies.

## The numbers

Run on a local copy of 68 orgs, 18,020 pairs, read-only (the real `match()`). Most of the orgs added since the first run
have no theme or place recorded, so they add only not-scored pairs:

| | Strong | Medium | Low | Not scored |
|---|---|---|---|---|
| match-v3 | 201 | 848 | 3,113 | 13,858 |

Seven pairs are held back from strong by the floor.

**Guardrail.** For the 18 orgs with recorded funders (67 pairs), score every funder with relationship left out and see
where the real funders rank: 15 of 67 land in the org's top 15, and a real funder ranks above another funder 75% of the
time (chance is 50%). They are a guardrail, not a selector: a rubric change reports both,
and a regression is flagged. No variant is chosen on them.

## The screen

One row per funder (tier, score, check chips), one open at a time. Buckets: Shortlist (the top 15), Strong, Medium, Low
and Hidden. Order is tier, then score, then name.

## Hiding

Hide is team-wide, with no reason. It is keyed by org and funder, not by run, so it survives a re-run. The Hidden bucket
shows who hid it and when, and restores it. Stewards, admins and staff may hide; members may not (both routes return 403).
Migration `0067_funder_match_hidden`.

## After deploy

`make migrate ENV=staging`, then `make match` for every org: until then an org's latest run is still v2.
