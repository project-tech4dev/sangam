Score one organisation against funders under the match-v3 rubric, from the database, in one call.

Args:
    org_id: the organisation's id (resolve the name with db_query first).
    funder_ids: the funders to score. Omit it to check every funder: those sharing a place or
        a theme are scored, the rest are listed under not_scored.

Returns text, ranked by tier, then score (out of 100), then name. A header gives the funders checked,
the count per tier (strong >= 75 with at least 65 of 100 points judged, medium 55-74, weak < 55) and which criteria were unknown how
often. Then each funder in full: score, tier, "judged on N of 100 points", card lines (✓ fit,
! gap), the six criteria (theme 35, geography 30, population 5, relationship 10,
funding size 15, capacity 5) as "- label points status: note cites", a "checks" line
(12A, 80G, audits, FCRA for funders whose money is foreign or mixed and, for CSR funders, CSR-1: eligibility is a check that earns no points
and never moves the score), "not judged" and "to raise the score" lines. With funder_ids every funder named is in full,
with its summary. Without, the top strong and medium fits (up to 10) are in full and every
other scored funder is one line: score, tier and its first gap; call
compare_fit(org_id, [their ids]) once for any you need in full. Last come the funders not
scored: nothing in common recorded, and nothing recorded at all (unknown, never a poor fit).
An unknown criterion is left out of the score, never counted as zero. Every figure is
computed in code from recorded rows: repeat it, never recompute or re-judge it.

Only Sangam staff and the organisation's stewards and admins may run it. For anyone else it
returns "compare_fit refused": report that plainly, and never assemble a match from db_query.
