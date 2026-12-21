# Plan: a signed-in member's documents insert can't escalate privacy or spoof a funder (#695)

## Problem

A signed-in org member can insert a `documents` row straight through Supabase's auto-generated Data API
(`POST /rest/v1/documents`), running as the `authenticated` role. Two things fail to stop them:

- **The grant is table-wide.** `GRANT INSERT ON documents TO authenticated` (`0025_table_grants.sql:65`)
  lets them name *any* column.
- **The RLS policy only checks the org and the path.** `documents_insert` (`0027_rls.sql:125`, tightened by
  `0056_documents_path_in_org.sql`) checks `org_id` is writable (or staff) and that `storage_path` sits in the
  org's own vault folder. It says nothing about the *values* of `is_public`, `funder_id` or `uploaded_by`.

So a member of an org can insert a row with `is_public = true` (a private vault doc made world-readable to every
signed-in user), a chosen `funder_id` (attaching a forged document to a funder), an `uploaded_by` pointing at
someone else (spoofing who created it), and any `source_name` / `doc_type` (e.g. `"Official audit"`), and it lands
in that org's Doc Vault. Confirmed locally: a member of org 1 inserted a row with `is_public = true`,
`source_name = 'Official audit'`, `doc_type = 'annual_report'` that showed in the vault with no Delete control.

There are **two** legitimate caller (non-staff, `authenticated`, under RLS) inserts, and both must keep working:

| Path | Code | `source_name` | `is_public` | `funder_id` | `uploaded_by` |
|---|---|---|---|---|---|
| Doc Vault upload (`POST /api/documents`) | `repositories/documents.py:87` | `'vault upload'` | `false` | — (NULL) | the caller (`require_user` → `users.id`) |
| Sangam Pitch "save version" (`save_version`) | `repositories/proposals.py:150` | `'Sangam Pitch'` | `false` | — (NULL) | the caller |

They agree on the three fields that matter — private, no funder, attributed to the caller — but **differ** on
`source_name` (`'vault upload'` vs `'Sangam Pitch'`), `doc_type` (`proposal_draft`) and `is_ai_generated` (Pitch
sets it `true`). So those cannot be pinned to a single value without breaking Pitch. The gap is only reachable by
going around the app to the Data API.

## Goal

A non-staff caller may insert only a **private, funder-less** document **attributed to themselves** into its own
org's vault. Staff keep the freedom to write public library docs and funder docs (they already do, on the owner
pool and as staff under RLS). Both legit caller paths — the vault upload and Pitch's save version — keep working
unchanged.

## 1. Pin the values in RLS — the real fix

A new migration (`db/migrations/00NN_documents_insert_values.sql`) tightens the insert policy so a non-staff
caller's row must be private, carry no funder, and be attributed to the caller:

```sql
ALTER POLICY documents_insert ON documents
  WITH CHECK (
    (SELECT app.is_staff())
    OR (
      org_id IN (SELECT app.my_writable_org_ids())
      AND (storage_path IS NULL OR starts_with(storage_path, 'org-vault/' || org_id::text || '/'))
      AND is_public = false
      AND funder_id IS NULL
      AND uploaded_by = (SELECT app.user_id())
    )
  );
```

- Keeps `0056`'s org-and-path check and adds three value checks for non-staff.
- `app.user_id()` (`0024_access_functions.sql:28`) is the caller's internal `users.id` — what both app paths
  already write — **not** `auth.uid()` (that is the Supabase `sub`).
- `app.is_staff()` still lets staff set `is_public`/`funder_id`/`uploaded_by`, matching how staff create public
  library and funder documents.
- Both legit paths pass: each writes `is_public = false`, leaves `funder_id` NULL, and sets `uploaded_by` to the
  caller's own id.

`WITH CHECK` is the idiomatic fit here — it pins *values* per role, declaratively, which neither a plain column
grant nor a trigger does as cleanly (a blanket trigger would also catch the staff/owner-pool paths that
legitimately create public and funder docs).

**Not pinned: `source_name`, `status`, `doc_type`, `is_ai_generated`.** These differ between the two legit caller
paths (vault upload writes `source_name = 'vault upload'`; Pitch writes `'Sangam Pitch'`, `doc_type =
'proposal_draft'`, `is_ai_generated = true`), so pinning any of them to a single value would break Pitch's save.
They stay caller-settable. The abuse that matters — privacy escalation, funder forgery, identity spoof — is the
three pinned fields, not the labels.

**Residual (accepted):** a member can still mislabel `source_name`/`doc_type` on a document **in their own
private vault** (e.g. `source_name = 'Official audit'`). It is contained — private, their own org, correctly
attributed to them. Closing it too would mean allowlisting `source_name IN ('vault upload','Sangam Pitch')` for
non-staff, which couples the policy to app string constants; left out as too brittle for the value.

## 2. Narrow the column grant — defense in depth

In the same migration, replace the table-wide grant with the exact columns the two legit caller inserts name
(their union):

```sql
REVOKE INSERT ON documents FROM authenticated;
GRANT INSERT (org_id, title, doc_type, source_name, storage_path, content_hash,
              content_md, uploaded_by, fetched_at, is_public, is_ai_generated, status)
  ON documents TO authenticated;
```

- A caller can no longer even *name* `funder_id`, `source_url` or `extractor_version` — the Data API insert errors
  before RLS runs. `funder_id` is thus blocked twice (grant + the RLS NULL check).
- `is_public` and `uploaded_by` stay grantable because the app names them; RLS (step 1) pins their *values*.
- `is_ai_generated` is included because Pitch's draft insert sets it `true`.
- The owner pool (Scout `save_research`, `make staff-source`, seed) connects as the superuser owner, which grants
  don't constrain, so the `source_dataset` insert (`repositories/documents.py:145`) and Scout's catalog writer
  (`ingest/catalog/writer.py:338`) are unaffected.

Column grants alone would be brittle (they rely on defaults and break when a new column is added), so they back up
the RLS check rather than replace it.

## 3. Tests

Integration tests against the RLS-enabled Postgres (the `integration` mark, like `test_agent_rls.py`):

1. Non-staff member, own org, `is_public = true` → insert refused.
2. Non-staff member, own org, `funder_id` set → insert refused.
3. Non-staff member, own org, naming `funder_id` at all → refused by the grant.
4. Non-staff member, own org, `uploaded_by` = another user's id → insert refused.
5. Non-staff member, own org, private + no funder + self-attributed + vault path → inserts (the legit upload works).
6. Staff, `is_public = true` and a `funder_id` → inserts (staff unchanged).

Plus two regression checks on the real app paths, which must not break: `POST /api/documents` (vault upload) still
returns 200 and writes a private row, and Pitch's save version (`source_name = 'Sangam Pitch'`,
`is_ai_generated = true`) still inserts.

## 4. Docs

- `docs/ARCHITECTURE.md`, auth/RLS section: a non-staff documents insert is private and funder-less; staff and the
  owner pool are unchanged.
- `docs/CHANGELOG.md`: one line naming the migration and #695.
- `CLAUDE.md` already describes `documents_insert` (`0056`); extend that sentence with the value pin.

## 5. How to check it

- As a non-staff member, `POST /rest/v1/documents` with `is_public: true` → `42501` (RLS) or a column-permission
  error. With `funder_id` → same.
- As the same member, upload a file through the app's Doc Vault → still works, row is private.
- `make migrate` then the integration tests above pass.

## Before deploying

Run the migration (`make migrate ENV=staging`, after a backup) **before** the backend deploy — the tighter policy
is backward-compatible with the current app (both caller paths already write private, funder-less, self-attributed
rows), so order is not fragile, but the migration must be applied for the hole to close. No `make match` or data
backfill needed.

Clean-up: the test rows created while confirming the bug (`TEST #695`, `kkw`, `kkw1`, `kkw12` on production; local
row 8157) should be deleted from the `documents` table.
