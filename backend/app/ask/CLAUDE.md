# Ask Sangam

Facts (tools, skills, middleware, prompt rules): `openwiki/architecture/ask-sangam.md`. Rules and decisions: `docs/ARCHITECTURE.md` §3; SQL tools also `docs/SQL_AGENT.md`.
Source wins when they disagree. Changing a tool or flow: run `make wiki-update`; changing a rule: edit §3.

## Tools

**The agent has exactly nine tools, and there is ONE open path to the database.**
`app/ask/agent.py` registers `db_list_tables`, `db_describe_table`, `db_profile_column`,
`db_query`, `search_graph`, `compare_fit`, `quick_scan_funder`, `quick_scan_org` and `remember`, plus Anthropic's own `web_search` and `web_fetch` (below). `remember` is its one interrupt: it saves a line
to `ask_memory` only after the person clicks Save, as the caller, on a private chat (`app/ask/memory.py`). Nothing else, and no subagent, so there
is no `task` tool. `compare_fit` is the one exception to "the model writes its own SELECT": funder
matching is a fixed checklist, so its queries are fixed too (`app/repositories/matching.py`, in a
read-only transaction with the same `statement_timeout`).

What keeps it to those tools is `app/agentkit/` (its `CLAUDE.md`). `compare_fit`'s rules are in `app/matching/CLAUDE.md`.

There used to be four hand-written tools wrapping fixed queries (`search_orgs`, `get_funder`,
`get_grants`, `get_fit_scores`). They were removed, and it is worth knowing why before
proposing another: they were a cached query plan rather than a capability, and a worse one.
Asked which organisations work in Assam, `search_orgs` read only `orgs.registered_location_id`
and returned all ten; the model writing its own SQL found `org_locations`, cross-checked both
relationships and answered seven. Two paths to the same rows also meant two places to keep
correct — a data caveat added to the catalog reached `db_query` and not `search_orgs`. The cost
is latency: a curated lookup was one tool call, the same question in SQL is three to five.

**Agent tools never raise, and every row they return is cited.** Two conventions that the
product depends on and that a new tool silently breaks:

- *Errors are return values.* A raised exception aborts the entire agent run; a returned
  error string lets the model see the failure and adapt. Every tool body in `app/ask/tools/` is
  wrapped in `try/except` returning `f"<tool> failed: {exc}"`. `tool_errors()` (`ToolErrorMiddleware`, on every agent and
  subagent) is the backstop for one that forgets: it returns the exception's type, never its message.
- *Every database and graph row carries a citation marker* — `[org:N]`, `[funder:N]`,
  `[activity:N]`, `[score:N]`, `[news:N]`, `[graph:<uuid8>]` — because `app/ask/instructions.md` requires the
  model to repeat it inline next to each fact. A tool that returns uncited rows produces
  uncitable answers. Ask fetches only through Anthropic's `web_fetch`, which refuses a URL that is not already
  in the conversation (`url_not_in_prior_context`), so a page it read cannot steer `db_query` rows out in a
  link; `fetch_url` stays removed, and the quick scans send only a name (no `://`, `www.` or `@`).

Adding a tool: write the async function in `app/ask/tools/` with both conventions, register it
in `app/ask/agent.py`, describe it in `app/ask/instructions.md` (a test asserts every
registered tool is named there), and give it a plain label with `label()` (`app/agentkit/labels.py`)
beside its definition, then run `make tool-labels` to refresh `frontend/lib/toolLabels.json`.
For Sangam Import the four places are the same shape but different files:
`app/ingest/tools/<module>.py`, a tool list in `app/ingest/agent.py`,
the prompt that owns that list, and the same `label()` plus `make tool-labels`.
**Which list, and therefore which prompt, is the decision.** The supervisor's `TOOLS` is
named in `instructions.md`; a subagent's `tools` is named in its `prompts/<name>.md`, and
instructions.md naming it does nothing — an isolated subagent never sees that file. A
parametrised test holds each spec against its own prompt.
There used to be a `HIDDEN_TOOLS` set there suppressing the `deepagents` filesystem built-ins
from the trace; the tools themselves are gone now, so hiding them is not needed.

## Web

Ask reaches the web two ways, its two quick scans and Anthropic's web tools. `quick_scan_org` (`app/matching/scan_org.py`) reads an organisation Sangam
does not hold into compare_fit's place, theme and population ids, and `quick_scan_funder` (`app/matching/scan.py`), for a funder Sangam does not hold, two basic
Tavily searches on the name only, run at once and read in one `UTILITY_MODEL` call into a fixed schema within
`SCAN_SECONDS`, scored by `match()`, and kept as a partial `entity_research` brief. Ask sees each fact with its quoted sentence, capped; once any web result is in the thread, a scan runs only on a name the person typed (`quick_scan_refusal`), so page text cannot choose what is sent out. An amount
counts only from the funder's own site or a page that is not a directory or the press, and a scanned funder with no
place found is unknown on geography, not 0. `web_search` and `web_fetch` (`NATIVE_WEB`, on unless `ASK_WEB=off`) run
inside the model call: Ask picks its own queries and pages, fetch opens only a URL the person gave or a result returned
(`url_not_in_prior_context`), `NativeWeb` gives them only to signed-in callers and spends each one's `max_uses` once per
question, and a `compat:` model runs without them. The web section is its own file, `app/ask/web.md`, and with no web tools it is swapped whole for `NO_WEB` (`app/ask/prompt.py`), so no code depends on its wording. Sangam Import's `search_public_sources`
(`research_tools.make_web_search`) and the news pipeline call Tavily too, so `tavily_api_key` matters.

## SQL

**The SQL tools let the model write its own SELECT, behind four layers.** Full design in
`docs/SQL_AGENT.md`; the parts you need before touching them:

- `app/ask/tools/sql/catalog.py` is the **allowlist, as data**, and a column not
  listed there does not exist as far as the tool is concerned. It also carries `defects`:
  evidence-backed caveats about the *data* that get injected into every result touching the
  table, so the model cannot report "0 rows" as "none exist". Delete a defect line when a
  migration fixes the underlying data. `verify_against_db()` runs at boot and **raises** on
  drift — deliberately not the degrade-quietly rule, because a catalog that disagrees with the
  schema produces confidently wrong answers.
- `validator.py` is pure: no pool, no async, no settings. **The model's SQL string never
  executes** — what runs is the regenerated sqlglot AST, which is what actually kills
  multi-statement injection and comment smuggling.
- `executor.py` wraps every query in a read-only transaction with `SET LOCAL statement_timeout`,
  and passes `prepare=True` so the *server* refuses multi-command statements. All
  transaction-scoped, because this pool is shared with the LangGraph checkpointer, which writes.
  **The app connects as the database owner, a superuser, but the chat's queries run as the
  caller.** `ask_access` (`core/security.py`) puts the caller's role and JWT claims in
  `agent_caller` (`db/pool.py`) on every `/agent` request — declared per route in
  `AGENT_ACCESS` (`core/lifespan.py`), so a new agent route with none fails at boot — and the executor `set_config`s them
  after `SET TRANSACTION READ ONLY`, as `CallerPool` does for REST — so RLS applies, and the server
  itself refuses the checkpoint tables and `pg_read_file`. With no caller it runs as `anon`, never
  the owner. Every catalog column must be SELECT-able by `authenticated` (`test_agent_rls.py`), or
  `SELECT *` breaks. `compare_fit` for staff and the org's stewards and admins, and Sangam Import, still read as the owner, by design; `compare_fit` for an
  organisation described in chat (places and themes, no `org_id`) reads as the caller, since it has no org to check.

`SQL_AUDIT_MODEL` turns on a post-answer audit (`app/ask/audit.py`): a cheap second model
checks grain, missing filters, false zeros and whether the figures in the prose match the rows,
and sends its verdict to Langfuse as the `answer_audit` score. **The person never sees it**: it
used to append a ⚠️ caveat, and most of those were wrong (#322). It comes back into the answer
only once the scores show it is right. On by default where Langfuse is set, on the cheap tier; `SQL_AUDIT_MODEL=off`
turns it off.

Adding a table to the catalog is a **security decision**, not bookkeeping: a new table is
invisible to the agent until someone puts it there, and boot logs any live table that is
neither catalogued nor in `KNOWN_EXCLUDED`.

## Skills

**Ask Sangam loads its matching procedures the same way**, from `app/ask/skills/`:
`funder-matching` (resolve the organisation → one `compare_fit` over the catalog),
`funder-comparison` (named funders → one `compare_fit` with their ids), `funder-shortlist-brief`
(the write-up), and `news-brief` (what changed in the news for one org or funder, cited `[news:N]`). The rules they lean on — compare_fit judges, call it once, an unknown is "not
recorded" — stay in `instructions.md`, under "Matching funders to an organisation".
