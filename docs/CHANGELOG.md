# Changelog

Everything that has landed on `master`, from the first scaffold (2026-09-22) to Import M4 (2026-10-13),
by subsystem and in date order within each. One line per change; a PR that touched two areas appears under both. A date is the day it merged, which is
often later than its plan doc's filename. `#N` is the PR; a short sha means a commit before PRs.

How the system looks *today* is `openwiki/` (facts) and `docs/ARCHITECTURE.md` (rules); this file is how it got there. Add a line here
in the PR that ships a change, under its subsystem.

---

## Foundation and scaffold

- 2026-09-22 · dce571d · Initial scaffold: Next.js + CopilotKit, FastAPI + LangGraph, Postgres + FalkorDB, a seeded registry, cited chat.
- 2026-09-22 · b0f89e9 · Pydantic schemas and a repository layer for the v2 model (`Page[T]`, `COUNT(*) OVER()` paging).
- 2026-09-22 · e66cb92 · Per-resource routers replace `rest.py`; targeted writes on contacts, RFP matches and score adjustments.
- 2026-09-22 · bb2a58c · Backend pytest suite on the stub-app pattern; `uv.lock`.
- 2026-09-25 · #32 · Per-environment config (`ENV=local|staging`), external Postgres, and the migration runner.
- 2026-09-26 · #50 · CLAUDE.md added; SSE route duration capped for Vercel.
- 2026-09-26 · #52 · Restructure: backend into `core/ db/ api/routes/ integrations/`, frontend into `app/` (routes only) + `features/`.
- 2026-10-01 · #63, #69 · The frontend container reinstalls npm deps when the manifests change, not on a flag.
- 2026-10-01 · #68 · Supabase auth variables read from the root `.env`.
- 2026-10-02 · #78 · `make help` is the default goal; `make seed` runs `migrate` first; README rewritten.
- 2026-10-21 · (unmerged) · Codecov's patch gate rises from 70% to 75% on both sides (the frontend's stays informational); the plan to reach 75% overall is `docs/features/2026-10-21-coverage-75.md`.
- 2026-10-21 · (unmerged) · Backend tests for Import's write path, tools and pipelines, Pitch, tracing, storage, egress and the migration runner take backend coverage from 60% to 94%; the backend's project target is now 75%.
- 2026-12-11 · (unmerged) · #620: Sangam is licensed AGPL-3.0-only, replacing MIT: `LICENSE`, the README, `pyproject.toml` and both `package.json`s.

## Data model and migrations

- 2026-09-22 · 4df88d1 · v2 normalised schema (`db/init/02_schema.sql`): locations, tags, identifiers, contacts, programs, grants.
- 2026-09-22 · 6081d57 · Seed restructured for v2: vocabularies first, then identifiers, contacts, tags, grants, programs.
- 2026-09-29 · #57 · The v3 data model as ten additive migrations `0001`–`0010`: provenance, taxonomy, geography (LGD), identity, documents, credentials, funder activity, org facts, proposals, signals.
- 2026-10-04 · #61 · `app/db/replicate.py` copies one database into another; loaded Supabase (2,104 rows, 50 tables).
- 2026-10-08 · #103 · `0031`: nine funder tables become five; spend, footprints and partners fold into `funder_activity`; eligibility and templates become `documents` rows.
- 2026-10-08 · #109 · `0033`: CSO tables gain `source_type` + `evidence`; `org_identifiers` gets a status; `credential_events` and `program_locations` dropped.
- 2026-10-08 · #110 · `0034`: grants become `funder_activity` partner lines; `grants`/`grant_locations` dropped; citations go `[grant:N]` → `[activity:N]`.
- 2026-10-11 · #160 · Places: districts matched against the LGD list instead of created; a clear nearest district is taken, anything less is held.
- 2026-10-12 · #181, #188 · Two migrations share the number `0044`; both are kept because staging applied `0044_news` first and the runner keys on file name.
- 2026-10-13 · #196 · `0046`: columns for Import's researched identity, place and partner-tier facts; `programs.kind` gains `'component'`.
- 2026-10-13 · #197 · `0047`: `document_links` — which owner, programme and year each document backs, with the pages cited.
- 2026-10-16 · #231 · `0049`: `rfp_matches.status` may be `saved` (RFP Watch). Numbered after `0048_proposal_work`.
- 2026-10-21 · (unmerged) · `0050`: proposals at step 3 or later move up one step, in `work` and `summary`, for Make a case.
- 2026-10-28 · #348 · `0051`: `GRANT DELETE ON documents` to `authenticated`, and `documents_delete`: staff only, and only a private, org-owned `vault_upload`.
- 2026-10-28 · #350 · `0052`: `GRANT DELETE ON proposals`, `proposals_delete` and `documents_delete_draft`: a proposal and its `proposal_draft` rows, for the org's admins and stewards and staff.
- 2026-10-30 · #353 · `0053`: `deleted_documents` and the `log_document_delete` trigger: every deleted `documents` row is kept, and the vault and proposal deletes move the file to `org-vault/trash/`.
- 2026-11-02 · #358 · `0054`: `org-vault` takes only PDF, Word, Excel, CSV, Markdown, text and PNG/JPEG/WebP files; the upload routes refuse any other extension (415), and a file whose bytes are not its type is refused at confirm and removed (#307 §4).
- 2026-11-04 · #361 · `0055`: `org-vault` takes PowerPoint (`.pptx`) too, so earlier slide decks can be imported; its slide text is saved at upload, and Pitch and Scout read it a slide at a time, cited `[vault:<id>#slide<n>]`.
- 2026-11-26 · #493 · `0064`: `funders.funder_type` is one of nine types under a CHECK; `funder_group` rolls them up to Corporate / HNI / Philanthropy / Govt. / Other; `money_origin` (default `unknown`) records foreign money for FCRA. The 17 `other` funders are retyped by slug, 11 marked foreign (`docs/FUNDER_TYPES.md`).
- 2026-11-18 · #428 · `0058`: `source_snapshots`, one row per distinct version (url and text hash) of a page or report Scout read, with its archive key; `entity_research.snapshot_ids` lists the versions a run read. Staff-only.
- 2026-11-19 · (unmerged) · `0062`: `source_check_runs`, one row per change check (depth, decision, who, error, the update it saved); `source_checks` keeps each source's removed and added paragraphs and fact verdicts, and may be `differs` (a free check stops before the judge). Staff-only.
- 2026-11-20 · (unmerged) · `0063`: `source_checks.status` may be `gap`, a page off the funder's site read for one open gap.
- (unmerged) · #324 M2 · `0070`: `funders.section_135_bound` is `india_csr`. A corporate funder's NULL becomes true and its false NULL, a foreign funder's NULL or false becomes false, and every logged `catalog_writes` funder row gets the same change so undo still works. CSR-1 in Funder Match and Pitch reads `india_csr` alone; unknown is "Not judged" in a match, and asked but not hard in Pitch. `?section_135=` on `/api/funders` is `?india_csr=`. Saved match runs keep the old line until rerun (`make match`).
- 2026-12-01 · (unmerged) · `0072`: `us_foundations`, one row per US organisation that e-filed a 990-PF in the IRS index 2022–2026 (144,290), keyed by EIN as `funders.external_ids` spells it; readable by everyone under RLS.
- 2026-12-03 · (unmerged) · `0073`: `funder_filings`, a funder's yearly totals as a filing states them (990-PF now), apart from `funder_activity` so a worldwide total is never counted as Indian money; `funder_activity` gains `external_ref`, `flow_type`, `amount_basis`, `india_share`, `recipient_country` (ISO; NULL before 0073 is India), `recipient_address` and `duplicate_of` (a research line that repeats a filed grant: shown, never counted); lines a research save wrote are labelled `source_key = 'research'`, in the undo log too.
- 2026-12-09 · (unmerged) · `0078`: unlinked Indian partner lines link once to the one org holding their CSR-1, else their exact name or alias.

Which PR brought each remaining migration: `0011`–`0019` #58 · `0020` #61 · `0021` #89 · `0022` #74 ·
`0023`–`0029` #92/#97 · `0030` #98 · `0032` #105 · `0035` #127 · `0036`–`0037` #100 · `0038` #130 ·
`0039`–`0041` #137–#139 · `0042` #142 · `0043` #162 · `0044_news`/`0045` #188 · `0044_one_read…` #181.

## Ask Sangam (the SQL agent)

- 2026-09-22 · 85e99b6 · First tools on the v2 schema: `search_orgs`, `get_funder`, `get_grants` (all later removed).
- 2026-09-23 · f052461 · Ask workspace: CopilotKit v2 headless, tool-call trace cards, `[kind:id]` citation chips, evidence rail.
- 2026-09-23 · d3b0f1d, 542d47f · Ask goes full-bleed with internally scrolling panes; mobile/tablet layout.
- 2026-09-27 · #54 · Safe text-to-SQL: the model writes a SELECT, sqlglot regenerates it, a catalog allowlists it, read-only transaction runs it; the four fixed-query tools go. `docs/SQL_AGENT.md`, `make evals`.
- 2026-10-05 · #91 · One trace, one task, a source per row: `db_query` appends provenance columns; the rail shows executed SQL and sources.
- 2026-10-08 · #122, #124 · Sidebar: collapsible Recent chats, Use Cases, a question-first new chat, Lucide icons.
- 2026-10-08 · #125 · Reopening a past chat shows its messages from any browser (`/api/threads`, read from the checkpointer).
- 2026-10-12 · #178 · Both agents are built on the first chat turn, not at boot (`load_agents()`).
- 2026-10-13 · #191 · Ask's `fetch_url` reads a page without a length cap.
- 2026-10-17 · (unmerged) · Ask efficiency M2: `compare_fit(org_id)` replies in text with the top 10 strong/medium fits in full and every other funder on one line (worst case ≈10k tokens, was one JSON line past the 20k eviction); tool-result clearing, past 60k, clears the oldest results in 20k steps (what is sent stays under 60k, the cached prefix moves once per step) and never `compare_fit`. Header counts only scored funders. Ask, Sangam Pitch and Sangam Import share it.
- 2026-10-19 · Ask efficiency M4: `fetch_url` removed, so Ask fetches no model-supplied URL (#247); `db_profile_column` errors carry their own prefix and count toward the 5-attempt limit; prompt rules that restated a tool's description shrink to a line.
- 2026-10-19 · Ask's limits in code: a question stops after `ASK_MODEL_CALL_LIMIT` (25) model calls, `compare_fit` refuses a repeat of the same arguments and a fourth call, and Ask falls back to `RESEARCH_MODEL` and summarizes on `UTILITY_MODEL` as Import and Pitch do (#248, #249).
- 2026-10-19 · Ask efficiency M3: the prompt carries the table list (`{{TABLE_MAP}}`, from `catalog.py`); `db_query` adds each table's id when none is selected, so plain rows come back cited; a one-row result shows text up to 2,000 characters; a table's caveats come in full once a turn, then as one line; the SQL that ran moves from the text to the tool's artifact (the evidence rail shows the model's SELECT).
- 2026-11-12 · #402 · The answer audit no longer adds a ⚠️ caveat under Ask's answer: 18 of 39 production answers had one and only 2–3 were real. Its verdict still reaches Langfuse as `answer_audit` (#322 step 1).
- 2026-11-12 · #403 · The answer audit reads every query result in the turn with its SQL, `compare_fit`'s output and today's date, and skips refusal turns; it used to see only the last query and flagged facts from the others (#322 step 2).
- 2026-11-20 · (unmerged) · Ten free Ask questions, in all, for a signed-in person outside every organisation: `threads.questions`, a 429 at `FREE_QUESTIONS`, the count on `/api/me`, and a notice in place of the question box (#314).
- 2026-11-20 · #451, #452 · The answer audit reads the whole chat's results, each marked with the question that found it, and keeps the rows an answer cites when a long chat passes the cap; it answers in a fixed shape (`verdict`, `check`, `reason`) with 4,096 tokens, and the failed check goes to Langfuse as the score's `metadata.check`. On the 19 Nov chat its 5 wrong flags passed and its 2 missing verdicts came back.
- 2026-11-20 · #467 · Every Ask citation chip says its record's name: `/api/orgs`, `/api/scores` and `/api/partner-lines` take `?ids=` (up to 100), and the workspace looks up the cited rows its page did not load (it holds 500 of 1,925 orgs); the chip no longer turns into "source" beside a written name (#466).
- 2026-11-20 · (unmerged) · #453 · Ask clears the tool results of questions already answered before each new one (answers, SQL and `compare_fit` stay); on the two 19 Nov chats the history sent with a question's first call fell by about half (30.3k → 16.4k tokens at question 10, 36.0k → 21.3k at 15).
- 2026-12-01 · (unmerged) · Ask reads `us_foundations` (catalog entry, two defects: no grants or amounts in it, and absence is not proof), and `funder_activity` gains a defect: an `iati_d_portal` line is a whole project's total, and a loan is not a grant.
- 2026-12-07 · (unmerged) · M6 Ask memory: `0076` adds `ask_memory` under RLS (`UPDATE` granted on `text` and `updated_at` only); `remember`, Ask's one interrupt, saves a line only after the person clicks Save, Edit or No; memory is added to each model call, never to state, and personal rows are used only on private threads. A resume that only answers `remember` is not a free question. The Save card is in chat and "What Ask remembers" in Settings.
- 2026-12-08 · (unmerged) · Ask searches the web with Anthropic's own web search and fetch, on by default (`ASK_WEB=off` turns it off): it chooses when to search, signed-out callers get neither, and each tool's uses are spent once per question. `public_research` never shipped. On the five research questions it matched Claude + web on three at $0.29 a question.
- 2026-12-09 · #595 · Ask's chips name what #467 missed: a funder the page did not load (`/api/funders?ids=`) and a spend, footprint or programme line (`/api/funder-activity?ids=`, any kind), shown as "FY2024-25 spend · ₹33.7 crore" or "FY2024-25 · Assam" rather than "Funding record"; any line with a public amount shows it. The steps card stays folded while Ask works, one line naming the step running now, and its styles are `.trace-*` classes.

## Knowledge graph

- 2026-09-22 · dce571d · Graphiti graph on FalkorDB in the scaffold.
- 2026-09-22 · 8847079, 6182381 · Neo4j replaces FalkorDB; `search_graph` reads Neo4j; `graph_seed.py` rebuilds it from Postgres.

## Sangam Import (on screen: Sangam Scout)

- 2026-10-01 · #58 · Import, a second agent on `/ingest`: migrations `0011`–`0019`, a typed-record writer (the model writes no SQL), 74 sources with access rules, the `/import` page. `docs/INGEST.md`, `docs/SKILLS.md`.
- 2026-10-04 · #61 · Supabase Storage (`0020`): every fetched document archived to `source-archive`; orgs upload to `org-vault`; the entity brief is published.
- 2026-10-04 · #82 · Agent architecture: the supervisor stops researching; subagents run only the tools they declare; the kind (funder/NGO) decides the tables.
- 2026-10-04 · #84 · Seven skills in three groups (what to pull, what to produce, what the catalog did).
- 2026-10-04 · #85 · Org writer: `resolve_org`/`write_org`; NGO research is promoted, not turned away.
- 2026-10-05 · #89 · `0021` funder_eligibility and the open-call field (the table was dropped again by `0031`).
- 2026-10-08 · #105 · Staff-only source workbooks: private `staff-sources` bucket (`0032`), `read_source_rows`, the staff-last lock.
- 2026-10-08 · #111 · `record_registry_check`: a staff Darpan/FCRA/MCA check, ranked as `manual_check`.
- 2026-10-08 · #112 · Give.do and GuideStar readable only on named paths; prior research pinned; egress to private addresses blocked.
- 2026-10-08 · #113 · Staff figures checked against the cell they cite; one money-unit rule (`{value, unit, text}`).
- 2026-10-08 · #117 · Staff pick workbooks from Storage through a human-in-the-loop pause (replaced by `choose_sources` in #141).
- 2026-10-08 · #120 · Five cases per funder fact: matched, newer → update, older/undated → ask, close match → ask, new → add.
- 2026-10-08 · #127 · Coverage report (`0035`): expected vs found by concept, year and field; every catalog write confirmed.
- 2026-10-09 · #130 · Guided Import, Start → Working → Review → Done (`0038`); `/import` becomes its own page with past imports.
- 2026-10-09 · #131 · Security-review safeguards pinned by tests (403 on every staff route, fixed kind map, safe links).
- 2026-10-09 · #133 · Model tiers: Opus reasons, Sonnet researches, Haiku formats.
- 2026-10-09 · #134 · Import middleware: per-tier fallbacks, escalation after a failed save, the research rubric grader, cheaper summaries.
- 2026-10-10 · #136–#139 · Import for every role: private sources stay out of briefs; opens by role; `vault-reader` reads the Doc Vault first (`0040`); who saved what and staff undo (`0039`, `0041`).
- 2026-10-10 · #141 · One pause before anything is read: `choose_sources`; `RunSources` refuses reads outside the choice.
- 2026-10-10 · #144 · Sangam Scout: Import becomes one chat thread like Ask; staff can read any org's Doc Vault.
- 2026-10-11 · #157 · Import runs may last 1800 s; re-sent tool results are dropped.
- 2026-10-11 · #158 · Ticked sources reach the supervisor as context; three refused saves accepted.
- 2026-10-11 · #162 · Import writes taxonomy tags on programmes, orgs and funders; `0043` logs them for undo.
- 2026-10-11 · #165 · Scout review fixes: one run order, `run_import_now` pauses before writing, Import canary evals, `ask-live` mid-run.
- 2026-10-12 · #166, #170 · `save_research` accepts what researchers really send; the rubric grades instead of erroring.
- 2026-10-12 · #183 · `/api/ingest/overview` returns the Import page's panels in one call (9 requests → 2).
- 2026-10-12 · #186 · `/registry/funders/<slug>/brief` renders the research brief in the app, with a PDF download.
- 2026-10-13 · #191 · No read limits: page and model-call limits unset by default; long pages evicted to a file instead of cut.
- 2026-10-13 · #192 · The brief merges every run for a slug, with full programmes; programmes must carry themes.
- 2026-10-13 · #194 · M1: the pull skills are the researcher's contract; `contract.py` refuses a save that leaves a field with neither a finding nor a gap.
- 2026-10-13 · #195 · M2: the brief is the record; saves merge by `fact_key`, and the stronger source wins.
- 2026-10-13 · #196 · M3: promotion reads the brief; every fact ends written, confirms, conflicts, waiting or held (`0046`).
- 2026-10-13 · #197 · M4: every public source a fact cites becomes a typed `documents` row, linked by `document_links` (`0047`).
- 2026-10-14 · `feat/scout-steward-staff-only` · Scout is for staff and stewards only: `require_scout` (403) on `/ingest` and `/api/ingest`; the sidebar link and `/import` are hidden from everyone else.
- 2026-11-04 · (unmerged) · Promotion merges every identity finding, within a run and across runs: tags, aliases and fields on a second finding or an older run are no longer dropped (#308).
- 2026-11-04 · (unmerged) · A re-run on the same day reads as unsaved again, so its new findings get their own Review & save; research is "saved" only when the save came after it (#222).
- 2026-11-04 · (unmerged) · A programme's tags roll up to its funder or org as `secondary`; a described programme with no theme is refused at save unless a gap names it (#241).
- 2026-11-05 · #367 · `save_research` repairs a payload instead of refusing it for a split URL, summary counts, a year on a non-yearly gap or an office's mailbox; a refusal for a top-level field also lists the contract's missing fields (#171).
- 2026-11-17 · (unmerged) · A metric's period is one of four shapes, rewritten when exact and refused otherwise; old research is rewritten, never refused (#200). A programme placed only in a fiscal year starts on its 1 April, `basis: derived` (#199).
- 2026-11-18 · #428 · Scout records each version it reads: `read_page` and `fetch_document` fingerprint the text (`reading/fingerprint.py`; a PDF by its extracted text, so a re-export is not a change) and keep one `source_snapshots` row per version, and `save_research` saves which ones a run read, so a later run can tell whether a source changed.
- 2026-11-19 · #431 · `make source-check SLUG=<slug>` checks whether a funder's sources changed since its research: it fetches each source, compares the fingerprint with its snapshot, diffs what changed and checks each fact's sentence is still there, with no model and no writes. An unreachable page is unverified or dead, never a change.
- 2026-11-19 · #433 · `make source-check` finishes the check: a cheap model judges whether a page that still differs matters, three searches on the funder's own site look for new reports, programmes and calls, and each run ends with one decision (nothing to do, refresh, or a full pull when most sources changed at once). `WRITE=1` archives what changed and saves one `source_checks` row per source (`0059`); without it the check stays read-only.
- 2026-11-19 · #434 · `make source-check WRITE=1 REFRESH=1` turns a refresh decision into a partial update: Sonnet reads only what changed and answers fact by fact (keep, update, remove, add), Haiku grades it once, and code refuses any sentence not on today's page. The result is saved as today's `entity_research` row and waits in Review & save. Its `supersedes` column (`0060`) keeps a removed fact out of the brief.
- 2026-11-19 · (unmerged) · Scout's change check on screen (`/import/check/<slug>`, staff): what the research read, a free check (fetch, fingerprint, diff, evidence; no model), the judge and the partial update behind a cost prompt, each source's diff and fact verdicts, and every past check. `refresh/service.py` runs it for both: `make source-check` prints the same pipeline, and `WRITE=1` is a recorded run that shows in the screen's history and waits for a check already running.
- 2026-11-20 · (unmerged) · A full change check also searches other sites for the research's open gaps (`refresh/gap_search.py`, one Tavily search per `not_stated` or `blocked` gap, at most five): Haiku picks primary sources, the update may add only that gap's fact from each, and the screen shows them as "Fills a gap". `make source-check UNTIL=gaps` stops after it.
- 2026-11-26 · (unmerged) · The researcher saves as it goes: `record_findings` checks each item alone into a per-run draft, `save_research` takes no findings and merges into today's row, code writes the summary's counts, two content refusals (never a format error) move the run to `MODEL`, and old tool results are cleared past 120k, never `research_goals`. The Haiku rubric is replaced by `ResearchJudge`, Langfuse scores only (`RESEARCH_JUDGE_MODEL`), which judges the saved row in the background. A fact sent again from its page replaces its copy, so a partner is no longer saved twice for two quotes.
- 2026-11-27 · (unmerged) · Scout's researcher is told when a page or report is the version saved research already read (`ALREADY READ`, no text sent unless asked again), skips a host that timed out twice in a day, and gives up on a stalled document after 30 s.
- 2026-11-27 · (unmerged) · Researching an organisation again is a top-up when `check_changes` says so and names its slug: `research_goals(top_up=)` lists what the saved research left open, earlier days' findings answer the save's contract, and unfilled gaps carry forward to the new row.
- 2026-11-27 · (unmerged) · Scout's supervisor runs the free change check first (`check_changes`, staff): a researcher runs only for fields never answered or gaps not reached, so nothing changed with only tried gaps costs no model; changed pages are named with the change-check screen's link.
- 2026-11-24 · #481 · A `compat:` model tier calls any OpenAI-compatible endpoint (`COMPAT_BASE_URL`, `COMPAT_API_KEY`) for a trial of an open model; boot refuses unless every tier is `compat:`. The Dockerfile's `uv export` typo from #427 is fixed.
- 2026-11-24 · #482 · Every agent summarises at a fixed 170k tokens and keeps the last 20k, not 85% of the model's window (850k on a 1M model); the summary keeps each source's full URL.
- 2026-11-27 · (unmerged) · #503: a funder pool queue (`0065`: `funder_pool`, `funder_ingest_settings`, the `funder_pool_status` view; staff-read RLS) and one worker (`app/ingest/pool/`, `make pool-worker`, compose profile `pool`) that claims rows in rank order above a category's spend floor, skips a funder Sangam holds, queues a close name for resolution and researches the rest with headless Scout. `done` means research saved and waiting on Review; nothing is promoted. `make pool-load FILE=` upserts the export, keeping each row's progress. Every category ships disabled.
- 2026-11-30 · (unmerged) · #523: The funder pool worker's limits are set from `.env` locally too: `POOL_MAX_JOBS` reaches the container through `docker-compose.yml`, and `POOL_WORKER_MEM_LIMIT` sets its `mem_limit` (both composes; blank keeps 2 jobs in 2g, `.env.example` sets 5 in 6g). `0067`: a category's `max_parallel` defaults to 5, and seeded rows still at 2 move to 5.
- 2026-11-30 · (unmerged) · #525: Answering a funder pool close name in Review puts every pool row of that name back to `pending`, with the close-name claim's attempt given back, so the worker researches a rejected one as its own funder and skips an accepted one; before, the rows stayed `needs_review` for good. `0068` requeues the ones already answered (141 on staging).
- 2026-11-24 · #440 · `read_document_pages(find="CSR obligation|Annexure II")` lists the pages of a long PDF or Word file that name any word, one line each, so a researcher reads those pages instead of guessing ranges; a find spends none of the reading limit, and a scanned PDF is a `blocked` gap.
- 2026-11-27 · (unmerged) · #508: answering a close name under "Waiting for you" saves again: `POST /api/ingest/queue/{id}` writes as the owner, like Import's other writes, since callers hold only SELECT on `resolution_queue`; every answer had been a 403.
- 2026-11-28 · (unmerged) · #480: `read_page` returns a page's same-site links (up to 30, CSR, annual-report, investor and PDF links first) above its text, and a 404 or 410 returns the home page's links, so the researcher follows real URLs instead of guessing paths; in the 27 Nov pool batch 91% of failed reads were guessed URLs.
- 2026-11-30 · (unmerged) · `save_research` no longer refuses a save for a field with neither a finding nor a gap: it saves each as a `not_reached` gap, names them in its reply and scores their count as `research_unrecorded_fields`. 525 of 1,091 prod saves (27–30 Nov) were refused this way, and in 58 of 60 sampled the researcher read nothing more before answering with an unchecked `not_stated` gap.
- 2026-11-30 · (unmerged) · Scout saves a new organisation itself as its researcher returns (`AutoSave`, `catalog/autosave.py`); one Sangam holds, a close name or a profile under 30% is held for Review with its reason in `entity_research.auto_save` (`0066`). `SCOUT_AUTO_SAVE`, `AUTO_SAVE_FLOOR`.
- 2026-11-30 · (unmerged) · A close name before an automatic save is decided by one model call (`catalog/identity.py`, `IDENTITY_MODEL`): DIFFERENT saves it as new, SAME or UNSURE holds it; `identity_verdict` score; `make evals TAG=identity` on the pool's parked pairs and one rename.
- 2026-11-30 · (unmerged) · The funder pool saves the funders it researches by the same rules, as its own user (`0069`), replacing #520's seven: a close name is asked of the model before research (SAME skipped, DIFFERENT researched, UNSURE `needs_review`), and a held save keeps its reason in `last_error`.
- 2026-12-09 · (unmerged) · #555: Pool requests carry the row's MCA facts; no staff file is a gap when none were chosen; a known CIN skips company-data sites. Loading MCA project lines is #590.
- 2026-12-03 · (unmerged) · #557: a funder pool row whose research was not saved as a funder is `not_saved`, not `done`, with the reason in `last_error`; a later save from Review makes it `done` with its funder, found by the row's new `research_slug`, and undoing that save puts it back to `not_saved`. `0074` fills `research_slug`, links the rows whose research a person already saved and marks the rest `not_saved`.
- 2026-12-11 · (unmerged) · #619: names are compared only in the shared matcher (R7): `same_name` and `name_keys` move there from the pool and promote, and MCA's bulk name linking becomes `matcher.link_names`, which no longer links a non-Latin name `by_name` would only propose. A funder pool row knows its own research under another spelling (Ltd/Limited, punctuation, a trailing bracket against none), by the shared matcher's `name_words`, and finds earlier research the same way when no researcher ran, the exact spelling first; a parent or sibling ("Acme Group", "Acme Foundation", "Acme Inc", a parent in brackets) still never counts.
- 2026-12-04 · (unmerged) · #558: the funder pool worker deletes downloads older than `DOWNLOADS_MAX_AGE_MIN` (60) each tick and claims nothing while less than `POOL_MIN_FREE_DISK_MB` (2048) is free; a full disk in `download()` is reported as the server's fault, never a gap in the source. A download is named `<8 hex of its URL>-<name>` and renamed into place when whole, so two sources' same-named files no longer overwrite each other. On 3 Dec each worker held about 17 GB of downloads, and about 405 rows were researched against a full disk (to be requeued by hand).
- 2026-12-02 · (unmerged) · A funder pool close name with no CIN or website is researched as its own funder when it and every look-alike file their own MCA CSR returns for the latest year (or the pool researched the look-alike from one); before, all 892 waited for a person. Two production trials (72 rows) found no wrong clears.
- 2026-11-30 · (unmerged) · Scout's Done screen says under each name what the automatic save did: "Saved automatically", or "Held:" and why; a person's later save replaces the hold (`CoverageOut.auto_save`).
- 2026-12-01 · (unmerged) · Foreign money and identity (`0071`): a `Money` finding carries USD, GBP, EUR, JPY or any of the 28 other currencies the ECB quotes; grant, spend and programme lines store `amount_original` and `currency` (any ISO code) beside `amount` in INR at the year's RBI average, crossed through the euro with ECB's fiscal-year mean for a currency RBI does not publish (`core/fx.py`, `core/fx_ecb.py` from `scripts/fx_ecb_rates.py`), the rate in notes, and any foreign figure without a rate is held with its reason. `TY2024`/`CY2024` file as FY2024-25. `funders.external_ids` (EIN unique) finds a foreign funder again before its name. Profiles show "$200,000 (about ₹1.69 crore)" (`formatMoney`).
- 2026-12-01 · (unmerged) · #492 items 1–3: `funder-intake-research` gives a source order per funder type (US, UK/European, bilateral, Indian family foundation, government, HNI): filed records, then the funder's own publications, aggregators as leads only. The registry adds IRS, the Charity Commission and OSCR registers, IATI, d-portal and DevTracker as `crawl_allowed`, and Candid and Kindora as refusing, each with its terms quoted; hosts nobody checked stay unregistered, so still readable.
- 2026-12-01 · (unmerged) · `make foreign-load` (`app/ingest/bulk/`): IATI projects with India as a recipient become spend lines (`iati_d_portal`, a project's lifetime total disbursed, India's share of it when given, under the year it started, or the year it ended if it started before the rate table, loans marked in notes) for 155 funders, matched by `resolve_funder` or added as placeholders after a person checks the match list; the IRS 990-PF index refills `us_foundations`. Re-runs keep line IDs.
- 2026-12-03 · (unmerged) · `make foreign-funder-data` (`app/ingest/funder_data/foreign.py`; steps irs, iati, dedupe, themes, match; dry run unless `APPLY=1`, local only): a US foundation's 990-PF grants in every country outside the US become lines (IRS country codes read as ISO by `countries.py`; US grants only in the filing's `by_country`), the filing's totals go to `funder_filings`; `dedupe` marks a research line as `duplicate_of` a filed grant (same funder, a year either side, the same dollars or rupees within 5%, a like name unless only one grant fits); a research save never rewrites a filed or IATI line.
- 2026-12-03 · (unmerged) · A funder found by name, alias, website or boilerplate is never resolved to one registered under another number in a one-number registry (EIN, UK charity, OSCR, RSIN): three US foundations filing as "Gupta Family Foundation" under three EINs are never joined by name, only proposed for a person to decide. The pool passes a US foundation's EIN to the resolver.
- 2026-11-30 · (unmerged) · #324 M4: Scout researches `money_origin` (`foreign`, `domestic` or `mixed`, cited, never inferred from where a funder is based) under a provisional rule in `docs/FCRA.md`; promote writes it with its URL in `profile.money_origin_source`, and a gap never turns a known value back to `unknown`.
- 2026-12-01 · (unmerged) · A funder whose parent Sangam lacks is saved automatically without the parent link instead of held; one whose parent resembles a stored name still waits.
- 2026-12-01 · #534 · Scout starts with public websites, Sangam's library and, for staff, every listed team spreadsheet ticked (`DEFAULT_SOURCES`, `withSheets`); the Doc Vault is never pre-ticked. The sheets are ticked once per chat, so an untick survives a task switch.
- 2026-12-02 · #544 · A note in a researched name is refused (`rows.note_in_name`): an identity finding's `name` at `record_findings` and `save_research`'s `canonical_name`, which also sets the slug. Eight production funders had been named, and slugged, after such notes, e.g. "X (CSR wing)".
- 2026-12-02 · (unmerged) · The note-in-name guard also catches a note that opens its brackets with a capital ("X (Now Y Limited)", "(CSR Arm of …)"), and a refused `canonical_name` counts toward moving the run to the strong model.
- 2026-12-09 · (unmerged) · #593: a gap recording Sangam's own failure (a full disk, a staff file nobody chose) is retried and never carried into a top-up as settled (`contract.ours`). `0077` strips the staff-file clause from saved gap details and requeues done pool rows whose newest research hit a full disk, flagging those and the pending ones `research_existing` so a placeholder funder is researched rather than skipped; the deploy restarts the pool worker, which claims nothing while every category is off.
- 2026-12-09 · (unmerged) · #600: a funder pool row loaded to fill a placeholder (`signals.research_existing`) now saves its own research, once it found the funder, onto that placeholder: the job re-runs the automatic save with the placeholder allowed, and a CIN the placeholder already holds is not a clash. Before, Scout held it as "already in Sangam" and the row ended `not_saved` or `needs_review`. Scout's own automatic save in chat is unchanged.
- 2026-12-09 · (unmerged) · #556: a partner line links to the org whose CSR-1 it carries, at write time and when the org is promoted, whatever the spelling.
- 2026-12-09 · (unmerged) · #516: a Tavily error reads as `search failed: …` in Scout, never as "No results". The funder pool worker pauses after 10 failed searches in a row (`reading/search_health.py`; an empty answer or a 4xx query error is not a failure): an outage gets a test search at 5 min, 15 min, then hourly and resumes when one answers; a spent plan or bad key (401/432/433) pauses until the worker restarts. A row researched while search was down that saved nothing goes back to `pending` with its attempt, once; a row already put back is charged, so it fails at `max_attempts`.
- 2026-12-11 · (unmerged) · #617: one entity matcher: funders and orgs resolve a name by one rare-word score (`name_score`, `by_name`, `pick`) instead of boilerplate stripping plus trigram; on held-out production names it links 17% more funders with no more wrong links, and a different company's CIN only proposes. "X" and "X Society" are now only proposed, not linked, and an org name two orgs share resolves neither. A trust and a foundation of one name are kept apart, a name with non-Latin letters is only proposed, a sibling company's CIN in the same state only proposes, and a fuzzy link adds no alias.

## Funder Match and the taxonomy

- 2026-09-23 · a700748 · Resources, methodology and taxonomy pages.
- 2026-10-08 · #98 · The theme taxonomy lives in `tags` (domain → theme → sub_theme); `0030` adds `tag_links` (sub-theme → SDG, Schedule VII clause, scheme).
- 2026-10-08 · #101 · Environment and Others domains; no Draft labels.
- 2026-10-11 · #100 · `compare_fit` in Ask under match-v1: seven criteria judged in code, Strong/Medium/Weak tiers (`0036`, `0037`).
- 2026-10-11 · #142 · Saved runs (`0042`): staff, stewards and org admins run and save; `make match`.
- 2026-10-11 · #150, #152 · The Funder Match page with Rerun, then on the shared list pattern.
- 2026-10-11 · #161 · match-v2: theme compares the taxonomy tree, not Darpan sectors; Others is never a shared area.
- 2026-10-11 · #164 · Taxonomy page: a theme is the fallback when the source is no more specific.
- 2026-11-30 · #514 · Funder Match match-v3: six criteria out of 100 (theme 35, geography 30, population 5, relationship 10, funding size 15, capacity 5); eligibility is a check that earns no points; theme counts the grain shared and the funder's focus; geography has state bands; strong needs 75 and 65 judged points. Saved runs keep `judged` and the checks in `card`; hiding a match is team-wide (`0067_funder_match_hidden`); the screen is a compact list with a top-15 shortlist. Sim over 68 orgs: 201 strong, 848 medium, 3,113 low, 13,858 not scored. Design: `docs/features/2026-11-30-funder-match-v3.md`.
- 2026-11-30 · (unmerged) · #324 M4: a funder whose money origin is unknown gets the not-judged line "FCRA: whether this funder's money is foreign isn't recorded."; foreign or mixed money keeps the FCRA check.
- 2026-12-03 · (unmerged) · Match counts only grants in India that repeat nothing (`recipient_country` IN, `duplicate_of` NULL, no loans or worldwide totals) and one source a year: IATI's projects over research lines for the same funder and year. An inferred funder theme needs 5% of its themed India lines, and is dropped when it falls below.
- 2026-12-10 · (unmerged) · #560: a funder with no theme Funder Match reads gets Schedule VII clause tags from the sectors it filed with MCA (its pool rows), when a pool row is linked to it, on a save, and through a new `sectors` step of `make csr-funder-data`; they are dropped once it has a theme of its own. `OUT=` writes `funders_without_theme_or_place.csv` for staff.
- 2026-12-02 · (this PR) · `make csr-funder-data`: MCA CSR figures from the CSRAnalytics workbook in staff storage, then themes for unthemed activity lines (`RESEARCH_MODEL`) with the funder tags they imply, then Funder Match. Run by hand; dry run unless `APPLY=1`. A schedule waits on #513.
- 2026-12-11 · (unmerged) · #590: the MCA CSRAnalytics workbook is loaded whole into `mca_csr_lines` (0079, readable by Ask), a year at a time and skipped when unchanged; held funders are matched exactly and then by the shared name matcher, and their filed project lines become `mca_csr` spend lines that Match ranks after IATI and before research. A funder save links its own filings and themes the new lines in the background once it commits, under its own promotion; a `funder_activity` delete is logged (0080), so undo puts back what a filing replaced. Each line cites as `[mca:N]` in Ask. `make csr-funder-data` gains an opt-in `load` step (`STEPS=load YEAR= FILE=`); the filing replaces a research line for the same project, place and year, and a dry run's counts are the apply's.
- 2026-12-03 · #552 · A saved Funder Match run is written 1,000 rows per statement, not one: one org against 3,301 funders took about 6 minutes from a laptop against staging (6,600 round trips), now about 7 s, and the slowest statement is 1.2 s under Rerun's 15 s limit whatever the funder count. `make match` carries on past an org that fails, retries a dropped connection, timeout or deadlock once, and exits listing the failed orgs.
- 2026-12-03 · (this PR) · Rerun stopped with a 500 once 0073's lines arrived: the funder-themes read wrote its India filter as `coalesce()`, which Postgres guessed at 2 rows of 72,509 and answered with an 8 s nested loop, past `load`'s 5 s timeout. Every WHERE filter on `recipient_country`, `flow_type` and `amount_basis` (Match, profiles, the theme backfill, partner linking, and the hint Ask reads) is now written `IS NULL OR =`: `load` takes 2.5 s, and each rewritten query returns the same rows on staging.
- 2026-12-11 · (unmerged) · #559: match-v4 wording. A share above 0 never reads "0%", a share under the lowest cut-off reads "under" it (never 2% beside "under 2%"), and that cut-off is printed from the rubric at its own precision. A what-if on production kept the cut-offs: the loosest option tried added 24% more scores of 70+ and left the thin orgs thin.
- 2026-12-11 · #621 · #559: match-v4 geography follows the money. A shared district or state scores by its share of the funder's placed India grant spend (district ≥25% → 30, ≥10% → 18, ≥2% → 9; state ×1.0/0.6/0.3 at 50/20/5%), a token share scores 0 and still shows as shared, and PAN India earns 5 at 20% of placed spend. Stated `priority` places keep full points; other stated places are read only when no spend is tied to a state, at 0.6 × breadth. The MCA loader gives a line filed as PAN India India's location. Design: `features-plans/funder-match/2026-12-11-match-v4-spend-places.md`.
- 2026-12-12 · (unmerged) · match-v5: a funder with no MCA or IATI filing is scored on presence (a place it names or spent in scores v3's points × breadth; never below v4), and a theme-fit unfiled funder with no place carries `card.look = "place_unknown"` with its score unchanged. Funder Match swaps the Low card for Place unknown, says how many more score under 55, and a typed search spans every visible tier. No migration; `make match` after deploy. Design: `features-plans/funder-match/2026-12-12-match-v5-non-filed-funders.md`.

## Auth, roles and RLS

- 2026-10-01 · #64 · Supabase Google sign-in.
- 2026-10-07 · #74 · JWT verification in `core/security.py`, route guards, the signup trigger (`0022`).
- 2026-10-07 · #92 · REST requests run as the caller: `CallerPool` sets role + claims per transaction; `0023`–`0027` roles, access functions, grants, RLS on every table.
- 2026-10-07 · #97 · Settings page, `/api/me`, org member management (`0028`, `0029`).
- 2026-10-12 · #181 · One read policy each on `users` and `org_members`, three FK indexes.
- 2026-10-14 · Each agent route declares its access in `AGENT_ACCESS`; a route with none fails at boot instead of falling back.
- 2026-10-15 · Only a thread's owner may post a turn in it, staff included, so rows read as one user are never replayed to another.
- 2026-11-10 · #190 · `/api/copilotkit` serves only the routes the chat client calls (`info`, `agent/run|connect|stop|suggest`); the runtime's `threads/*`, `memories/*` and `inspector/*`, which handed every in-memory run to anyone, are 404 (#189).
- 2026-11-10 · (unmerged) · `0056`: a `documents` row may only name a file in its own org's vault folder, and the file link, the vault reader and Pitch's form reader refuse one that does not (#329).
- 2026-11-10 · (unmerged) · Scout's `save_research` saves an NGO's research only for staff or a steward of the NGO it writes to (by match or slug), and `funder_dossier` applies RLS on the owner pool: private contacts, documents and registrations to staff and their own org, private `funder_activity` lines and hidden funders to staff (#328).
- 2026-11-10 · #395 · `/api/copilotkit`'s `agent/connect` and `agent/stop` replay or stop a run only for the thread's owner, asked of the new `GET /api/threads/{id}/owned` (204 yours or unclaimed, 404 anyone else's, staff included) (#189).

## Frontend and design system

- 2026-09-23 · 040eb94 – 50e834d · Design system and shell, Registry over real data, org and funder profile pages.
- 2026-10-01 · #60 · shadcn/ui and Tailwind v4 themed with Sangam tokens; new home page.
- 2026-10-04 · #86 · Public Ask preview, one navbar everywhere, `?next=` validated, Resources as one tabbed page.
- 2026-10-08 · #107, #108 · Sangam Design System v2 is the system of record; every UI PR keeps it in step.
- 2026-10-10 · #146 · Design-system mapping for Sangam Scout.
- 2026-10-11 · #151 · One list pattern for list pages (`components/ui/ListPage.tsx`).
- 2026-10-12 · #175 · Registry cards wrap long theme tags; styles move to `.reg-*` classes.
- 2026-10-16 · #236 · Phone nav folds its links into a menu beside Sign in; Home's five steps become one numbered card; hero copy.
- 2026-10-17 · #242 · Registry rows show domains (most programmes first) and up to three populations served, with "+N more"; a Theme filter names the sub-themes it matched. Lenses move to their own line on the profile.
- 2026-10-21 · #273 · Back returns to the previous screen: Ask views, chats and proposals, Import threads and profile tabs are pushed URL entries; Registry filters and Funder Match's organisation are replaced into the URL. Vitest cases in `lib/__tests__/back-navigation.test.ts` pin the URL round trips.
- 2026-10-21 · (unmerged) · Component tests: jsdom and Testing Library under Vitest (`*.test.tsx`, `tests/setup.ts`), and tests for every screen take frontend coverage from 1% to 97%; the frontend's patch gate now blocks and its project target is 75%.
- 2026-10-22 · #311 · Design system catch-up: the UI kit recreates Funder Match, Proposals (Sangam Pitch), RFP Watch and Scout's open-calls pull; a new `tokens/workspace.css` holds the workspace screens' classes; the list-page classes live once, in `base.css`; partner logos and hidden composer stubs synced. The mapping in `docs/DESIGN_SYSTEM.md` and the sync notes follow.
- 2026-10-27 · #343 · Doc Vault shows "No documents linked yet" when the server refuses the list (401/403), instead of crashing on `docs.length` (#282).
- 2026-10-27 · #344 · Doc Vault names a document by its title, else its source label, else its website, so cited-only sources no longer read "Untitled document"; Import now writes a title for a URL a fact cites with no document finding (`cited_title`), and fills an untitled row it matches again. VaultView's styles move to `.vault-*` classes (#290).
- 2026-10-27 · #346 · Five bugs pinned by `it.fails`/`xfail(strict)` tests fixed and their markers removed (#345): a metric of 0 prints in the Import brief; a year before a comma is not a missed number; a news run with one working scope classifies its hits; Ask's step label lists a table once; the staff members picker drops a slow answer for an organisation no longer picked.
- 2026-12-03 · (unmerged) · Funder profile, Giving tab: Money to India in rupees by source with a Counted column (the IRS filing, else IATI, else research, never their sum); Giving by country from the latest 990-PF; Projects in India from IATI; Partners lists grants abroad with their country and marks a research line that repeats a filed grant. Empty CSR and programme cards are hidden for a funder outside Section 135.
- 2026-12-05 · (unmerged) · No markdown image loads anywhere: Ask's answers, Scout's replies, Pitch's research brief, a funder's mandate and the Registry brief show an image as its alt text (`lib/markdown.tsx` `noImages`), because an `<img>` loads with no click and could send data out in its URL. A test fails on any new `ReactMarkdown` without it.
- 2026-12-10 · (unmerged) · Resources is a navbar menu of two pages: How Sangam works (unchanged) and Articles (`/resources/articles`), the Tech4Dev blog's `sangam` posts read from WordPress on the server, refreshed hourly, links and images kept only on projecttech4dev.org, with a fallback to the blog (#607).

## Proposals

- 2026-10-11 · #153 · Proposals screens and steps 1–2, kept in the browser (`localStorage`), started from a Funder Match card.
- 2026-10-15 · — · Proposals and RFP Watch show "Coming soon" (`COMING_SOON` in `features/ask/lib/comingSoon.ts`); Funder Match's proposal button and filter are hidden with them.
- 2026-10-15 · M2 · Proposal Copilot agent (`/proposal`): steps advance only through code, each editor has their own private chat in the side panel, teammates' changes reach it from the proposal's log.
- 2026-10-15 · M3a · Sangam Pitch facts and asking: facts from the record checked against it and shown in words with Yes / No, change it / Don't use it; one question at a time, by rule, never asked of two people; "Later" frees it for anyone.
- 2026-10-15 · M3b · Sangam Pitch reads the ticked files and what the funder looks for, one reader each, in parallel, from "Write the first draft"; every screen shows each file's progress, and "Try again" re-reads only a file that failed.
- 2026-10-15 · M4 · Sangam Pitch writes each part from the facts: "Write" per tab, every number, amount, place and partner traced to a fact cited in the same paragraph or refused, a gap where no fact supports it, parts in dependency order with the Summary last, each scored 0–2.
- 2026-10-15 · M5 · "Before you send it": every fact the text uses with Yes / change it / Don't use it and Confirm all; a correction rewrites each sentence that states the old value word for word and marks the rest for a rewrite, facts worked out from it go back to amber, and Fix first / Worth checking decide Ready.
- 2026-10-15 · M6 · Finish: "Smooth the language" in one model call, kept only when code finds every figure, place, name and gap unchanged (else it says what changed); "Download as a Word file" saves the next version to the org's Doc Vault (`proposal_draft`, written with AI) with a snapshot of the facts it cites, and every version stays listed.
- 2026-10-15 · M7 · Suggested wording: asked to improve a sentence, Sangam Pitch calls `suggest_edit` and a card shows it before and after with why; only "Use this" saves it, as the part's next rev, and code refuses wording whose figures, places or names trace to no cited fact before the person sees it.
- 2026-10-15 · M8 · Write in place: step 3 is the prototype's four tabs, with each part a text box that saves as the person types, sources as [1], [2] that code maps back to facts, and any typed figure, place or name with no source listed under the part and in Fix first; Done grades the part once on its text, and typing clears the old grade. Ticked files must be the org's own, and a saved link is shown as one Sangam cannot read.
- 2026-10-16 · — · Proposals are on for everyone: `"proposals"` leaves `COMING_SOON`, so the sidebar, the view and Funder Match's Start a proposal button and filter come back. RFP Watch stays Coming soon.
- 2026-10-19 · Ask efficiency M5: a Sangam Pitch run with no new message ends without a model call (`nothing_to_answer`), instead of asking Claude to continue its own reply and failing with a 400.
- 2026-10-20 · (unmerged) · Sangam Pitch public research: its own card in step 2 and its own button, "Search public sources", runs a reader with web search, from the registry's public rows only, for the problem at district, state and India level, why this place, government schemes and plans, SDGs and what worked elsewhere; each fact's quote must be on a page it read in that run, and it never searches for the org. Its facts are kept or dropped in that card, grouped by topic, beside the sites it could not open. Off without `TAVILY_API_KEY`.
- 2026-10-22 · (unmerged) · Sangam Pitch fill-the-form M1, backend only: `POST /versions {shape: "form"}` reads the funder's form from step 2 once (`proposals/form.py`, a PDF sent to the model as a document), fills its prose headings from the written parts in one call (`proposals/fill.py`), and saves a Word file in the form's headings with a report. Code refuses an answer that adds a figure, place or name and falls back to the parts as written or an [Add: …] mark; fields, tables and annexes are [You fill: …]. The button is M2.
- 2026-10-22 · (unmerged) · Sangam Pitch fill-the-form M2: step 5 has "Download in the <funder> form" when a form was chosen in step 2, with a report under it (answered, cut to fit, put in as written, nothing for, left for you). Step 2 now says the form shapes the download, not the writing; a blank form uploaded among the documents to read is caught by its reader (`looks_like_form`) and "Use it as the funder's form" moves it in one change.
- 2026-10-22 · (unmerged) · Sangam Pitch fill-the-form, after an end-to-end test on the RF form: one call now sees every written part plus the org's name and country, and answers prose and field headings from any part, rephrased to fit. A refused answer (an added figure, or over the limit) becomes a plain `[Add: … (the form allows N characters)]` mark and is logged; nothing is pasted as written any more. Fixes a part shared by 3(a)–3(s) pasted under each, an empty "Proposed strategy", gap-only answers counted as answered, and known fields left blank. The report is answered / still to add / left for you. An answer only over the limit is cut at its last sentence end or ";" that fits, never at a comma. The file shows each heading's limit and the form's own field groups ("Personal Information of Head of Organization") as headings over their fields; the byline date is India's; step 2 no longer lists the chosen form among the files to read. The form reader no longer matches headings to Sangam's parts: it lists the form as it is, and the one fill call finds the answer in any part.
- 2026-10-22 · (unmerged) · Word files are read where only PDFs were: a .docx link (`read_page` points it to `fetch_document`, which names an extensionless download by its type), a downloaded one (`read_document_pages`), and an archived library or funder document (`read_library_document`, `read_funder_document`), by numbered paragraph with table rows kept. Uploaded files already were. Report fixes: a dropped `[Add: …]` is not a cut, an answer that is only gaps counts as nothing, and a fresh upload is no longer shown as a link.
- 2026-10-21 · (unmerged) · Make a case: a new step 3 between "Your documents and style" and the writing, holding the Summary (locked, "Written after your plan", until every other part has text), Context and target area, Problem and baseline, and Secondary research (public research renamed and moved out of step 2). It is left once Context and Problem are written. Each research topic lists its facts with their sources, and one Use this / Don't use for the whole topic. "Write the proposal" becomes step 4, Make a plan, whose first tab is "Objectives and plan" (A4–A7). `0050` moves existing proposals at step 3 or later up one step.
- 2026-10-21 · (unmerged) · The step bar goes forward too: a step can be clicked when every step before it can be left (`summary.furthest`, `POST /advance?to=N`); `work.apply` refuses any jump a step on the way would block.
- 2026-10-21 · (unmerged) · Secondary research can be steered from the chat: `read_files(public=True)` takes the person's ask, focus angles and sites, recorded as `work.research_asks` (no migration); the run gets a Focus block and what is already found, never the person's text or files, and angles naming the org or a partner are dropped. Its facts carry the ask's id and join the five topics; the card lists what was asked and how many facts each added.
- 2026-10-22 · (unmerged) · Research deeper from your case: once Context and target area and Problem and baseline are marked done, `GET /api/proposals/{id}/research/angles` has the utility model read the case (Summary included when written, citations taken out) into up to eight search angles, every `[Add: …]` gap first, dropping any naming the org, funder, a partner or a person; the person removes or adds angles on the card, and "Search these" runs `read_files(public=True, deeper=True)` with them.
- 2026-10-22 · (unmerged) · Secondary research ends with a brief, like a researcher's: what it is based on, Problem magnitude and Impact evidence (at most ten high-quality links each, ordered region → state → India → global, evidence by design), and caveats. The brief is written by one call with Anthropic's web search and fetch (`brief.py`, `research_brief.md`, outside `check_url`, never given the org's name) beside the guarded fact reader, kept on `readers.public.brief` and shown first on the Secondary research card, with the facts behind it, by topic, in one closed section; Sangam Pitch only says in a line what it is doing and, after, what it found at a high level.
- 2026-10-22 · (unmerged) · Secondary research can be started fresh or deleted: `DELETE /api/proposals/{id}/research` (refused while a search runs) removes the brief, asks and every public fact no part cites, derives from or corrected, so a new search can find them again; the card asks before either.
- 2026-10-22 · (unmerged) · The Secondary research card's Search and Start fresh buttons start the search themselves (`POST /api/proposals/{id}/research`, run in the background by `readers.search`), not by a chat message: Sangam Pitch could decline to retry, and a search longer than the chat's stream left no reply. The brief's fetched pages are capped (`max_content_tokens`), a brief that still overflows the context (a PDF fetched whole) is written again with search alone, and a call to a tool it lacks is answered, so long reports no longer leave it empty.
- 2026-10-22 · (unmerged) · Secondary research runs a supervisor that launches one researcher per angle at once, as many as the proposal needs, and the card lists each while it runs, with the sources found so far. `repo.save` locks and writes in one transaction, so parallel researchers never drop each other's facts.
- 2026-10-22 · (unmerged) · Step 2's form card confirms an upload: "✓ Uploaded" with the file's name, "Sangam Pitch reads the form then" until it is read, and the date and number of written questions once it is; a form that is not a PDF or Word file is refused before it uploads, as `form.read` would refuse it in step 5. Recording an upload drops NUL bytes from the extracted text: Postgres refuses them, and the 500 reached the browser as "Failed to fetch".
- 2026-10-22 · (unmerged) · Sangam Pitch reads the public pages and reports Sangam saved for an org, not only its Doc Vault uploads: `read_org_file` replaces `read_vault_document` in the file reader, saved `.md`/`.txt` pages read by numbered line (also in Import's library reader and the funder's documents, and a vault text upload), and readers clear old windows of a long file. Step 2 no longer lists a link with no saved copy. In production 85 saved pages and 22 PDFs had been ticked and refused as "no readable file".

## Media & Signals

- 2026-10-12 · #188 · Tavily news pipeline (`0044_news`, `0045` drops `news_mentions`), one list page, "In the news" on profiles, the `news-brief` Ask skill, an optional verifier agent.

## Performance, deploy and ops

- 2026-09-25 · #33 · CORS ready for Vercel.
- 2026-10-01 · #71, #72, #76 · A GitHub Actions deploy workflow; Vercel's git deploys turned off.
- 2026-10-01 · #77 · `pypdf` locked; production had returned 500 on every route.
- 2026-10-03 · #79 · Only `/ask` and `/import` load the chat runtime.
- 2026-10-08 · #106 · Deploy runs only by hand.
- 2026-10-10 · #148 · Both Vercel functions in `bom1` beside Supabase (warm `/api/funders` 1.2 s → 0.2 s).
- 2026-10-11 · #155 · The frontend starts independent backend calls together.
- 2026-10-12 · #167–#169 · Plan to drop CopilotKit; frontend container restarts; `emit_raw_events=False` (an answer went from 1.69 MB to 107 KB).
- 2026-10-12 · #179 · One backend call per registry profile page.
- 2026-10-12 · #180 · Signed-out reads come from Next's data cache; a cron keeps one backend warm.
- 2026-10-14 · Signed-out cached reads are keyed per deploy, so a new deploy never renders the last one's API shapes (profile pages 500ed after #202).
- 2026-10-16 · Dependabot: `next` 16.3.8 (RCE in `next/og`, image SSRF), CopilotKit 1.75.2 (last on AG-UI 0.0.x), `undici`/`katex` overrides, PyJWT 2.15.1. A `Dependency review` check fails any PR that adds a high or critical advisory.
- 2026-10-16 · CI on every PR: ruff, unit and integration tests (pgvector, migrate, seed), coverage on Codecov (no drop over 1%, 70% of changed lines), and the frontend's lint, types and build.
- 2026-10-19 · langchain 1.4.6, deepagents 0.7.28; `ToolErrorMiddleware` on every agent and subagent, so a tool that raises answers the model with its error type instead of ending the run (#252, #253).
- 2026-10-21 · (unmerged) · Outbound fetches trust certifi plus `app/core/certs/intermediates.pem`, so censusindia.gov.in (which omits emSign SSL CA - G1) can be read; verification stays on, and a test fails a year before an intermediate expires.
- 2026-11-10 · (unmerged) · certifi 2026.10.18 (supersedes #383), which drops the emSign roots over compromised intermediate keys; `intermediates.pem` loses emSign SSL CA - G1 and is loaded only when it holds a certificate, so censusindia.gov.in is refused again, like nrlm.gov.in.
- 2026-11-23 · (unmerged) · A self-hosted deploy to one EC2 instance: `deploy/aws/deploy.sh` checks out a ref, builds both images on the instance and restarts them behind Caddy; domains and keys stay in the instance's `.env`. A GitHub Actions version (`Deploy (AWS)`, via GHCR) is kept for a later phase (`docs/DEPLOY_AWS.md`).
- 2026-10-21 · MIT license. The frontend gets Vitest and its own Codecov flag; backend and frontend coverage are gated and badged separately in the README.
- 2026-10-21 · The README is rewritten for newcomers (127 lines from 449: features, how it works, quickstart); setup and conventions move to `CONTRIBUTING.md`, beside `SECURITY.md`, a code of conduct and issue and PR templates.
- 2026-10-21 · README screenshots in `docs/assets/readme/`: Ask with citations as the hero, then Registry, Funder Match and Scout.
- 2026-10-21 · — · Funder Match, RFP Watch and Media & Signals open with one call, not two in a row: the `/ask` page hands its `/api/me` to `useOrgChoices`. `?org=` is optional on `/api/funder-matches` and `/api/rfps/feed` (the caller's first organisation by name), and the Funder Match list reads in one transaction (`repo.read_latest`).
- 2026-10-21 · #285 · The pool's limits are written down:
  - wait, connect and REST statement timeouts;
  - a checked checkout;
  - counts on `/health`;
  - checkpointer DDL moved from every cold start to `make migrate`;
  - one who-may-do-what table in ARCHITECTURE §8.
- 2026-10-22 · `search_public_sources` checks its hits at once, not in turn (a Pitch search took 10–34 s against Tavily's 2–7 s); Pitch and Import both use it.
- 2026-10-30 · #356 · `STORAGE_BUCKET_SUFFIX`: a local backend writes to `-local` buckets, so its files and proposal drafts never land in, or overwrite, the deployed ones (#307 §3); a backend sharing the deployed buckets from another database warns at boot.
- 2026-11-10 · Dependabot alerts with no PR of their own: `next` 16.4.6 (RCEs in `use cache` and SVG image optimisation), aiohttp 3.14.5, langgraph-checkpoint-postgres 3.2.0, and `@hono/node-server` 2, `graphql-scalars` 2 and typescript-estree's `minimatch` 11 as overrides past CopilotKit's and typescript-eslint's ranges.
- 2026-11-10 · (unmerged) · CodeQL alerts fixed: Pitch's gap, citation and amount regexes run in linear time, its Wikipedia check matches the host rather than a suffix, and the Registry brief strips HTML comments until none is left.
- 2026-11-10 · #360 · `entity_tags` reaches a tag's domain through its parent and grandparent (the taxonomy is domain → theme → sub_theme) instead of walking every tag, and counts programmes in one grouped join; the Registry index uses `entity_tag_domains`, with no programme count. A Registry page over 2,000 orgs: 885 ms → 25 ms.
- 2026-11-11 · #366 · The ten paged lists read through one `fetch_page` and answer through `PageParams.build_page`. Each sorts on a unique id (eight did not, so tied rows could repeat or vanish between pages), a page past the end reports the list's real total instead of 0, and `fetch_page` refuses SQL that does not end in `ORDER BY … id`.
- 2026-11-11 · (unmerged) · #341's last items: `research_counts` finds an entity's runs through three equality joins and two new indexes on `entity_research`'s resolved ids (0057) instead of a `CASE … OR` join; the Registry and both profiles show a loading line at once (`loading.tsx`). At 2,050 entities a Registry page's queries take 15–17 ms on local Postgres.
- 2026-11-11 · (unmerged) · Codecov judges a commit only once all three coverage uploads are in (`after_n_builds: 3`). It used to post the frontend checks before the frontend job uploaded, and `codecov/project/frontend` on #366 stayed in progress.
- 2026-11-12 · #379 · `UTILITY_MODEL` and `SQL_AUDIT_MODEL` default to Claude Haiku 5.5 at low effort, about a tenth of Haiku 4.5's price; the audit and news headlines read the reply's text, since Haiku 5.5 can start with a thinking block (#378).
- 2026-11-17 · (unmerged) · Import's entity-researcher, vault-reader and workbook-reader are built with `checkpointer=False`, so their steps no longer go into `checkpoint_blobs` (97% of its bytes locally); a researcher killed mid-run restarts. A researcher's evicted pages still reach Scout's saved state until #415. The catalog-writer, whose approval card is an interrupt, still checkpoints (#310 step 1).
- 2026-11-17 · (unmerged) · The entity-researcher, workbook-reader and catalog-writer drop their files as they finish, as the vault-reader did, so a page evicted from a researcher no longer joins Scout's saved state or reaches the next researcher (#415).
- 2026-11-17 · (unmerged) · `make checkpoint-sizes [ENV=staging] [THREAD=<id>]`: one saved, read-only query for checkpoint bytes by table (uncompressed and on disk), thread (top level vs subagents) and channel, so before-and-after numbers compare (#416).
- 2026-11-17 · (unmerged) · Each Import turn that finishes sends its thread's running checkpoint size to Langfuse as the `checkpoint_mb` score, so checkpoints growing again show on a chart; a turn paused on an approval is counted by the next one to finish. On only where Langfuse is set (#419).
- 2026-11-18 · (unmerged) · `make prune-checkpoints [ENV=staging] [APPLY=1] [THREAD=<id>]` deletes the subagent checkpoint namespaces of threads idle 6 h and not paused, a dry run unless `APPLY=1`, for the one-off cleanup of Dev (#418). `make checkpoint-sizes` now counts `checkpoint_writes` per channel, where delta channels are saved.

## Tracing and evals

- 2026-09-23 · 5f51ee1, 60340f8 · Langfuse tracing (env-gated); `make smoke`.
- 2026-09-27 · #53 · Conversation-scoped traces; each SQL statement a span under its tool call.
- 2026-10-11 · #156 · Langfuse SDK v4: `sangam_ask` is the trace root, the `answer_audit` score, flush after each run.
- 2026-10-16 · (unmerged) · Ask efficiency M1: evals count tool calls, model calls and tokens per case, fail on `max_calls` budgets, and run as a Langfuse dataset experiment (`ask-golden`, environment `eval`) so runs compare side by side; `make evals K=<case>`; the Better Life Foundation cost case.
- 2026-10-22 · (unmerged) · Chat traces name the caller: Langfuse's user is their email, and tags carry `org:<name>` and `role:<role>` for each organisation they belong to (`role:staff` for staff); Pitch traces add `proposal_id`.
- 2026-10-22 · (unmerged) · Every span of a chat run, not just its root, carries the caller, session, tags and trace name (`propagate_attributes`), Pitch's file readers included, so Langfuse v4 dashboards can sum cost per user and per organisation; the caller's organisations also go in the trace `version` (`FFRH + SeSTA`, `Sangam staff`), the one field Langfuse can group a chart by.
- 2026-10-19 · Import evals count every tool call, subagents' under their own name (`entity-researcher.save_research`), and the two canaries fail on `max_calls`: one sources card, no bulk import, at most two `task`s and three saves (#250).
- 2026-11-20 · (unmerged) · `make audit-review`: `CMD=setup` creates the `answer_correct` score config and the "Ask answer review" annotation queue in Langfuse; `CMD=rerun` re-audits past local turns from their checkpoints as `answer_audit_v2` and queues them, so Score Analytics can compare the audit with a person's labels (#451).
- 2026-11-18 · (unmerged) · One generation per model call: the local image installs from `uv.lock`, each call is named `<agent>/<node>`, cached tokens have one name, and `service.name` is `sangam-backend` (#325).
- 2026-11-20 · (unmerged) · Each change check is one Langfuse trace, `sangam_source_check` (session `source-check-<run_id>`): the judge, page picker, update and grader nest under it, and its output is the decision, the `source_checks` rows saved and any research row the update saved. `traced_job` wraps a job outside any agent the same way; a check from the Scout screen builds the masked client first and flushes after; the person who ran it is the trace's user, and each model call is named `source-check/<step>`.

## Docs

- 2026-09-23 · 4b97d7e, eb84385 · README architecture section.
- 2026-09-26 · #51 · CLAUDE.md made usable for a cold start.
- 2026-10-01 · #55 · Data platform architecture spec and the v3 data model, for review.
- 2026-10-04 · #87 · UI roadmap after Phase 1.
- 2026-10-08 · #99, #102, #119 · Plans: funder consolidation, CSO consolidation, Import update-or-ask.
- 2026-10-14 · (unmerged) · `docs/ARCHITECTURE.md`, this changelog and nested `CLAUDE.md` pointers; then OpenWiki generates `openwiki/` (`make wiki-update`) and ARCHITECTURE.md keeps only the why.

---

## RFP Watch

- 2026-10-15 · #228 · M1: `make calls-pull` reads each funder's calls page (pinned six first) and writes open calls; dead ends print as "Needs a look". UNDP's notices feed is registered permission-only (robots.txt disallows it).
- 2026-10-16 · #231 · M2: open calls are matched to orgs with members by shared domain (`make calls-match`, also the end of every pull); `GET /rfps/feed?org=` returns an org's open and saved calls; PATCH accepts `saved`.
- 2026-10-16 · #232 · M3: the RFP Watch screen in Ask (For you · Closing soon · Saved, search, a theme filter, Save, Not for us, Ask about this call); no longer "Coming soon".
- 2026-10-19 · #246 · M4: Scout runs the pull: a staff-only "Check open calls" task and `run_import_now(sources="funder_calls")` with its own approval card. A re-run reuses only a page the pull itself read, not the report a research call names.

## Code structure

- 2026-11-06 · #368 · Refactor phase 0, dead code deleted: `mcp.py`, its five settings and `langchain-mcp-adapters` (9 packages out of the bundle); `_http`'s unused polite client; `sql_max_attempts`; 8 more functions and classes nothing called. `_filled` now lives once, as `expectations.filled`. `tests/test_architecture.py` fails on a top-level name with no caller outside tests (R6).
- 2026-11-06 · #369 · Refactor phase 1, tools are tools: the save path a route shares with `promote_research` moved out of `catalog_tools.py` to `ingest/catalog_save.py`; `ingest/office.py` and the PDF reader became `core/extract.py`; the staff-lock and save-question middleware moved from `agent/` to `ingest/middleware.py`; the record text Pitch's tools share moved to `proposals/records.py`. Every other import hidden inside a function went to the top of its module; four circular ones stay listed. `test_architecture.py` checks R1 and R2.
- 2026-11-06 · #370 · Refactor phase 2, `agentkit/`: model tiers, the harness and the shared middleware (`tool_errors`, `clear_old_tool_results`, `fallback`, `cheap_summarizer`, `AgUiState`) moved out of Ask's and Import's packages into `app/agentkit/`. `agent/build.py` is `agent/agent.py`, like Import's and Pitch's. The never-registered `download_file`/`read_pdf` tools are deleted; Import keeps its download folder and Tavily search in `research_tools.py`. `test_architecture.py` checks R3 and that a cold start does not load `deepagents`.
- 2026-11-06 · #371 · Refactor phase 3, `ingest/research/`: what a researcher must find and the shape it saves. `research_records.py` (1,105 lines) is split into `finding_types.py` (the per-concept models) and `findings.py` (`EntityResearch`, `Gap`, the summaries); `contract`, `expectations`, `coverage` and `source_guards` move in. The `research_records` ↔ `source_guards` circular import is gone, and R2's `CYCLES` list is down to one.
- 2026-11-06 · #372 · Refactor phase 4, `ingest/reading/`: where a run may read. `access`, `run_sources`, `staff_sources` and `vault` move in, and `sources.py` (the source registry) becomes `reading/registry.py`. Pitch may import anything under `reading/` (R3).
- 2026-11-06 · #373 · Refactor phase 5, `ingest/catalog/`: from the brief to Sangam's tables. `catalog_save` becomes `catalog/save.py` and `records` becomes `catalog/rows.py`; `matcher`, `undo`, `review` and `manual_checks` move in. `promote.py` (1,626 lines) splits into `promote` (entry and matching), `promote_records`, `promote_documents` and `promote_facts`; `writer.py` (1,395) into `writer` (the gate, upserts, ranking, tags), `writer_funder` and `writer_org`. Helpers a sibling imports lost their underscore. `test_architecture.py` caps a file at 800 lines (R4).
- 2026-11-06 · #374 · Refactor phase 6: `app/agent/` is `app/ask/`, so the folder names say which agent is which (`ask/`, `ingest/`, `proposals/`) beside the `agentkit/` they share. Paths in CLAUDE.md, CONTRIBUTING.md and docs/ follow; dated plans keep the paths they were written with.

---

## Not finished

Plans that shipped in part, and what is left. Check here before assuming a plan doc describes the code.

| Plan | Shipped | Left |
|---|---|---|
| `2026-11-03-registry-server-paging.md` | #360, #366 | Every paged list counts all its matching rows on each request (`COUNT(*) OVER ()`), which for funders builds every row's arrays first. A Registry page builds an index of every entity and then queries the page's details again, and the place and theme rules are written twice, in SQL and Python: fold the details into the index's one query. |
| `2026-10-15-rfp-watch.md` | M1 (#228), M2 (#231), M3 (#232), M4 (#246) | The staging exit gates; the design-system sync of the Ask page. |
| `2026-10-11-drop-copilotkit.md` | M1 (#168), M2 (#169) | **#178 removed `emit_raw_events=False`, so raw events stream again** (`core/lifespan.py`). M3 (drop CopilotKit from the frontend) and M4 (from `pyproject.toml`) not started. |
| `2026-10-13-import-researcher-contract.md` | M1–M4 (#194–#197) | M5: backfill KABIL and Axis on staging. |
| `2026-10-13-programme-themes-required.md` | steps 1–4 (#192) | Step 5, `write_funder_tags_from_programs`: PR #172, unmerged. |
| `2026-10-10-list-pages-proposals-media.md` | PRs 1–3 (#151–#153) | PRs 4–5: proposal drafting, section editor, assemble/polish/.docx. No proposals backend. PR 6 superseded by #188. |
| `2026-10-10-page-load-performance.md` | PRs 1, 4, 7–11 | PR 2 closed (#149), PR 3 dropped, PRs 5–6 deferred. |
| `2026-10-09-import-guided.md` | #130 | Its "review follow-ups" list is still open. |
| `features-plans/access/auth-plan.md` | Phase 1 (#74, #92, #97) | Phase 2 (email-domain matching, join requests). Ask's SQL and Import still run on the owner pool (branch `fix/ask-sql-runs-as-caller`, unmerged). |
| `features-plans/roadmap/2026-10-04-ui-roadmap.md` | D1 (#98), B1 (#92) | A4–A10, R1–R6. |
| #503, funder pool worker | queue, loader, worker (unmerged) | An admin screen for the settings and status (SQL until then); Celery is #504. |
| `2026-12-04-ask-research-analyst.md` | (unmerged) native web | Searches are not in Langfuse and show no step in the chat (server tools send no tool-call event); Assam and KABIL need a rerun without the injection probe's rows. |

Plan docs whose status line is out of date (the work did ship): `2026-09-30-supabase-storage.md` (#61),
`2026-10-10-import-for-every-role.md` (#136–#139), and the "Draft v1" docs for #120, #125, #127, #130.
Superseded: `2026-10-04-funder-eligibility.md` (table dropped by `0031`), `2026-10-08-import-storage-picker.md`
(replaced by `choose_sources`), `2026-10-07-funder-matching-in-code.md` (replaced by match-v1).

Unmerged branches with real work: `fix/ask-sql-runs-as-caller`,
`feat/access-check`, `fix/funder-tags-from-programmes` (#172), `docs/proposals-spec`, `docs/funder-match-spec`,
`docs/import-comprehensive-data`, and the graph branches `graphiti`, `graphiti-supabase`, `supabase-graphiti`,
`add-episode-ui`.
