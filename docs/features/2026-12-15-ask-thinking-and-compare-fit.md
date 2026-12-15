# Ask keeps answering: a chat that never gets stuck, and a funder shortlist that always loads

**Status:** Draft v4, 2026-12-15, for review. M1–M3 were approved in v3; v4 adds a saved-run fallback and load timing to
M3, and two new milestones: M4 keeps saved runs fresh, M5 sums spend in the database. Issues #609 (Ask fails with "thinking blocks cannot be modified") and #637
(compare_fit times out, and Ask can't fall back to the saved Funder Match run). Replaces Draft v1 of 2026-12-14, which
covered #637 only, plus an answer-audit fix and #616 (both moved to §9).

## 1. Goal

**A person asking Ask about funders gets an answer: the chat never locks up, and "which funders can <org> apply to?"
always returns a shortlist.**

Success means:

- No Ask request fails with a thinking-block 400. A chat that hit it before the fix answers again once the fix is deployed.
- `compare_fit` over the full catalog finishes with each query under 2.5 s (half the 5 s limit), on production data.
- The faster queries return the same funders, scores, tiers and card lines as today, checked for every org.
- An org with a current saved Funder Match run gets that run in chat within seconds. It is the same shortlist the
  Funder Match page shows.
- If a live match fails, a person whose org has a saved run still gets that run, with its date, never an error alone.
- Every org's saved run is at most a day old, so the chat and the Funder Match page agree.
- A full live match reads totals, not lines: the rows it fetches grow with funders and places, not with projects.

## 2. Evidence

| What happened | Where | Count |
|---|---|---|
| 9th turn of a chat: `400 … messages.47.content.1: thinking or redacted_thinking blocks in the latest assistant message cannot be modified`; the fallback retry failed the same way | Langfuse `741d0502…`, 9 Dec | 1 chat, stuck from then on |
| "which funders can <cohort org> apply to" → `compare_fit failed: canceling statement due to statement timeout` | `ea236dbd`, `a3f0a5c1` | 2 of 13 calls, 7–14 Dec |
| A full shortlist for another org took 54 s and only just finished | `7baae537` | 1 |
| After a timeout, Ask answered "stored scores: none, 0 rows" from the empty `fit_scores` table | #637 | a false zero |
| A follow-up "pull from earlier compare_fit?" found nothing: Ask can't read saved runs | `bc8169d8`, `590addb4` | 3 follow-ups |
| `make bench-match ENV=staging` on M1: old and new rows identical for owner, staff and no-role, and 127 of 127 orgs' match rows identical. A full load took 16–25 s **from a laptop**, which includes pulling ~310k rows (93k tag, 219k spend) from Mumbai; one funder took 0.54 s | 15 Dec | in-database time not yet measured |

Vinod's `EXPLAIN ANALYZE` on production (in #637): the spend-lines query takes 4.7 s and the tag query 3.9 s, against a
5 s `statement_timeout`. His rewrites bring them to 1.5 s and 1.2 s.

## 3. What we know about #609, and what we don't yet

**The API rule (Anthropic docs, Opus 5.5 / Sonnet 5.5):**

- The thinking blocks in the **latest assistant message** must come back exactly as the model sent them. That check
  applies to every account, and it is the one this error names.
- Separately, each thinking block is bound to everything sent before it: system prompt, tools and earlier messages
  ("preserved thinking"). That check is **enforced only for accounts created on or after 31 Aug 2026**. On older
  accounts it is recorded but not acted on.

**Confirmed:** Ask's harness rewrites history between requests in five places:

| # | Where | What it changes |
|---|---|---|
| a | `NativeWeb._answered_without_web_blocks` (`ask/middleware.py:245`) | drops web blocks and `citations` from every assistant message **before the last question**, which includes the previous turn's answer |
| b | `ClearAnsweredTurnsEdit`, `SteppedClearToolUsesEdit` (`agentkit/middleware.py`) | replaces old tool results with a placeholder |
| c | `NativeWeb._request` | changes each web tool's `max_uses` on every call (the `tools` array) |
| d | `cheap_summarizer` | at 170k tokens, summarises older turns and keeps the last 20k word for word |
| e | `langchain_anthropic._merge_messages` | merges consecutive AI messages, for example a `pause_turn` and its resume, into one wire message |

Ask works in most chats, so our account is not enforced on the second check. Rewrites b, c and d therefore pass today.

**Assumed, not yet confirmed:** the most likely cause is (a).

- On the first call of a new turn, the "latest assistant message" is the previous turn's answer.
- If that answer used web search, its content can look like `[thinking, server_tool_use, web_search_tool_result,
  thinking, text]`.
- Dropping the web blocks moves the second thinking block to `content.1`, which is exactly the index in the error.

Two other candidates are still open:

- **(e) message merging:** two thinking-bearing responses are merged into one wire message.
- **The AG-UI regenerate path** (`ag_ui_langgraph` `prepare_regenerate_stream`): this chat asked the same question twice.

M2's first step decides between them from the failing request itself.

**A risk this plan does not fix:** if Sangam ever moves to an Anthropic organisation created after 31 Aug 2026, edits
b, c and d break Ask on every multi-turn chat. §8.3 asks whether to measure that now.

## 4. Blast radius

Built by hand from `catalog.py`, the Architecture section of `CLAUDE.md`, and a grep for every caller of
`repositories/matching.py` and of `NativeWeb`.

| Surface | Hop | Why affected | Status |
|---|---|---|---|
| `repositories/matching.py::_funders` | 0 | the two slow queries | in scope (M1) |
| `compare_fit` (`ask/tools/matching_tools.py`) | 1 | calls `load()`; M3 adds the saved-run read | in scope (M1, M3) |
| Funder Match page and `make match` (`matching/service.py::run_and_save`) | 1 | same `load()`, as the owner | in scope (M1): faster, same results |
| Import theme backfill (`ingest/funder_data/themes.py`) | 1 | embeds `counted_line()` | in scope (M1): helper stays byte-identical |
| `quick_scan_funder` / `quick_scan_org` | 1 | call `match()`, never `_funders` | unaffected |
| Ask prompt rules 4, 12, 16 and the `funder-matching` skill | 1 | "stored score" points at the empty `fit_scores`; no saved-run step | in scope (M1, M3) |
| `NativeWeb` (`ask/middleware.py`) | 0 | rewrites earlier assistant messages | in scope (M2) |
| Model fallback (`agentkit/middleware.py::fallback`) | 1 | retries with the same broken history | in scope (M2): the backstop retries differently |
| Sangam Import, Pitch, news verifier | 1 | share `agentkit/middleware.py` but not `NativeWeb` | unaffected by M2's main fix; the backstop is checked on them in M2 |
| `funder_matches` / `funder_match_details` | 1 | M3 reads the latest run | in scope (M3); not added to the SQL catalog |
| Research-quality gate reuse key | 2 | hashes `ask/`, `matching/`, `agentkit/` | affected: each merge re-runs the gate's base once (~$1–2) |
| PR #616 (Apeksha) | 1 | adds a caller path to `load()` | conflicts with M1; rebases on it |
| Frontend | 2 | output shapes unchanged; M3 adds one opening line of chat text | unaffected |
| `make match` (`matching/run.py`) | 1 | M4 runs it on a schedule and loads funders once per batch, not once per org | in scope (M4) |
| AWS host (`deploy/aws/`, `docs/DEPLOY_AWS.md`) | 2 | M4 adds the nightly job; there is no scheduler in the app today (the only cron is Vercel's `/health` ping) | in scope (M4) |
| `FunderProfile` (`matching/rules.py`) | 1 | M5 fills `spend_places`, `spend_lines` and `spend` from totals | in scope (M5): field types unchanged, so `rules.py` does not change |
| `quick_scan_funder` (`matching/scan.py:263`) | 1 | builds a `FunderProfile` by hand, `spend` with id 0 | unaffected by M5: same field shape |
| Langfuse traces | 2 | M3 adds load time and row counts to the `compare_fit` span | in scope (M3) |

## 5. High-level design

```
person ── Ask (MODEL) ──┬─ db_query …
                        ├─ compare_fit ──┬─ [M3 new] latest saved run, as the caller ──────── reply "from the run of <date>"
                        │                │      none, or "update it" asked ┐                 ▲
                        │                └─ load() ◄───────────────────────┘                 │
                        │                     ├─ [M1 faster _funders]                        │
                        │                     ├─ [M5 new] totals per funder × place / tag / year, not lines
                        │                     ├─ [M3 new] load time + rows → Langfuse        │
                        │                     └─ fails or times out ─ [M3 new] saved run ────┘ "a fresh match failed"
                        └─ web_search / web_fetch (inside the model call)

 [M4 new] nightly on the AWS host:  make match ── load funders once ── every org ── funder_matches (a new run each)

 before each model call:  NativeWeb ── [M2 changed] never edits the latest assistant message
                          context edits · summarizer        (rewrites a–e, §3)
 on a thinking-block 400: [M2 new] retry once with earlier turns' thinking stripped, never the same request
```

- Postgres only. No migration, no new route, no new table. The model sees only prompt text changes (M1, M3).
- **Trade-off (M1):** rewrite the SQL rather than precompute a profile per funder. A precomputed profile would be
  written as the owner, so a caller (#616) would read hidden funders unless it carried its own policy.
- **Trade-off (M2):** fix the edit that caused the error, and add a backstop that strips thinking and retries. The
  backstop alone would hide the bug. The fix alone leaves chats stuck when the next library upgrade adds another edit.
- **Trade-off (M3):** `compare_fit` reads the saved run in fixed SQL rather than opening `funder_matches` to
  `db_query`. Rule 12 ("compare_fit judges, call it once") stays true, and no catalog decision is needed.
- **Trade-off (M4):** refresh every org nightly rather than after each import. One schedule covers imports, foreign
  loads and pool promotions alike, and a run costs database time only, no model call. The cost is up to a day of lag.
- **Trade-off (M5):** sum in SQL at query time rather than store a precomputed table. Totals are read under the same
  RLS as the lines, so a caller never sees a hidden funder's money, and there is nothing to keep in step on import.

## 6. The stack

One PR per milestone, each based on the one before:

| PR | Branch | Base | Content |
|---|---|---|---|
| 0 | `docs/ask-609-637-plan` | `master` | this plan |
| 1 | `fix/compare-fit-sql-637` | PR 0 | M1 |
| 2 | `fix/ask-thinking-609` | PR 1 | M2 |
| 3 | `feat/compare-fit-saved-run-637` | PR 2 | M3 |
| 4 | `feat/match-nightly-refresh` | PR 3 | M4 |
| 5 | `perf/match-spend-totals` | PR 4 | M5 |

M1 comes first because it is prototyped and certain. If the #609 investigation stalls, M1 can still merge. M2 and M1
touch different files, so either can be rebased out if needed. M3 needs M1, because a stale saved run falls back to a
live run that must finish in time. M4 comes after M3 because fresh saved runs matter only once Ask reads them. M5 goes
last: after M3 and M4 most questions never run the heavy load, and M3's timings show how much M5 is still needed.

## 7. Milestones

### M1 · The full shortlist loads in time (#637 part 1), and "stored score" stops pointing at an empty table

- **Problem:** on 13 Dec, `compare_fit` timed out twice for one cohort org. Another org took 54 s. After the timeout,
  Ask read the empty `fit_scores` table and said "stored scores: none".
- **Why (measured):**
  - `ONE_SOURCE` compares each spend line with every other line of the same funder and year, and throws away about 5.1M rows.
  - `counted_line` runs one lookup for each of about 67k lines.
  - This week's foreign loads pushed `funder_activity` past the limit.
- **Goal:** each query is under 2.5 s, with identical results.
- **Change:**
  - `ONE_SOURCE` becomes a per-(funder, year) best-rank CTE joined back to the lines. `fiscal_year` is NOT NULL
    (`0031`), so there is no NULL-year case to keep.
  - The tag and sub-theme-breadth queries become set-based. The set of MCA-filed funder-years is built once,
    `(funder_id, tag_id)` is de-duplicated before joining `tags`, and stated tags are excluded with a two-key anti join.
  - `counted_line()` stays byte-identical for `themes.py`. The set-based form is a separate helper used only by `_funders`.
  - The old queries move into `scripts/bench_match_load.py` (`make bench-match`) as the oracle, which the
    integration test also reads, so R6 (no dead code) holds.
  - Ask's rules 4 and 16 and the `funder-shortlist-brief` skill stop naming `fit_scores`. `[score:N]` stays in rule 2's
    marker list while the table is in the catalog, or its rows would be uncitable (`test_prompt`). The table, its
    catalog entry, its route and the `top-fit-score` canary stay; removing them is the separate clean-up (§9).
  - `sql_timeout_ms` stays at 5 s, because it also guards the SQL Ask writes itself.
- **Example:** today, an org with 4,474 candidate funders times out at 5 s. After M1 the same call returns in about
  3 s, with the same 20 funders in the same order.
- **Accuracy check, in two layers:**
  1. **Per query:** `EXCEPT ALL` both ways, old against new, as the owner and as each caller role.
  2. **End to end:** old `load()` against new `load()` for every funder, field by field, with lists compared as
     multisets. Then `match()` for every org with a saved run (59), diffing tier, each criterion's points and the card
     lines. It passes at zero differences.
- **Integration fixtures (local Postgres):**
  - an IATI loan and an MCA filing in the same year
  - a hidden funder
  - an `is_public = false` line
  - a stated tag that a line contradicts
  - `duplicate_of` set
  - a recipient outside India
- **Performance check:** `scripts/bench_match_load.py` times the real `load()`, including fetching the rows, since
  `statement_timeout` counts sending about 219k rows. It runs read-only on production, 5 runs, p50 and p95 per query,
  for:
  - the owner
  - a staff caller
  - a caller with no role (#616's path)
  - one owner pair
- **Exit:**
  - both accuracy layers show zero differences (met 15 Dec: 127 of 127 orgs on production)
  - each new query's in-database time (`EXPLAIN ANALYZE`, no rows sent) is under 2.5 s on production. The laptop bench
    cannot show this, because its times include the download from Mumbai
  - unit and integration tests pass
  - after deploy, `make match` saves 59 of 59 orgs (55 today); the PR names the four that were missing

### M2 · A chat never gets stuck on a thinking-block 400 (#609)

- **Problem:** on 9 Dec, the 9th question in a chat ("Which NGOs are funded by three or more different funders?")
  failed with `messages.47.content.1: thinking … blocks in the latest assistant message cannot be modified`. The retry
  sent the same history and failed too. Every later question in that chat fails the same way.
- **Why:** something rewrites the previous answer before it is sent back. §3 lists the candidates; (a) is the likely one.
- **Goal:**
  - Ask never changes the latest assistant message.
  - If a thinking-block 400 still happens, the call is retried once in a form the API accepts. It is never sent again unchanged.
- **Change, step 1 (find the cause; no code):**
  - Pull the failing request from Langfuse `741d0502…`, or the thread's checkpoint (read-only; you run it with `!`).
  - Note what `messages[47]` was: which turn produced it, its blocks in order, and whether that turn used web or paused.
  - Note whether the thread holds two consecutive AI messages (e), and whether turn 8 came from a regenerate.
  - Pass the stored history through Ask's middleware and `_format_messages` offline, then diff `messages[47]` against
    the stored message. This is free.
- **Change, step 2 (the fix, by finding):**
  - **If (a):** `_answered_without_web_blocks` leaves the latest assistant message as it is. For earlier answered
    turns, it drops their thinking blocks along with the web blocks. The API allows thinking from finished turns to
    be left out, and it is not read anyway.
  - **If (e):** never send two adjacent AI messages that both carry thinking. Either keep a resumed `pause_turn` as one
    message, or strip the earlier one's thinking.
  - **If regenerate:** stop the AG-UI regenerate path rewriting the previous answer, or strip its thinking.
- **Change, step 3 (backstop):**
  - A small middleware next to `fallback` catches a 400 whose message names thinking blocks.
  - It retries once with thinking stripped from every assistant message before the current question.
  - If the bad message is part of the current turn's own tool loop, stripping isn't possible. In that case the turn
    ends with a plain "Something went wrong with this answer; please ask again" message, and the history is kept.
  - It logs a warning with the trace id.
  - It replaces today's same-request retry for this error only.
- **Example:** a chat where turn 8 searched the web for EdelGive's grantees. Today turn 9 fails, and so does every
  turn after it. After M2, turn 9 answers. A chat that broke on 9 Dec answers its next question with no data repair,
  because the fix is applied to each request, not to stored history.
- **Exit:**
  - Unit test: a stored answer with the real block shape (`thinking, server_tool_use, web_search_tool_result,
    thinking, text` with citations), followed by a new question. After Ask's middleware and `_format_messages`, the
    latest assistant message equals the stored one, block for block. The test fails on master.
  - Unit test: the backstop retries once with stripped thinking, and never sends the same request twice.
  - Replay of the 9 Dec thread's history offline through the new middleware: `messages[47]` is unchanged.
  - One live check, asked first (about 30¢). On a local Ask with web on, turn 1 searches the web and turn 2 asks a
    database question. Run it with `prefix_mismatch_behavior: "drop_block"` set, logging `input_transformations`, so
    we also see which of b–d would break on an enforced account (§8.3).
  - Unit tests pass for Import and Pitch too, since they share `agentkit/middleware.py`.

### M3 · A known org gets its saved run (#637 part 2, option A)

- **Problem:** the org in M1 had a complete saved run from that morning. Ask could only run live; it timed out and then
  said "I can't see any matches".
- **Why:** the prompt and the `funder-matching` skill allow only a live `compare_fit`, and `funder_matches` is in
  `KNOWN_EXCLUDED`.
- **Goal (decided 2026-12-15):** for an org with any saved run, `compare_fit` returns the latest one, whatever its age.
  The reply opens "From the saved run of <date>" and renders exactly as a live run. It runs live only when the org has
  no saved run, or when the person asks for an updated match (a `fresh=True` argument the prompt sets only on that ask).
  A saved run under an older rubric version counts as no saved run, because its points mean something else.
- **The rule:** the saved run is read as the caller, under the `funder_matches_read` policy. A saved run is computed as
  the owner and can include hidden funders, and RLS already limits it to the org's members and staff.
- **Example:**
  - Priya, a steward of the org, gets the saved run of 13 Dec in 1 s.
  - Ravi, with no role, is refused the saved run by RLS. He gets a live match read as himself, which needs #616.
- **Change:**
  - a fixed query in `repositories/matching.py` for the org's latest run at the current `RUBRIC_VERSION`
  - `compare_fit` uses it unless `fresh=True`, `funder_ids` are given, or the org is described
  - one line each in the `funder-matching` skill and rule 12
  - **[v4] Fallback.** When a live run raises (a timeout or any SQL error) and the org has a saved run the caller may
    read, `compare_fit` returns that run, opening "A fresh match failed; this is the saved run of <date>". With no saved
    run it returns today's error string. This also covers `funder_ids` given: the saved run is filtered to those funders.
  - **[v4] Timing.** `compare_fit` records the load's seconds, the rows of each query, and saved-vs-live on its Langfuse
    span, found with `current_observation()` as the SQL retriever spans do (`integrations/tracing.py`). No new table.
- **Example (fallback):** on a busy morning Priya asks "which funders fit KABIL?" with "update it". The live load times
  out. Today she reads "compare_fit failed: canceling statement". After M3 she reads "A fresh match failed; this is the
  saved run of 14 Dec", then the shortlist.
- **Exit:**
  - unit tests for the saved-run, `fresh=True`, no-run, older-rubric and no-role cases
  - **[v4]** unit tests: a live run that raises falls back to the saved run; with no saved run, the error string; with
    `funder_ids`, only those funders
  - **[v4]** one local trace shows the load seconds and row counts on the `compare_fit` span
  - one local Ask turn per role (steward, staff, no role)
  - an L1 run of the research-quality gate on the matching cases (about $2, asked first)

### M4 · Every org's saved run is at most a day old

- **Problem:** a saved run is as old as the last time someone clicked Run or ran `make match`. After M3, Ask quotes it.
  KABIL's run could be from November while 40,000 pool funders are promoted since.
- **Why:** nothing runs `make match` on a schedule. There is no scheduler in the app; on AWS the backend is one
  long-lived container.
- **Goal:** every org gets a new saved run each night. No model is called, so the cost is database time only.
- **Change:**
  - `matching/run.py` (`make match`) loads the taxonomy, funders and places **once** per batch and judges every org
    against them, instead of calling `load()` per org. `run_and_save` gains an optional pre-loaded funder list.
    Today a batch of 127 orgs loads all funders 127 times.
  - A nightly job on the AWS host: a crontab line in `deploy/aws/` that runs the backend container's `make match`
    command at 02:00 IST, logging to the host. `docs/DEPLOY_AWS.md` documents it.
  - A run that fails for one org logs it and goes on, as `make match` already does.
- **Example:** at 02:00 the job saves 127 runs in about N minutes (measured in this milestone). At 10:00 Priya's
  "which funders fit KABIL?" gets "From the saved run of 16 Dec": last night's, including funders promoted yesterday.
- **Exit:**
  - unit test: a batch loads funders once and saves one run per org, the same rows as per-org `run_and_save`
  - `make match` locally saves every org; its time is written in the PR
  - after deploy, the next morning every org's `funder_matches` latest `run_at` is from that night (a read-only count)

### M5 · A full live match reads totals, not 219,000 lines

- **Problem:** "which funders fit KABIL?" fetches every counted spend line, about 219,000 on production, plus 93,000
  tag rows, and adds them up in Python. The count grows with every project filed, and about 40,000 funders are pending
  promotion.
- **Why:** the rules need only sums: spend per place (geography), spend per theme tag (theme), and the years with spend
  plus three line ids to cite (capacity). `rules.py` already only adds amounts up.
- **Goal:** the same `FunderProfile`, filled from totals. Same scores, tiers and card lines for every org.
- **Change** (all in `repositories/matching.py`; `rules.py` does not change):
  - `SPEND_PLACES`: the M1 `SPEND` set grouped by `(funder_id, location_id, state_location_id)`, `sum(amount)`. Each
    row becomes one `spend_places` entry.
  - `SPEND_THEMES`: the same set grouped by `(funder_id, theme_tag_id, csr_sector_id)`, `sum(amount)`. Python keeps
    today's check of which ids are themes or clauses, on far fewer rows.
  - `SPEND_YEARS`: per `(funder_id, fiscal_year)`, the three lowest line ids. Capacity cites the first three ids in its
    window in id order, and each of those is among its own year's three lowest, so the cites are unchanged.
  - Amounts stay Postgres `numeric` summed exactly, so each share is the same `Decimal` as today.
- **Example:** Axis Bank Foundation's ~300 lines become about 15 place rows and 10 theme rows. KABIL's geography still
  reads "6% of its recorded spend in Assam", from one row instead of 40.
- **Exit:**
  - `make bench-match` compares the M1 form with the M5 form: 0 differences for every org, owner and each role. It
    runs locally and then read-only on production
  - the PR states the row counts before and after, and the in-database time
  - unit tests: a funder with two lines in one place gives one place row with their sum; a line with no theme and no
    clause counts toward places only; capacity cites are the same three ids

## 8. Open questions

1. **When is a saved run fresh enough?** Decided: always use the latest saved run, show its date, and run live only
   when there is none or the person asks for an updated match.
2. **Should a stale run be saved from chat?** The recommendation is no: chat stays read-only, as the saved-runs design
   decided.
3. **Should we also measure the history edits that only an enforced account would reject (b, c, d in §3)?** M2's one
   live check already logs them, at no extra cost. Fixing them is a separate plan.
4. **The caller path may stay slow after M1.** If the no-role bench row is still over 2.5 s, the fallback is a
   narrower read for callers: only funders that share a place or a theme with the org. That changes which funders are
   scored, so it would need its own decision.
5. **[v4] Where does the nightly job run?** Recommended: a crontab line on the AWS host, because the app has no
   scheduler and the host already runs the containers. The other option is a GitHub Actions schedule that runs
   `make match ENV=staging` from a runner, which needs the database secrets in GitHub.
6. **[v4] Is M5 still needed after M3 and M4?** Recommended: build it. `make match` itself runs the full load for every
   org each night, and the line count keeps growing. M3's timings in Langfuse decide how soon.
7. **[v4] Should the compare_fit limit be raised meanwhile?** Its queries are fixed code, not model SQL, so a 15 s limit
   for `load()` alone is low-risk. Recommended only if the post-M1 check still shows timeouts.

## 9. Not in this stack

- **Removing `fit_scores` itself** (table, catalog entry, REST route `api/routes/scores.py`, the `[score:N]` marker in
  rule 2, and the `top-fit-score` canary in `golden.jsonl`): a separate clean-up. M1 only stops rules 4 and 16 and the
  skills from offering it beside a computed match.
- **The answer audit reading web evidence** (Draft v1's M1). The audit marks web-backed answers "unsupported" because it
  reads only ToolMessages. It is a real issue but not #609 or #637, so it should be filed as its own issue.
- **#616**, people with no role running `compare_fit` (Apeksha's PR). It rebases on M1. M1's bench covers its
  no-role read path, so it can merge right after M1 with the bench result in hand.
- **Pruning old saved runs** (#637 part 3). Needs its own decision. `funder_matches_latest` already indexes the read M3
  makes.
- **Precomputing a profile per funder** (a stored table). M5's query-time totals come first; a stored table only if
  they are not enough.
- **Removing `fit_scores`**: in progress as its own PR, `chore/remove-fit-scores` off `master` (tables kept).

## 10. Security review

- **M1** changes only the shape of the SQL. Every query stays inside `_read_only` (`SET TRANSACTION READ ONLY` plus
  `statement_timeout`). The per-role row comparison proves a caller still sees no hidden funder or internal line.
- **M2** changes only which blocks of the history are sent. Thinking is removed, never added or altered. The backstop
  retries at most once, so a bad history can't loop or double the spend. No route or permission changes.
- **M3** reads `funder_matches` as the caller, so RLS decides. Nothing is added to the SQL catalog. No new route.
  `may_run` is unchanged. The fallback reads the saved run under the same rule, so a failed live run never shows a
  caller a run RLS would refuse. Langfuse gets counts and seconds, no rows.
- **M4** runs as the owner, as `make match` does today, with `run_by` NULL. The crontab lives on the host, and no new
  secret or route is added.
- **M5** changes only how rows are summed. Totals come from the same filtered set under the same role, and the per-role
  bench proves a caller's totals include no hidden funder or internal line.
- **Production reads** (the bench, the `EXCEPT ALL` checks, the #609 trace or checkpoint) are read-only. Each needs the
  author's OK, and the author runs it with `!`, since `.env` can't be read here.
- No personal data, credentials or tokens are added. The PRs name trace ids and `org:N` ids, not cohort org names.

## 11. Deploy order and rollback

1. **M1:** deploy, then run `make match` against production to refresh saved runs (as the owner; results are the same
   as before). Rollback is a revert. No migration.
2. **M2:** deploy any time after M1. Rollback is a revert. Stored chats are untouched; the change applies to each request.
3. **M3:** after M1 is live. Rollback is a revert. Saved runs are only read.
4. **M4:** deploy, then install the crontab on the host (`docs/DEPLOY_AWS.md`). Rollback: remove the crontab line.
   If it is never installed, saved runs simply age, with their date shown.
5. **M5:** deploy any time after M1. Rollback is a revert. No migration.

If M1's `make match` is skipped, M3 serves an older run with its date shown. Nothing breaks.

**Public-repo check:** no CSV, funder list, Drive link or production rows in the diffs. Trace ids and counts only.
