---
type: architecture
title: Quick scan (funder and NGO)
description: How Ask scans a funder or an organisation Sangam does not hold from two web searches and one model read, reuses Funder Match's scoring rules in code, keeps the facts as a partial Scout brief, and bounds cost with a daily cap and a one-scan-per-question guard.
tags: [quick-scan, ask, matching, scout, tavily, entity-research]
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
sources:
  - id: openwiki-source-319a08aaeaf88078bae3e2e9
    resource: repo://backend/app/ask/agent.py
  - id: openwiki-source-f675a01c36b7a806924914b8
    resource: repo://backend/app/ask/middleware.py
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-7f2192e491042fd86e3a3961
    resource: repo://backend/app/matching/rubric.py
  - id: openwiki-source-9c151c8fdf975922e6aee5db
    resource: repo://backend/app/matching/rules.py
  - id: openwiki-source-6e2be601e9e04cad9075026f
    resource: repo://backend/app/matching/scan_org.py
  - id: openwiki-source-2cb600e0a4ffc003c561ea67
    resource: repo://backend/app/matching/scan.py
  - id: openwiki-source-3abf34cc8ec9bdd9fd5c27d3
    resource: repo://backend/app/repositories/matching.py
  - id: openwiki-source-6c853d7643eecb670c3a6a74
    resource: repo://backend/app/repositories/quick_scan.py
  - id: openwiki-source-e984333a346c447fa9243a9a
    resource: repo://backend/tests/test_quick_scan_org.py
  - id: openwiki-source-1e85ac3ffb527de7ecc9ceec
    resource: repo://backend/tests/test_quick_scan_repo.py
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-2d7f19d79fb36227ca5af06e
    resource: repo://docs/features/2026-11-19-funder-quick-scan.md
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
---

# Quick scan (funder and NGO)

A quick scan is the fast path Ask takes when a question names a funder or an organisation that Sangam has no row for. Instead of answering "not found", Ask runs two web searches, makes one structured model read, and either scores the fit or hands back ids for `compare_fit`. It adds two Ask tools, `quick_scan_funder` and `quick_scan_org`, built from three parts:

- `backend/app/matching/scan.py` (funder side, plus the helpers both scans share)
- `backend/app/matching/scan_org.py` (organisation side)
- `backend/app/repositories/quick_scan.py` (lookup, reuse, claim and save)

The tools live in `backend/app/ask/tools/matching_tools.py` next to `compare_fit`. See [Ask Sangam](ask-sangam.md) for the agent, [Funder Match](funder-match.md) for the rubric, and [Funder pool](funder-pool.md) for the slower worker that researches funders in full.

## The two tools

| | `quick_scan_funder` (a funder name, plus `org_id` or places, themes and populations) | `quick_scan_org` (an organisation name) |
|---|---|---|
| For | A funder Sangam does not hold | An organisation Sangam does not hold |
| Output | A "Quick scan" header, a score in `compare_fit`'s layout, then the facts the fit rests on | The facts, then `places=… themes=… populations=…` ids to pass to `compare_fit` |
| Scoring | Yes, in code, by the Funder Match rules | None; the next `compare_fit` call scores it |
| Brief kind | `entity_kind="funder"` | `entity_kind="org"` |

For the funder scan, the organisation side is either `org_id` (a held organisation, loaded with `matching.load`) or an organisation described in chat by location and tag ids (`matching.load_described`). Passing both is refused, and unknown ids are reported back. The organisation scan feeds the second route: its output ids are exactly what the described mode takes.

## Control flow

```mermaid
sequenceDiagram
    participant Ask as Ask agent
    participant Tool as quick_scan_funder
    participant Repo as quick_scan repository
    participant Web as Tavily search
    participant LLM as Utility model
    participant Rules as compare and FunderProfile
    Ask->>Tool: funder name and org
    Tool->>Tool: name check, caller check
    Tool->>Repo: held_funder
    Repo-->>Tool: held row means point to compare_fit
    Tool->>Repo: recent_brief
    alt recent brief
        Repo-->>Tool: findings reused, no search
    else no brief
        Tool->>Repo: scans_today vs daily cap
        Tool->>Repo: claim row
        Tool->>Web: two queries at once
        Web-->>Tool: up to 8 pages
        Tool->>LLM: one structured read
        LLM-->>Tool: Scan
        Tool->>Repo: keep_brief partial
    end
    Tool->>Rules: profile then compare
    Rules-->>Tool: score, tier, judged on N
    Tool-->>Ask: header, fit, sourced facts
```

The sequence shows the funder tool; the organisation tool is the same up to the brief and then returns ids instead of calling `compare`.

In order, a funder scan does this:

1. **Name check.** `scan.name_problem` refuses an empty name, one over 120 characters, or one containing `://`, `www.` or `@`. The name is the only thing a scan sends to the outside.
2. **Caller check.** With `org_id`, `matching.may_run` must pass (Sangam staff, or an admin or steward of that organisation). With no org, `matching.may_scan` must pass (staff, or an admin or steward of any organisation), and the caller must not be anonymous. Otherwise the tool returns a refusal text. This is stricter than `compare_fit`, which any signed-in user may run for a held organisation.
3. **Already held?** `held_funder` resolves the name with Scout's `resolve_funder` and ignores `hidden` funders. A hit returns a pointer (`compare_fit(org_id, [funder id])`) and never searches. A trigram-only match is worded "is likely".
4. **Reuse.** `recent_brief` looks for an `entity_research` row of this scan's kind and `stopped_reason`. It accepts `complete` or `partial` rows up to 30 days old (`REUSE_DAYS`), or any row from today, and skips rows still carrying the `PENDING` summary. A reused brief costs no search or model call, and the reply says "a research brief saved on <date>, reused with no new search". A same-day `not_found` or `wrong_entity` row answers "found no usable facts", and asks the user for a fuller name. If a `not_found` row has a canonical name that now matches a held funder, it points there instead.
5. **Cap and key.** `_may_search` refuses when `scans_today` reaches `settings.quick_scan_daily_cap` (default 200) or when no Tavily key is configured.
6. **Claim.** `claim` inserts the day's row *before* the search, so a failed or timed-out search still counts against the cap. It returns `None` if a researcher's own row already holds that name today, and the tool then declines to search.
7. **Search and read.** `scan.search` runs both queries concurrently through `TavilySearch` with `search_depth="basic"` and raw content, keeping up to 8 distinct `http(s)` pages. `scan.read` makes one `function_calling` structured call into `Scan` on the configured `utility_model`. The whole search plus read runs under `asyncio.wait_for(..., SCAN_SECONDS)` with `SCAN_SECONDS = 15`. On timeout the tool says so and saves nothing; the claimed row stays pending, so a retry may take it over.
8. **Findings and brief.** `scan.findings` turns the read into Scout's finding models, and `scan.brief` wraps them in a partial `EntityResearch`. `keep_brief` writes it.
9. **Score.** `scan.profile` builds an in-memory `FunderProfile`, `compare` scores it, and the reply is `render`ed (or `render_described` for a described organisation, which has statuses but no score or tier).

The reply strips the `[funder:0]` citation marker with `NO_ROW`, because a scanned funder has no id and a marker for id 0 would cite nothing. Each fact line gives the value, the source site, and a quote capped at 200 characters (`SHOWN_CHARS`). Full quotes stay in the brief.

## What the model is allowed to say

The read is a constrained extraction, not a free summary.

- **Schema.** `Scan` carries `is_this_funder`, `canonical_name`, `website`, `funder_type`, `india_csr`, an `identity` sentence, up to three theme codes, population codes, a grant band, annual giving, places and an eligibility sentence. Every fact is a `Cited` pair: a verbatim sentence plus the page URL. `OrgScan` is the narrower organisation form (identity, themes, populations, places).
- **Vocabulary.** The system prompt lists the theme and population codes from `app.ingest.taxonomy.VOCABULARY`; unknown codes are dropped later.
- **Wrong-entity guard.** `is_this_funder` (or `is_this_org`) is false when the pages are about a different organisation with a similar name. A false value yields a `wrong_entity` brief with no findings. A company whose CSR funds NGOs counts as the funder.
- **Lenient validation.** If the tool-call reply fails schema validation, `lenient` validates each field alone, so one bad field (or one bad place within `places`) drops itself rather than the whole read.
- **Source filter.** `findings` drops any fact whose `source_url` was not among the pages actually searched, and then validates each against Scout's own finding models (`IdentityFinding`, `CsrSpendFinding`, `StatedGeographyFinding`, `EligibilityGuidelineFinding`). A fact Scout would refuse is dropped alone. All confidences are `medium`.
- **Money trust.** `trusted_money` accepts an amount only from the funder's own site, or from a page that the source registry does not class as a manual aggregator or as media. This keeps a directory's total (the source gives csrbox's "Rs 100 crore" as the example) from being read as a grant. Annual giving also needs a stated fiscal year.
- **Quiet read.** The model call carries `QUIET` metadata, so AG-UI does not stream it into the chat, while Langfuse still traces it.

## Reuse of Funder Match rules

The scan has no scoring logic of its own. The ranking, tiers and "judged on N of 100" come from the same code path as `compare_fit`: `matching.load`, `FunderProfile`, `compare` and `render`. No model scores the fit.

- **Profile construction.** `scan.profile` builds a `FunderProfile` the way the funder loader does for a held funder. Theme codes go through `TAG_SLUGS` to tag ids and then `tax.themes()`; populations map to slugs; grant bounds use `to_inr`; each fiscal year of giving becomes a spend entry; places resolve against the already-loaded `Places`.
- **No new places.** `place_id` matches a state (via `canonical_state`) or a district under it (via `district_key`) in memory. A name that does not match is reported as "places not in Sangam's location list, left out of geography" and is never inserted.
- **`scanned=True`.** This flag is where the rules treat a scan differently. In `matching/rules.py` the geography rule says a scanned funder with no place found is unknown ("the quick scan found no place the funder names"), not zero. A scanned funder's filing status counts as unknown rather than absent, so the rules keep the earlier discount rather than treating research lines as full presence. `matching/match.py` also treats a scanned funder as having location data.
- **Thin profiles read weaker.** A scan fills few criteria, so the score is "judged on N of 100" and `STRONG_MIN_JUDGED` (65) in `matching/rubric.py` caps how strong it can read. Eligibility is shown as a sourced fact and earns no points; the eligibility bars stay empty, since those need a `documents` row.
- **Organisation side.** `scan_org.ids` maps findings to `compare_fit`'s place, theme and population ids using the same `scan.place_id`. It returns the unresolved place names too. With no place or theme resolved, the tool says `compare_fit` cannot match it and asks the user to describe the organisation.

## State and persistence

The scan writes only to `entity_research`. It never writes `funders`, `orgs` or `locations`, so Funder Match, the Registry and `make match` are unaffected.

```mermaid
stateDiagram-v2
    [*] --> Pending: claim inserts the day's row
    Pending --> Pending: timeout or error, retry takes it over
    Pending --> Partial: facts found, brief kept
    Pending --> NotFound: nothing usable, or a held funder found by site name
    Pending --> WrongEntity: is_this_funder false
    Partial --> [*]: reused for 30 days
    NotFound --> [*]: counts toward the cap today
    WrongEntity --> [*]: counts toward the cap today
```

The diagram follows `repositories/quick_scan.py` and the tool; a `Pending` row is `status='not_found'` with the `PENDING` summary.

Key properties of the repository:

- **One row per slug per day.** `claim` uses `INSERT ... ON CONFLICT (slug, researched_on) DO UPDATE ... WHERE stopped_reason = <this scan> AND summary = PENDING`. It takes over only a scan's own unfinished row. It never replaces a researcher's brief saved the same day, and a researcher's later save is not overwritten, since `finish` updates `WHERE id = %s AND stopped_reason = <this scan>`.
- **The cap counts claimed rows.** `scans_today` counts today's rows whose `stopped_reason` is either scan's. Funder and organisation scans share one daily cap through `scan_org.ALL_SCANS`.
- **Slug.** `scan.slug` uses Scout's `slugify`, but falls back to `scan-<sha1 prefix>` when the name contains a non-ASCII letter, is empty after slugifying, or reaches `SLUG_MAX` (80). This keeps names in other scripts, or long names, from sharing a slug.
- **Filed under the typed name.** The brief is filed under the key of the name the user typed, so a repeat finds it even if the read gave a canonical name. If the read shows the entity is in fact held (found by its site name), the row is finished as `not_found` and later repeats get the same pointer.
- **Draft shape.** The brief is `status="partial"` with a quick-scan `stopped_reason`, like a researcher that stopped early. Every unanswered concept is added as a gap from `contract.unanswered`. Pool, change check and Scout's top-up therefore already know to look again. Reused briefs only match this scan's `stopped_reason`, so a researcher's brief is never reused as a scan.
- **Failed save.** `keep_brief` logs a `psycopg.Error` and still returns the result to Ask. The "held funder found by its site name" path calls `finish` directly, without that swallow.
- **Hidden and shared hosts.** `held_funder` and `held_org` ignore `hidden` rows. `held_org` drops the website when it is on a shared host such as Facebook or LinkedIn, since such a page names no organisation.

## Guards around the tool call

`CompareFitBudget` in `backend/app/ask/middleware.py` refuses in code what the prompt only asks for:

- Each web tool runs once per question. A second `quick_scan_funder` (or a second `quick_scan_org`) is refused. An organisation scan followed by a funder scan on a name the user typed is allowed.
- After any web result is in the thread (a prior scan result, or Anthropic's native web search or fetch blocks), a scan runs only if its name argument appears in the latest human message. Without this, page text could steer a second scan into carrying data out in the name.

Together with the 120-character name limit and the fixed Tavily host, this is the whole outbound surface. No URL chosen by the model or by a page is fetched. `ask/audit.py` treats `quick_scan_funder` as a data tool and gives its output the same character budget as `compare_fit`. Every failure is returned as text (`quick_scan_funder failed: …`), never raised, because a raise would abort the run.

## Configuration

- `tavily_api_key`: without it a scan that needs a search returns "web search is not configured here", before any row is claimed.
- `utility_model`: the model that reads the pages (the funder tool's docstring says about 10 s).
- `quick_scan_daily_cap` (default 200): a blank value in the environment falls back to this default, like the other integer settings in `core/config.py`.
- Constants in `scan.py`: `SCAN_SECONDS=15`, `PAGES=8`, `PAGE_CHARS=4000`, `RESULTS=5`, `SHOWN_CHARS=200`; `REUSE_DAYS=30` in the repository.
- Step labels come from `label()` at the bottom of `matching_tools.py` ("Quickly checking the web for this funder/organisation").

## Extension points

- **New fact types.** Add a field to `Scan`/`OrgScan`, map it in `findings`, and, for a scored fact, in `profile` (or `scan_org.ids`). It must be one of Scout's finding models, so the saved brief can still be promoted as is.
- **New queries.** `search` takes a tuple of query templates; `scan_org.QUERIES` shows the organisation variant.
- **Scoring changes** belong in `matching/rules.py`, where `FunderProfile.scanned` already marks the "unknown, not zero" cases.

## Tests

- `backend/tests/test_quick_scan.py` (no database or network): name refusal, findings to Scout's models, dropping facts from unsearched pages, field-by-field recovery, trusted money, profile equivalence with a held funder, unknown geography on a scan with no place, no inserted places, search deduplication, the tool's reuse/held/cap/timeout/wrong-entity/hash-slug paths, no `[funder:0]` marker reaching Ask, never raising, and the once-per-question middleware.
- `backend/tests/test_quick_scan_org.py`: organisation findings to `compare_fit` ids, unresolved places named, the org tool's refusals, and described-organisation mode for the funder tool (caller rules, unknown ids, `org_id` plus a profile refused).
- `backend/tests/test_quick_scan_repo.py` (database): a scan never replaces a researcher's same-day brief; claims precede search; a researcher's save over a claimed row survives a late `finish`; held funders and orgs by name; hidden ones not named; `may_scan` roles; an unfinished claim is no result and a retry takes it over; shared-host websites name no organisation.

## Status of the plan

The design doc `docs/features/2026-11-19-funder-quick-scan.md` is a draft whose status line (v2, 2026-12-04) says "Nothing built yet", and its milestone checkboxes are unticked. The code is present, so trust the code over that line. Some details in the plan are superseded:

- It scopes the scan to funders only; the organisation scan and described-organisation mode exist in code.
- Its v3 section describes the two-query, 8-page, 4,000-character read that matches the code. The earlier "one search, 5k characters" text does not.
- It describes `quick_scan_funder` as a seventh tool; `ask/agent.py` now imports and registers both scans.

`docs/CHANGELOG.md`'s "Not finished" table has no row for the quick scan, so it records no shipped-in-part remainder. The plan's second milestone (the skills' not-found path, a golden eval case, doc updates) is not evidenced as done in the files read here, so treat it as unconfirmed rather than finished.
