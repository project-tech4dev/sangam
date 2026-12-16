# Plain Language Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** No tool name, id, snake_case code, file name or rubric version reaches a person in Ask, Scout, Pitch or Funder Match.

**Architecture:** Each tool carries its own label in LangChain `metadata`; `make tool-labels` writes them to a checked-in
`frontend/lib/toolLabels.json` that one shared frontend module reads. Source codes get words from one backend list.
Database source names are fixed by one migration the author runs.

**Tech Stack:** Python 3.12, LangChain tools, pytest; Next.js, TypeScript, Vitest; Postgres SQL migration.

**Spec:** `features-plans/plain-language/2026-12-16-plain-language-design.md`, plus the approved checklist (sections A–I).

## Global Constraints

- No `_`, no em or en dash, and no registered tool name in any label or detail template.
- Detail templates fill `{arg}` from the call's arguments; a missing argument drops its part (and its ` · `).
- Only three filters: `{url|host}`, `{findings|count}`, `{filename|file}`. Page ranges read "pages 3 to 9".
- An unknown tool reads "Working", never its raw name.
- `rubric_version`, tool names, tables and routes keep their names in code and data; only what is shown changes.
- Public repo: no real funder or NGO name in code, tests, migration or commit. The migration matches patterns only.
- Nothing here writes to production. The migration, the eval and the deploy are the author's to run.
- Comments one or two lines. No new layers beyond `agentkit/labels.py`, `core/sources.py` and `frontend/lib/toolLabels.ts`.
- Skip `make wiki-update`. No commit or push until the author asks; "Commit" steps below mean stage and stop.

## Review Focus

1. **A label template naming an argument the tool lacks** renders a dangling "·": the test in Task 1 checks every `{arg}` is a real parameter.
2. **A new tool added later with no label**: `make tool-labels` raises, and the freshness test fails with "run make tool-labels" (Task 2).
3. **Consecutive steps of one tool** in Ask's phases must merge into one phase, not repeat the title (Task 3 test).
4. **A citation chip after the visible id goes** must still link to the same record (Task 5 test asserts the href).
5. **A legacy row whose `source_type` is not in the list** shows the plain code today; it must read "another source", never snake_case (Task 4 test).

---

### Task 1: Labels on every backend tool

**Files:**
- Create: `backend/app/agentkit/labels.py`
- Modify: every tool module in `backend/app/ask/tools/`, `backend/app/ingest/tools/`, `backend/app/proposals/tools/`, and `backend/app/ingest/news/verify.py`'s tools
- Test: `backend/tests/test_tool_labels.py`

**Interfaces:**
- Produces: `label(t: BaseTool, text: str, detail: str | None = None) -> BaseTool` (sets `t.metadata`, returns `t`);
  `NOT_OURS: dict[str, dict | None]` (`None` = hidden); `tool_labels() -> dict[str, dict]` mapping every tool name
  to `{"label": str, "detail": str | None}` or `{"hidden": true}`; raises `ValueError(f"{name} has no label")`.
- `tool_labels()` walks the three `tools/` packages with `pkgutil.iter_modules` (as `tests/test_ingest.py:328` does)
  plus `verify.py`'s list, never builds an agent, and merges `NOT_OURS`.

- [ ] **Step 1: Write the failing tests**

```python
def test_every_tool_has_a_label():
    labels = tool_labels()
    for name in registered_names():  # Ask TOOLS + NATIVE_WEB + SKILL_READING_TOOLS, every ingest list, proposals lists, verify
        assert name in labels

def test_no_code_in_any_label():
    names = set(tool_labels())
    for name, v in tool_labels().items():
        for text in filter(None, [v.get("label"), v.get("detail")]):
            assert "_" not in re.sub(r"\{[^}]+\}", "", text)
            assert "—" not in text and "–" not in text
            assert not any(n in text for n in names)

def test_every_placeholder_is_an_argument():
    for t in all_tools():
        for arg in re.findall(r"\{(\w+)", (t.metadata or {}).get("detail") or ""):
            assert arg in t.args

def test_unlabelled_tool_raises():
    with pytest.raises(ValueError, match="has no label"):
        tool_labels(extra=[unlabelled_stub])
```

- [ ] **Step 2: Run** `cd backend && pytest tests/test_tool_labels.py -q`. Expected: FAIL, `ModuleNotFoundError: app.agentkit.labels`.

- [ ] **Step 3: Write `labels.py`, then label each tool** with the approved wording. Ask:

| Tool | label | detail |
|---|---|---|
| db_list_tables | Checking what Sangam holds | |
| db_describe_table | Seeing how records are kept | |
| db_profile_column | Checking how values are written | |
| db_query | Looking it up in Sangam's records | `{purpose}` |
| search_graph | Searching how organisations connect | `{query}` |
| compare_fit | Comparing funders | |
| quick_scan_funder | Quickly checking the web for this funder | `{funder_name}` |
| quick_scan_org | Quickly checking the web for this organisation | `{org_name}` |
| remember | its current label from `features/ask/lib/toolLabels.ts` | none |

`NOT_OURS`: `read_file` "Looking up how to do this"; `ls` hidden; `write_todos` "Planning"; `task` "Researching one
organisation"; `web_search` "Searching the web" · `{query}`; `web_fetch` "Reading" · `{url|host}`.

Scout: the approved changes are `read_source_rows` "Reading Sangam vetted sources" · `{name}`; `read_library_document`,
`read_workbook`, `read_vault_document` with no document id in their detail; `list_import_sources` "Listing where Sangam
can import from" · `{category}`; `import_run_summary` "Reading an import report"; `pending_resolutions` "Checking what
waits for review"; `record_registry_check` "Recording a registry check you made" · `{org}`; `record_findings` and
`save_vault_findings` · `{findings|count}`. Every other Scout label and all of Pitch's move over from
`features/ingest/lib/toolLabels.ts` and Pitch's map unchanged, with dashes and ids removed.

- [ ] **Step 4: Run** `pytest tests/test_tool_labels.py tests/test_architecture.py -q`. Expected: PASS.
- [ ] **Step 5: Stage** `git add backend/app/agentkit/labels.py backend/app/*/tools backend/app/ingest/news/verify.py backend/tests/test_tool_labels.py`

### Task 2: `make tool-labels` and the generated file

**Files:**
- Modify: `backend/app/agentkit/labels.py` (add `main()`), `Makefile`
- Create: `frontend/lib/toolLabels.json`
- Test: `backend/tests/test_tool_labels.py`

**Interfaces:**
- Consumes: `tool_labels()` from Task 1.
- Produces: `frontend/lib/toolLabels.json`, `{"<tool>": {"label": "...", "detail": "..."} | {"hidden": true}}`, keys sorted, 2-space indent, trailing newline.

- [ ] **Step 1: Write the failing test**

```python
def test_generated_file_is_fresh():
    path = Path(__file__).parents[2] / "frontend/lib/toolLabels.json"
    assert json.loads(path.read_text()) == tool_labels(), "run make tool-labels"
```

- [ ] **Step 2: Run** `pytest tests/test_tool_labels.py::test_generated_file_is_fresh -q`. Expected: FAIL, file not found.
- [ ] **Step 3: Add `main()`** printing `json.dumps(tool_labels(), indent=2, sort_keys=True)`, and a Makefile target
  `tool-labels:  ## Write every tool's label to frontend/lib/toolLabels.json` running
  `cd backend && .venv/bin/python -m app.agentkit.labels > ../frontend/lib/toolLabels.json`. Run `make tool-labels`.
- [ ] **Step 4: Run** `pytest tests/test_tool_labels.py -q`. Expected: PASS.
- [ ] **Step 5: Stage** the Makefile, `labels.py`, the JSON and the test.

### Task 3: One shared frontend labels module

**Files:**
- Create: `frontend/lib/toolLabels.ts`, `frontend/lib/toolLabels.test.ts`
- Delete: `frontend/features/ask/lib/toolLabels.ts`; the `TOOL_LABELS`/`humanizeTool` half of `frontend/features/ingest/lib/toolLabels.ts` (`host`, `fileLabel` move into `lib/toolLabels.ts`)
- Modify: `features/ask/lib/phases.ts` (drop `BY_TOOL`), `TraceCard.tsx`, `EvidenceRail.tsx`, `ChatPane.tsx`, `AskPreview.tsx`,
  `views/proposals/TellSangam.tsx`, `WorkingBoard.tsx`, `failures.ts`, `words.ts`, `board.ts`, and their tests

**Interfaces:**
- Consumes: `toolLabels.json` from Task 2.
- Produces: `labelFor(name: string, args?: Record<string, unknown>): string | null` (`null` when hidden);
  `nameFromResult(name: string, result: string): string | null`; `stepNote(error: string): string`.

- [ ] **Step 1: Write the failing tests**

```ts
expect(labelFor("db_query", { purpose: "funders in Assam" })).toBe("Looking it up in Sangam's records · funders in Assam");
expect(labelFor("db_query", {})).toBe("Looking it up in Sangam's records");
expect(labelFor("web_fetch", { url: "https://example.org/a/b" })).toBe("Reading · example.org");
expect(labelFor("record_findings", { findings: [1, 2, 3] })).toMatch(/3 findings/);
expect(labelFor("ls", {})).toBeNull();
expect(labelFor("no_such_tool", {})).toBe("Working");
expect(nameFromResult("compare_fit", "Funder comparison · Example Trust\n...")).toBe("Comparing funders · Example Trust");
// phases: three db_query steps in a row make one phase titled by the label
```

- [ ] **Step 2: Run** `cd frontend && npx vitest run lib/toolLabels.test.ts`. Expected: FAIL, module not found.
- [ ] **Step 3: Implement**, then move every consumer to `labelFor`, delete the two maps and `BY_TOOL`. A phase's title is
  `labelFor(tool)` without detail; consecutive steps of one tool join one phase.
- [ ] **Step 4: Run** `npm test && npm run lint && npm run build`. Expected: all pass; `grep -rn "humanizeTool\|BY_TOOL\|TOOL_LABELS" features lib` empty.
- [ ] **Step 5: Stage** the frontend changes.

### Task 4: Source codes in words, one list

**Files:**
- Create: `backend/app/core/sources.py`
- Modify: `backend/app/schemas/profiles.py:33`, `backend/app/matching/rules.py:402`, `backend/app/ask/instructions.md` (rule 5),
  `frontend/features/registry/.../OrgOverview.tsx:14` (drop `SOURCE_TYPES`, read the served words)
- Test: `backend/tests/test_sources.py`, the `OrgOverview` test

**Interfaces:**
- Produces: `SOURCE_WORDS: dict[str, str]` (the eight approved pairs, staff_dataset "Sangam vetted sources");
  `source_words(code: str | None) -> str`, "another source" for an unknown or empty code. The profile schema gains
  `source_words: str` beside `source_type`.

- [ ] **Step 1: Write the failing tests**: `source_words("staff_dataset") == "Sangam vetted sources"`;
  `source_words("legacy_thing") == "another source"`; every `SOURCE_WORDS` value appears in `instructions.md` rule 5 and
  no `source_type` code does; a rules check line for a seed claim reads "Sangam's starter data".
- [ ] **Step 2: Run** `pytest tests/test_sources.py -q`. Expected: FAIL, module missing.
- [ ] **Step 3: Implement** and wire the three backend users; rule 5 reads "claimed by <the source in words>" and lists them.
- [ ] **Step 4: Run** `pytest -m "not integration" -q` and `cd frontend && npm test`. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 5: No ids on screen

**Files:**
- Modify: `frontend/features/registry/.../indexRows.ts:28-29`, `frontend/features/ask/lib/citations.ts:99`,
  `backend/app/ingest/catalog/catalog.py:979`, `seed/graph_seed.py:56,90,141`
- Test: `indexRows` and `citations` tests

- [ ] **Step 1: Write the failing tests**: a row with no name reads "an organisation" / "a funder" and its href is unchanged;
  a `[score:7]` chip reads "a Funder Match score" and links as before; no rendered text matches `/#\d+/`.
- [ ] **Step 2: Run** `npx vitest run` on those tests. Expected: FAIL on the text.
- [ ] **Step 3: Implement.** Internal vetting as a source reads "Sangam vetting team · checked {date}".
- [ ] **Step 4: Run** `npm test` and `pytest -m "not integration" -q`. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 6: Ask's wording rule, result headers and canary

**Files:**
- Modify: `backend/app/ask/instructions.md` (new rule), `backend/app/ask/tools/matching_tools.py:87,127,396,490`,
  `backend/tests/evals/golden.jsonl` (one canary case), the eval check for it
- Test: `backend/tests/test_ask_prompt.py` (or the existing prompt test file)

- [ ] **Step 1: Write the failing tests**: `compare_fit`'s result opens `Funder comparison · `; the quick scans' headers
  contain no tool name; `instructions.md` contains the rule "never name a tool, table, column, id, code or rubric version".
- [ ] **Step 2: Run** `pytest tests/test_matching_tools.py tests/test_ask_prompt.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**, and add a `canary` eval case whose check fails an answer matching `\b[a-z]+_[a-z_]+\b`, any
  registered tool name, or `match-v\d`. Update `nameFromResult` if the header text changed.
- [ ] **Step 4: Run** the unit tests. Expected: PASS. The eval is the author's: `make evals TAG=canary`.
- [ ] **Step 5: Stage.**

### Task 7: Failure words for Scout and Pitch

**Files:** Modify `frontend/lib/toolLabels.ts` (`stepNote`, `reason`), `features/ingest/.../failures.ts`; test in `lib/toolLabels.test.ts`.

- [ ] **Step 1: Write the failing tests**: 403 → "the site refused", 404 → "page not found", 503 → "the site was down",
  "ReadTimeout" → "the search timed out", "KeyError: x" → "could not finish".
- [ ] **Step 2: Run** `npx vitest run lib/toolLabels.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement**; never return an exception type name.
- [ ] **Step 4: Run** `npm test`. Expected: PASS.
- [ ] **Step 5: Stage.**

### Task 8: Source names in the database

**Files:**
- Create: `db/migrations/0085_plain_source_names.sql`
- Modify: the writers that produce the old names (find with `grep -rn "activity backfill\|staff-sources\|org-grant-intelligence\|ProPublica" backend seed scripts`;
  `foreign.py:49` `FILING_NAME` only if it is written to `source_name`; the `staff-sources` bucket name stays),
  `seed/data/programs.json`, `seed/data/grants.json`, `seed/graph_seed.py`
- Test: `backend/tests/test_migration_integrity.py` (integration) and a unit test over the writers

- [ ] **Step 1: Write the failing tests**: no writer string contains "(activity backfill)", "staff-sources " as a
  source name, "org-grant-intelligence" or a GitHub URL in `seed/data`; the migration applies cleanly on the integration DB.
- [ ] **Step 2: Run** `pytest tests/test_seed.py -q` (or the writers' test). Expected: FAIL.
- [ ] **Step 3: Write the migration**: a commented dry-run `SELECT count(*)` per rule, then batched `UPDATE`s by `ctid`
  ranges of ~50k for the four rules (drop " (activity backfill)"; "staff-sources …" → "Sangam vetted sources", keeping a
  bracketed year; "org-grant-intelligence <FILE>.md" → "Sangam research notes on <organisation>" from the row's own name;
  ProPublica spellings → "ProPublica Nonprofit Explorer (US tax filings)"). Patterns only, no names. Change the writers.
- [ ] **Step 4: Run** `pytest -q` (with the compose Postgres up) and `make migrate` locally. Expected: PASS, migration applied.
- [ ] **Step 5: Stage.** The author runs the dry-run counts and `make migrate ENV=staging`.
