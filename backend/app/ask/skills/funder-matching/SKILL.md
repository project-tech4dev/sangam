---
name: funder-matching
description: Use when someone asks which funders an organisation could apply to, should approach, or fits — "Which funders can KABIL apply to?", "find funders for Goonj", "who should we pitch?". From the organisation's name to one compare_fit call that scores every funder in the catalog under Funder Match, ready to write up. The write-up itself is funder-shortlist-brief. When the user names the funders to judge, use funder-comparison instead.
---

# From an organisation to a shortlist

compare_fit judges and scores; you resolve the name and write it up. It reads
both sides with fixed queries, so there is nothing to look up before it and
nothing to re-check after it.

## 1. Resolve the organisation

One db_query by name or slug, projecting orgs.id. If more than one
organisation could be meant, ask which before going on.

If Sangam does not hold it, or the person describes their own work instead of
naming it, look up the ids of its places in `locations` and of its themes (and
any population) in `tags`, in one db_query, and call
`compare_fit(places=[...], themes=[...], populations=[...])` with no org_id.
Check the reply's `read as:` line against what they described. That reply has
no score and no tier, only each criterion's status: write the funders up as
alignment (what they share, what is unknown), never as a ranking out of 100.

## 2. Call compare_fit once

`compare_fit(org_id)`, with no funder_ids. It checks every funder in the
catalog and replies in text:

| in the reply | meaning |
|---|---|
| `From the saved Funder Match run of <date>` | answered from the organisation's last saved run: say that date; with no such line it was judged just now |
| `N funders checked` | every funder in the catalog (on the run's date, for a saved run) |
| `scored N: …` | how many share a place or a theme, per tier: strong (75 or more), medium (55–74), weak (under 55) |
| `funders under 55 and those not scored are not saved with the run` | a saved run lists only strong, medium and Place unknown funders; the counts above still cover every funder, and `compare_fit(org_id, [id])` judges any other by name |
| `unknown across the N scored: …` | each criterion, and how many scored funders it was unknown for |
| numbered entries | the top strong and medium fits (up to 10), in full, ranked highest first |
| `- …` one-line entries | every other scored funder: score, tier and its first gap |
| `not scored, nothing in common earns points` | places or themes recorded on both sides; none shared, or a shared place holds too little of the funder's spend to earn points |
| `not scored, the funder has nothing recorded` | no places and no themes recorded: unknown, not a poor fit |

The reply is complete for the write-up. Call compare_fit again only when the
user asks about one of the one-line funders in detail: then
`compare_fit(org_id, [its id])`, never the whole catalog again.

Each match carries six criteria — theme 35, geography 30, population 5,
relationship 10, funding size 15, capacity 5, out of 100 — each met, partial,
fail or unknown. An unknown criterion is left out of the score, so "70 of 90
judged points" is 78/100. Eligibility is a check that earns no points: report
it as recorded, never as a verdict. A strong score on under 65 judged points
comes back as medium.

If it returns "compare_fit failed", say so with the error and stop. Never
judge the funders yourself instead.

If it returns "compare_fit refused: running a match", the user is not signed in. Tell them
running a match needs them to sign in, and stop. Any other "compare_fit refused" is a call limit:
answer from the results already returned. Never build a shortlist from
db_query instead.

## 3. Write it up

Load funder-shortlist-brief and follow it, from this one reply.
