# Architecture

The **why** of Sangam: the shape of the system, the rules that must not break, the decisions behind them and the
known regressions. The **what** (tool lists, routes, tables, settings, file maps) is generated in
[`openwiki/`](../openwiki/quickstart.md) and kept current by `make wiki-update`; each section below links its page.
Source code wins over both. How each piece got here is `docs/CHANGELOG.md`.

**Keeping it true:** a PR that changes a rule or decision here edits this file in the same PR. A PR that only
changes a fact (a tool, a column, a route) runs `make wiki-update` instead.

Contents: [1 System](#1-system) · [2 Backend layout](#2-backend-layout) · [3 Ask Sangam](#3-ask-sangam) ·
[4 Sangam Import / Scout](#4-sangam-import--scout) · [5 Funder Match](#5-funder-match) ·
[6 Media & Signals](#6-media--signals) · [7 Data](#7-data) · [8 Auth, roles and RLS](#8-auth-roles-and-rls) ·
[9 Frontend](#9-frontend) · [10 Models and settings](#10-models-and-settings) ·
[11 Deploy, tracing, performance](#11-deploy-tracing-performance) · [12 Knowledge graph](#12-knowledge-graph) ·
[13 Deeper docs](#13-deeper-docs)

---

## 1. System

```
browser ── Next.js (Vercel "sangam", bom1)
             │  server components ── REST ──────────────┐
             │  /api/copilotkit (CopilotKit v2 runtime)  │
             │        │ AG-UI over SSE                    ▼
             │        └────────────► FastAPI (Vercel "sangam-backend", bom1)
             │                         ├─ /api/*      REST, runs as the caller under RLS
             │                         ├─ /agent      Ask Sangam   (deep agent, Opus)
             │                         └─ /ingest     Sangam Import (deep agent + 4 subagents)
             ▼                                │
   Supabase Auth (Google)        Postgres + pgvector (Supabase, Mumbai) · Supabase Storage
                                 Neo4j (optional) · Tavily (web/news search) · Langfuse (traces)
```

- **Two agents, one backend.** Ask Sangam answers questions over the catalog. Sangam Import ("Sangam Scout" on
  screen) researches organisations on the open web and writes what it finds into the catalog.
- **Two paths from frontend to backend.** Server components call REST; the chat proxies AG-UI through
  `/api/copilotkit`. `AGENT_URL` ends in `/agent`; the REST base is it minus `/agent`.
- **Postgres is the system of record.** The graph and the published briefs can both be rebuilt from Postgres and Storage.

Walkthroughs: [one Ask turn](../openwiki/workflows/ask-turn.md), [one Import turn](../openwiki/workflows/import-turn.md).

## 2. Backend layout

Generated map: [platform](../openwiki/architecture/platform.md).

- **A REST resource is three files**: router, hand-written SQL repository, Pydantic schema, plus one line in
  `api/router.py`. No ORM, so no Alembic. `routes/profiles.py` is the one exception: it composes other routes.
- **Agents are built on the first chat turn, not at boot.** Most cold starts serve a REST call, and two-thirds of the
  import time was the agent stack. A REST module therefore imports agent code inside the function that uses it, never at
  the top.
- **Code boundaries are rules with a test**: `backend/CLAUDE.md`'s "Code boundaries" lists them and `tests/test_architecture.py`
  checks them, one rule per refactor phase (`docs/features/2026-11-05-backend-refactor-plan.md`). R6: nothing in `app/`
  is defined without a caller outside tests.
- **A paged list goes through `repositories/paging.py::fetch_page`, and its SQL ends in `ORDER BY …, <table>.id`**, the
  listed table's own id: without a unique last key, tied rows (two contacts named "Asha") swap between page queries.
  `fetch_page` refuses SQL not ending in an id, but cannot tell a joined table's id from the row's own.
- **The Registry list reads each filter's own part, never a whole index.** `registry_sql` takes the entities each
  part-filter and the search keep (places, tags, SDGs, search text) and `INTERSECT`s them before reading orgs and
  funders: chained `EXISTS` were planned as a loop, 13–46 s on production for a theme in the north-east. Dropdowns count
  those rows on the first page only, the search text is built only for a search, and only the page's 30 are enriched.
  A whole-table subquery is `IN (SELECT id …)`, never `= ANY(ARRAY(SELECT …))`, which Postgres estimates at a few rows
  (76 for 24,181). `make bench-registry` holds it against the old query, per role and filter, with timings.
- **Boot raises when the SQL catalog and the live schema disagree**, on purpose: a catalog that is wrong produces
  confidently wrong answers.

## 3. Ask Sangam

Generated detail (tools, skills, middleware order, prompt rules): [ask-sangam](../openwiki/architecture/ask-sangam.md).

- **The model writes its own SQL**; there are no curated lookup tools. The four removed ones (`search_orgs`, …) were a
  cached query plan, and a worse one: asked about Assam, `search_orgs` returned ten orgs, the model's own SQL found seven.
- **The tool list is pinned by tests.** deepagents adds filesystem tools and a general-purpose subagent with every tool;
  `agentkit/harness.py` strips both, and the next library upgrade is free to add more.
- **The SQL path has four layers** (`docs/SQL_AGENT.md`): the catalog is the allowlist, the regenerated sqlglot AST is
  what executes (never the model's string), a read-only transaction with a timeout, and cited rendering.
- **Ask's SQL runs as the caller**: the executor sets their role and JWT claims after `SET TRANSACTION READ ONLY`, so RLS
  applies, and with no caller it is `anon`, never the owner. The catalog still decides what can be named at all, so adding
  a table to it is a security decision.
- **Tools never raise, and every row is cited.** A raised exception aborts the run; a returned error lets the model adapt.
  An uncited row makes an uncitable answer.
- **The answer audit is a score, not a caveat.** It runs after the answer has streamed and sends `answer_audit` to Langfuse;
  the person sees nothing. 18 of 39 production answers got a ⚠️, and only 2–3 were real (#322). It returns to the answer
  only once its scores agree with hand labels. It judges an answer against everything the answer could draw on: every
  query result and `compare_fit` output in the turn, and today's date; a turn where nothing returned data, or a refusal, is not audited.
- **A new question drops the tool results of the answered ones** (#453, `ClearAnsweredTurnsEdit`), Ask only. The answers stay,
  with their citations, and so do the SQL and `compare_fit`, so a follow-up can re-run a query in one call. The cleared set
  changes only when a question starts, so every model call within a question shares one cached prefix. Edits apply to the
  request, never to state, so the answer audit still reads every result. Pitch and Import keep the 60k stepped clearing alone:
  their later steps read earlier results. Import's researcher clears at 120k instead, once per run, since each
  clearing rewrites its cached prompt, and never clears `research_goals`, the contract its records are checked against.
- **Someone outside every organisation gets `FREE_QUESTIONS` (10) Ask questions in all, no reset** (#314). `threads.questions`
  counts their turns in `claim_thread`; `ask_access` sums every chat they have, under a lock on their `users` row, and
  answers 429 before the agent runs. Every chat counts whatever its id, since the browser picks the id, and the count can't
  go negative, since `authenticated` may insert its own `threads` rows. Staff and members' turns are never counted, so a
  removed member starts at 0. A question counts when it starts, even if the run fails. No new table, by decision: hence no reset.
- **Ask's memory is added per model call, never to state, and `remember` is the one write Ask has** (M6, `0076`
  `ask_memory`). `AskMemory` middleware prepends the caller's rows (an `<ask-memory>` block, which tracing redacts) and, on a
  shared chat, removes `remember` and rebuilds any reply that still calls it. `remember` pauses on `HumanInTheLoopMiddleware`;
  Save, Edit and No resume the run, and one decision is sent per paused call. A resume that only answers it is not metered.
- **Ask searches the web with Anthropic's own `web_search` and `web_fetch`, and decides when.** They replaced
  `public_research`, which searched only from Sangam's labels and found less than Claude with web search on four of five
  research questions. Simple questions made no search in tests. Three things keep Sangam's data in: fetch refuses a URL
  the model built (`url_not_in_prior_context`), so a row cannot be written into a link; the always-hold rule on the web keeps Sangam's results out
  of queries; and a quick scan after a web result anywhere in the thread runs only on a name typed in the latest question. The query itself is the accepted risk: only
  the prompt keeps a row out of it, and it goes to Anthropic's search, not to a site Ask picks.
  Signed-out callers get neither tool, and their prompt says so. `max_uses` binds one model call, so `NativeWeb` takes what
  the question has used off it; the tools stay declared with a floor of one, because the turn's history holds their blocks,
  so a question can make at most one more search per later model call. The basic tool versions only: the
  dynamic-filtering ones run code whose results LangChain drops, a 400. `ASK_WEB=off` is the rollback.
- **An answered question goes back to the API without its thinking or web blocks.** The API checks the latest
  assistant message's thinking against what it signed: dropping a search block beside it moved it up, a 400 on every
  later question (#609), while thinking left out is accepted, and a web answer costs ~3k tokens a call rather than ~17k.
  `ThinkingRefusal` sits inside the fallback, which would resend the same messages to another tier: a changed-thinking
  400 ends the turn in words and is logged.
- **An answer's first lines must stand alone.** They carry the answer and the fact that most changes what to do next, an
  existing grant before a fit score; then the sources, and for several names what each rests on ("Writing the answer"). Staff
  read the opening and had to ask a second time for the evidence and for an existing grant.
- **A web fact is stated only from a page Ask opened.** A grant, amount, grantee, eligibility rule or deadline comes from
  a `web_fetch`ed page; one seen only in a search result is worded "appears in a search result, not confirmed", and a
  listing site is a lead, not the source (`web.md`). Ask opened no page in 376 eval answers before this rule. A quick
  scan's facts keep the quick-scan wording, since a scan reads search results and never fetches.

## 4. Sangam Import / Scout

Generated detail (agents and their tools, middleware, skills, frontend): [sangam-import-scout](../openwiki/architecture/sangam-import-scout.md).

> `docs/INGEST.md` predates #192–#197 and is wrong in places (its header lists where).

- **The person makes every choice but one.** `choose_sources` comes before any read, and `RunSources` refuses a read
  outside it; `run_import_now` and every catalog-writer `promote_research` pause too. The exception is saving a new
  organisation, below.
- **`money_origin` is researched only from a cited source.** Never inferred from the funder's or its parent's country; no
  source means a gap, and a gap never turns a known value back to `unknown`. Cited sources that disagree reset an
  unreviewed value to `unknown`, so a `foreign` finding never loses to a `domestic` one ([FCRA](FCRA.md)).
- **A robots.txt we cannot read has no rules.** A 5xx, timeout or failed handshake reads like a 4xx (`reading/access.py`),
  against RFC 9309's "5xx means disallow all": the hosts that answered 503 were bot shields, and the portals that 503
  outside India are in the source registry, which decides first. A served Disallow is obeyed, a path-scoped source still
  fails closed, and a robots.txt the egress guard refuses closes the host. Chosen 2026-12-16: 803 gaps in 30 days were
  this refusal. Pitch's and Ask's brief readers share the rule through `check_url`.
- **A gap a scanned page blocked is not settled.** Top-ups retry `not_reached` gaps; a `blocked` one waits for a changed
  page, except one a scanned page or the OCR cap left (`contract.rescannable`), since OCR reads it now. One OCR already read
  (illegible, or a gap naming OCR other than its cap) stays settled, so it cannot loop. A page is scanned with under 30 characters, or under 200 with an image
  covering half of it (`extract.scanned_of`), which has a read's OCR only after its blank pages and never ends it.
- **The choice starts ticked, except the Doc Vault.** A run starts from `DEFAULT_SOURCES` (websites and library), and
  staff also get every listed team spreadsheet, ticked once per chat by the choice's owner (`ScoutChat`, `SourcesCard`)
  so an untick survives a task switch. An org's private files are always a deliberate tick; unticking everything blocks Send.
- **A new organisation saves itself; anything a person must judge waits.** `AutoSave` (supervisor middleware) runs
  `catalog/autosave.py` as each researcher returns: a funder or NGO Sangam already holds, a close name, a funder whose parent
  resembles a stored name without matching, or a save that
  leaves the profile under `AUTO_SAVE_FLOOR` (30%, rolled back inside the save's transaction) is held for Review with
  its reason in `entity_research.auto_save`. A close name goes to `catalog/identity.py`: one call on `IDENTITY_MODEL`
  (blank = `RESEARCH_MODEL`), no web, comparing CIN, website, address and parent from public findings only: its reason
  is stored on the shared research row. Only DIFFERENT saves, as a new
  organisation, and only when it differs from every close candidate, not just the nearest; SAME and UNSURE wait. The
  stored records are read first and the model is asked with no connection held. Its verdict is the `identity_verdict` Langfuse score. The floor binds only the automatic save; a person may save a thin profile. A funder's MCA filings are linked before the floor counts, and a pool funder whose filings carry CSR spend lines is not held to it. A chat's funder is: its filer is matched by name alone, which proves less than a pool row named as the filer.
  A funder whose parent Sangam lacks saves without the link: most funder parents are foreign groups (Apple, Canon)
  no run researches, so holding them never cleared.
- **An NGO has no parent.** Only a funder's parent matters (the company behind a CSR foundation); an NGO's research,
  save, Review and identity check carry none. Of 19 NGO "parents" research had saved, most were related parties,
  sister bodies or networks, and the field only ever held one for Review. `orgs.parent_id` stays, unused, until a
  migration drops it; research saved with one still loads. Network membership, many-to-many, is its own design.
  `SCOUT_AUTO_SAVE=0` turns it off. A run with no user does not auto-save; the funder pool saves as its own user (`0069`).
- **The supervisor never reads the web or writes catalog rows.** Researchers read; `catalog/writer*.py` writes, always with fixed
  SQL. The model never writes SQL here.
- **The brief is the record** (`source-archive/entities/<slug>.md`, no table). Every run merges into it by `fact_key`; the
  later run wins unless the earlier source is stronger. Facts no column can hold stay in the brief only. Promotion reads
  the merged brief, not one research row, and every fact ends in a stated outcome — nothing is dropped silently.
- **A brief opens with what Sangam holds, not what the last run did** (`ingest/brief_summary.py`). Code builds a capped
  fact sheet from the merged public findings (no gaps, no process notes, every line with an `[sN]` source id), and
  `BRIEF_SUMMARY_MODEL` (default `UTILITY_MODEL`; `off` for code sentences) only words it. Code checks every sentence is
  cited and every number is on the sheet, and falls back to template sentences otherwise. The result is cached in the
  brief's `sangam:summary` block by the sheet's hash, so a rewrite with unchanged facts makes no call. A private finding
  never reaches the sheet; a private newest row keeps `PRIVATE_NOTE` after the summary and drops the researcher's notes.
  A total on the sheet (recorded projects by year, theme or state, a partner's grants) is added up within one source
  and one fiscal year only, so two sources never count the same project twice; a filed aggregate is reported as filed, never added in.
- **Identity is merged, never picked.** An identity fact is keyed by its source page, so every run's survives (a weaker re-read of
  the same page too, while it adds a tag or alias), and
  promotion folds them into one record (`promote.merged_identity`): lists unioned, each other field from the strongest
  source stating it, at most three themes, and every value or theme left out named in `reasons`. An org record takes the
  tier of the weakest source it carries, so a claimed value never rides in on an evidenced one.
- **Every `amount` is INR; a foreign one keeps what was printed beside it.** A `Money` finding carries its currency;
  `.inr` and `to_inr` return None for anything but rupees, so a dollar figure can never pass as one. A grant, spend or
  programme line converts at its year's RBI average (`core/fx.py`, Table 133) into `amount`, keeps `amount_original` and
  `currency` (0071, any ISO code), and names the rate in `notes`. A currency RBI does not publish (SEK, CHF, AUD…)
  crosses through the euro: RBI's INR per EUR over ECB's fiscal-year mean of units per EUR (`core/fx_ecb.py`, generated
  by `scripts/fx_ecb_rates.py`). No rate for the year, or any other concept, and the figure is held
  with its reason. A foreign band has no year, so `grant_size_*` stay NULL for it. A tax or calendar year is `TY2024`/
  `CY2024` and is filed as FY2024-25 (#492), the source's year in `as_of`; a bare "2024" is still refused.
- **A foreign funder is found again by its registry number.** `funders.external_ids` (0071; `ein` is unique) is matched
  before the CIN with the same same-organisation guard; a number another funder holds, or one differing from the stored
  one, is held, never written.
- **A programme's tags are its owner's too.** Promotion writes each programme's themes, populations and lenses onto
  `funder_tags`/`org_tags` as `role = 'secondary'` (the Registry reads only those), never over a primary one. A programme
  with a description and no theme is saved with a `not_reached` `themes` gap naming it, unless one names it already.
- **The pull skills are the researcher's contract.** Every field ends as a finding or a gap: `save_research` saves one
  left with neither as a `not_reached` gap and names it, and writes their count as the `research_unrecorded_fields`
  score. It used to refuse the save, and in 58 of 60 sampled refusals the researcher read nothing more and sent a
  `not_stated` gap no one had checked. Those gaps alone never send a researcher back (`Saved.worth_a_run`): a
  change check launches a top-up only for a gap a researcher recorded, and that top-up lists them too.
  A `complete` save with any becomes `partial`, a yearly concept with nothing gets one per year (a gap for every
  year is never closed by one), and the brief lists them on one "Not looked for" line per section.
  Constraints never live in skills, because loading a skill is the model's choice.
- **A save is repaired only where nothing is lost, and refused once.** A URL split at its colon, the summary's
  counts and a year on a gap that is not by year are fixed in place (#171).
- **A name is a name, never a note.** An identity finding's `name` and `save_research`'s `canonical_name` become the
  funder's or org's name and its slug, so a note in one ("X (CSR arm; separate trust)", "X (formerly Y)") is refused
  (`rows.note_in_name`): a former or trading name goes in `aliases`, the note in the summary. Bracket keywords match
  lowercase; a few may open the brackets with a capital ("(Now Y Limited)", "(CSR Arm of Y)"), never in all caps, so a
  branch, a unit, an acronym or a title-case name ("(Delhi Branch)", "(NOW)", "(Parent Teacher Association)") stays a
  name. A `canonical_name` refused this way counts toward moving the run to `MODEL`, like a save refused for its content. A
  stored finding is never refused, so research saved before the rule still promotes; aliases are not checked.
- **Code checks the shape; a model judges the quality, as a score.** `record_findings` validates each finding, gap and
  unplaced fact on its own, drops (and names) unknown keys, and refuses only the bad items, so only those are sent
  again. The draft lives in a ContextVar beside `snapshots.COLLECTED`, outside the messages, so summarisation and
  cleared tool results cannot lose it; a crash loses it, as it lost everything before. `save_research` merges into
  today's row (`brief.merge_findings`, `snapshot_ids` unioned), so a short re-run no longer needs a shrink refusal or a
  `replace` flag. A fact sent again from its page replaces the earlier copy (a contact is keyed by its quote too, since
  one page lists a mailbox and a helpline); the reply names a replacement whose values changed, so two facts under one key are not lost in silence. A save refused for a finding takes that finding out of the draft, guard refusals included, so its fix is not a second copy. A refresh's `updated` notes stay while the row still holds their facts. A save of the other kind replaces today's row only when it holds findings of its own.
  Only a refusal for what a save contains counts towards `MODEL`. The Haiku rubric that gated each save was removed: it sent correct saves back ($0.27 on `c2b6973d`).
  `ResearchJudge` scores correctness, completeness, relevance, consistency and source quality to Langfuse, from public
  findings only, and never retries. It reads the row as saved, merged with today's earlier one, and runs in the
  background, so the researcher's return never waits on it; the hook's Langfuse run is taken before, since it has ended by then.
- **A funder's source is classed in code, not by the researcher (#512).** `research/source_class.py` stamps every
  finding with `source_class` from its URL: 1 a filing or official record (`.gov.in`, `.nic.in`, a registry entry
  marked 1), 2 the funder's own or its parent's site, a staff sheet or a partner's own report, 3 anything else,
  so an unknown host is never trusted. For a funder, a class 3 value is kept but answers no field, closes no gap,
  loses to an official copy, and shows as "third-party only" in coverage and "Claimed" on the review card. Promotion
  saves it marked (`0075`): fact rows carry `source_class`, and `funders.claimed_fields` names each field only a third
  party gave, with its host. A class 1 or 2 source replaces a class 3 value without asking; a class 3 value never
  writes onto a row another source wrote (`writer.by_class`), never vouches for a website as the funder's own
  (`vouched_sites`), and a CIN it put on one funder moves to the company an official source names. Wikipedia never supports a money field and gives an identity only its name,
  founded year, parent and aliases. One deny list (`core/untrusted.py`) serves Import, Pitch and the gap search. NGO
  findings keep the `evidence_tier` path; M2 extends the classes to other funder types and bulk tables.
- **Research again reads only what is new.** `read_page` fetches and fingerprints every page, but a version a saved
  research row of the same entity already read (`source_snapshots` joined to `entity_research.snapshot_ids`, on the
  slug `research_goals` matched) answers `ALREADY READ` with the date, not its text; a second `read_page` in the same
  run sends the text, so a researcher who needs it for an open item is never blocked. Another entity's researcher, or a
  first research, always gets the text, and so does a page only a `wrong_entity` run read. `fetch_document` says the
  same in its reply. A host that timed out twice in an hour is not asked again (in memory, shared by every run on the
  instance, so the window is short; a restart forgets it), and a document gives up after 30 s with
  no bytes, not 120 s, because NSE held nine reads for 8 minutes in `7925d873`.
- **Research on a later day is a top-up only when `check_changes` says so.** Its NEXT line names the slug, the
  supervisor's task passes it on, and `research_goals(top_up=<slug>)` reads that slug's newest row; without it a run
  is a full research, as after a redesign, and builds on no earlier day. The slug is never taken from a name match no
  model saw: one matched "Infosys" to Infosys Foundation's research. A top-up's goals are the newest row's open gaps
  and the fields no saved row answers (`contract.holes`, over the merged findings, so a fact a refresh removed
  answers nothing). `save_research` lets those findings answer the contract (`unanswered(..., held=)`), so a run that
  filled two gaps is not refused for the 26 fields it never looked at. A first save today starts from the newest
  earlier row's gaps less those this run answered and those recording Sangam's own failure (a full disk, a
  staff file nobody chose: `contract.ours`, offered for retry when a run starts but never a reason to start one, and never carried as settled); an every-year gap of a yearly concept is spread over the years its
  run asked (`contract.spread`), so a new year is asked again. The private findings of that row are carried, as a
  refresh row carries them, since promotion reads them from the newest row only. A top-up that found nothing saves
  `partial`, since `complete` needs findings of its own. `check_changes` still matches by slug or one name inside the
  other on whole words, never by trigram similarity (which matched "NRL Foundation" to Piramal), and says when the
  match was by name.
- **Research again starts with the free change check.** For staff with the web open, the supervisor calls
  `check_changes(name)` before launching anything: `refresh/service.run` at free depth (fetch, fingerprint, diff,
  evidence; no model), recorded as a `source_check_runs` row like the screen's, plus the saved research's open items.
  Its NEXT line decides, with no question to the person: a top-up researcher runs only for what a new run can fill
  (fields never answered, a new year, gaps `not_reached`), since a `not_stated` or `blocked` gap was already tried;
  with none, no researcher runs. Changed pages are named in the report with `/import/check/<slug>`, whose update reads
  only what changed; a redesign is a full research. When no source could be opened it is a full research too, and
  when some could not, the research is never called current. A check already running ends the tool's turn rather than
  inviting a retry, and a stopped turn marks its run `cancelled` so it does not block checks for 30 minutes. It fetches pages itself, so `ChosenSources` refuses it before `choose_sources` is
  answered or when public websites were not ticked. HCL's check took 8 s for 18 sources.
- **A metric's period has four shapes**, because it is part of the metric's key: `FY2024-25`, `CY2025`,
  `cumulative to <date>`, `as of <date>` (`rows.shape_period`). A save rewrites an exact match and refuses the rest;
  research read back for promotion (`STORED` context) is rewritten the same way but never refused, so a rule added
  later never strands what was saved before it (#200).
- **A subagent inherits no filesystem limits.** Each one carries its own `filesystem(...)` middleware, or it gets all
  eight tools, including writes to real disk. A test walks the compiled subagent graphs.
- **One name matcher for every entity.** `catalog/matcher.py`'s `name_score`/`by_name`/`pick` decide whether a name is one
  Sangam holds, after the exact, identifier and website steps: words weighted by rarity, linked at 0.85 with a 0.08 lead,
  proposed from 0.4. A foundation or trust never matches a name without one, nor one number another, a name that
  shares only one word beyond the generic ones (India, Foundation, Trust...) is only proposed unless its words are the same
  in the same order, and a funder filed under a different company's CIN is only proposed. A new matcher calls these rather than its own normaliser; why not
  Splink is in [the design note](features/2026-12-11-entity-matcher.md).
- **Geography is a closed list.** The matcher never creates a place; a weak near-match is held, not guessed.
- **A partner line links to an org by its CSR-1 first, then its name.** At write time `_partner_org` tries the line's
  `partner_csr1` before the name. Later, `catalog/link.py` links a line to the org that *alone* holds its CSR-1,
  else to the org `resolve_org` would merge it into (`MERGEABLE`); a tie or a mere proposal stays unlinked. It runs
  for the org a save writes, and over every line with `make link-partners`. An org's own partner finding adopts the
  funder's unlinked line in its name (`same_name`) that year rather than write a twin of it. CSR-1s compare as letters and
  digits only (`csr1_key`). A line and an org that carry differing CSR-1s never link by name: they are two
  organisations of one name (#556). `make link-partners APPLY=1` runs under a promotion, so Undo reverses it. MCA matching (`mca.matched`) keeps
  linking on one shared word (`one_word_links`), since an unlinked funder's filed lines are deleted by the next apply.
- **Undo replays `catalog_writes` newest-first**, and refuses when a row has changed since. A `funder_activity` delete is logged too (0080), so the line an MCA filing replaces comes back; a save's theming runs after it commits, under the same promotion, so it is undone first.
- **Tools run on the owner pool**, so each checks `chat_scope` itself; private findings are stripped for non-staff.
- **Scout is for staff and stewards only.** `require_scout` refuses everyone else (403) on the `/ingest` agent route
  and every `/api/ingest` route, before a thread is claimed; the sidebar link and `/import` are hidden from them too.
- **A redesign means a full pull.** When a funder has at least four sources and more than half of them lost most of
  their old text at once (`REDESIGN` in `refresh/decision.py`, counted after the diff stage), the site was rebuilt,
  not updated; a new footer year on every page, or one edit on a one-page funder, is not a redesign: the judge is
  skipped, every source that differs counts as changed, and the decision is a full pull rather than a partial refresh.
  Judging page by page would cost a model call each to learn what the full pull rereads anyway.
- **A refresh is a draft until a person saves it.** `REFRESH=1` saves the delta as a new `entity_research` row and
  never writes the catalog itself; it reaches the catalog only when someone saves it in Review & save, like any other
  research.
- **A superseded fact stays out of the brief.** A refresh that removes a fact lists it in `supersedes` (`0060`) by its
  key and source, and `brief.merge_findings` drops that source's copy from every older row, so a later merge cannot
  bring it back; a copy cited from another source was not rechecked and stays, even one a stronger copy displaced
  earlier. An update supersedes only a fact with its own key, so a page rolling over to a new fiscal year adds that
  year beside the last. This holds for the brief only: a fact already saved to the catalog stays there until someone
  removes it.
- **A refresh moves only the baselines it read whole.** A source whose diff or text was cut for the question, or that
  did not fit in it, keeps its old version, and dead sources take only the room left. The refresh row carries the
  newest row's versions forward for every page it did not reread, so promotion archives the version that was read.
- **A partial update reads off the funder's site only for an open gap.** A full change check searches the web for each
  `not_stated` or `blocked` gap (at most five; `not_reached` waits for a full run), skipping its own site, social
  media and the registry's aggregators and media, and not at all when no website is recorded. At most five picks are
  read (`MAX_PICKS`). A page read that way (`source_checks.status = 'gap'`) may only `add` a fact that fills its gap,
  year and field included: `delta.apply` refuses any other add and any update from it. A gap closes only when a saved
  finding fills it, never on the model's word alone. Gap pages never join the baseline, so a partner's page is never
  rechecked as if it were the funder's own, and a later check skips the ones read before, and any version of one the
  update already read. A programme's field gap is never searched, since only that programme, already held, fills it;
  an `unknown` value answers no topic gap, and a yearly gap never reopens a year the record holds. A fact whose
  sentence is still on its own page is never removed, whatever a gap page says.

### Funder data refresh (`make csr-funder-data`)

- **Four steps by default, in order, each runnable alone** (`app/ingest/funder_data/csr.py`, `STEPS=`): MCA figures and
  lines, activity themes, filed-sector themes, then Funder Match, since match reads all of them. `STEPS=load` reads a
  new workbook first; the data then lives in the table, so it is not a default step. Run by hand for now; a schedule
  belongs to #513. A dry run writes inside a transaction it rolls back, so its counts are the apply's.
- **The workbook is loaded whole, then matched** (`funder_data/mca_load.py`): every company's filed project lines go into
  `mca_csr_lines` (0079), public and catalogued for Ask, a year at a time across every sheet it runs on; a year whose rows hash the same
  is skipped, a changed one is replaced whole. Each line cites as `[mca:N]`. A new year's file is loaded with `STEPS=load YEAR= FILE=`, then the other steps run.
- **A company is matched exactly first, then by name score** (`mca.matched`): the exact spellings run as before, and only
  the funders and companies that left untouched go through the shared matcher's bulk entry point (`matcher.link_names`,
  link at 0.85 with a 0.08 lead), which scores each name as `by_name` does: a name in another script, or of legal words
  alone, is only ever proposed (`never_links`), never linked. A near spelling never adds to a funder matched exactly, and a foundation held back from its
  parent's filings is not matched to them by score either. `OUT=` writes `mca_fuzzy.csv` for a person to read.
- **A matched funder's project lines become its spend lines** (`source_key = 'mca_csr'`), with their Schedule VII clause
  and state. Match counts one source a year: IATI, then MCA, then research (`ONE_SOURCE`).
  The filing replaces a line another source holds for the same project, place and year (the unique key spans sources);
  lines a later load dropped are deleted. A negative outlay is not stored.
- **A funder save links its filings too** (`mca.link`, in `catalog/save.py`): the companies whose names are near the
  funder's (pg_trgm) go through the same match, then every spelling those companies filed under is read, and
  only that funder is written. It runs in a savepoint, so a failure
  never fails the save, and the filed sectors are synced after it. Once the save commits, its new lines are themed
  (`themes.run` for that funder, `research_model`, up to `THEME_SECONDS`); a failure or timeout leaves them to the next run.
- **MCA figures win unless they conflict badly** (`mca.decide`): a gap is filled, a figure within 2x or off by a unit
  is replaced, anything else is held back for a person (`OUT=` writes them). A company two funders claim, or a
  foundation matched only to its parent, is skipped. An existing row keeps its own source columns; `notes` say what MCA filled or replaced.
  Later research for that year keeps the note and asks before overwriting a figure. Each apply is a logged promotion (`undo.start`), so staff can undo it.
- **Themes come from the database's own tree**, so a code the model invents never resolves. An answer outside the
  line's domain replaces a domain read only from the filed clause, and an Import never puts a filed clause's domain back over
  one read from the line's text (`keeps_classification`); against a domain from research the line is noted no fit. A line it can place only in a domain keeps
  that domain ("domain only") and Match reads it at that grain; the catch-all "others" counts as no domain. `REASK=1`
  asks the no-fit lines with no domain or only the filed clause's once more. A line's filed sector (its Schedule VII clause, or the DAC sector an IATI
  activity names) goes with it as a hint that settles a theme, never a sub-theme alone; a themed line still counts toward
  its clause. Lines sharing a project, partner and sector are asked once. A line it cannot place is noted and not asked
  again (one placed without its sector is asked once more with it). Confirmed lines are never touched, and
  funder tags it adds are `secondary`, inferred, `tagged_by = 'activity-classifier'`.
- **Filed spend decides a funder's themes; research fills the gaps** (`funder_data/themes.py`, #590). The retag keeps a
  theme or clause at 5% of the funder's themed India spend (by amount when every line is priced, else by line count),
  counting a research line only in a year with no MCA filing; opaque lines are outside the base. A research tag the
  filings contradict becomes `role = 'stated'` (its earlier role kept in `note`, restored when spend backs it): shown on
  profiles, never read by Match or the focus list. MCA judges alone; IATI and 990-PF judge from a pool with research
  grant lines and partner themes; under 3 themed lines or half the spend themed, nothing is judged. Staff tags, the
  retag's own and tags with no clause path are never touched.
- **Research tags a funder's theme only from evidence of its work**: a programme, project, partner or a page that
  describes what it funds. A CSR policy's list of focus areas or Schedule VII clauses gets no tag; it becomes a
  `not_stated` gap that counts the areas, so an unfiled funder with only a policy list has no themes for Match
  (theme unknown, not zero). The rule is in the `funder-intake-research` skill (§11), `Tagged.themes` and the
  `_TAGS` themes note.
- **A dry run never pays the model for the whole catalog**: it counts the lines, and asks only with `FUNDER=`.
- **Filed sectors stand in only while a funder has no theme of its own** (`funder_data/sectors.py`): the MCA sectors on
  its pool rows become clause tags (`tagged_by = 'mca-filed-sector'`), never a sub-theme, and are deleted once research
  or a line Match reads (India, grant) gives it a theme (a domain alone, on a line or as a research tag, does not); research naming the same clause takes the row over. `sync` runs
  when a pool row is linked to its funder (`queue.finish`, a Review save) and on a funder save; `OUT=` lists the
  funders still with no theme or place.

### Funder pool worker

- **One process researches the pool, and the settings rows are its only switch.** `app/ingest/pool/worker.py` rereads
  `funder_ingest_settings` every minute: a disabled category claims nothing, `max_parallel` and `daily_cap` bound it,
  and `min_csr_spend_cr` is the floor. Claims are `FOR UPDATE SKIP LOCKED` in `priority_override NULLS LAST,
  rank_in_category` order; a lock older than `lock_timeout_min` goes back to pending, or failed after `max_attempts`.
- **Jobs are asyncio tasks, not threads**, because the psycopg pool and Scout's graph belong to one event loop.
  The whole process runs at most `POOL_MAX_JOBS` (default 2) at once, whatever the categories' `max_parallel` add up to:
  one job peaked near 940 MiB, so `POOL_WORKER_MEM_LIMIT` (default 2g) rises with it, about 1g a job. A category's
  `max_parallel` defaults to 5 (`0067`), so on one machine `POOL_MAX_JOBS` is normally the limit that binds.
- **`done` means saved as a funder, and always carries its `funder_id`; Scout's automatic save decides which.** The worker
  runs Scout as the pool worker's user (`job.WORKER`, `0069`) and links the `entity_research` row to the row's
  `ingest_runs` entry. A new funder is saved and its id goes on the row. Research held, or saved as something other than a
  funder, is `not_saved` (`0074`), with the reason in `last_error`; saving it from Review makes the row `done` with that
  funder (`catalog/save.py`, found by the row's `research_slug`), and undoing that save makes it `not_saved` again. A funder
  already in Sangam is `skipped`, unless it is still a placeholder and the row was loaded to fill it
  (`signals.research_existing`): then the row is researched, and its own research, once it found the funder, is saved
  onto that placeholder by the job (`autosave(..., stub=)`), since Scout's own save holds it as already in Sangam. A
  CIN already on another funder, or research that did not find the funder, is `needs_review`. Only a researcher that saved counts, and research for other entities with none named for the row
  never gives it a CIN or a funder. "Named" is the shared matcher's spelling (`name_words`): Ltd and Limited,
  case and punctuation aside, and a trailing bracket against none; "Acme Group", "Acme Foundation", "Acme Inc", two
  different brackets, a bracket naming a parent, or a non-Latin name spelled otherwise never is.
- **A close name is asked of the model before research** when the pool row has a CIN or website to compare, on its
  name, CIN, website and parent against each candidate (`job.same_or_not`, `identity.against_all`): SAME is `skipped` with that funder, DIFFERENT from every candidate is researched,
  anything else is `needs_review`. With neither to compare, a pooled MCA filer with recent spend is researched when every
  candidate filed an MCA return for the latest year or was researched by the pool from one (`separate_filers`): two filers
  in the same year are two companies, while a candidate with no latest-year return may be the same one renamed and stays
  with a person. Otherwise the names alone are asked (`identity.name_only`, one call over every candidate:
  same, related, different or unsure): only "different" at confidence 0.9 or more is researched; a name is never
  linked on its spelling, and any other answer waits with its reason, naming the candidate, in the queue item's `notes`.
  For an NGO (`table="orgs"`) the prompt is the NGO one and the call carries the list's state and CSR-1 and each
  candidate's state, address and public numbers; 0.9 was set on funders and is re-measured on the NGO pool's first trial.
  The answer is written to `resolution_queue` as accepted or rejected with the reason,
  as a reviewer's would be; a reviewer's own answer is never asked again. Answering a parked close name puts every pool
  row of that name still parked back to `pending` (`answer_queue`), since the worker claims nothing else, and gives
  back the attempt that claim spent.
- **The request says what the row already holds** (`worker.request`): CIN, aliases, parent, IATI id or EIN, and for an
  MCA filer its three-year average spend, MCA themes and last filed year. It tells the researcher that the statutory
  yearly figures come from MCA data, not mca.gov.in or csr.gov.in, and that no staff file is chosen, so neither is a gap
  or a reason for `partial`. Those years, themes and Funder Match come from `make csr-funder-data` after a pool batch:
  dry run first, then `APPLY=1`, since its `themes` step calls a model.
- **The worker keeps its own disk clear.** A download's local copy was never deleted, and runs share
  `DOWNLOADS_DIR`, so each tick deletes files older than `DOWNLOADS_MAX_AGE_MIN` (60; at least 30, a run's cap) rather than
  a finished run's own; below `POOL_MIN_FREE_DISK_MB` (2048) free it claims nothing. A full disk read as a missing
  document in every source, so `download()` returns it as the server's fault, never a gap (#558). A download's name starts with
  8 hex of its URL's hash and is written aside then renamed in, so two sources' `report.pdf` stay apart and a run
  reading the same URL never sees half a file; the archive drops the prefix and keeps the publisher's name. Only the
  worker prunes: the backend's own downloads wait for #513.
- **A PDF is read in a child process, with a deadline.** `core/extract.py` runs `core/pdf_pages.py` (pypdfium2) as
  a subprocess for each file, since PDFium is not thread-safe and a file that hangs it must be killable: past
  `PDF_SECONDS` (60) it raises `PdfTooSlow` and the reader replies with an error instead of holding the run; the same
  file version and page range is not tried again. A change check turns `PdfTooSlow` into "unverified", never a
  fingerprint of the bytes, which would never match a text baseline, unless the bytes are the very ones a long report's
  baseline hashed, which is unchanged; a research save records it by its bytes, which a
  check equally slow to read it calls unverified. A research save hashes every document afresh rather than reusing the
  hash stored for the same archive key, so a hash from an older PDF engine moves on. A page-range read extracts only those pages, so a long report's pages 10–12 stay cheap.
  Pitch cuts a funder's form to its first 100 pages through the same child (`first_pages`), so pypdfium2 is the
  only PDF library and is never loaded in the server's own process.
  A download stops at `MAX_DOWNLOAD_MB` (100, refused up front by `Content-Length` when the server sends one). It is
  `storage.MAX_ARCHIVE_BYTES`, the one limit every bucket holds (0083) and every upload and download takes by default,
  so whatever is read is archived and its facts can be re-checked, and no reader caps a bucket below what it holds.
  Past `DOWNLOAD_SECONDS` (90) only a trickle under `MIN_KB_PER_SECOND` (20) gives up, and every download ends by
  `DOWNLOAD_LONGEST` (600 s), so a slow but steady government site still delivers a 10 MB report. Both are errors, not
  timeouts: a big file from a working host must not count toward `SLOW_AFTER` and block the host for `SLOW_FOR`.
- **A scanned page is transcribed when it is read, never at download.** `read_document_pages` treats a page with under
  30 characters of text as scanned and sends up to 10 such pages a read to `OCR_MODEL` (default `RESEARCH_MODEL`;
  `off` or a `compat:` tier turns it off), rendered in the PDF child as greyscale JPEG at 150 dpi, 5 at once. Each
  transcription is kept in `source_snapshots.ocr` (0084) under the file's bytes hash, not its text hash, which ignores
  scanned pages, so the same file from any URL is never transcribed twice; a file with no snapshot is transcribed but
  not kept. `OCR_MAX_PAGES` (30) caps new pages per researcher run; past it a page reads "scanned, not read" and is a
  `blocked` gap. `find` transcribes a file only when at least half of it is scanned and all of that fits what the run
  has left, else it lists the file's bookmarks; a few blank pages in a text report are left unsearched. Pitch's readers share the tool, each reader run with its own `OCR_MAX_PAGES`. A page is kept only on the
  snapshot of its own scan, and a render that fails gives its pages back. A record keeps
  model, prompt version and tokens, and a `check` slot for a totals check that is not built.
- **A search outage pauses the worker; it never researches blind.** Tavily's client returns an error as a result, so
  `search_public_sources` reports `search failed: …` and counts it in `reading/search_health.py`, shared by every run in
  the process. After 10 failures in a row (an empty answer or a bad query, any other 4xx, is not one) the worker claims nothing: an outage is re-tested at 5 min, 15 min, then hourly;
  a spent plan or bad key (401/432/433) waits for a restart. A row whose research ended while search was down and saved nothing goes back to
  `pending` with its attempt, once; put back again it is charged, so a partial outage ends at `max_attempts`. Nothing notifies anyone yet; the worker's log says why it paused.
- **The loader never resets progress.** A rerun of `make pool-load` updates name, rank, score, spend, signals and
  export version only; status, `funder_id`, `cin`, attempts and locks are the worker's.
- **The pool is not Ask's.** `funder_pool`, `funder_ingest_settings` and `funder_pool_status` are in `KNOWN_EXCLUDED`;
  the view reports `funders.fetched_at` (funders have no `updated_at`).

### NGO pool worker

- **The funder pool's worker, run from another `PoolSpec`** (`app/ingest/ngo_pool/`, `ngo_pool`,
  `ngo_ingest_settings`): same claims, caps, outage pause and loader rules, its own process (`--profile ngo-pool`).
  Its tables are in `KNOWN_EXCLUDED`, like the funder pool's.
- **An NGO in the Registry is linked, not researched.** `resolve_partner` on the list's name and CSR-1: a CSR-1 one org
  holds, or a mergeable name, links that funder's lines (`link_lines`, undoable as one promotion) and the row is
  `skipped` with the org. `skipped` always means linked.
- **A person's answer outranks a name, never a CSR-1.** An accepted queue card links the row to its org and also the lines
  carrying the row's CSR-1 (`link_csr1`), which the matcher declines when the org holds another; a CSR-1 one org holds
  wins over the card. An org of the same name holding another CSR-1 waits on a card; one a person rejected is parked
  for a person, since Scout's save would merge it into that org.
- **Names alone only reject.** A close name goes to `identity.name_only`; "different" at 0.9 or more is researched,
  anything else waits for a person. A new NGO is researched by Scout and saved as `done` with its org.
- **Save and undo keep the row true.** Saving its research from Review makes it `done`; undoing the save that made its
  org puts `done` rows back to `not_saved` and rows linked to that org back to `pending`.

## 5. Funder Match

Generated detail (criteria, points, tiers, saved runs): [funder-match](../openwiki/architecture/funder-match.md).

- **Judged in code, not by a model.** Two model-judged versions came first and were removed for running ~35 open-ended
  queries per subagent. A rule change is `rules.py`; a point value or tier is `rubric.py`.
- **Unknown is not zero.** An unknown criterion leaves both earned and possible points; a funder sharing no place and no
  theme gets no score. A score shows "judged on N of 100". One exception, set in the v3 design: a funder with no
  recorded place scores 0 on geography, and the card says so.
- **match-v5 has six criteria, out of 100**: theme 35, geography 30, population 5, relationship 10, funding size 15,
  capacity 5. Eligibility is a check that earns nothing and is never a verdict. Strong needs 75 and 65 judged points.
  Design and numbers: [2026-11-30-funder-match-v3](features/2026-11-30-funder-match-v3.md).
- **Geography follows the money.** A funder with spend tied to a state is judged on that spend: a shared district or
  state earns by its share of the funder's placed spend, so a token project earns 0 (and still shows as shared), and
  PAN India earns 5 only at 20% of it. Its stated `priority` places score at full points; its other stated places are
  not read, since they restate the spend without amounts. Without such spend, stated places score at 0.6 × breadth.
  Design: [match-v4](../features-plans/funder-match/2026-12-11-match-v4-spend-places.md).
- **A funder without a filing is judged on presence.** With no `mca_csr` or `iati_d_portal` spend, its research lines
  are not its whole spend, so a share means little: every place it names or spent in counts as presence, scores v3's
  points through `_by_place`, and is discounted only for breadth. The better of that and v4's result wins, so none
  scores lower. A quick-scanned funder keeps v4's rule: its filing is unknown, not absent. A theme-fit unfiled funder
  with no place keeps 0 on geography (theme alone never ranks) and carries `look: place_unknown` in `card`, a pointer
  that changes no score; Funder Match lists those under Place unknown, and drops the Low card.
  A US foundation's 990-PF grants (`irs990pf`) count as presence too: their place is the grantee's address, not where
  the work ran, so a share of them would read as spend in Delhi, Mumbai and Bengaluru.
  Design: [match-v5](../features-plans/funder-match/2026-12-12-match-v5-non-filed-funders.md).
- **Theme compares the taxonomy tree**, not Darpan's sector tags; the grain shared and the funder's focus set the points.
- **A described organisation gets statuses, never a score.** `compare_fit` with places and themes instead of an
  `org_id` judges what was typed: a place and three themes would read 100/100 strong, so the reply shows no number or
  tier, relationship is unknown rather than 0, and credentials are not asked rather than missing. With no org to check
  a steward against, it reads funders as the caller under RLS, never the owner.
- **Hiding a match is team-wide** and keyed by org and funder, not by run, so it survives a re-run and can be restored.
- **CSR-1 follows the money, not the funder's type.** It is a check only when `funders.india_csr` is true; NULL is a
  "Not judged" line for a corporate or untyped funder (any other type is not asked), and Pitch step 1 asks it on
  the same terms but a No stops the proposal only when `india_csr` is true. A US
  company foundation is `csr_foundation` with `india_csr = false`, so it is never asked.
- **FCRA follows `funders.money_origin`, which is provisional.** `foreign` or `mixed` adds the FCRA check; `unknown` is a
  "Not judged" line, never a pass; Scout sets it only from a cited source, never from where the funder is based
  ([FCRA](FCRA.md)).
- **A saved run is written by the people responsible for the org** — staff, or the org's admins and stewards — and no
  role may update or delete one.
- **A saved run keeps only what Funder Match lists.** Strong, medium and Place unknown rows are saved, each with the
  run's tier counts in `card.run`; weak and unscored funders were 80% of the table and no screen showed them, and Ask's
  `compare_fit(org_id, funder_ids)` judges any of them live. `run_and_save` then prunes the org to its latest two runs
  per rubric (the score change needs the one before), as the owner; a failed prune is logged, never fails the run.
- **Anyone signed in may run `compare_fit` in chat.** Staff and the org's admins and stewards read as the owner; anyone
  else reads as the caller under RLS, so a hidden funder or an internal line (`is_public = false`, staff-only) never
  reaches them. Their score can therefore differ from a steward's, lower or higher: a funder whose only Assam spend or only line to
  the org is internal reads as no Assam spend, or no relationship, and a hidden line in another state raises the share
  of the rest. Privacy wins over parity, by decision. Someone outside the org has "not recorded" credentials left out,
  since one they cannot see may be private, and a shown shortfall is marked as read from visible papers, with no action
  to raise it; the reply's header says both.
  The two quick scans stay for staff, stewards and admins, since each spends Tavily and model calls.
- **Ask answers from the saved run, and nothing refreshes it but a person.** `compare_fit(org_id)` reads the org's
  latest run under the current rubric, of any age, and says its date; only staff, stewards and admins get it, since
  it was judged on every record, and anyone else, or a run it cannot use, is judged live, since loading every funder's spend took most of the 5 s limit on production. A run goes stale until
  someone presses Run or a big load is followed by `make match`; a nightly run was rejected for ~570k rows a night.

### RFP Watch

Plans: [2026-10-15-rfp-watch](features/2026-10-15-rfp-watch.md), [2026-10-19-rfp-watch-scout](features/2026-10-19-rfp-watch-scout.md).

- **Supply is a fixed pipeline, not an agent** (`app/ingest/calls/`, `make calls-pull`): per funder, one search of
  its own domain, a Haiku pick of one page, a Haiku extraction, and `writer.write_rfp`. Every page passes `check_url`
  first, so robots.txt and the source registry decide, as in Import.
- **The pinned list is read first and never skipped** (`calls/pinned.json`); a dead end there is a "Needs a look"
  line, and its `note` records what a person found, so it is not rediscovered each run.
- **No column of its own.** A call goes into `rfps`, `rfp_locations` and `rfp_tags`; a re-run reads a funder's
  page again from the newest call *the pull* wrote (`extractor_version` = the calls prompt's), so a page that held
  no call is searched afresh, and a call Scout's research wrote, which names a report, never becomes the calls page.
- **Only a call with a future deadline is written.** Past and undated calls are reported, not stored.
- **Scout starts the pull; it doesn't do it.** `run_import_now(sources="funder_calls")` is the news pull's shape: no
  `choose_sources`, no researcher, one approval card naming the funders, then `calls.pull.run`'s report. No new tool,
  subagent or interrupt, so Scout's tool set is unchanged. Staff only (`staff_only`). The CLI stays for staging.
- **A call reaches an org through a shared domain, in one SQL insert** (`repositories/rfps.py::flag_matches`):
  both sides' tags roll up through `tags.parent_id` to a `domain`, and only orgs with members get rows. No score and
  no match rubric: a call says little about place, size or eligibility that a person can't read faster on the card.
- **Rows exist before anyone acts**, because `rfp_matches` RLS allows UPDATE only; Save and "Not for us" are an
  update to `saved` / `dismissed`, open to the org's members and admins and staff.
- **`rfp_matches.status` belongs to the NGO**; matching inserts with `ON CONFLICT DO NOTHING`, so a re-run never
  changes it. A saved call stays in the feed after it closes.
- **The screen asks the server once per org** (`features/ask/views/RfpWatchView.tsx`): the buckets, search and theme
  filter all narrow that one feed in the browser, and the buttons show only when `can_act` says RLS would allow them.
  "Ask about this call" fills a new chat's composer and sends nothing.

### Proposals: file readers

- **A ticked file is either the org's upload or a public page Sangam saved about it.** Step 2 lists every `documents`
  row linked to the org, and most are Import's archives (`source-archive/`, `.md` pages and PDFs), not Doc Vault
  uploads. So the file reader's one tool, `read_org_file`, opens both: a vault file through `vault.read`, cited
  `[vault:<id>#…]`, and a public copy through `_archived`, whose facts are web facts citing the page's own link.
  `RunSources` still lets a reader open only the one document it was given.
- **A reader sees a file one window at a time, and forgets old windows.** Every read is cut at `MAX_CHARS` and names
  where to carry on (a text page by `[line N]`); the reader saves facts as it goes, and `clear_old_tool_results`
  drops all but the last five windows past 60k tokens. The chat never holds a file: only each reader's closing note
  reaches it.
- **Pitch reads, it never fetches.** A `documents` row with no stored copy (a bare link) has nothing to read, so step 2
  does not list it, and Pitch neither pulls the web for it nor writes `documents`. A reader given one ticked earlier
  says "upload the file instead".

### Proposals: secondary research

- **Two readers, two rules.** The facts a proposal's parts cite come from the public researcher (a deep agent whose
  every page passes `check_url`, so robots.txt and the source registry decide, and whose facts code traces). The brief
  on the Secondary research card comes from one call with Anthropic's own web search and fetch
  (`app/proposals/brief.py`), outside `check_url`: it only cites links, never reaches the proposal text, and
  Anthropic's fetcher follows robots.txt itself. Chosen 2026-10-22 because the guarded reader could not open the
  sources a good brief needs (NFHS, the Census, NITI, journals).
- **The brief's task never names the organisation.** Server-side search cannot be filtered by `PublicGuard`, so the
  name, the org's files and the fact list are never given to it.
- **The card's buttons start the search, not the chat.** `POST /api/proposals/{id}/research` claims the run under
  the row lock and runs it in the background (`readers.search`). Through the chat, Sangam Pitch could decline to
  retry after interrupted runs, and a search outlasting the chat's stream (about five minutes) left no reply.
  Asking Pitch in words still runs it through `read_files`.
- **A supervisor splits public research; no number caps it.** `readers.BUILT.public` is a deep agent with only
  `task`: it picks the angles that fit the proposal and launches one `public-researcher` per angle, all at once
  (`prompts/public_supervisor.md`). Each researcher is isolated, so it carries its own `RunSources` and `PublicGuard`;
  `ResearchProgress` adds the run's task to every angle and writes each one's line to `readers.public.slices`. All
  share one `PublicRun` (contextvars copy into each parallel task), so a page one read is quotable by any. Chosen
  2026-10-22 over a fixed split in code: the split depends on the proposal and the person's focus.

## 6. Media & Signals

Generated detail: [media-and-signals](../openwiki/architecture/media-and-signals.md).

- Classification is cheap (Haiku); grouping into stories needs Sonnet. The verifier is a bounded deep agent, off until
  `NEWS_VERIFY_MAX` is above 0.

## 7. Data

Generated detail (table groups, buckets, migration list): [data-and-migrations](../openwiki/architecture/data-and-migrations.md),
and [writing a migration](../openwiki/workflows/writing-a-migration.md).

- **Baseline plus migrations.** Schema changes go only in `db/migrations/`; they are not automatic, and the managed DB is
  migrated by hand after a backup.
- **Provenance on every scraped or extracted table** (`source_url`, `source_name`, `fetched_at`, `content_hash`,
  `extractor_version`): every field traces to a source.
- **Supabase Storage is one project, so a local backend gets its own buckets.**
  `SUPABASE_URL`/`SUPABASE_SERVICE_KEY` are not environment-scoped, so `STORAGE_BUCKET_SUFFIX`
  (`-local` in docker-compose and `.env.example`) sends a local backend's files to
  `org-vault-local`, `source-archive-local` and `staff-sources-local`; rows keep the plain
  bucket name. It is ignored on the Storage project's own database (staging, deployed, and
  `make staff-source`/`client-docs ENV=staging`), since those rows name the plain buckets.
  A backend with no suffix on a database outside the Storage project warns at boot.
- `proposals` exists but nothing uses it; proposals live in the browser.

## 8. Auth, roles and RLS

Generated detail: [auth-roles-rls](../openwiki/architecture/auth-roles-rls.md).

- **Two pools.** REST runs as the caller (`CallerPool` sets the role and JWT claims per transaction, so RLS applies).
  Import, the matching reader and seeds run on the **owner** pool, a superuser, and check access themselves.
  Ask's SQL borrows that pool but runs as the caller (§3), and so does `compare_fit` for a described organisation, or for an `org_id` run by a signed-in user without a role, which reads as the caller (§5).
- **RLS is on for every table** (`0027`); a new table needs its policies in the same migration.
- **A `documents.storage_path` is trusted only inside the row's own folder.** The service key can sign any object,
  so an `org-vault/` key's first segment must be the row's `org_id` and a `staff-sources/` file must sit on a private,
  org-less row. `documents_insert` refuses any other path (`0056`), and every signer or reader checks it again with
  `storage.owned_split` for rows the owner pool wrote. Example: org 3's row naming `org-vault/4/report.pdf` is a 404.
- **The staff dev user exists only where `ALLOW_DEV_USER` is on.** With `SUPABASE_URL` empty, or `DEV_AUTH` on, a
  backend without it refuses to boot (`refuse_open_auth` in `core/lifespan.py`), and `resolve_principal` answers
  anonymous rather than staff should a request get there anyway. Fail closed: a missing variable on a deployed host
  is an outage someone sees, not a site where everyone is staff. Only local config sets it.
- Not built yet: Phase 2 of `features-plans/access/auth-plan.md` (email-domain matching, join requests).

### Who may do what

One row per action. A ✓ means the request succeeds for that caller in their own organisation. A member, admin or
steward never reaches another org's private rows. **Gate** is what refuses everyone else, route first, then RLS.
`tests/test_permission_table.py` fails when a route uses a gate this table does not name, or has no gate and is not
listed as open.

| action | anon | member | admin | steward | staff | gate |
|---|---|---|---|---|---|---|
| read the Registry, profiles, funders, programs, RFPs, news on a profile | ✓ public | ✓ | ✓ | ✓ | ✓ all | none (`get_current_user`) + RLS `*_read`: `is_public` or `app.my_org_ids()` |
| read `/me` | ✓ empty | ✓ | ✓ | ✓ | ✓ | none |
| read an org's private rows (contacts, documents, proposals) | — | ✓ | ✓ | ✓ | ✓ | RLS `app.my_org_ids()` |
| read Funder Match | — | ✓ | ✓ | ✓ | ✓ | `require_principal` + RLS `funder_matches_read` |
| read RFP Watch | — | ✓ | ✓ | ✓ | ✓ | `require_user` + RLS `rfp_matches_read` |
| read Media & Signals | — | listed | listed | listed | ✓ all | `require_principal` + RLS `news_stories_auth` |
| read your own chat history | — | ✓ | ✓ | ✓ | ✓ | `require_user` + RLS `threads_read` |
| save a Funder Match run | — | — | ✓ | ✓ | ✓ | `require_principal` + RLS `app.my_match_org_ids()` (`0042`) |
| start or edit a proposal | — | — | ✓ | ✓ | ✓ | `require_principal` + RLS `app.my_match_org_ids()` (`0048`) |
| delete a proposal and its saved Word versions | — | — | ✓ | ✓ | ✓ | `require_principal` + RLS `proposals_delete`, `documents_delete_draft` (`0052`); only drafts under `<org>/proposals/<id>/` |
| chat with Sangam Pitch | — | 403 | ✓ own | ✓ own | ✓ own | `proposal_chat_access`, then `CallerScope.can_edit_proposal` |
| upload to the Doc Vault | — | ✓ | ✓ | ✓ | ✓ | `require_user` + RLS `documents_insert` (`0048`); the file only under `org-vault/<org>/` (`0056`) |
| delete a Doc Vault upload and its file | — | — | — | — | ✓ | `require_staff` + RLS `documents_delete` (`0051`) |
| add or edit a contact | — | ✓ | ✓ | — | ✓ | `require_user` + RLS `app.my_writable_org_ids()` |
| save or dismiss an RFP match | — | ✓ | ✓ | — | ✓ | `require_user` + RLS `app.my_writable_org_ids()` |
| adjust a fit score | — | ✓ | ✓ | — | ✓ | `require_user` + RLS `app.my_writable_org_ids()` |
| add, change or remove org members | — | — | ✓ | — | ✓ | `require_user` + the `app.*` member functions (`0028`) |
| chat with Ask Sangam | — | ✓ own | ✓ own | ✓ own | ✓ own | `ask_access`; its SQL runs as the caller |
| use Scout: chat, research, save research | — | — | — | ✓ | ✓ | `require_scout`, plus `chat_access` on `/ingest`; tools check `chat_scope` |
| Import pipeline: sources, runs, queue, workbooks, undo, delete research | — | — | — | — | ✓ | `require_scout` + `require_staff` |
| hide a news story, plan a news run | — | — | — | — | ✓ | `require_staff` |

Someone else's chat is 404 to post in, staff included; staff read it over REST. The CopilotKit runtime
(`/api/copilotkit`) keeps every run in the instance's memory, so it serves only what the chat client calls, and
`agent/connect` and `agent/stop` ask the backend's `GET /api/threads/{id}/owned` first: same rule, owner only.

**Known inconsistency:** the three writes on `app.my_writable_org_ids()` (`0024`: member and admin) exclude stewards,
and the two on `app.my_match_org_ids()` (`0042`: admin and steward) exclude members. Example: Ravi, a steward, can
save a Funder Match run and write the proposal, but cannot save the RFP he found for the same org. This is recorded,
not fixed: changing it is a migration and a product decision.

## 9. Frontend

Generated detail (routes, features, workspace views): [frontend](../openwiki/architecture/frontend.md).

- `app/` holds routes only; everything else goes in `features/`.
- **A screen Back should undo lives in the URL as a `pushState` entry**: Ask's `?view=`, `?thread=` and `?proposal=`,
  Import's `?thread=`, a profile's `?tab=`. Filters (Registry, Funder Match's `?org=`) use `replaceState`, so Back leaves
  the page rather than undoing each one. Native `history` calls, not `router.push`: `/ask` is `force-dynamic` and a
  router navigation refetches it. An in-app back link names its parent URL; it never calls `history.back()`.
- **Proposals live in `localStorage`** only, started from a Funder Match card; drafting and assembly are not built.
- **The funder spend map reads `csr_lines` and the LGD boundaries in `public/geo/`**; a district with no polygon is counted
  under its state, and the map and the Reach gate share one placed-lines CTE so they cannot disagree.
- **Every list page uses `ListPage.tsx`'s pattern**, not its own pills or stats.
- **The design system is the system of record**; a UI PR updates it (`docs/DESIGN_SYSTEM.md`). Styles in classes,
  icons from Lucide.

## 10. Models and settings

Generated detail (every setting and default): [platform](../openwiki/architecture/platform.md),
[environments](../openwiki/operations/environments.md).

- **Models are tiered by how hard the work is**: Opus reasons once per turn, Sonnet reads long pages in parallel, Haiku
  does fixed-shape work. Defaults are written only in `core/config.py`.
- **A `compat:` tier runs alone.** `compat:<model>` calls any OpenAI-compatible endpoint (`COMPAT_BASE_URL`,
  `COMPAT_API_KEY`) for a trial of an open model; boot refuses unless every tier is `compat:` (the audit may be off), so
  no fallback or escalation quietly reaches Claude and the trial measures one model. The graph keeps its OpenAI key.
- **`MAX_PARALLEL_RESEARCH` is substituted into Import's prompt** (Ask's prompt gets `{{TABLE_MAP}}` the same way), because
  a number frozen in prose made the setting decorative. The pool size moves with it; Supabase allows 60 connections across every instance.
- **Every agent summarises at a fixed 170k tokens and keeps the last 20k**, never a share of the window. Read off the
  model's profile, a 1M window meant 850k (a researcher reached 421k, at $1 a call) and a model with no profile kept 6
  messages. The summary lists each source by its full URL: without that, facts saved after a summary cited a homepage.

## 11. Deploy, tracing, performance

Generated detail: [deploy-and-vendors](../openwiki/operations/deploy-and-vendors.md),
[deploying by hand](../openwiki/workflows/deploying-by-hand.md).

### Where each piece runs

`docker-compose.yml` is local development only. A self-hosted alternative, one EC2 instance that builds and
restarts itself with `deploy/aws/deploy.sh`, is in `docs/DEPLOY_AWS.md`. On Vercel, the stack splits across three hosts:

| Piece | Runs on |
|---|---|
| Next.js frontend | Vercel project `sangam` (root directory `frontend`) |
| FastAPI backend | Vercel project `sangam-backend` (root `backend`, framework preset `fastapi`) |
| Postgres | Supabase (ap-south-1, Mumbai) |
| Neo4j | Neo4j Aura, or omitted |

**Both functions run in `bom1` (Mumbai), beside the database** — `"regions"` in each
`vercel.json`. Left at Vercel's default `iad1`, every Postgres round trip crossed iad1↔Mumbai
(~200 ms), and a 2 ms query cost ~1.2 s once BEGIN, `set_config` and COMMIT were counted.
`curl -sI <backend>/health` should show `x-vercel-id: bom1::bom1`.

Both also run for up to **1800 s**: `functions` in `backend/vercel.json` and `maxDuration` in the
copilotkit route, which every Import turn streams through, so the two must match. An 8-organisation
Import takes 15–20 min, and 1800 s needs Pro's extended-duration beta.

Non-obvious constraints:

- **Use Supabase's session pooler, not the direct host.** `db.<ref>.supabase.co` resolves
  to IPv6 only, which Docker containers cannot reach — connections hang rather than fail.
  The pooler has IPv4. The transaction pooler (port 6543) breaks `pg_restore`; use session
  mode on 5432.
- **`NEXT_PUBLIC_*` is inlined at build time.** Changing it requires a fresh deploy, not
  just an env edit.
- **Vercel's Python bundle limit is 500 MB.** The backend's dependency tree is ~256 MB and
  fits with no trimming.

**Nothing deploys automatically; `.github/workflows/deploy.yml` is run by hand.** A merge to
`master` deploys nothing — run Actions → Deploy → Run workflow on `master` when it should go
out, and it deploys both projects. `frontend/vercel.json` and `backend/vercel.json` each set
`git.deploymentEnabled: false`, so no push builds anything either — before that, every push to
any of twenty branches built *both* projects, 40 deployments in one day. There are no preview
deployments by design.

Each `vercel.json` must stay in its project's **Root Directory** (`frontend` / `backend`) —
that is where Vercel reads it from, which is why a repo-root one did nothing. The workflow
needs one secret, `VERCEL_TOKEN`; the org and project IDs in it are identifiers, not
credentials.

### Rules

- **Nothing deploys automatically.** Every push to twenty branches once built both projects, 40 deployments in a day.
- **Both functions run in `bom1`, beside the database.** In `iad1` a 2 ms query cost ~1.2 s.
- **Both may run 1800 s**, and the backend's limit and the copilotkit route's `maxDuration` must match.
- **Known regression:** #178 dropped `emit_raw_events=False` from both agents (`core/lifespan.py`). Raw events stream
  again: one answer was 1.69 MB with them, 107 KB without.
- Tracing settings that look optional are load-bearing (`backend/app/core/CLAUDE.md`, "Tracing config").
- **One generation per model call, named `<agent>/<node>`** (`integrations/tracing.py`, #325).
  - anthropic>=2 traces its own calls over OTel; `export_span` drops that scope, or every call is counted twice.
    The local image ran 2.10 while `uv.lock` pinned 1.7, because the Dockerfile ignored the lock; it installs from
    it now, as CI does. Production traces never had the copy.
  - A call is named from its LangGraph metadata (`entity-researcher/model`, `sangam_import/model`), not `ChatAnthropic`.
  - An invoked call's cached tokens are sent under the same names as a streamed one's (`input_cache_read`).
- **The pool's limits are written down** (`db/checkpointer.py::make_pool`, settings in `core/config.py`):
  - A request waits `DB_POOL_TIMEOUT_S` (10 s) for a connection, then fails.
  - A new connection gets `DB_CONNECT_TIMEOUT_S` (5 s).
  - Every checkout is checked, because a thawed Vercel instance can hold sockets the pooler closed.
  - Every REST statement stops after `DB_STATEMENT_TIMEOUT_MS` (15 s). Ask's executor sets a lower one.
  - `/health` shows the pool's counts.
- **The checkpointer's tables are migrated by `make migrate`, never at boot.**
  - Boot only checks the version and refuses to start when it lags.
  - Before this, `saver.setup()` ran DDL on every cold start, 3,771 times.
  - Concurrent cold starts after a langgraph upgrade would have raced each other on its version table.
- **Import's subagents write no checkpoints, except the catalog-writer** (`ingest/agent.py::_unsaved`, #310).
  - A subagent's every step was saved in full: 97% of checkpoint bytes locally; on Sangam Dev, 143 of the largest
    thread's 169 MB, when checkpoints were 98% of the database.
  - Its findings are already rows (`entity_research`, `vault_research`), so a dead one restarts instead of resuming.
  - The writer keeps the parent's checkpointer: its approval card is an interrupt, and resuming needs one.
  - All four drop their files as they finish (`DropFilesOnExit`). Otherwise an evicted page merges into Scout's
    state, is saved at each later step and reaches the next researcher. Scout's own files are untouched.
  - Nothing prunes checkpoints on a schedule; with Langfuse on, each Import turn that finishes sends the thread's
    running size as the `checkpoint_mb` score (`CheckpointSize`), so regrowth shows on a chart, not as a full database.
    A thread left paused on an approval is not scored until a later turn finishes. Scout's own
    steps were 480 kB for a three-organisation Import (398 kB of it one saved file), so saving at the end and pages
    in Storage were not built (#417). Old subagent namespaces are cleared by hand: `make prune-checkpoints`, a dry
    run unless `APPLY=1`, which deletes whole namespaces only and skips a paused thread.

## 12. Knowledge graph

Optional; on only when `NEO4J_URI` and an OpenAI key are both set, and imported lazily so the app boots without it.
**Nothing may live only in the graph** — `make graph-seed` rebuilds it from Postgres.

## 13. Deeper docs

| Doc | Read when |
|---|---|
| [`openwiki/quickstart.md`](../openwiki/quickstart.md) | you need a fact about an unfamiliar area (generated; source wins) |
| `docs/SQL_AGENT.md` | changing the SQL tools, catalog, validator or executor |
| `docs/INGEST.md` | Import's sources, access rules, amounts and fiscal years (check its stale-list header first) |
| `docs/SKILLS.md` | how skills are discovered and loaded, for either agent |
| `docs/DATA_PLATFORM.md` | the v3 data model and why it is shaped this way |
| `docs/DESIGN_SYSTEM.md` | any UI change |
| `docs/features/*.md` | the plan behind a feature; check `CHANGELOG.md` → "Not finished" before trusting a plan's status |
| `db/migrations/README.md` | writing a migration |
