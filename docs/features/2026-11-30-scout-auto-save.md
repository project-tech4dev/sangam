# Scout saves new organisations itself

## Context

Today nothing Scout researches reaches Sangam until a person opens Review and presses **Review & save**. The supervisor is told "after research, report and stop", `SaveQuestions` pauses every `promote_research`, and the funder-pool worker tells Scout "do not save anything". With the pool running, Review is the bottleneck: research is paid for and the funder still isn't in Sangam.

Wanted: Scout saves automatically, with only three rules:
1. **New or already held?** Save automatically only when it is a new organisation. One Sangam already holds waits for Review, as now.
2. **Let the model decide close names.** When the name only resembles a stored one (trigram), one model call says SAME / DIFFERENT / UNSURE. DIFFERENT → save it as new. SAME or UNSURE → hold for a person.
3. **30% floor, automatic save only.** If the saved profile would be under 30% complete (the Done screen's bar), roll back and hold. A person can still save it from Review.

Same rules for Scout chats and the funder-pool worker. This replaces #520's seven rules (Vinod's issue; agree with him first, his branch also claims migration `0066`).

## How it fits

```
Scout supervisor ──task──▶ entity-researcher ──save_research──▶ entity_research row
        │  (task returns {slug,...})
        ▼
 [NEW] AutoSave middleware (supervisor only, after each `task`)
        │  autosave(slug, scope)            [NEW] app/ingest/catalog/autosave.py
        ├─ already saved / resolved to a held entity ─▶ hold "already in Sangam"
        ├─ dry run Gate(plan=True): case-4 close name?
        │     └─ [NEW] identity.decide(research, candidates) ─▶ SAME/UNSURE: hold
        │                                                    └▶ DIFFERENT: decisions {item: "new"}
        ├─ save_to_catalog(slug, scope, decisions, floor=0.30)
        │     └─ in the transaction: share < 30% ─▶ SaveRefused, rollback ─▶ hold "15% complete"
        └─ record outcome on the research row (saved / held + reason)
Done screen: saved rows already show as saved; held rows show the reason
```

Worked examples:

| Research | Matcher | Model | Share | Result |
|---|---|---|---|---|
| Ambuja Foundation, never in Sangam | none | — | 46% | Saved automatically |
| Oil India Ltd | trigram → Indian Oil | DIFFERENT (CINs differ) | 38% | Saved as new funder |
| HDFC Bank CSR | exact → HDFC Bank [funder:12] | — | — | Held: already in Sangam |
| "Tata Trusts" | trigram → Sir Dorabji Tata Trust | UNSURE | — | Held: "might be Sir Dorabji Tata Trust" |
| Small NGO, 2 of 9 topics | none | — | 22% | Rolled back, held: "22% complete, under 30%" |

## Milestones (one PR each, stacked; stop for review after each)

### M1. `autosave()` and the 30% floor (no model yet)
- `app/ingest/catalog/save.py`: `save_to_catalog(..., floor: float | None = None)`. After `promote`, compute the share with `_rows_now(conn, kind, entity_id)` over `concepts_for(kind)` (`app/ingest/research/expectations.py:449`), the same formula as `done.ts:53` (`completeness`). Below the floor → raise `SaveRefused`, so the transaction rolls back. The `finally` block (`snapshots.moved`, ~:300) already undoes moved documents. Manual Review passes no floor.
- New `app/ingest/catalog/autosave.py::autosave(slug, scope) -> Outcome(saved | held, reason)`:
  - Hold when the slug's research is already linked to an entity (`_resolved` / `resolved_*_id`) or the matcher resolves it (MERGEABLE methods), with reason "already in Sangam".
  - Run a dry run (`Gate(plan=True)`, as `write_preview` does). If a case-4 close-name item is asked, hold with "might be X". M2 replaces this with the model.
  - Otherwise call `save_to_catalog(slug, scope, {}, floor=0.30)`. A `SaveRefused` becomes a hold with its reason.
  - NGOs have no dry run, so use `org_match` (as `review_view` does) for the close-name check.
  - A steward saving a new NGO is refused by `_may_save`, which becomes a hold.
- Record the outcome on the research row. Add a migration with an `auto_save jsonb` column on `entity_research` (`{outcome, reason, at}`), numbered after whatever #520 takes.
- Settings: `SCOUT_AUTO_SAVE` (default on; `0` turns it off and restores today's behaviour), and `AUTO_SAVE_FLOOR` (default 0.30). Both go in `app/core/config.py`.
- Tests: in `tests/test_cov_ingest_tools_catalog.py` / `tests/test_ingest.py` style, one per row of the table above, with the identity call faked. Include a floor test that the rollback leaves no `funders` row.
- **Exit gate:** unit tests green, then on the local DB call `autosave` on 3 existing research rows (one new, one held, one under 30%).

### M2. The model decides close names
- New `app/ingest/catalog/identity.py::decide(research, candidates) -> Verdict(SAME|DIFFERENT|UNSURE, candidate_id, reason)`:
  - One structured-output call, with no tools and no web.
  - Input: the research's name, CIN, website, registered address, and parent; each candidate's same fields from `funders`/`orgs`.
  - Model: `RESEARCH_MODEL` via `agentkit/models.py`, setting `IDENTITY_MODEL`; `off` means always UNSURE, i.e. hold.
  - A SAME naming a non-candidate counts as UNSURE.
- `autosave` asks for a verdict when a case-4 item comes up:
  - DIFFERENT → re-run with `decisions={item_id: "new"}`.
  - SAME → hold, "same as X, already in Sangam".
  - UNSURE → hold, "might be X".
- The verdict goes in `auto_save.reason` and becomes a Langfuse score (`identity_verdict`), so it can be checked later, in line with the "a judge is a score first" practice.
- Tests: verdict parsing and the three branches. Add an eval (`TAG=identity`) on the 13 real pairs from #511 (Oil India/Indian Oil, ICICI/HDFC, Mankind/Gland…) plus one real rename.
- **Exit gate:** the eval gets 13 of 13 DIFFERENT, and the rename comes back SAME or UNSURE, never DIFFERENT.

### M3. Wire it into Scout and the pool
- `app/ingest/middleware.py`: a new `AutoSave` middleware on the supervisor only.
  - It wraps `task`. After the researcher returns, it parses the slug (as `worker.summaries` / `slugsOf` do) and calls `autosave(slug, chat_scope)`.
  - It appends one line to the task result ("Saved to Sangam" / "Held for review: …") so the supervisor reports it.
  - It never raises.
- `app/ingest/instructions.md` "Saving when asked" (:280-299) and :185: Scout now saves new organisations itself and reports what was saved and what was held. A request to save one that was held still goes through `promote_research`/`SaveQuestions` as now.
- `app/ingest/pool/worker.py::request`: drop "Do not save anything".
- `app/ingest/pool/job.py`:
  - After research, read `auto_save` and finish the row `promoted` (or keep `done` with the hold reason in `last_error`).
  - Also use `identity.decide` for the pre-research close-name branch (:60): DIFFERENT → research it, SAME → `skipped`, UNSURE → `needs_review` as now.
  - The worker's saves need a user. Check how the worker's scope is built today; if it has none, add a system user as #520 proposes.
- Tests: the middleware appends the outcome and never raises; the pool row statuses.
- **Exit gate:** a local Scout run of 2 funders (one new, one held) shows one saved and one held.

### M4. Done screen shows why it was held
- `CoverageOut` adds `auto_save`.
- In `frontend/features/ingest/components/DoneReport.tsx`, a held row shows its reason under the name (e.g. "Held: 22% complete, under 30%", "Held: might be Indian Oil"), and a saved row shows "Saved automatically", with classes in `globals.css`.
- Sync the design system (DoneReport is part of the Import screen the UI kit recreates).
- Tests: `DoneReport.test.tsx` cases for saved / held.
- **Exit gate:** browser check per role (staff, steward) and at phone width.

## Verification
- `cd backend && pytest tests/test_ingest.py tests/test_cov_ingest_tools_catalog.py tests/test_funder_pool.py -m "not integration"`, `ruff check .`
- `make evals TAG=identity` (M2; costs money, after the 1 Dec spend cap resets).
- Local DB only: run Scout on 2–3 funders and confirm that `entity_research.auto_save`, the `funders` rows and the Done screen agree.
- `cd frontend && npm test && npm run build`.

## Before deploy
- Agree with Vinod: #520 is replaced by this, and the migration numbers are settled.
- `make migrate ENV=staging` after a backup.
- `SCOUT_AUTO_SAVE=0` is the kill switch. Every automatic save is one undoable promotion (`/promotions/{id}/undo`).
- Watch the first day's automatic saves in Langfuse (`identity_verdict`) and spot-check them.

## Not in this
- Updating organisations Sangam already holds (still Review).
- Changing the researcher's own `save_research` refusals (separate issue).
