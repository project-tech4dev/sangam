# compare_fit that finishes, and an answer audit that can see the web

**Status:** Draft v1, 2026-12-14. Issues #637 (compare_fit timeout, no saved-run fallback) and #614/#616 (people with
no role run compare_fit). Runs beside the Ask research-quality plan (`2026-12-09-ask-research-quality.md`, PR #592),
which stays the live plan for research behaviour. This document does not replace it.

## 1. Goal

**"Which funders can <org> apply to?" always gets a shortlist, for every kind of signed-in person, and the answer audit
stops marking web-backed answers as unsupported.**

Success means:

- `compare_fit` over the full catalog finishes with each query under 2.5 s (half the 5 s limit), for the owner path, a
  staff caller and a caller with no role, on production data.
- The faster queries return the same funders, scores, tiers and card lines as today, checked for every org.
- An org with a current saved Funder Match run gets it in chat in seconds, the same shortlist the Funder Match page shows.
- `answer_audit` reads what the web returned, so its scores can be trusted when we judge the research-quality changes.

## 2. Evidence (Langfuse, 7–14 Dec, production)

| What happened | Trace | Count |
|---|---|---|
| "which funders can <cohort org> apply to" → `compare_fit failed: canceling statement due to statement timeout` | `ea236dbd`, `a3f0a5c1` | 2 of 13 calls |
| A full shortlist for another org took 54 s and only just finished | `7baae537` | 1 |
| A follow-up "pull from earlier compare_fit?" found nothing to pull: Ask can't read saved runs | `bc8169d8`, `590addb4` | 3 follow-ups |
| Audit: "the IKEA Foundation facts come from web pages that appear in no tool result" | `eed2fa18` | 4 of 9 "unsupported" scores are web answers |

Vinod's `EXPLAIN ANALYZE` on production (in #637): the spend-lines query takes 4.7 s and the tag query 3.9 s against a
5 s `statement_timeout`. His rewrites take them to 1.5 s and 1.2 s.

## 3. Blast radius

Built by hand from `catalog.py`, the Architecture section of `CLAUDE.md` and a grep for every caller of
`repositories/matching.py`. There is no domain map.

| Surface | Hop | Why affected | Status | Notes |
|---|---|---|---|---|
| `repositories/matching.py::_funders` | 0 | the two slow queries live here | in scope (M2) | |
| `compare_fit` in Ask (`ask/tools/matching_tools.py`) | 1 | calls `load()` and `load_described()` | in scope (M2, M4) | |
| Funder Match page and `make match` (`matching/service.py::run_and_save`) | 1 | same `load()`, as the owner | in scope (M2) | gets faster, same results |
| `quick_scan_funder` / `quick_scan_org` | 1 | call `match()` and `scan_reference()`, not `_funders` | unaffected | they never load all funders |
| Import's theme backfill (`ingest/funder_data/themes.py`) | 1 | embeds `counted_line()` as a WHERE fragment | in scope (M2): must stay byte-identical | |
| `ingest/funder_data/sectors.py` | 1 | imports `INDIA_GRANTS` only | unaffected | |
| `funder_matches` / `funder_match_details` | 1 | M4 reads the latest run | in scope (M4) | not added to the SQL catalog |
| Ask prompt rules 4 and 16 (`ask/instructions.md`) | 1 | send "stored score" to the empty `fit_scores` | in scope (M2) | |
| `answer_audit` (`ask/audit.py`, `ask/middleware.py`) | 0 | reads ToolMessages only | in scope (M1) | |
| Eval checker (`tests/evals/arms.py::native_web`) | 1 | already reads web evidence | in scope (M1): moves to `app/`, behaviour unchanged | |
| Research-quality gate reuse key | 2 | hashes `ask/`, `matching/`, `agentkit/` | affected | M1 and M2 each change the base once; see §8 |
| PR #616 (Apeksha) | 1 | adds a caller path to `load()` | in scope (M3) | rebased on M2 |
| Funder profile and Registry pages | 2 | read `funder_activity` through other repositories | unaffected | `_funders` is Match-only |
| Frontend | 2 | `compare_fit` output shape and Funder Match page unchanged | unaffected | M4 adds one opening line in chat text |
| #609 (thinking-block 400) | — | different code (history editing) | out of scope | Apeksha, in parallel |

## 4. High-level design (HLD)

```
person ── Ask (Sonnet 5.5) ─┬─ db_query ...
                            ├─ compare_fit ──┬─ [M4 new] latest saved run, read as the caller ── fresh? ── reply
                            │                │                                                 └ stale ┐
                            │                └─ load() / load_described() ── [M2 faster _funders] ◄────┘
                            │                        owner (staff, steward, admin) │ caller under RLS [M3 #616]
                            └─ web_search / web_fetch (inside the model call)
                                     │
  after the answer ── answer_audit (Haiku) ◄── ToolMessages + [M1 new] web evidence ──► Langfuse score
```

- **Postgres only.** No Neo4j, no Storage, no migration. The model is touched only by prompt text (M2, M4).
- **Key trade-off (M2):** rewrite the SQL now rather than precompute a per-funder profile. A rewrite keeps one source
  of truth and the RLS caller path. A precomputed profile is written as the owner, so a caller would read hidden
  funders' data unless it carried its own policy.
- **Key trade-off (M4):** `compare_fit` reads the saved run in fixed SQL, rather than opening `funder_matches` to
  `db_query`. Fixed SQL keeps rule 12 ("compare_fit judges, call it once") true and needs no catalog decision.

## 5. Milestones

Each milestone is one PR. M1 and M2 start now, in parallel. M3 waits for M2, and M4 for M3.

### M1 · The audit reads what the web returned

- **Problem:** on "What does the IKEA Foundation fund in India?" (`eed2fa18`) the audit scored 0: "the facts come from
  web pages that appear in no tool result". Ask did search, but the results arrived as content blocks inside the
  model's own message, not as ToolMessages.
- **Why (confirmed):** `audit.py::collect_turn` (line 162) reads only `ToolMessage` content. The eval checker already
  reads these blocks (`tests/evals/arms.py::native_web`, line 188), so the gate is right and the audit is not.
- **Who reads this score:** the post-deploy `answer_audit` digest in the research-quality plan (§7 there) and trace
  reviews like this one. No eval code reads it. Group B's M3 makes Ask read more pages, so without this fix the digest
  would show a false rise in "unsupported" right after M3 ships.
- **Goal:** the audit sees what Ask saw:
  - fetched page text, cut like other results (`_cut`)
  - the sentences Ask cited (`cited_text`)
  - the URL and title of each search hit (the hit's text is encrypted, so only those two are readable)
- **The rule:** a claim resting only on a search hit's title still scores unsupported.
  **Example:** Ask says "SBI Sashakti closes on 7 July" from a search hit it never opened. The audit still flags it,
  which is research-quality M3's own rule ("not confirmed").
  **Why it matters:** the fix must not turn the audit lenient. It must only stop it being blind.
- **Change:**
  - move `native_web()` to `app/ask/web_evidence.py`, reusing `NATIVE_RESULTS` / `WEB_BLOCKS` from `middleware.py`
  - `collect_turn` adds one evidence block per page
  - `arms.py` imports the function, so the gate and the audit read the same evidence
  - add `"audit": 2` to the score's metadata, so Langfuse trends from before and after are never averaged together
- **Exit:**
  - unit tests with the real block shapes: search, fetch, citations, `max_uses_exceeded`
  - re-run the audit, read-only, on the five production web traces from their checkpoints (Haiku, about 1¢ in all)
  - first note which traces fetched a page and which only searched
  - pass when fetched or cited claims stop being "not in any tool result", and snippet-only claims stay flagged

### M2 · The full shortlist loads in time (#637 part 1), and "stored score" stops pointing at an empty table

- **Problem:** for one cohort org, `compare_fit` timed out twice on 13 Dec. Another took 54 s.
- **Why (measured by Vinod):**
  - `ONE_SOURCE` compares each spend line with every other line of the same funder and year, about 5.1M rows thrown away
  - `counted_line` runs a lookup for each of about 67k lines
  - this week's foreign loads pushed `funder_activity` past the limit
- **Goal:** each query is under 2.5 s, with the same results.
- **Change:**
  - `ONE_SOURCE` becomes a per-(funder, year) best-rank CTE plus a `LEFT JOIN`. NULL years are kept as today. No window function.
  - The tag and sub-theme queries use a set-based form: the MCA-filed funder-years are built once, and stated tags are
    excluded with a two-key anti join.
  - `counted_line()` stays byte-identical for `themes.py`. The set-based form is a separate helper used only by `_funders`.
  - The old predicates move into the integration test as the oracle. `ONE_SOURCE` would otherwise have no caller in
    `app/`, which breaks R6. `test_foreign_funder_data.py:100` is updated on purpose.
  - Rules 4 and 16: drop "a stored score is a fit_scores row". Add a catalog defect line saying `fit_scores` is empty
    and retired.
  - `sql_timeout_ms` stays at 5 s. It also guards the SQL Ask writes itself.
- **Accuracy check, in two layers:**
  1. **Per query:** `EXCEPT ALL` both ways, old against new, as the owner and as each caller role in the matrix below.
  2. **End to end:**
     - Old `load()` against new `load()` for every funder, compared field by field. Lists are compared as multisets,
       since the spend query has no `ORDER BY`.
     - Then `match()` for every org with a saved run (59 today), diffing tier, each criterion's points and the card lines.
     - Pass when there are zero differences.
- **Integration fixtures (local Postgres):**
  - a NULL `fiscal_year`
  - IATI loans and an MCA filing in the same year
  - a hidden funder
  - an `is_public = false` line
  - a stated tag that a line contradicts
  - `duplicate_of` set
  - a recipient outside India
- **Performance check, by permission:** `scripts/bench_match_load.py` times the real `load()`, including fetching the
  rows, because `statement_timeout` counts sending them and the spend query returns about 219k rows. It runs read-only
  against production, 5 runs each, p50 and p95 per query.

  | Path | Who | Old p95 | New p95 |
  |---|---|---|---|
  | Owner | staff, steward, admin; `run_and_save` | | |
  | Caller, staff | `load_described` for staff | | |
  | Caller, no role | `load_described`; #616's path | | |
  | Owner, one pair | "does SBI fit <org>" | | |

  The caller rows matter most. The `funder_activity` policy runs `EXISTS (funders …)` for each row, `funders` has its
  own policy, and inside a correlated `NOT EXISTS` that check runs again for every inner row. A no-role caller is
  expected to be the slowest. The bench sets the caller itself with `set_caller`, so it works before #616 lands.
- **Exit:**
  - both accuracy layers show zero differences
  - every row of the table is under 2.5 s p95
  - unit and integration tests pass
  - after deploy, `make match` saves 59 of 59 orgs (today 55); the four missing ones are named in the PR

### M3 · People with no role can run compare_fit (#616, rebased on M2)

- **Problem:** "How well does <cohort org> fit <funder>?" from an account with no role ends in "I can't run this
  match for you" (`038a0918`).
- **Why:** `compare_fit` reads as the owner, so it refuses anyone outside staff and the org's stewards and admins.
- **Goal:** anyone signed in gets a match, read under their own permissions, in under the timeout.
- **Change:** Apeksha's PR as it stands, rebased on M2. Only the conflict in `repositories/matching.py` is resolved.
- **Exit:**
  - M2's bench, re-run on the rebased branch: the "caller, no role" row is under 2.5 s p95
  - #616's tests pass
  - until then the team holds the merge; the 14 Dec triage listed it as ready

### M4 · A known org gets its saved run (#637 part 2, option A)

- **Problem:** the org in M2 had a complete saved run from that morning, but Ask could only run live, timed out and
  then said "I can't see any matches".
- **Why:** the prompt and skills allow only a live `compare_fit`, and `funder_matches` is in `KNOWN_EXCLUDED`.
- **Goal:** for an org with a current saved run, `compare_fit` returns it within seconds. The reply opens with "From
  the saved run of <date>" and renders exactly as a live run. Otherwise it runs live and says why.
- **The rule:** the saved run is read as the caller, under `funder_matches_read`.
  **Example:** Priya, a steward of the org, gets the saved run. Ravi, with no role, is refused it by RLS and gets a
  live match read as themselves (M3).
  **Why it matters:** a saved run is computed as the owner and can include hidden funders. RLS already limits it to
  members and staff.
- **Change:**
  - a fixed query in `repositories/matching.py` for the latest run of the org at the current `RUBRIC_VERSION`
  - `compare_fit` uses it when it is fresh (rule decided in §8), with no `funder_ids` and not described
  - one line each in the `funder-matching` skill and rule 12
- **Exit:**
  - unit tests: fresh, stale, older rubric and no-role cases
  - one local Ask turn per role: steward, staff and no role
  - an L1 of the research-quality gate on the matching cases (about $2, asked first)

## 6. Security review

- **M1** adds no route and no permission. Web page text now reaches the audit model, which is Haiku, with no tools,
  and whose verdict only becomes a Langfuse score. Page text could carry instructions. The worst it can do is skew one
  score; it can't reach a tool or the person.
- **M2** changes SQL shape only. Every query stays inside `_read_only` (`SET TRANSACTION READ ONLY` plus
  `statement_timeout`). The per-role `EXCEPT ALL` proves a caller still sees no hidden funder or internal line.
- **M3:** see #616. A no-role match is read under RLS, never as the owner.
- **M4** reads `funder_matches` as the caller, so RLS decides. Nothing is added to the SQL catalog. No new route.
  `may_run` is unchanged.
- **Production reads:** the bench, the `EXCEPT ALL` checks and the audit re-run are read-only. Each needs the author's
  OK, and the author runs it with `!`, since `.env` is not readable here.
- No personal data, credentials or tokens are added.

## 7. Deploy order and rollback

1. **M1:** deploy any time, but **before research-quality Group B (M3/M4) deploys.** Rollback is a revert. The
   `"audit": 2` metadata separates the scores.
2. **M2:** deploy, then run `make match` against production to refresh saved runs (as owner, the same results as
   before). Rollback is a revert. No migration.
3. **M3:** after M2 is live, and after the bench re-run on the rebased branch.
4. **M4:** after M3. Rollback is a revert. Saved runs are only read.

**Public-repo check:** this document and the PRs name trace ids, `org:N` ids and counts, not cohort org names.

## 8. Open questions and risks

1. **When is a saved run fresh enough? (needed before M4)** The production pool and foreign loads write funders every
   day, so "no funder written since the run" may almost never hold. A read-only count of `funder_activity` rows changed
   in the last 24 h decides it. Options:
   - **a. Same rubric, org unchanged, run at most 7 days old.** Example: a run from Monday is used on Friday, and says
     "from the saved run of 8 Dec".
   - **b. Same rubric, org unchanged, any age, with the age shown.** Example: a run from a month ago is used, and says
     "31 days old; run a new match on the Funder Match page".
   - **c. Only runs from today.** Example: a run from yesterday is ignored and a live run starts.
2. **Should a stale run trigger a save from chat?** The saved-runs design keeps saving on the Funder Match page. The
   recommendation is to leave chat read-only.
3. **The research-quality stack's saved answers.** M1 changes `ask/` and M2 changes `matching/`, both in the gate's reuse
   key. Each merge means the next gate run re-runs its base (about $1–2). Merging M1 and M2 close together, then
   rebasing the stack once, keeps that to one re-run.
4. **The caller path may stay slow after M2.** If the no-role row is still over 2.5 s, the fallback is a narrower read
   for callers: only funders sharing a place or theme with the org. That changes which funders score, so it needs its
   own decision.
5. **Later, if the catalog keeps growing:** precompute the per-funder profile when a funder is written (#637). Not now:
   it is written as the owner, so the caller path would need its own policy.
6. **Pruning old saved runs** (#637 part 3) stays out of scope. `funder_matches_latest` already indexes the latest-run read.
