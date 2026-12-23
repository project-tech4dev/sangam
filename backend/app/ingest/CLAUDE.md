# Sangam Import / Scout

Facts (agents, tools, middleware, skills, frontend): `openwiki/architecture/sangam-import-scout.md`; `news/` is `openwiki/architecture/media-and-signals.md`. Rules and decisions: `docs/ARCHITECTURE.md` §4 and §6.
Where `docs/INGEST.md` disagrees, source and the wiki are right. Changing a tool or flow: run `make wiki-update`; changing a rule: edit §4.

## Flow

**Sangam Scout is Sangam Import's name on screen.** The route stays `/import`, threads stay
`import-<uuid>`, and the backend, endpoint and prompts keep "ingest"/"Import". Scout is one chat
thread like Ask: task cards over the composer, sources ticked in the right rail before the first
message (they answer `choose_sources`, so no card asks mid-run), then every turn inline.

**Sangam Import has one human-in-the-loop step before it reads anything: `choose_sources`.**
It is in `INTERRUPT_ON` in `app/ingest/agent.py`, which `create_deep_agent(interrupt_on=…)` turns
into LangChain's `HumanInTheLoopMiddleware`; the Import screen answers with CopilotKit's
`useInterrupt` (`SourcesCard`: public websites, Sangam's library, Doc Vault files, and for staff the
team spreadsheets) and resumes with `{decisions: [...]}`. The answer stays in the checkpoint as the
tool call's arguments, no table. `ChosenSources` holds every subagent until it exists, and
`RunSources` (`app/ingest/middleware.py`) refuses any read outside it. A picked spreadsheet becomes
a `documents` row, so no script is needed; `make staff-source` still writes the same row. The
supervisor never reads rows: when a request is about everyone in a file, the `workbook-reader`
subagent (one tool, `read_workbook`) returns the names, and a researcher per name follows.

**Import's middleware** (`app/ingest/middleware.py`). Each tier falls back to the next one when a call
fails. A researcher has no page, model-call or page-length limit by default: a long page is evicted to a
file it pages back. `RESEARCH_PAGE_LIMIT` and `RESEARCH_MODEL_CALL_LIMIT`, when set, cap pages read (then
it saves what it has) and model calls; Vercel's 1800 s is the stop that always applies.
A researcher records findings as it goes with `record_findings`, each item checked alone into a per-run draft
(`research/draft.py`) that a summary cannot lose; `save_research` sends no findings, merges the draft into today's row,
and code writes the summary's counts. Two saves refused for their content move the rest of that run to `MODEL`; a format
error never does. Quality is a score, not a gate: `ResearchJudge` (`RESEARCH_JUDGE_MODEL`, default `UTILITY_MODEL`, `off`
disables) writes `research_*` Langfuse scores and never sends the researcher back.
Summaries of long runs are written by `UTILITY_MODEL` at a fixed 170k tokens, keeping the last 20k, for every model
(`SUMMARY_TRIGGER`/`SUMMARY_KEEP` in `agentkit/middleware.py`), and keep each source's full URL beside its facts.

**How many organisations Import researches at once is a setting, not a number in the
prompt.** `MAX_PARALLEL_RESEARCH` (default 8) bounds one *wave*, never the size of the list:
above it the agent researches in waves until every organisation asked for is done.
`app/ingest/instructions.md` carries a `{{MAX_PARALLEL_RESEARCH}}` placeholder —
one of two substitutions an agent prompt gets (the other is Ask's `{{TABLE_MAP}}`, the catalog's table list; Media & Signals' classifier prompts, `app/ingest/news/prompts/`, take their subject and the Registry names the same way) — because a number frozen in prose made the
setting decorative. A SKILL.md is read raw from disk and never substituted, so no skill names a
wave size. It is a plain `.replace()`, not `.format()`: the file is full of literal
braces. The fan-out is bounded by connections, so `DB_POOL_MAX_SIZE` (default 10) moves with
it; the pool is shared with the checkpointer, which writes on every graph step, so the
concurrency gates in `sql/executor.py` and `ingest/runner.py` derive from it and sit under
it. The ceiling is the database's: Supabase allows 60 connections, 3 reserved, across every
deployed instance.

## Tools

**A tool of either agent lives under a `tools/` package, and nothing else does.**
`app/ask/tools/` for Ask Sangam, `app/ingest/tools/` for Sangam Import — five modules
there, split by what the tool touches: `pipeline_tools.py` (the adapter path),
`catalog_tools.py` (what Sangam already holds), `research_tools.py` (the open web),
`library_tools.py` (public documents Sangam archived), `vault_tools.py` (an org's Doc Vault).
Both agents register their list in one place, their `agent.py` — and
a test walks the package to prove every tool defined is also registered.

Every tool also follows the two conventions in `app/ask/CLAUDE.md`: errors are return values, and every row is cited.
Adding one: `app/ingest/tools/<module>.py`, a tool list in `app/ingest/agent.py`, the prompt that owns that list
(the supervisor's is `instructions.md`, a subagent's is `prompts/<name>.md`), then `label()` and `make tool-labels`.

## Skills

**Sangam Import loads its procedures from skills.** `app/ingest/skills/<name>/SKILL.md` holds a
reusable procedure, advertised by its frontmatter and read only when the model judges it
relevant. There are seven, in three groups: **what to pull** (`funder-intake-research`,
`ngo-credential-research` — cited fields in a set source order; `funder-intake-research` also
pulls the open call itself, and `ngo-credential-research` lists the documents to request from a
CSO), **what to produce** (`entity-record` for one organisation, `funder-scan-for-fundraisers`
and `ngo-brief-for-funders` for a comparison across several), and **what the catalog did
with it** (`catalog-mapping` before a write, `catalog-write-report` after). The two outer
groups split by entity kind because the kinds genuinely differ; the record, the mapping and the report do not. **The pull pair is the researcher's contract**: they live under
`skills/research/`, which `entity-researcher` declares and the supervisor's listing skips (that folder holds no
`SKILL.md` itself). It reads the one for its kind with `read_file`, and `save_research` saves a field left with neither a finding
nor a gap as a `not_reached` gap, so a top-up asks for it again (`app/ingest/research/contract.py`). The other five are the supervisor's. Constraints never live there: progressive disclosure
means the model chooses whether to load, and the money-unit rule, the entity-confirmation step and
the access rules cannot be optional. `docs/SKILLS.md` has the mechanism, the discovery rules and
the honest cost.
