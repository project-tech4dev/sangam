# Funder Match

Facts (criteria, points, tiers, saved runs): `openwiki/architecture/funder-match.md`. Rules and decisions: `docs/ARCHITECTURE.md` §5.
A rule change goes in `rules.py`; a point value or tier in `rubric.py`. Then run `make wiki-update`.

**Funder matching is judged in code, not by a model.** `compare_fit(org_id, funder_ids=None)` loads
an `OrgProfile` and `FunderProfile`s with fixed SQL (`repositories/matching.py`), and
`app/matching/rules.py` — pure, no I/O — judges the six criteria of the **match-v5** rubric
(`app/matching/rubric.py`): theme 35, geography 30, population 5, relationship 10, funding size 15,
capacity 5, out of 100. Eligibility is a check that earns no points and is never a verdict (`Match.checks`).
Theme compares the `/resources/taxonomy` tree, not Darpan's `sector` tags: a tag brings its ancestors
and a sub-theme its Schedule VII clauses, the finest grain both sides share scores, and the funder's focus
scales it. Geography reads where the funder spent: a shared district or state scores by its share of the funder's
placed spend, a stated priority at full points, and other stated places only without spend, at a discount. A funder with no MCA or IATI filing is scored on presence instead: any place it names or spent in scores v3's points, discounted only for breadth, and the better of that and the spend rule wins. A theme-fit unfiled funder with no place keeps 0 on geography and carries `look: place_unknown`, which Funder Match lists under Place unknown. Strong needs 75 and at least 65 judged points (`STRONG_MIN_JUDGED`). A criterion's status (met / partial / fail / unknown) is computed from
its points, an unknown one is left out of the score rather than counted as zero (one exception: a funder with
no recorded place scores 0 on geography, so a funder known only by theme cannot rank on theme alone), and a funder
sharing no place or theme gets a NULL score. `app/matching/match.py` builds the card lines, summary and
"what would raise the score" from templates. Changing a rule is `rules.py`; changing a point value
or a tier is `rubric.py`. The shape follows the Funder Match spec (`features-plans/funder-match/` on `docs/funder-match-spec`),
and a saved run stores `match()` as it is. Design:
`docs/features/2026-10-10-funder-matching-match-v1.md`, and the theme change in
`docs/features/2026-10-11-funder-match-v2-themes.md`, v3 in `docs/features/2026-11-30-funder-match-v3.md`, v4 in `features-plans/funder-match/2026-12-11-match-v4-spend-places.md`, and v5 in `features-plans/funder-match/2026-12-12-match-v5-non-filed-funders.md`. Two model-judged versions came before it —
a `funder-assessor` subagent per pair, then `org-readiness` once plus assessors — and were removed
for running ~35 open-ended queries per subagent.

**A saved run is written by the people responsible for the org.** `POST /api/funder-matches/runs?org=`
and `make match` both call `app/matching/service.py::run_and_save`: it reads as the owner, so every
runner judges the same inputs, and writes the run in one transaction as the writer: only strong, medium and
Place unknown rows, each carrying the run's totals in `card.run`, since Ask judges any other funder by name. It then
deletes all but the org's latest two runs per rubric, as the owner, since no role may delete one. The route
writes as the caller, and `0042_funder_matches`' RLS lets only staff and the org's stewards and admins
insert (`app.my_match_org_ids()`), with `run_by` their own id; members read. No role may update or delete
a run. In chat, `compare_fit` runs for anyone signed in: staff and those stewards and admins read as the owner,
anyone else as the caller under RLS, so a hidden funder or an internal line never reaches them. Design:
`docs/features/2026-10-10-funder-match-saved-runs.md`.

**An organisation Sangam lacks can be described instead.** `compare_fit(places=, themes=, populations=)`, with ids
Ask looked up in `locations` and `tags`, judges a described `OrgProfile` (`described=True`): relationship is unknown,
the credential checks are not asked, and the reply opens with `read as:` and gives statuses only, no score or tier,
since what was typed is not a record. Anyone signed in may run it; funders are read under RLS (`load_described`).
