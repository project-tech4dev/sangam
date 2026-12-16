# Sangam Import: from a public source to a catalog row

An agent that finds funder information in permitted sources, matches it against the catalog, and
writes what is safe to write. People see it as **Sangam Scout** (route `/import`). Separate from Ask Sangam in every respect: its own graph, its own
endpoint (`/ingest`), its own UI, its own instructions, its own trace name (`sangam_import`).

Ask Sangam reads the catalog. This one builds it.

> **Out of date since #192–#197 (2026-10-13).** Where this file disagrees with `docs/ARCHITECTURE.md` §4 or
> `openwiki/architecture/sangam-import-scout.md`, they are right. Known wrong here:
> - **The durable record.** It is the merged brief (`source-archive/entities/<slug>.md`, with hidden fact blocks), not one
>   `entity_research` row. Promotion reads `brief.promotable()`.
> - **Pauses.** Two tools are in `INTERRUPT_ON` (`choose_sources`, `run_import_now`), and the catalog-writer also pauses every
>   `promote_research`.
> - **Tool modules.** There are five, not three.
> - **`StaffLastLock`.** It refuses every tool outside a short allowlist, not just the three web tools.
> - **The researcher's order.** It reads its pull skill before `research_goals`, and `contract.py` refuses a field with neither
>   finding nor gap.
> - **Saves and promotion.** A save merges every run for the slug into the brief. Promote writes a `documents` row per cited
>   source, plus `document_links` (`0047`).
> - **Matcher.** The order is identifier → exact → alias → name variants → website → boilerplate → trigram; five methods merge.
> - **Districts.** They come from a closed LGD list (784) and are never created.
> - **NGOs.** They promote through `_promote_org`.
> - **Undo.** It logs 19 tables, not 16.
> - **The `/ingest` endpoint.** It is `_add_agent_route`, not `add_langgraph_fastapi_endpoint`.
> - **Sources.** The registry has 80, not 79.
> - **Known gaps.** The registry-check tool and `csr_sector_id` both exist now.

## The rule everything else follows from

**The model never writes SQL.** Ask Sangam's safety story is that model-authored SQL is read-only
and regenerated from an AST; an importer that emitted `INSERT`s would reverse it. Here the model's
only write-shaped output is a **typed record** — a pydantic object with named fields — and
`app/ingest/catalog/writer*.py` perform the upsert with fixed SQL. The model decides what a source says
and how it maps; it cannot decide which table or which row.

## Who can use it

Import is for staff and the stewards of an org. `require_scout` (`app/core/security.py`) returns 403
to anyone else on the `/ingest` agent route and every `/api/ingest` route, and the frontend hides the
sidebar link and sends them from `/import` to `/ask`. Agent tools run on the owner pool, so each one
checks the caller itself (`app/ingest/caller.py`, the `chat_scope` ContextVar) and returns a refusal
string outside its scope.

| Role | Researches | Reads first | Also |
|---|---|---|---|
| Org member or admin | no access | | |
| Steward | the NGOs it supports, and any funder | those orgs' Doc Vaults, if ticked | saves both |
| Staff | anything | team spreadsheets, any vault, if ticked | the adapter path, deleting research, undoing a save |

`/research`, `/research/{slug}/review|coverage` and `/threads*` return the caller's own research
and, for stewards, their orgs'. `/sources`, `/proposals`, `/runs*`, `/queue*` and `/workbooks`
stay staff-only.

**The leak rule.** Private text (a vault file or a staff spreadsheet) never sits in a context that
can reach the web. The vault is read by its own subagent, which has no web tools, and the
researcher locks its web tools once it reads staff rows (`StaffLastLock`).

**A person chooses the sources, before anything is read.** The supervisor's first move is
`choose_sources`, the one tool in `INTERRUPT_ON`: the run pauses on a "Where should Sangam read
from?" card with public websites, Sangam's library, the person's Doc Vault files and, for staff,
the team spreadsheets. The answer is the tool call's arguments (an edit; a reject means public
websites only), so it lives in the thread's checkpoint and no table holds it. `ChosenSources`
refuses to launch a subagent before that answer and sets `run_sources.CURRENT` around each
`task`; `RunSources`, on every subagent, refuses any read outside it: a web tool when websites
are off, a library tool when the library is off, a vault or staff document that was not ticked.

## The two paths

There are two ways data reaches the catalog. They share the matcher and the writer, and nothing
else.

```
  ┌─ RESEARCH PATH (the main one) ────────────────────────┐
  │  entity-researcher, one per organisation:             │
  │    research_goals  what the schema expects, minus     │
  │                    what the catalog already holds     │
  │         ↓                                             │
  │    search_public_sources → read_page / fetch_document │
  │         ↓                                             │
  │    save_research → entity_research (typed findings)   │
  │         ↓                                             │
  │  catalog-writer, one per organisation:                │
  │    promote_research ──────────────────┐               │
  └───────────────────────────────────────│───────────────┘
                                          │
  ┌─ ADAPTER PATH ────────────────────┐   │
  │  run_import_now → tavily_news     │   │
  │         ↓                         │   │
  │  news pipeline → news_* tables    │   │
  └───────────────────────────────────┘   │
                                          ↓
                    matcher.py    identifier → exact → alias →
                                  boilerplate → trigram → queue
                                          ↓
                    geography.py  "Barpeta, Assam" → location_id
                                          ↓
                    writer.py     fixed SQL upsert, provenance required
                                          ↓
                    the catalog   + ingest_run_items (adapter path only)
```

**The research path** answers a question like "profile SBI Foundation for a fundraiser". It reads
whatever the access rules permit, and its intermediate product is durable: `entity_research`, one
row per organisation per day, holding every finding with the sentence that states it.

**The adapter path** is a pull from a source with code written for it. One exists: `tavily_news`, the
Media & Signals news pull (`app/ingest/news/`), run only when named. It writes the news tables and logs
every record to `ingest_run_items`. India CSR and GDELT are parked: their code is gone, and asking for
either records a refused row with the reason (`runner.PARKED`).

**A bulk load** sits beside both: `make foreign-load` (`app/ingest/bulk/`) reads two downloaded folders
that stay outside the repo. IATI projects become `funder_activity` spend lines (`source_key`
`iati_d_portal`, one per project, its lifetime total under the year it started) for about 155 funders
found by `resolve_funder` or added as placeholders; the IRS 990-PF index refills `us_foundations`, a
lookup by EIN. It uses the matcher but not the writer: a first pass writes a match list for a person to
check, and only `APPLY=1` writes, in one transaction. Plan and decisions:
`docs/features/2026-12-01-iati-and-irs-bulk-load.md`.

## Sources: access rules are config, not comments

Every source carries the rule that governs it and the evidence for that rule — `access_rule`,
`basis`, `robots_checked_at`. The inventory is **79 sources** in
`backend/app/ingest/data/sources/*.json`, across four overlapping categories:

| Category | Sources | Dispatchable |
|---|---:|---:|
| funder | 35 | 8 |
| ngo | 26 | 3 |
| rfp | 11 | 2 |
| media | 26 | 15 |

It lives inside the package because the Dockerfile copies only `app/`, and it is JSON so it can be
reviewed by someone who does not write Python. `reading/registry.py` runs a `_self_check()` at **import**
that raises on a duplicate key, a missing category, an unknown yield kind, or a basis short enough
to be a verdict rather than evidence. An access rule is a security decision, so it changes in a
pull request, never at runtime.

Only `open_api` and `crawl_allowed` are dispatchable. Everything else is reported as **refused**,
with its basis, so "give.do: terms bar data mining" is a row in the report rather than a crawl
that should never have happened.

A source is a **product, not a host**: `mcacdm.nic.in` carries several. `rule_for_url()` resolves
a URL to the **strictest** rule among its host's products, so declaration order can never decide
whether a crawler runs.

**Two rules are path-scoped**: `manual_aggregator` (Give.do's `/discover/` pages, GuideStar India's
public search method) and `internal_research` (the team's org-grant-intelligence repository at one
pinned commit, and its directory listings). Neither is dispatchable; the researcher's fetch tools
read them one URL at a time. An entry names its exact host, `allowed_paths` (a prefix ending in `/`
needs a segment below it; anything else is exact) and `allowed_query` (the keys allowed, each with
a pinned value or any). The URL checked is the one httpx sends (`str(httpx.URL(url))`), so the host
is IDNA-encoded (`give。do` is `give.do`), lower-cased and its trailing dot dropped; the path is
decoded once with `.`, `..` and `//` resolved, and a path still encoded after that, a `;`, a
backslash, a user name, a port, plain http or a sign-in segment is refused. A path the entry does
not claim keeps the host's strictest other rule (`give.do/api/` stays `no_scraping`), and robots.txt
is still asked for one it does: unreadable robots.txt refuses a path-scoped read (fail closed).
`read_page` and `fetch_document` run the same check on every redirect hop before requesting it.
`source_guards.py` makes every value from these sources `claimed`, as `aggregator` or
`prior_research`, at save and again at promote, where a finding whose table cannot mark it claimed
is held.
The repository's other copies (github.com, codeload, jsDelivr) are refusing entries that govern
only the repository's path (`governs_paths`), and a value citing any of them is still
`prior_research`.

**No fetch reaches a private address.** `app/core/egress.py` refuses loopback, private, link-local,
metadata, `localhost`, single-label hosts and any literal form of them (`2130706433`,
`[::ffff:127.0.0.1]`), then resolves the name and refuses if any address is not global. It runs
on every redirect hop for the research tools, `fetch_url` and robots.txt. It does not pin the
resolved address for the connection, so a name that rebinds between check and connect is not
caught. A NAT64 address (`64:ff9b::/96`) is judged by the IPv4 address in its last 32 bits.

Three states, and they are not the same thing:

| | Count | Meaning |
|---|---:|---|
| **pulls** | 1 | permitted *and* something runs it — `tavily_news` |
| **parked** | 2 | permitted, but retired — India CSR, GDELT; asking says why |
| **permitted, not built** | 20 | legally readable, nothing reads it yet. Not a failure |
| **held** | 57 | its rule forbids it; the basis says what would unblock it |

`read_page` and `fetch_document` check twice before fetching: the registry decides the site,
`robots.txt` decides the path. A 4xx on robots means allow (RFC 9309), and so does a 5xx, a timeout
or a failed handshake: a robots.txt we cannot read published no rules to us, and the host is noted as
`unreadable`. A served robots.txt that disallows a path is obeyed, and a path-scoped registry entry still
fails closed. A robots.txt that fails is asked again at once, and once more after 10 minutes, one fetch per host at a
time; one the egress guard refuses (a private address, a name that does not resolve)
closes the host until it is asked again. Crawl etiquette lives in the adapter rather than in the operator's
head: one request at a time per host, a `Sangam/0.1` user agent, and `documents.content_hash` so a
re-run does not re-fetch an unchanged page.

**A host read but not registered becomes a proposal.** `ingest_source_proposals` records it with
what robots said and how often it has been seen. That is a note, never a permission: promoting it
means adding it to the JSON with a basis and a robots check, in a pull request.

## The agents

One main agent and four subagents, built in `app/ingest/agent.py`.

**Every tool lives in `app/ingest/tools/`, and nothing else in `app/ingest/` is a tool** — the
rest of the folder is the pipeline the tools drive. Three modules, by what the tool touches,
mirroring `app/ask/tools/` on the Ask Sangam side:

| Module | Tools |
|---|---|
| `pipeline_tools.py` | `list_import_sources` · `plan_import` · `run_import_now` · `import_run_summary` · `pending_resolutions` · `choose_sources` · `read_source_rows` · `read_workbook` |
| `catalog_tools.py` | `research_goals` · `funder_dossier` · `compare_with_catalog` · `coverage_report` · `promote_research` · `record_registry_check` |
| `library_tools.py` | `list_library_documents` · `read_library_document` |
| `vault_tools.py` | `list_vault_documents` · `read_vault_document` · `save_vault_findings` |
| `research_tools.py` | `search_public_sources` · `read_page` · `fetch_document` · `read_document_pages` · `save_research` · `publish_brief` |

**Sangam Import** (main) holds eleven: six pipeline tools (not the two readers), `funder_dossier`,
`compare_with_catalog`, `coverage_report`, `record_registry_check` and `publish_brief`. It supervises. It cannot open a web page, and the
only catalog row it writes is a staff member's own registry check (`app/ingest/catalog/manual_checks.py`:
checker from the chat's user, ranked as `manual_check`, evidenced only with a document of that
organisation). Research and promotion go through a subagent, so there is one path to a source
and one path from research to the catalog, each under the prompt written for it. The parent held all of them until 2026-10-03, and a
single-organisation run then researched under `instructions.md`, without the researcher's
budget, entity-confirmation or money-unit rules: two paths to the same work, already drifted.

`research_goals` went with them. In a kind-aware world it refuses `"unknown"`, and a supervisor
that has not read a source can only ever guess `"funder"`.

A tool's **prompt** is therefore whichever one owns its list. An isolated subagent never sees
`instructions.md`, so naming a researcher's tool there does nothing for it;
`test_a_subagent_prompt_names_every_tool_its_spec_declares` holds each spec against its own
`prompts/<name>.md`.

**`entity-researcher`** — one per organisation, `mode: "isolated"`, so each gets its own context
window. The reason is context, not speed: a single broad turn once read three PDFs across twenty
tool calls and never reached its report, because each document displaced the last one's findings.
An isolated subagent returns its conclusion, not its reading. It hands back a thin
`ResearchSummary` — counts and status, not the findings, which it has already saved itself.

**Picking the workbooks, with a person in the loop.** Staff tick team spreadsheets on the sources
card, which lists the `staff-sources` bucket itself (`GET /api/ingest/workbooks`). On the answer,
`choose_sources` registers each picked file as a `documents` row (`staff_sources.register`) and
returns the document ids the researchers' tasks carry; `RunSources` refuses a staff read of any
other id. Any `.xlsx` in the bucket is selectable, at any depth; a first folder named for a
registry key also names the source (and its unit). A file dropped in through the Supabase
dashboard therefore works with no script; `make staff-source` still writes the same row.

**Sangam's library.** `list_library_documents` and `read_library_document` (`library_tools.py`)
let a researcher read the public documents Sangam already holds (`documents.is_public`) from their
archived PDF in `source-archive/`, and cite each finding with the document's own `source_url`.
A link-only row needs `read_page`, so it is readable only when websites are ticked too.

**`workbook-reader`** — for a request about everyone in a file ("research every funder in the CSO
workbook"), where there is no name to give a researcher. Isolated, one tool: `read_workbook`
(an outline of every sheet, then pages of rows, with the same markers and redaction as
`read_source_rows`). It returns `WorkbookEntities` — names, kinds and the marker of each name's
cell — and the supervisor launches a researcher per name. The supervisor itself never reads a row.

**Staff workbooks.** `read_source_rows` is a researcher tool (the supervisor does not
have it). It reads the workbooks staff ticked (its `documents` argument, which must name them) from Storage with openpyxl and returns header rows and matching rows as
`cell=value`, each cited `[source:<document>#<sheet>!<cell>]`. There is no layout parser: how each
sheet is laid out, and its unit, is in the researcher's prompt under "The staff sheets". On a sheet
of side-by-side blocks (a sparse title row over a dense header row), a matched row shows only the
cells of the block its match sits in, so one CSO's funders never appear on another's line. **Staff
rows last:** `StaffLastLock` (`app/ingest/middleware.py`) refuses `search_public_sources`,
`read_page` and `fetch_document` once a run has called `read_source_rows`, so an injected page
cannot have a staff row carried out in a URL or query. Contact columns are dropped. Promoted facts
are public (D14); the files and their `documents` rows stay staff-only, and `promote` holds a staff
finding without its marker. It also re-opens the workbook and holds any staff amount that its cited
row does not print, in the unit it was saved in: the cell's own unit (`12 Lakhs`, `3Cr`) when it
states one, crore for the filing exports (`staff_sources.SOURCE_UNITS`), and the number alone
otherwise (`hold_mismatched`). Tool output reaches the model provider and, with tracing on, Langfuse,
like every tool output.

**`vault-reader`** — runs first when the person ticked Doc Vault files on the sources card. Its tools are
`list_vault_documents`, `read_vault_document`, `save_vault_findings` and `research_goals`, and no
web tools. It cites `[vault:<doc>#p3]` or `[vault:<doc>#Sheet!B12]` under
`https://org-vault.sangam.invalid/<doc_id>` and saves to `vault_research` (one row per org, RLS to
its members), never the shared research row. It returns `VaultSummary` (concept names and document
ids, no free text), and `DropFilesOnExit` clears its file state so nothing it read merges into the
next subagent. The researchers are then told only which concepts are still missing. Vault findings
reach the catalog-writer, `coverage_report` (counts only) and the Review and Done views, never
`compare_with_catalog`. On save, a funder's general facts (`vault.PROMOTABLE`) link to the
existing private `documents` row; everything else from a vault, and anything for an NGO, is held.

**Saving happens on the screen.** After research the supervisor reports and stops. The Review
step lists every researched organisation with "Review & save": the card reads
`GET /api/ingest/research/{slug}/review` (answers with proof, and any question about values not
clearly the same), and saving posts the person's answers to `POST /api/ingest/research/{slug}/save`.
That runs the same `save_to_catalog` as `promote_research`, under the same role check
(`_may_save`), so organisations are saved one at a time, in any order, from a run or from
Researched recently. It used to be an agent pause per writer: ten writers paused together, the
screen could answer only the last, and a reload or an error lost the rest.

**`catalog-writer`** — launched only when the user asks in chat to save a named organisation. Its only tools
are `promote_research` and `funder_dossier`. It cannot research and cannot author a value: it
promotes, reads the dossier back, and reports the difference. A promotion claiming six rows
against a dossier showing none is the failure worth catching, and nothing else was catching it.

**Waves, not a cap.** `MAX_PARALLEL_RESEARCH` (default 8) is how many researchers run at once;
ask for thirty organisations and the agent runs four waves, not a list trimmed to eight. It used
to say *"research the first six and tell the user what is left"*, which quietly turned a list of
twenty into a list of six. The number is bounded by connections rather than by ambition — each
researcher holds one from a pool shared with the checkpointer — so `DB_POOL_MAX_SIZE` (default
10) is raised with it, and both are logged at boot. Each subagent gets its own recursion budget,
so the count is not bounded by `RECURSION_LIMIT`; the ceiling that remains is the model
provider's rate limit.

## The research path in detail

**0. One search, to resolve and classify.** Before any budget is spent, the researcher
confirms the organisation is the one that was asked for, and decides whether it **gives**
money or **receives** it. That is `entity_kind`, and it is the most consequential call of
the run: the two kinds get different tables, and an NGO aimed at the funder tables is offered
an identifier enum with no 12A, no 80G and no FCRA. A wrong *entity* is a STOP; a wrong
*kind* is just a different goal list.

The same search gives a funder's type and country, which pick its list of where to look in
`funder-intake-research` (#492): Indian CSR, US foundations (IRS 990-PF first), UK and European
foundations (the national charity register first), bilateral donors (the agency's own project data),
Indian family foundations, government schemes and HNIs. Each list runs filed records, then the funder's
own publications, then aggregators as leads only. The supervisor names the type and country in the task
when it already knows them.

**1. `research_goals(name, entity_kind, years)`** — the first call after that. `entity_kind`
is required and `'unknown'` is refused: it stays a save-time value for `not_found` and
`wrong_entity` rows, where it is true, and is never a research target. The tool derives what to
look for from `app/ask/tools/sql/catalog.py`, the same data the SQL tool allowlists and that
`verify_against_db()` checks against the live schema at boot. Per concept it returns the fields a
source could state, their CHECK-constraint values, which of them the row cannot be written
without, and what the catalog already holds. There is no second list of research targets to keep
in sync with the schema.

**2. Research**, strongest source first — a statutory filing or annual report before a news
article. `search_public_sources` marks each hit READABLE or HELD, and a HELD result is a dead end,
not an obstacle: never look for another route to withheld content.

**3. `save_research`** validates and persists. Findings are **typed per concept** — one pydantic
model per target table, its fields named for that table's columns. A finding used to be a `label`
and a `value`, both strings, and promotion bridged the gap with regular expressions: sniffing for
the word "crore" to decide a scale, grepping a label for a fiscal year. That is how a figure
becomes wrong by a factor of ten million, which this codebase shipped twice. Validation happens at
the tool boundary, so a bad finding comes back as an error the model can correct rather than
losing the whole task.

Saving is an upsert on `(slug, date)`. It refuses when the stored result has more findings than
the one offered — a short re-run silently replacing a long one has already cost fifteen findings.

It also **publishes the brief** — `brief.py` renders the row it just wrote and uploads it to
`entities/<slug>.md` in `source-archive`, which is what the funder page's "Research brief" link
serves. That used to wait for someone to run `make client-docs` on the host, so between a
research turn and the next time a person remembered, the page's "Research brief" link pointed
at nothing. Publishing is silent either way, like archiving — the model cannot act on a storage failure and the findings are saved
regardless. `publish_brief(slug)` re-publishes; `make client-docs` is still the only thing that
writes `docs/entities/`, because the container cannot write a repo file and should not.

**4. `promote_research`** maps fields to columns. Documents are written first, so every fact can
cite the report it was read from; then programmes, parents before children, because six concepts
resolve a `program_name` to a `program_id` and a programme written afterwards leaves nulls behind
it.

## What lands where

Seventeen concepts, every one with a writer — a funder is researched against thirteen of them
and an NGO against nine, with five shared. The tables below are a copy; the source is
`CONCEPTS` in `app/ingest/research/expectations.py`, from which the table map, the brief's section
titles, the promotable list, the "researched but not written" excuses and `concepts_for(kind)`
are all derived.

A **funder** (13):

| Concept | Table |
|---|---|
| identity | `funders` |
| csr_year | `funder_csr_years` |
| csr_spend | `funder_activity`, `kind='spend'` |
| footprint | `funder_activity`, `kind='footprint'` |
| stated_geography | `funder_locations` |
| partner (grants included) | `funder_activity`, `kind='partner'`, from either side |
| programme_spend | `funder_activity`, `kind='programme'` |
| eligibility_guideline | `documents`, `doc_type='funder_eligibility'` |
| program | `programs` |
| metric | `metrics` |
| contact | `contacts` |
| document | `documents` |
| rfp | `rfps` |

Several concepts share one table. `ConceptSpec.row_filter` names the rows each owns and `ConceptSpec.columns` the columns it may fill; `expected_fields()`, `research_goals` and the writers read both.

An **org** (9). `program`, `metric`, `contact` and `document` are the same four tables as
above, which each carry an `org_id` as well as a `funder_id`; only the foreign key changes.
`partner` is each funder that gave the NGO money, written as that funder's partner line.
The other four are the NGO's own:

| Concept | Table |
|---|---|
| program · metric · contact · document | as above, on `org_id` |
| partner | `funder_activity`, `kind='partner'`, on the funder named by `funder_name` with `partner_org_id` = the NGO; held when Sangam does not hold that funder |
| org_identity | `orgs` |
| org_identifier | `org_identifiers`, one row per registration with a `status`; an `applied` row needs no number. 12A, 80G and FCRA live here |
| org_financials | `org_financials` |
| org_location | `org_locations`, and the `registered` one sets `orgs.registered_location_id` |

**On an org the catalog already holds, promotion fills blanks only.** A column is written
where it is NULL and nowhere else; every difference between a stated catalog value and the
research is reported for a person instead. The funder side is the other way round — a stated
value wins — because funder rows are machine-made and the ten cohort orgs were vetted by
hand.

`org_tags` is deliberately unmapped: `tag_id` is a bare `_id`, so the concept would have no
field naming its own subject. The org concepts are namespaced because `Finding` is a tagged
union on `concept` and two members cannot both declare `Literal["identity"]`.

A grant is a `partner` finding with `project_name`, `amount`, `start_date`, `end_date` and
`relationship_status` (`0034` folded the `grants` table into these lines). A funder's research
links the line to an organisation only on a merging match, never a trigram one; an NGO's research
writes the line on a funder Sangam holds and holds it otherwise. `grant` findings saved before
`0034` are promoted as the partner findings they are now.

**`stated_geography` and `footprint` are two concepts on purpose.** Where a funder *says* it
prioritises is not where money demonstrably went. Collapsing them destroys the distinction the
whole agent runs on.

## Four things the writer refuses

Each is reported with its reason, never logged and dropped.

**A place that is not an Indian state.** `geography.py` holds the 28 states and 8 union
territories under the spellings reports actually print — Orissa, NCT of Delhi, Pondicherry,
Tamilnadu. Districts are created on first sight under their stated state, because no offline list
of 780 exists to check against; states never are, because a typo that becomes a state row is wrong
for good and nothing in the schema would flag it. A district always travels with its state:
several states have a Bishnupur.

**A name that resembles one we hold without matching it.** The matcher runs identifier → exact →
alias → boilerplate → trigram → queue, and only the first four merge. Step five proposes and a
person accepts, because a Graphiti spike once merged Christian Medical College, Vellore into the
registry org Better Life Foundation. "Axis Bank" and "Axis Bank Limited" resolve; "Tata Trusts"
and "Tata Foundation" queue, because there the boilerplate is doing the work of telling them
apart. When saving research, Review asks "Is this the same organisation?". "Yes, the same" saves to the stored
one and keeps the research's spelling as an alias, "No, they're different" adds a new one (staff only, for
an NGO), and "Not sure" saves nothing.

**An organisation that is not one organisation.** "NSE-listed companies spent ₹22,212 crore" is a
real sentence with a real number and no funder in it. `reject_if_aggregate()` raises on any record
carrying such a name.

**An NGO promoted as a funder.** Every promotable table hangs off `funders`, so promoting
research with `entity_kind = 'org'` would write an NGO into the funder table — a wrong answer
wearing a catalog citation. The supervisor does not launch a `catalog-writer` for one at all:
`ResearchSummary.entity_kind` is required precisely so it can tell, and spending a subagent to
be handed a refusal is the thing to avoid.

## Amounts

Every amount is `{value, unit, text}` — the number as printed, the unit (`inr`, `lakh`, `crore`),
and the source's own wording kept beside it. `Money.inr` is the only conversion in the ingest
path, and `to_inr()` reads the same table for findings that have been through jsonb. The unit is a
**field**, not something inferred from the text, because inference is what got it wrong twice.

The column contract everywhere is INR. ₹1 crore = 10,000,000.

A foreign amount carries its `currency` (USD, GBP, EUR, JPY, or any currency the ECB quotes) and
`unit: as_printed`, the full number.
`.inr` and `to_inr()` return None for it, so it can never pass as rupees. Grant, spend and programme
lines convert it at the fiscal year's RBI average (`core/fx.py`, RBI Handbook Table 133), or for another
currency RBI's euro average over ECB's fiscal-year mean per euro (`core/fx_ecb.py`), into `amount`,
and keep `amount_original`, `currency` and the rate (in `notes`) beside it. With no rate for the year,
and on every other concept, the figure is held with its reason.

## Fiscal years

`FY2024-25`, enforced by a CHECK on five tables and by the finding models. "FY 2025" in Indian CSR
reporting means FY2024-25; an ambiguous year returns nothing rather than a guess. Never mix years
in one record — recurrence across years is the signal, and collapsing them destroys it.
A foreign report's calendar or tax year is written `CY2024`/`TY2024` and filed as FY2024-25 (#492's
rule); the year as printed goes to `as_of`. A bare "2024" is still refused.

## What a run produces

The **adapter path** writes `ingest_runs` (one row per run) and `ingest_run_items` (one per
record) with `status` in `added | updated | matched | queued | failed | refused` and, for an
update, the old and new value. The summary the agent returns is a query over those two tables, so
it reads the same during the run, after it, or a week later.

The **research path** writes `entity_research` and returns a promotion report naming the tables
written, the rows held back with their reasons, and the concepts that stayed research.

## Undoing a save

Every save, from the screen or from `promote_research`, opens a `promotions` row (who, when, which research) and sets
`sangam.promotion_id` for its transaction. While it is set, the trigger `app.log_catalog_write()`
(`0041`) logs each insert and update on the sixteen catalog tables `promote` writes to
`catalog_writes`, with the row before and after as jsonb. Nothing else is logged; a save that wrote
nothing leaves no promotion.

Staff undo a save with `POST /api/ingest/promotions/{id}/undo` (`app/ingest/catalog/undo.py`): the writes
replay newest first in one transaction, an insert becoming a delete and an update restoring the
old row. Each row must still match what the save left, so a row edited since, or one something else
now points at, refuses the whole undo and changes nothing. `DELETE /api/ingest/research/{slug}`
removes research, vault findings too, only once no save of it stands. The Researched recently list
shows staff who saved each row, with Undo save and Delete.

Not undone: `locations` and `resolution_queue` rows a save added on the way. And undoing the newer
of two saves of the same research leaves `saved` (the Done step's numbers) from that newer save.

## The documents

`make client-docs` renders markdown **from the database, on the host**. Two reasons it is not the
container's job: the backend mounts only `./backend/app`, `./seed` and `./db`, so it cannot see
`docs/` — and a generated doc went missing once already.

- `docs/entities/<slug>.md` — fully generated, one per researched organisation: what was found per
  concept with the evidence sentence and source under each, what was looked for and not found, and
  where it stopped.
- `docs/clients/<ngo>/README.md` — only the blocks between `<!-- generated:x -->` and
  `<!-- /generated -->` are rewritten. Hand-written analysis outside them survives, because a
  generator cannot write "the highest-scoring funder is the inactive one" and should not overwrite
  someone who did.

Rendering is from the database rather than by parsing the markdown back, so the two cannot
disagree.

## Where it plugs in

Three additive insertion points: a second `add_langgraph_fastapi_endpoint(path="/ingest")` in
`app/core/lifespan.py`, a second entry in the CopilotKit runtime's agents map, and
`frontend/features/ingest/` behind `/import`. Ask Sangam is untouched.

The Import screen shows one box per subagent — researchers, then writers nested beneath. A
researcher is finished when its **result arrives**, not when the run ends: `running` is run-wide,
so keying off it made every unfinished researcher read as "done" the moment a run stopped.

## Known gaps

- **Registry checks are not yet their own write.** Since `0033` an org's website, description,
  aliases and staff live on `orgs`, and a registration is an `org_identifiers` row with a `status`
  and validity dates, so nothing here is held for want of a column. What is missing is a tool that
  records a staff registry check (`checked_by`, `checked_at`) apart from research.
- **`repositories/orgs.py::get_org` does not read `org_financials`**, so promoted figures do
  not appear on `/orgs/<slug>` yet.
- **`csr_sector_id` is always NULL.** `tags.kind` allows `'csr_sector'` but no Schedule VII
  taxonomy is seeded to normalise against, so a funder's own wording for a theme stays in `notes`
  rather than being invented into a tag.
- **`archive_url` is written by nothing in the ingest path**, against the provenance convention
  in CLAUDE.md. `content_hash` and `extractor_version` are written (`catalog/promote_records.py`); the hash is
  over the sentence and the URL, so re-reading the same claim is recognisably the same fact.
- **Batch durability** — per-organisation timeouts, resumability and per-organisation status are
  designed and not built.
