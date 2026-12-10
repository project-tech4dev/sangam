# MCA filed-sector themes (#560) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A funder with no theme gets Schedule VII clause tags from its MCA filed sectors, on save and once by backfill.

**Architecture:** One module `app/ingest/funder_data/sectors.py` holds the name→clause table and `sync`; the funder
save and a new `sectors` step of `make csr-funder-data` both call `sync`.

**Tech Stack:** Python 3.12, psycopg, pytest (integration tier on :5433).

**Spec:** `features-plans/tagging/2026-12-10-mca-filed-sector-themes.md`

## Global Constraints

- Worktree `/Users/vinod/GitHub/sangam-mca-themes`, branch `feat/mca-filed-sector-themes`. No push, no PR until asked.
- `tagged_by = 'mca-filed-sector'`; only `csr_sector` tags; never delete or change another writer's row.
- Invented names only (`Zz …`); comments 1–2 lines; no model calls.

## Review Focus

- A funder whose only theme is ours must not count as "has a theme" (else the tags flip off on the next save).
- A plan (`Gate(plan=True)`) writes nothing.
- A pool row with `signals` missing, `{}`, or `themes` not an array gives nothing and does not fail the save.
- Two pool rows for one funder: union of their sectors.
- Sector names compare trimmed and lower-cased.

---

### Task 1: `sectors.py` with `sync`

**Files:** Create `backend/app/ingest/funder_data/sectors.py`; test `backend/tests/test_mca_sectors.py` (unit for the
table, integration for `sync`).

**Interfaces:** Produces `CLAUSE_OF: dict[str, str | None]`, `TAGGER = "mca-filed-sector"`,
`async def sync(conn, funder_id: int, run_id: int | None = None) -> int` (rows added, or minus rows dropped).

- [ ] Tests: `test_every_name_maps_or_is_excluded` (sports → `csr-sports`, nec/funds → None);
  integration on invented funder + pool row: `test_a_funder_with_no_theme_gets_clauses`,
  `test_a_funder_with_a_theme_gets_none`, `test_research_theme_drops_ours`, `test_excluded_names_give_nothing`,
  `test_bad_signals_give_nothing`.
- [ ] Run → FAIL; implement; run → PASS; `ruff check .`; commit.

### Task 2: On save and as a backfill step

**Files:** `backend/app/ingest/catalog/promote.py::_promote_funder`; `backend/app/ingest/funder_data/csr.py`
(`STEPS` gains `sectors` before `match`; `run(pool, funder, apply, out)` in `sectors.py`); Makefile help text;
`docs/CHANGELOG.md` (unmerged); `docs/ARCHITECTURE.md` §4 one sentence.

- [ ] Test `test_a_save_tags_a_themeless_funder` (promote with a pool row) and that a plan writes nothing.
- [ ] Run → FAIL; implement; PASS; local dry run `python -m app.ingest.funder_data.csr --steps sectors`; commit.
