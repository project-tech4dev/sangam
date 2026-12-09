# Stale carried gaps (#593) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A gap that records Sangam's own failure (disk full, staff file not chosen) is retried, never carried; saved rows are corrected once.

**Architecture:** One predicate `ours(gap)` in `research/contract.py`; `saved.py` treats it like `not_reached`;
`_merged` drops the earlier row's `ours` gaps. A data migration cleans saved details and requeues pool rows.

**Tech Stack:** Python 3.12, pytest, Postgres SQL migration.

**Spec:** `features-plans/funder-pool/2026-12-09-stale-carried-gaps.md`

## Global Constraints

- Worktree `/Users/vinod/GitHub/sangam-gaps`, branch `fix/stale-carried-gaps`. No push, no PR until asked.
- Disk regex (case-insensitive): `disk space|no space left|enospc`.
- Staff regex (case-insensitive): `\bstaff\b[^.;]*\b(selected|chosen)\b|no staff (file|workbook|sheet)`.
- Replacement detail: `Not found in the public sources read.` (gap detail min_length is 3).
- Comments 1–2 lines; no new modules beyond the migration; tests use invented names only.
- The migration is not applied to staging or production by this work.

## Review Focus

- A detail that merely mentions staff ("staff strength not stated") must not match `ours`.
- A gap with no `detail` key or a `None` detail must not raise in `ours`.
- Today's own disk gap stays in the saved row (only the earlier row's are dropped).
- After stripping, a detail like "No CSR filing readable." keeps its first clause intact.
- Requeue touches only done/not_saved rows, never running or pending ones.

---

### Task 1: `ours` and how research uses it

**Files:**
- Modify: `backend/app/ingest/research/contract.py` (beside `written_by_save`)
- Modify: `backend/app/ingest/research/saved.py` (`to_try`, `worth_a_run`, `goal_lines`)
- Modify: `backend/app/ingest/tools/research_tools.py::_merged` (the `open_gaps = spread(...)` line)
- Test: `backend/tests/test_top_up_research.py`

**Interfaces:**
- Produces: `contract.ours(gap: dict) -> bool`; `saved.retry(gap: dict) -> bool` = `reason in RETRY or ours(gap)`.

- [ ] **Step 1: Write the failing tests**
  - `TestOurs`: true for "ERROR: Sangam's server ran out of disk space", "No CSR filing readable; no staff files selected.",
    "staff workbooks not selected for this run"; false for "NSE timed out", "staff strength not stated", `{}`, `{"detail": None}`.
  - `TestGoals`: a `blocked` gap with a disk detail is counted by `to_try` and `worth_a_run`, and `goal_lines`
    lists it as not reached, not under "Also open".
  - `TestSavingATopUp`: earlier row holds a staff gap and a `not_stated` gap → the inserted row keeps the
    `not_stated` gap and not the staff one; a disk gap in today's research is kept.
- [ ] **Step 2:** `cd backend && pytest tests/test_top_up_research.py -q` → the new tests FAIL.
- [ ] **Step 3:** Implement `ours`, `retry` (used by the three `saved.py` places), and in `_merged` filter
  `[g for g in earlier gaps if not ours(g)]` before `spread`.
- [ ] **Step 4:** `pytest tests/test_top_up_research.py tests/test_research_contract*.py -q && ruff check .` → PASS.
- [ ] **Step 5:** Commit `fix(import): a gap about our own failure is retried, not carried`.

### Task 2: Migration `0077_research_our_failure_gaps.sql`

**Files:** Create `db/migrations/0077_research_our_failure_gaps.sql`

- [ ] **Step 1:** `UPDATE entity_research` setting `gaps` to each element with the staff clause removed from
  `detail` (`regexp_replace(detail, '[;,]?\s*[^.;]*\mstaff\M[^.;]*\m(selected|chosen)\M[^.;]*|[;,]?\s*no staff (file|workbook|sheet)[^.;]*', '', 'gi')`),
  trimmed, and the replacement detail when under 3 characters; only rows where some detail matches the staff regex.
- [ ] **Step 2:** `UPDATE funder_pool` → pending, `last_error` NULL, `attempts = greatest(attempts - 1, 0)`,
  `updated_at = now()`, where `ingest_status IN ('done','not_saved')` and the newest non-`wrong_entity`
  `entity_research` row for `research_slug` has a disk-matching detail.
- [ ] **Step 3:** On the local database, insert two invented rows (one staff, one disk + pool row), `make migrate`,
  and check: details cleaned, "No CSR filing readable." kept, pool row pending; rerunning changes nothing.
- [ ] **Step 4:** `pytest tests/test_migration_integrity.py -m integration -q` → PASS. Commit.

### Task 3: Docs

- [ ] CHANGELOG line under Import; one sentence in ARCHITECTURE's research section: our own failures are retried,
  never carried. Commit.
