# Pool researcher context (#555) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A pool research stops chasing MCA sites, staff files and company-data aggregators, because its request says what the pool row already holds and where the rest comes from.

**Architecture:** Text changes only, plus one function. `pool/worker.py::request()` passes the row's MCA facts and two scope sentences; the researcher prompt and the funder skill learn what to do with them. The statutory yearly figures, themes and Funder Match keep coming from `make csr-funder-data`, run in batches after a pool batch, as a documented step, not code.

**Tech Stack:** Python 3.12, pytest, Markdown prompts.

**Spec (short design, agreed in conversation 2026-12-06):**
- Request passes CIN, 3-year average CSR spend, MCA themes and last filed year; says yearly statutory figures load from MCA data separately; says staff files are out of scope.
- With no staff files chosen, a staff file is never a gap's source and never a reason for `partial`.
- `funder-intake-research`: when the task gives a CIN, skip company-data sites; go to the funder's own domain and its exchange-filed annual report.
- After a pool batch, run `make csr-funder-data` (mca, themes, match) in a batch; dry run first, since `themes` calls a model.
- Not doing: a per-row MCA call in the worker; the researcher reading the MCA staff sheet.
- Split out to #590: loading MCA project lines into `funder_activity`, which `themes` reads; nothing writes them today.

## Global Constraints

- Comments are one or two lines (`.claude/rules/comments.md`). No new tool, table, setting or migration.
- No `make wiki-update` on this PR. CHANGELOG gets one line; ARCHITECTURE.md the batch step.
- Money in the request is crore, two decimals, with the ₹ sign: `₹2.60 crore`.
- The MCA sentences appear only when `"mca_csr"` is in `signals["sources"]`; a foreign or IATI row's request is unchanged apart from the staff sentence.
- Public repo: tests and docs use invented names only (Acme), never a pool funder's.

## Review Focus

1. A row whose `csr_spend_3y_avg_cr` is `None` or `0` with `mca_csr` in sources: no spend sentence, no "₹0.00 crore", but the "loaded separately" sentence still appears.
2. `themes` missing, empty, or a string rather than a list: no "under: ." fragment, no Python list repr.
3. `csr_spend_3y_avg_cr` arrives as `Decimal` or `str` from psycopg: formatted, not crashed.
4. A non-pool Import run (staff picked files) keeps reading staff sheets: the prompt change must only affect "none listed".
5. A researcher that finds CSR spend in the funder's own annual report still records it; only the statutory sites are skipped.

---

### Task 1: The request says what the row holds

**Files:**
- Modify: `backend/app/ingest/pool/worker.py` (`request()`, lines ~43-61)
- Test: `backend/tests/test_funder_pool.py` (`class TestScoutRequest`)

**Interfaces:**
- Produces: `request(row: dict[str, Any]) -> str`, unchanged signature. Reads `row["csr_spend_3y_avg_cr"]` (may be absent, `None`, `Decimal`, `str`), `signals["sources"]`, `signals["themes"]`, `signals["last_india_year"]`.

Exact copy, in this order, after the existing CIN/IATI/EIN lines and before "Research this one organisation only…":

- When `mca_csr` in sources and the average is above 0:
  `Its MCA CSR filings average ₹{avg:.2f} crore a year over three years, the latest for {last_india_year}.`
  (drop `, the latest for …` when `last_india_year` is missing)
- When `mca_csr` in sources and themes is a non-empty list:
  `MCA lists its CSR work under: {', '.join(themes)}.`
- When `mca_csr` in sources:
  `Sangam loads its yearly statutory CSR figures from MCA data separately: do not look for them on mca.gov.in or csr.gov.in. Record CSR spend its own annual report states; otherwise one csr_spend gap for every year, reason not_reached, detail "loaded from MCA data separately".`
- Always:
  `No staff files are chosen for this run: do not call read_source_rows, and a staff file is never a gap.`

- [ ] **Step 1: Write the failing tests** in `TestScoutRequest`:

```python
MCA = {"sources": ["mca_csr"], "themes": ["education", "health care"], "last_india_year": "FY2024-25"}

def test_an_mca_filer_gets_its_spend_themes_and_where_the_years_come_from(self):
    text = worker.request({"name": "Acme Ltd", "category": "indian_csr", "cin": "U00000MH2000PLC000000",
                           "csr_spend_3y_avg_cr": Decimal("2.597"), "signals": MCA})
    assert "average ₹2.60 crore a year over three years, the latest for FY2024-25." in text
    assert "MCA lists its CSR work under: education, health care." in text
    assert "do not look for them on mca.gov.in or csr.gov.in" in text

def test_no_spend_sentence_without_a_positive_average(self):
    for avg in (None, 0, "0"):
        text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None,
                               "csr_spend_3y_avg_cr": avg, "signals": MCA})
        assert "₹" not in text and "loaded from MCA data separately" in text

def test_themes_that_are_not_a_list_are_left_out(self):
    for themes in (None, [], "education"):
        text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None, "csr_spend_3y_avg_cr": "1.5",
                               "signals": {**MCA, "themes": themes}})
        assert "lists its CSR work" not in text

def test_a_row_not_from_mca_gets_no_mca_lines(self):
    text = worker.request({"name": "Sweden", "category": "bilateral_multilateral", "cin": None,
                           "csr_spend_3y_avg_cr": None, "signals": {"sources": ["oecd_philanthropy"]}})
    assert "MCA" not in text and "mca.gov.in" not in text

def test_every_request_says_no_staff_files(self):
    text = worker.request({"name": "Acme", "category": "indian_csr", "cin": None, "signals": {}})
    assert "No staff files are chosen for this run" in text
```

- [ ] **Step 2: Run them; expect FAIL** — `cd backend && pytest tests/test_funder_pool.py -k TestScoutRequest -q`
- [ ] **Step 3: Implement** in `request()`. Use `row.get("csr_spend_3y_avg_cr")` (older tests pass rows without it); convert with `float()` inside a guard for `None`.
- [ ] **Step 4: Run; expect PASS**, plus the existing `TestScoutRequest` tests unchanged. `ruff check .`
- [ ] **Step 5: Commit** — `feat(pool): the request says what the pool row already knows (#555)`

### Task 2: The researcher prompt and the funder skill

**Files:**
- Modify: `backend/app/ingest/prompts/entity_researcher.md` (line ~24 STAFF DATASETS LAST; line ~34 gap reasons)
- Modify: `backend/app/ingest/instructions.md` (line ~99)
- Modify: `backend/app/ingest/skills/research/funder-intake-research/SKILL.md` (Indian CSR list, ~line 237)
- Test: `backend/tests/test_funder_pool.py` or the existing prompt test module that loads `entity_researcher.md`

Exact copy:

- `entity_researcher.md` line 24: replace
  `With none listed, staff chose none: do not call it, and record each staff-only fact as a \`blocked\` gap under the concept it belongs to (\`csr_spend\` for a filing's spend), never a concept of its own.`
  with
  `With none listed, staff chose none: do not call it. A staff file not chosen is never a gap's source and never a reason for \`partial\`: a concept only a staff file would hold gets its gap from the web sources you read.`
- `entity_researcher.md` line 34: `a staff file that failed or was not selected` → `a staff file that failed`.
- `instructions.md` line 99: after `say "no staff files were selected" in every researcher's task` add `; that is a scope, not a gap`.
- `SKILL.md`, Indian CSR list, item 1 gets a second sentence:
  `When your task says Sangam loads the MCA figures separately, skip this step.`
  and after the list, before "**US foundations…**":
  `**When your task gives the CIN, open no company-data site** (InstaFinancials, IndiaFilings, Zauba, Tofler and the like), not even as a lead: the CIN already identifies the company. Go to its own domain and the annual report it files with the stock exchange.`

- [ ] **Step 1: Write the failing test** — `test_no_staff_file_is_a_gap_when_none_were_chosen`: read `entity_researcher.md` and assert `"never a gap's source and never a reason for `partial`"` is in it and `"was not selected"` is not; read the funder SKILL.md and assert `"When your task gives the CIN, open no company-data site"` is in it. Put it beside the existing test that reads these prompt files (find with `git grep -n "entity_researcher.md" backend/tests`).
- [ ] **Step 2: Run; expect FAIL.**
- [ ] **Step 3: Edit the three files** with the exact copy above.
- [ ] **Step 4: Run the test and the prompt/spec tests** — `pytest tests -k "prompt or skill or spec or ingest_agent" -q`; expect PASS.
- [ ] **Step 5: Commit** — `fix(import): no staff file is a gap when none were chosen; skip aggregators when the CIN is known (#555)`

### Task 3: Docs

**Files:**
- Modify: `docs/ARCHITECTURE.md` (the funder pool section)
- Modify: `docs/CHANGELOG.md` (Import / funder pool)

- [ ] **Step 1:** ARCHITECTURE.md, funder pool section, add two sentences: the request carries the row's MCA spend, themes and last filed year, and tells the researcher the yearly statutory figures come from MCA data; after a pool batch, `make csr-funder-data` (dry run, then `APPLY=1`) loads those years, themes new activity lines and re-runs Funder Match — themes calls a model, so the dry run's count is checked first.
- [ ] **Step 2:** CHANGELOG line under the pool entries: `Pool requests carry the row's MCA facts; no staff file is a gap when none were chosen; a known CIN skips company-data sites (#555).`
- [ ] **Step 3: Commit** — `docs: pool researcher context and the csr-funder-data batch step (#555)`

### Task 4: Trial (asks before spending)

Not code. Ask the user before running: it spends model time (~5 researches).

- [ ] **Step 1:** Pick 5 pending rows over ₹1 cr: 3 with a CIN, 2 without, none named in the PR.
- [ ] **Step 2:** Run them through the worker locally against a database copy or as the user directs; collect the Langfuse trace links.
- [ ] **Step 3:** Compare with the last 3,955 pool runs (92% `partial`, 2,821 citing staff files; 2,521 MCA gaps; 1,641 aggregator mentions): count `partial`, staff mentions, mca.gov.in/csr.gov.in reads, aggregator reads. Aggregate counts and trace links only go on the PR.

Then the usual pre-PR steps: unit suite, ruff, `/code-review`, `/security-review`, the browser review page, and wait for go.
