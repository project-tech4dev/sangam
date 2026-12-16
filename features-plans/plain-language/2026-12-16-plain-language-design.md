# Plain language everywhere a person reads

Short design, 2026-12-16. Branch `fix/rubric-wording`, which already carries the rubric-wording change.

## Why

The people who read Sangam are NGO staff and funders, often checking an answer before they trust it. They meet
engineering words exactly there: `compare_fit`, `match-v5`, "claimed by seed", "Reading a skill", "org 9",
`db_describe_table · funders`, "HTTP 403", "staff-sources". Those words make a cited answer look like a debug log.

## Goals

- No tool name, id, snake_case code, file name or rubric version reaches a person, in Ask, Scout, Pitch or Funder Match.
- A tool's label lives with the tool, so a new tool cannot ship without one.
- Source names in the database read as a person would say them.

## Non-goals

- Translation. No i18n library, no message files.
- Rewording screens that already read plainly ("rubric" in sentences on Home and Terms, Funder Match score lines).
- Renaming tools, tables, routes or the stored `rubric_version`. Code and data keep their names; only what is shown changes.

## Approaches considered

1. **One shared English labels file in the frontend.** Simple, but a separate edit from the tool, which is how
   today's gaps got in.
2. **Labels on each tool, served by the backend (chosen).** The label sits beside the tool it describes; a test
   fails a registered tool with none. Costs one small endpoint and a short list for tools we don't write.
3. **Fix the strings where they are.** Cheapest now, and it drifts again with the next tool.

## Design

### 1. Tool labels on the tool

- Each tool sets LangChain's own `metadata`: `{"label": "...", "detail": "<template>"}`. `detail` fills `{arg}`
  placeholders from the call's arguments; a missing argument leaves its part out. No code in a label.
- Tools we don't write (`read_file`, `ls`, `write_todos`, `task`, `web_search`, `web_fetch`) get one short list in
  `agentkit/`. "Reading a skill" becomes "Looking up how to do this"; "Listing skills" is hidden.
- `make tool-labels` writes every registered tool's label for Ask, Scout and Pitch to `frontend/lib/toolLabels.json`,
  checked in and never hand-edited. The frontend imports it: no route, no fetch, no database. A backend test fails
  when the file and the tools disagree. (A runtime endpoint was considered and dropped: it adds a fetch and a loading
  state for data that only changes with a deploy.)
- The three frontend maps go: `features/ask/lib/toolLabels.ts`, `features/ingest/lib/toolLabels.ts` and the titles in
  `features/ask/lib/phases.ts` read the served labels. An unknown tool falls back to "Working", never its raw name.
- Tests: every tool registered on any agent has a label; no label or detail template contains `_` or a tool name.

### 2. Names in place of ids

Arguments often carry only ids (`compare_fit(org_id=9)`). The step shows its label while running, then the name once
the result arrives, read from the result's first line ("Comparing funders · <organisation name>"). The name comes from
the database, not the model. `org #9` / `funder #12` fallbacks become "an organisation" / "a funder".

### 3. Source codes in words, one list

`OrgOverview.tsx`'s map from `source_type` to words moves to the backend, used by the Registry profile, Funder Match
checks (`rules.py:402`) and Ask's rule 5. Words: registry "government registry", manual_check "manual check",
org_document "the organisation's own document", funder "the funder", staff_dataset **"Sangam vetted sources"**,
prior_research "earlier research", aggregator "a directory site", seed "Sangam's starter data".

### 4. Ask's wording rule and eval

- A rule in `backend/app/ask/instructions.md`: never name a tool, table, column, id, code or rubric version; say what
  was done ("Sangam's funder comparison", "Sangam's records"). Rule 5's "claimed by <source_type>" uses the words above.
- Tool result headers the model reads drop tool names (`compare_fit · …` becomes `Funder comparison · …`), so there is
  nothing to echo.
- A canary eval case fails an answer containing a snake_case identifier, a registered tool name or `match-v\d`.

### 5. Other screen text

- Scout's `stepNote`: "HTTP 403" becomes "the site refused", 404 "page not found", 5xx "the site was down".
- Internal vetting as a source reads "Sangam vetting team · checked <date>".

### 6. Database source names: one migration, run by the author

- Drop " (activity backfill)" (276 names, 808 rows).
- "staff-sources" becomes **"Sangam vetted sources"**, keeping a bracketed year: "Sangam vetted sources (MCA export
  2024-25)" (107 rows).
- "org-grant-intelligence <FILE>.md" becomes "Sangam research notes on <organisation>" (74 rows).
- The ~10 spellings of ProPublica's source become "ProPublica Nonprofit Explorer (US tax filings)" (~500 rows).
- Batched UPDATEs, no `catalog_writes` logging (not inside a promotion), dry-run counts first. Writers that produce the
  old names (the backfill job, `make staff-source`) are changed in the same PR so the names don't come back.
- `seed/` and `seed/graph_seed.py` drop "hand-vetting" and GitHub sources; production has none.

## Constraints

- Public repo: the migration matches patterns, never a real name.
- The migration and the deploy are the author's to run; nothing here writes to production.
- `rubric_version` stays in data and code (`prev_score`, `beforeV5`).

## Left to the builder

The exact label wording per tool (plain, present tense, under six words), the endpoint's cache headers, and the eval
case's question.
