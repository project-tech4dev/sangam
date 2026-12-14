# Partner lines link by CSR-1 (#556) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A partner line links to the Sangam org whose CSR-1 it carries, at write time, at promote time and once for saved lines.

**Architecture:** `_partner_org` passes the line's CSR-1 to `resolve_org` (identifier step first); `link_partner_lines`
adds a CSR-1 match beside its name match; migration `0078` backfills by CSR-1, then exact name or alias, unique only.

**Tech Stack:** Python 3.12, psycopg, pytest (integration tier, compose Postgres on :5433), SQL migration.

**Spec:** `features-plans/data-model/2026-12-09-partner-csr1-linking.md`

## Global Constraints

- Worktree `/Users/vinod/GitHub/sangam-csr1`, branch `fix/partner-csr1-linking`. No push, no PR until asked.
- CSR-1 compare: `upper(btrim(...))` on both sides; `org_identifiers.id_type = 'csr1'`.
- Only Indian lines (`recipient_country IS NULL OR 'IN'`), only `kind = 'partner'`, only `partner_org_id IS NULL`.
- Invented names only (`Zz …`, `CSR000Z…`); comments 1–2 lines; no new modules.

## Review Focus

- A CSR-1 held by two orgs links neither (backfill); `resolve_org` returns the first — acceptable, it is one row per value in practice.
- A blank or NULL `partner_csr1` never matches anything.
- A line already linked is never relinked.

---

### Task 1: Write time and promote time

**Files:** Modify `backend/app/ingest/catalog/promote_facts.py` (`_partner_org` and its caller ~line 383),
`backend/app/ingest/catalog/promote.py::link_partner_lines`. Test: `backend/tests/test_cov_promote_extra.py`.

- [ ] **Step 1:** Tests:
  - `test_link_partner_lines_matches_the_csr1_not_the_name`: org `Zz Csr Trust` with identifier `csr1 = CSR000Z1`;
    a line named `Zz Other Spelling` with `partner_csr1 = ' csr000z1 '` links; a line with `CSR000Z2` does not.
  - `test_a_partner_line_links_by_its_csr1_at_write_time`: promote funder research with a partner finding whose name
    differs from the org but whose `partner_csr1` is the org's → the line's `partner_org_id` is that org.
- [ ] **Step 2:** `pytest tests/test_cov_promote_extra.py -k csr1 -q` → FAIL.
- [ ] **Step 3:** `_partner_org(conn, name, csr1: str | None)` passes `{"csr1": csr1.strip()}` when set; caller passes
  `f.partner_csr1`. `link_partner_lines` loads the org's csr1 values and also selects `partner_csr1`, linking a row
  when its trimmed, upper-cased CSR-1 is one of them.
- [ ] **Step 4:** Same pytest → PASS; `ruff check .`. Commit `fix(import): a partner line links to the org holding its CSR-1`.

### Task 2: Migration `0078_partner_lines_link_csr1.sql`

- [ ] **Step 1:** Two UPDATEs on unlinked Indian partner lines: (a) by CSR-1 via `org_identifiers` grouped to values
  held by exactly one org; (b) remaining lines by `lower(btrim(partner_name))` against orgs' lowered name or alias,
  names held by exactly one org.
- [ ] **Step 2:** Integration test in `tests/test_migration_integrity.py` style or a direct run on local DB with invented rows:
  unique CSR-1 links, shared CSR-1 links neither, rerun changes nothing. `make migrate` locally.
- [ ] **Step 3:** CHANGELOG line (unmerged), ARCHITECTURE sentence where partner linking is described. Commit.
