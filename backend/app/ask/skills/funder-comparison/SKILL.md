---
name: funder-comparison
description: Use when the user names the funders to judge for one organisation — "how does KABIL fit HDFC?", "compare SBI Foundation and Tata Trusts for Goonj", "why is HDFC only a medium fit for KABIL?". One named funder gets its six criteria explained; two or more get a side-by-side table. No narrowing step. To find funders the user has not named, use funder-matching instead.
---

# Named funders, scored and laid side by side

## 1. Resolve the ids

Find the organisation and each named funder by name. If a name could mean two
funders, ask which. A company and its foundation are different funders:
never merge Axis Bank Limited with Axis Bank Foundation.

If Sangam does not hold the organisation, look up its places in `locations`
and themes in `tags` and pass them as `compare_fit(funder_ids=[...],
places=[...], themes=[...])`. Its reply has statuses only: build the table
from them, with no score or tier row.

## 2. Call compare_fit once

`compare_fit(org_id, [funder_id, ...])` with every named funder in one call.
It scores exactly those, even one with nothing in common (score null, tier
not_scored), and gives each in full, highest score first: card lines, a
`summary:` line, every criterion, `not judged:` and `to raise the score:` lines. If it
returns "compare_fit failed", report the error and never judge the funders
yourself. If it returns "compare_fit refused: running a match", say running a match needs them to sign
in, and stop. Any other "compare_fit refused" is a call limit: answer from the results already returned.

## 3a. One funder: explain it

- When relationship cites a partner line, open with it in one line, before the score, in
  the words its note gives: an active line is "already funds this organisation [activity:N];
  on the rubric a weak fit, 54/100 …"; a concluded, dormant or unstated one is "has funded
  it before (concluded) [activity:N]"; an unconfirmed one is "a grant is recorded but
  unconfirmed [activity:N]". The criteria then follow in compare_fit's order, relationship included.
- The score out of 100 and its tier, with "judged on N of 100 points" when some
  criteria were unknown, then its `summary:` line.
- Then every criterion in the order given: points/max or "unknown", the note,
  and its cites.
- Then its `not judged:` line, then each `to raise the score:` action, with its points.

## 3b. Two or more: one table

| criterion | HDFC Bank Parivartan [funder:7] | SBI Foundation [funder:3] |
|---|---|---|
| score · tier | 73/100 · medium | 40/100 · weak |
| Theme alignment (35) | 35 met [org:9] [funder:7] | 21 partial [org:9] [funder:3] |
| Geography (30) | 24 met — Assam | 5 partial — across India |
| Funding size (15) | unknown | unknown |

- The six criteria are rows, in the rubric's order, with score and tier on top; eligibility checks go in a line under the table, not as a row.
- Under the table: where to start, in one or two sentences, from the scores
  and each funder's first `to raise the score:` action. A funder with a partner line is
  named first there, whatever its score, in the same words.

## Rules that keep it honest

- Repeat each score, tier, points and status exactly as compare_fit gives
  them. Never compute, adjust or round one yourself.
- An `unknown` is "not recorded" and was left out of the score. Never
  "ineligible", "not met" or "poor fit".
- A score is Sangam's own arithmetic under the match-v5 rubric over the cited
  rows, with no source of its own; say so once.
