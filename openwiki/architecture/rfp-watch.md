---
type: system architecture
title: RFP Watch (open calls)
description: How Sangam finds, reads and stores funders' open calls for proposals, matches them to organisations by shared theme domain, serves them through /rfps routes, shows them in the RFP Watch screen and starts the pull from Scout or the make targets.
tags: [rfp-watch, open-calls, ingest, rfps, rfp-matches, scout, calls-pull, rls]
sources:
  - id: openwiki-source-bb520e58d272c5fe6ee64d79
    resource: repo://backend/app/api/routes/rfps.py
  - id: openwiki-source-9b6d69bde61ab0ad4b7ae1c1
    resource: repo://backend/app/ingest/calls/extract.py
  - id: openwiki-source-303c46dcbda1a08a825cf68e
    resource: repo://backend/app/ingest/calls/find.py
  - id: openwiki-source-96fdc2475005b906363d6610
    resource: repo://backend/app/ingest/calls/pinned.json
  - id: openwiki-source-3989af0aeb9aec49100af3ef
    resource: repo://backend/app/ingest/calls/prompts/extract.md
  - id: openwiki-source-77165639c031e6ecb0d9a84d
    resource: repo://backend/app/ingest/calls/prompts/pick.md
  - id: openwiki-source-d6ae1b935f35d5f42105acc8
    resource: repo://backend/app/ingest/calls/pull.py
  - id: openwiki-source-005aaff315c996a45f8735d6
    resource: repo://backend/app/ingest/calls/run.py
  - id: openwiki-source-907b6c478a494f6da09029da
    resource: repo://backend/app/ingest/catalog/rows.py
  - id: openwiki-source-38cffcd1cd7e602e91b3f353
    resource: repo://backend/app/ingest/catalog/writer_funder.py
  - id: openwiki-source-d288bc2e951972169ef9f259
    resource: repo://backend/app/ingest/data/sources/rfps.json
  - id: openwiki-source-602238f4e5bb2de7ed53155c
    resource: repo://backend/app/ingest/reading/access.py
  - id: openwiki-source-2df755596e53353deddeb8d3
    resource: repo://backend/app/ingest/tools/pipeline_tools.py
  - id: openwiki-source-92830c579a4b35108978ae40
    resource: repo://backend/app/repositories/funder_matches.py
  - id: openwiki-source-ba18d0cbe843f3b2c07ce30c
    resource: repo://backend/app/repositories/paging.py
  - id: openwiki-source-7883f648138e78c1e5c84c85
    resource: repo://backend/app/repositories/rfps.py
  - id: openwiki-source-8b5590d38dd10784b7da1f6d
    resource: repo://backend/app/schemas/rfps.py
  - id: openwiki-source-e863856c857e426d63a2b3d8
    resource: repo://backend/tests/evals/test_import_calls.py
  - id: openwiki-source-0b6953f97e2ec38da8aae61d
    resource: repo://backend/tests/test_cov_ingest_tools_pipeline.py
  - id: openwiki-source-73a27a577369ed3d4a74c9b3
    resource: repo://backend/tests/test_cov_pipeline_calls.py
  - id: openwiki-source-804c17c1cdc7ceed1bf73c82
    resource: repo://backend/tests/test_cov_repositories.py
  - id: openwiki-source-7bddfb21b7b68785fcb8051a
    resource: repo://backend/tests/test_cov_routes_members_rfps.py
  - id: openwiki-source-ca30f17cb9dd7937a8d05058
    resource: repo://backend/tests/test_paging.py
  - id: openwiki-source-03cd5f1c2ac1a4db6357df24
    resource: repo://backend/tests/test_rfps.py
  - id: openwiki-source-ae9507c4a442eab54c70e7da
    resource: repo://db/init/02_schema.sql
  - id: openwiki-source-5f6d7c0d06ed3da25ab03957
    resource: repo://db/migrations/0010_signals.sql
  - id: openwiki-source-a63cf999b1937db913f804d5
    resource: repo://db/migrations/0025_table_grants.sql
  - id: openwiki-source-a51b4e8aa8968bfd9e155474
    resource: repo://db/migrations/0027_rls.sql
  - id: openwiki-source-d2d39b77b74bd31e2a50555d
    resource: repo://db/migrations/0049_rfp_match_saved.sql
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-7a4e3a48f46b667a9f4beaec
    resource: repo://docs/features/2026-10-19-rfp-watch-scout.md
  - id: openwiki-source-17ed8077ede3eb3144d5df85
    resource: repo://frontend/features/ask/views/__tests__/RfpWatchView.test.tsx
  - id: openwiki-source-d9832bbe5d3063927e7f4e88
    resource: repo://frontend/features/ask/views/rfp-watch/api.ts
  - id: openwiki-source-d32a39579c6a596157860696
    resource: repo://frontend/features/ask/views/rfp-watch/CallCard.tsx
  - id: openwiki-source-d9a884d0a22ed50f19bac516
    resource: repo://frontend/features/ask/views/RfpWatchView.tsx
  - id: openwiki-source-d6037beaa11ae38e613a17e5
    resource: repo://frontend/features/ingest/components/ImportApproval.tsx
  - id: openwiki-source-43adf5265fe8e731c1f8b3a1
    resource: repo://frontend/features/ingest/lib/access.ts
  - id: openwiki-source-9e86dbac2cec46334e85282e
    resource: repo://frontend/features/ingest/ScoutChat.tsx
  - id: openwiki-source-5aab7733935be9ebdc565c78
    resource: repo://frontend/lib/api/auth-headers.ts
  - id: openwiki-source-2d49b42b08914606aa9caf47
    resource: repo://frontend/lib/api/rest.ts
  - id: openwiki-source-f92593a15af29a6fd1dcc83a
    resource: repo://frontend/lib/supabase/middleware.ts
  - id: openwiki-source-56c8c240c17d0ab0ca7b7ae6
    resource: repo://frontend/lib/toolLabels.json
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# RFP Watch (open calls)

RFP Watch tells an NGO about **open calls for proposals** from funders Sangam already knows, while there is still time to apply. It has four parts:

- a fixed, non-agent **pull** (`backend/app/ingest/calls/`) that finds a funder's calls page, reads it, extracts the calls and writes the open ones to `rfps`;
- a rule-based **match** that fans each open call out to organisations sharing a theme domain (`rfp_matches`);
- the **`/rfps` routes**, whose `GET /rfps/feed` is the screen's only read;
- the **RFP Watch screen** in Ask, plus a staff-only **Scout** task that starts the pull.

The design record is `docs/features/2026-10-15-rfp-watch.md` (M1–M3) and `docs/features/2026-10-19-rfp-watch-scout.md` (M4). The changelog's "RFP Watch" section lists M1 (#228) through M4 (#246) as shipped.

**Not finished** (changelog "Not finished" table, row for `2026-10-15-rfp-watch.md`): the **staging exit gates** and the **design-system sync of the Ask page** are still listed as left. RFP Watch's styles are `.rfp-*` classes. A separate changelog line (#311, 2026-10-22) says the design-system UI kit now recreates RFP Watch and Scout's open-calls pull, but the table has not been updated, so treat that row as the authority on what is open. Treat the staging behaviour described in the plan as unverified.

## End-to-end flow

```mermaid
flowchart TD
    A["make calls-pull or Scout funder_calls"] --> B["pull.run: pinned sources first, then every other funder"]
    B --> C["page: pinned URL, else last page this pull read, else find + pick"]
    C --> D["read_page: check_url, guarded fetch, text"]
    D --> E["extract_calls: structured model output"]
    E --> F{"deadline?"}
    F -->|"none"| G["reported as undated, not written"]
    F -->|"past"| H["reported as past deadline, not written"]
    F -->|"today or later"| I["write_rfp + places + themes"]
    I --> J["close_expired"]
    J --> K["flag_matches: org x open call by shared domain"]
    K --> L["GET /rfps/feed"]
    L --> M["RFP Watch screen"]
```

One pull from page discovery to the screen. Any step that cannot proceed for a funder becomes a "NEEDS A LOOK" report line instead of aborting the run.

## The pull (`backend/app/ingest/calls/`)

`run.py` is the CLI behind the make targets; `pull.py` holds the logic. There is **no agent**: the same steps run for every funder, and the model is used only for two narrow structured calls.

| Step | Where | What it does |
|---|---|---|
| Choose the page | `pull.pull_one` | Uses, in order: the pinned URL for that funder, the page this pull last read a call from, or discovery. |
| Find | `find.candidates` | Candidates are pages Import already cited (`documents` / `document_links`, no PDFs, up to 20), the funder's website, and one Tavily search restricted to the funder's own domain. Only candidates on the funder's own host are kept, so an aggregator's copy of a call is never used. |
| Pick | `extract.pick_page` + `prompts/pick.md` | The model returns one candidate URL or null (annual reports, CSR policies, news and single-project pages are not calls pages); a URL it was not given is discarded. |
| Read | `pull.read_page` | `check_url` (from `ingest/reading/access.py`: robots.txt and the source registry) first, then a fetch through `guarded_client` with the importer's user agent. PDFs are refused; HTML goes through `trafilatura`; under 200 characters of text counts as unreadable ("may need a browser to render"). A pinned feed is parsed as RSS items into plain lines. |
| Extract | `extract.extract_calls` + `prompts/extract.md` | One structured-output call per page (first 30,000 characters). It lists calls with title, deadline, optional `url`, rupee band, states, domains, themes (codes from the fixed taxonomy; unknown codes are dropped) and eligibility lines. The prompt excludes procurement tenders, jobs, programme descriptions and always-open forms, asks for at most three themes, reads rupee bands only (no currency conversion), and says to use only what the page states (a month-only or missing date stays null, a passed date is still listed so the pull can report it). Titles under four characters are dropped. The version tag is `PROMPT_VERSION = "calls-v1"`. |
| Write | `pull._write` → `writer_funder.write_rfp` | Deduplicates on `(funder_id, title, deadline)` and keeps provenance (`source_url`, `source_name`, `fetched_at`, `content_hash`, `extractor_version`). Rows are written as `open`, and on a match the call's link, status, rupee band, eligibility and provenance columns (`RFP_UPDATABLE`) are refreshed through the shared `upsert`; the pull passes no document. `_tag_ids` collects the call's theme tags **and** its `domain` tags (so a call with no theme still reaches orgs in its field), ordered domain tags first, then by id. `write_rfp` attaches the first place (`rfp_locations`, role `funds`) and the first tag in that order (`rfp_tags`, primary, inferred, tagged by `EXTRACTOR_TAGGER`); `_write` adds further places to `rfp_locations` and further tags to `rfp_tags` as secondary, inferred tags. In practice the primary tag is therefore a domain tag whenever the call has one. |

`write_rfp` also honours the import gate (`GATE` in `catalog/writer.py`): under a planning gate, or when the upsert is asked, skipped, kept or held, it returns without an `rfp_id` and attaches no place or tag. The calls pull never sets a gate, so its writes always go through and `_write` always has an id to attach places and tags to.

Date handling follows the Indian calendar (`Asia/Kolkata`). A call with **no deadline** is only reported as "no date", and one whose deadline has **passed** is only reported as "past deadline"; neither is written. Only calls due today or later become `rfps` rows.

### Run shape

`pull.run` selects funders whose `registry_status` is not `hidden` (optionally filtered by slug), reports pinned slugs that Sangam does not have, and runs funders under an `asyncio.Semaphore(PARALLEL)` with `PARALLEL = 4`, pinned funders first. The CLI opens a pool of `PARALLEL + 1` connections. Each funder's writes share one transaction; one funder's exception becomes its own report line. After all funders it runs `close_expired` (open calls with a past deadline become `closed`) and `flag_matches`, then prints a summary: funders read, calls written, expired calls closed, funders needing a look, new matches, and how many member orgs have no theme.

`close_expired` compares against the database's `current_date`, while the pull and matching use the Indian date; near midnight the two can disagree by a day.

### Reuse on a re-run

A funder's starting page for a re-run is `source_url` of its newest `rfps` row **with `extractor_version = 'calls-v1'`** (`pull._funders`). A call that Scout's research wrote names a report, not a calls page, so it is never reused. In short, **a re-run reuses only pages the pull itself read.** The same `calls-` prefix defines the feed's `last_pulled` (`repositories/rfps.feed`).

### Pinned sources and "Needs a look"

`pinned.json` lists funders whose calls page is always read first, each with a hand-checked URL, an optional `feed` flag and a `note` of what a person found. Discovery never replaces a pinned URL, and on failure the note is appended to the report so a known dead end is not rediscovered. As of the recorded checks, each of the pinned sources hits a dead end of one of these kinds: a page that sends no text without a browser, a refusal to automated requests, a robots.txt that disallows all paths, no dated call, or no apply page. They are expected to land under "NEEDS A LOOK" rather than produce rows, and an empty feed is an expected result, not a bug. Many calls are annual, so a pull out of season finds few open ones.

A funder lands under **NEEDS A LOOK** (`Outcome.look`) when:

- it has no website and no page Import cited ("nowhere to look");
- none of the candidate pages looks like a calls page (with the Tavily failure, or a missing `TAVILY_API_KEY`, appended when that is why the search found nothing);
- the page could not be read: blocked by robots or the registry, HTTP error, fetch failure, PDF, or too little text;
- it is pinned but not in Sangam (the pull never creates a funder; add it with Import first);
- any unexpected exception occurred.

A slug that matches no funder and no pinned entry gets its own "nothing read" line.

**UNDP is permission-only.** The UNDP procurement-notices feed is pinned with `feed: true`, but `backend/app/ingest/data/sources/rfps.json` registers it as `crawl_only_with_permission` (robots.txt disallows every path, and its items are mostly procurement). `check_url` therefore refuses it with that reason and it appears under "NEEDS A LOOK". The RSS-reading code exists so that, if permission is granted, the extractor can keep only grant calls. `rfps.json` also registers other call-related sources (for example `funder_apply_pages`, which defers to each site's robots.txt) with their access rules; see [Sangam Import / Scout](sangam-import-scout.md) for how the registry gates reading.

## Storage

Calls live in the existing tables from the base schema, with no new table for RFP Watch:

- `rfps` (status `open` / `closed` / `removed`, deadline, rupee band, `eligibility`, provenance columns), with `rfp_locations` and `rfp_tags` for places and themes;
- `rfp_matches(rfp_id, org_id)` with `status`, `matched_by`, `match_notes` and `week_of` (added in `0010_signals.sql`).

**Migration `0049_rfp_match_saved.sql`** is the only RFP Watch schema change. It replaces the `rfp_matches_status_check` constraint so `status` may be `flagged`, `saved`, `reviewed` or `dismissed`. The original schema allowed only `flagged`, `reviewed` and `dismissed`. "Saved" is the new value; **"Not for us" stays `dismissed`**. See [Data and migrations](data-and-migrations.md) and [Writing a migration](../workflows/writing-a-migration.md) for conventions.

Access is row-level security from `0027_rls.sql`: `rfp_matches` rows are readable by the org's people and staff, and updatable only by members and admins of the org (`my_writable_org_ids`) and staff, so stewards and other roles read only. `0025` grants callers `UPDATE` only on this table. That is why matches are written up front by the pull: save and dismiss are updates to existing rows, never inserts.

## Matching (`repositories/rfps.flag_matches`)

`make calls-match` runs it alone, reading nothing and costing no model call; every pull also runs it last.

- A call's tags and an org's tags (its own `org_tags` plus its programmes' `program_tags`) are rolled up through `tags.parent_id` with a recursive CTE until they reach a tag of kind `domain`.
- One `INSERT … SELECT` creates a row for every **organisation that has members** and every call that is `open` with a deadline of today or later (IST) and shares a domain. It writes `matched_by = 'rules:domain'` and `week_of` as the Monday of the current week.
- It is `ON CONFLICT DO NOTHING`, so a re-run never touches an existing row's `status`: a saved or dismissed call stays that way.
- There is no score and no model. Orgs with members but no domain tag cannot match anything; the count is reported as `orgs_without_theme`.

## API (`api/routes/rfps.py`)

| Route | Notes |
|---|---|
| `GET /rfps` | Paged list with `status`, `deadline_before` and `tag` filters (`tag` matches a tag slug or, case-insensitively, its label), ordered by deadline (nulls last), then id. Any signed-in user. |
| `GET /rfps/feed?org=<slug>` | The screen's read; declared before `/{rfp_id}` so `feed` is not parsed as an id. Requires a user and runs as the caller, so RLS hides another org's matches and the feed comes back empty. `org` is optional: without it the route uses the caller's first organisation by name (`FIRST_ORG`, shared with Funder Match). An unknown slug gives 404, and so does no organisation at all ("You are not a member of an organisation"). |
| `GET /rfps/{id}`, `GET /rfps/{id}/matches` | Detail, and the orgs flagged for a call (404 when the call does not exist). |
| `PATCH /rfps/{id}/matches/{org_id}` | Body `status` in `flagged`, `saved`, `reviewed`, `dismissed` (anything else is 422) and optional `match_notes`. Stores the caller's user id as `matched_by`. 404 when no visible row matches the pair, which includes rows RLS does not let the caller update. |

`Feed` carries `org_id`, `org_slug`, `org_name`, `can_act` (may this caller save or dismiss: the org's members and admins, and staff), the org's `domains`, `last_pulled` (newest `fetched_at` among `calls-` rows) and `items`. An item is included when it is **saved, whatever became of the call**, or when it is not dismissed and the call is open with a deadline of today or later. Items are ordered by deadline, and each carries its places and the themes shared with the org, rendered like "Livelihoods · Skilling for jobs" (a bare domain only when no theme under it is tagged).

### Paging

`list_rfps` goes through `repositories/paging.fetch_page`, which every paged list shares. The SQL must select `COUNT(*) OVER () AS total` and end in an `ORDER BY` whose last key is the row's `id`, so tied rows cannot move between pages; `fetch_page` raises `ValueError` before querying otherwise (no trailing `LIMIT`, `;` or comment). It appends `LIMIT`/`OFFSET`, reads the total from the first row, and when a page past the end comes back empty it runs a plain `count(*)` so `total` is still the list's size. `GET /rfps/feed` is not paged: it returns every item for one org in one response. `match_score` exists on `rfp_matches` and in `RfpMatchOut`, but `flag_matches` never sets it (matching is rule-based), so `GET /rfps/{id}/matches` orders by score with nulls last and in practice returns unscored rows.

### Tests

- `backend/tests/test_rfps.py` covers the PATCH route (happy path, unknown pair 404, invalid status 422) with the repository stubbed, plus `list_rfps` using the `recording_pool` fixture from `conftest.py`: the filters, `limit` and `offset` reach the SQL parameters and `(rows, total)` come back from `fetch_page`.
- `backend/tests/test_cov_routes_members_rfps.py` covers the other routes with the repository stubbed: `GET /rfps` passing filters and a null `deadline_before`, `GET /rfps/feed` (with `org`, without it, and an unknown org giving 404), and detail and matches (404 for an unknown call).
- `backend/tests/test_paging.py` covers `fetch_page` (LIMIT/OFFSET, totals past the end, refusal of SQL that does not end in `ORDER BY … id`) and checks that `rfps.list_rfps` and every other paged list sort on a unique id.
- `backend/tests/test_cov_pipeline_calls.py` covers the pull with fakes: extraction validators and title/length limits, `pick_page` refusing an ungiven URL, `find.candidates` (own-domain filter, missing key, search failure), `read_page` failures and feed parsing, `pull_one` outcomes (nowhere to look, pinned note, past/undated/open split, a failure as a report line), `_write` extra places and tags, `run` ordering and the CLI's confirmation exit.
- `backend/tests/test_cov_repositories.py` has a database test for `flag_matches` (a second run adds nothing), `feed`, `update_match` (a dismissed call leaves the feed) and `_themes`.
- `frontend/features/ask/views/__tests__/RfpWatchView.test.tsx` covers the screen (buckets, filters, save and dismiss, read-only, empty states, org switching).
- `backend/tests/test_cov_ingest_tools_pipeline.py` covers `_calls_pull` inside `run_import_now` with `pull.run` stubbed: named funders resolved to slugs with unknown names and other source keys reported, no known funder reading nothing, and an empty list meaning everyone.
- The route tests stub the repository, so the `feed` SQL is exercised only by the database test in `test_cov_repositories.py`; no test drives `GET /rfps/feed` through HTTP against a real database, so the RLS filtering described above is not tested end to end. `backend/tests/evals/test_import_calls.py`, despite its name, is not about this pipeline: it checks the Import eval harness's tool-call budgets on a scripted run.

## The screen (`RfpWatchView`)

`frontend/features/ask/views/RfpWatchView.tsx` is mounted by `AskWorkspace` (see [Frontend](frontend.md) and [Ask Sangam](ask-sangam.md)). It follows these rules:

- **Data:** `getFeed` calls `/api/rfps/feed?org=` once per selected organisation (`useOrgChoices` supplies the picker, and the `/ask` page passes in its `/api/me` so the screen can ask for the feed straight away); bucketing, search and the theme filter run client-side.
- **Buckets:** *For you* (open calls), *Closing soon* (within `SOON_DAYS = 30`) and *Saved*. In `CallCard`, a deadline of 14 days or fewer is flagged urgent.
- **Card:** funder, title, days left, rupee band, places, shared themes and a "Read the call" link, shown only for `http(s)` URLs (`safeHref`) because the URLs were extracted by a model. Actions are Save/unsave (`saved` ↔ `flagged`), **Not for us** (`dismissed`, labelled "Remove" on a saved closed call) and **Ask about this call**, which starts a new chat. When `can_act` is false the card shows a read-only line.
- **Empty states:** an org with no domains is told it has no theme, so nothing can match; an org with no open calls is pointed to Funder Match, since most CSR money moves without an open call.
- A dismissed call, or an unsaved one that has closed, is dropped from the local list the way the server would drop it; failures show an inline error.

`rfp-watch/api.ts` holds the two calls: `getFeed(org)` and `setStatus(rfpId, orgId, "flagged" | "saved" | "dismissed")`, both through `call()` in `lib/api/rest.ts`. `call()` sends `authHeaders()` (a `dev:` bearer under `DEV_LOGIN`, otherwise the Supabase session token), parses the JSON body, and throws an `ApiError` carrying the status and the response's `detail`, which is what the inline error shows. The screen never sends `reviewed`, although the API accepts it.

When the Supabase keys are absent (a local run), `lib/supabase/middleware.ts` passes requests through without gating anything, so `/ask` still renders; nobody can sign in, so the feed has no session token to send unless `DEV_LOGIN` supplies one.

## Running it

| Command or surface | Behaviour |
|---|---|
| `make calls-pull FUNDER=<slug>` | Pulls one funder (`--funder`, repeatable on the CLI). |
| `make calls-pull CONFIRM=1` | Pulls every funder. With neither `FUNDER` nor `CONFIRM` it prints a warning (about one search and two model calls per funder) and exits with status 2. |
| `make calls-match` | `flag_matches` only. |
| Scout (`/import`, staff only) | The "Check open calls" task card, and `run_import_now(sources="funder_calls")`, which has its own approval card naming the funders and the cost. |

The pull needs `TAVILY_API_KEY` for discovery (a missing key is reported, not fatal) and uses the configured `utility_model`. Tracing is flushed on exit.

### From Scout

`run_import_now` in `ingest/tools/pipeline_tools.py` gains a third mode beside the adapter import and the news pull; no new tool, subagent or interrupt was added. `funder_calls` is handled by `_calls_pull`:

- `staff_only` runs first, so stewards and members get a refusal string.
- Funder names are resolved case-insensitively by name or slug; unknown names become report lines, and if none resolve the tool returns a "nothing was read" message. An empty list means every funder.
- Other source keys named in the same call are reported as not run, since a calls pull runs alone.
- The report lines from `pull.run` are returned for the supervisor to relay; the supervisor never sees page text. The approval card is the confirmation, so there is no `CONFIRM` equivalent.
- Like the other agent tools, it never raises: any exception comes back as a `run_import_now failed: …` string.

On the frontend, `ScoutChat` has the card, `access.ts` limits it to staff, `ImportApproval` renders the "Check open calls?" card with a cost line, and the step has no calls-specific label: `run_import_now` is labelled `label(run_import_now, 'Importing', '{funders} · {years}')` in `pipeline_tools.py`, and `make tool-labels` copies the labels into `frontend/lib/toolLabels.json` (read by `lib/stepLabels.ts`), so a pull shows as "Importing · <funders>" (the empty `years` part is dropped). The agent's side is in `ingest/instructions.md` ("the adapter path"). For the broader Scout turn see [Sangam Import / Scout](sangam-import-scout.md) and [Import turn](../workflows/import-turn.md).

## Invariants and cautions

- The pull never creates a funder or organisation; it only reads funders already in Sangam.
- Reads always pass `check_url` first, so robots.txt and the access-rule registry apply; a permission-only source is refused rather than worked around.
- Only calls with a known, current deadline become rows, so rolling and undated programmes never appear.
- Matching is deliberately broad (a shared domain, not a theme score), so an Education org sees every open Education call.
- Save and dismiss rely on rows already existing and on RLS; if matching has not run for an org, there is nothing to update.
- Research calls written by Scout's research path are not part of this flow: they lack the `calls-` extractor version, so they do not set `last_pulled` or seed a re-run's page.
- The write path moved with the ingest refactor: `write_rfp` now lives in `ingest/catalog/writer_funder.py` (`EXTRACTOR_TAGGER` stays in `catalog/writer.py`), and the access check in `ingest/reading/access.py`. Look there, not at the old `ingest/writer.py` or `ingest/access.py`.
