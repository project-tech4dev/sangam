# Re-research stops carrying our own failures (#593) — short design

**Why.** A top-up starts from the last row's gaps, and the researcher is told to leave the settled ones alone.
A gap that records *our* failure (disk full, a staff file not chosen) is settled forever: it is neither retried
nor cleared. In the last 10 days of research, about 590 gaps name the disk and about 4,660 name an unchosen staff file.

**Approaches.**
1. *Picked:* a gap whose detail is our own failure is not carried and is offered for retry.
2. A source read today clears carried gaps that name it — fuzzier (matches on free text); revisit if a trial still
   shows stale gaps.
3. One-off cleanup of saved rows. *Added on approval:* a row that is never re-researched still shows these details
   in Review and in the research brief, so they are corrected once, in a migration.

**Design.**
- `research/contract.py`: `ours(gap) -> bool`, true when the detail names the disk running out or a staff file
  not selected or chosen. One regex, beside `MCA_LOADED` and `written_by_save`.
- `research/saved.py`: such a gap is retried as `not_reached` is: listed under "not reached" in `goal_lines`
  and counted by `to_try`, never under "Also open … do not record it again". `worth_a_run` counts a full disk
  but not a staff gap: a pool run never chooses staff files, so that gap alone would send a researcher back every run.
- `tools/research_tools.py::_merged`: the earlier row's `ours` gaps are carried as `not_reached`, "Not recorded by the
  researcher.", so today's gap or finding replaces them. Today's own gaps are kept as recorded.

**Data fix (migration `0077`, applied by the deploy just before the new backend starts).**
- Strip the staff-file clause from every saved gap detail; a gap left with no detail becomes
  `not_reached`, "Not recorded by the researcher." (what a save writes for a field never looked at), so the next run
  retries it (about 1,700 newest rows carry one).
- Requeue the `funder_pool` rows (done or not_saved) whose newest research holds a disk gap, as `0068` requeues:
  pending, `last_error` NULL, one attempt refunded. Production has 31 such rows. The other 251 disk-gap funders are
  pool rows already back at pending (from the 3 Dec run, before `research_slug` existed). The deploy restarts the worker
  with the code fix, and it claims nothing while every category is off.
- Flag all of these pending rows `signals.research_existing` (the 251 matched to their research by name): a row whose
  funder is already a placeholder is otherwise skipped by `job.fills_stub`. The worker still checks the placeholder.
  Name matching uses the newest research of that name. `make pool-load` before these run would drop the flag (its upsert replaces `signals`).

**Not doing.** Tool errors (about 30 gaps; too varied to match safely), source-read clearing (approach 2).

**Tests.** `ours` on real-shaped details (and a plain "not stated" one); `goal_lines` lists a disk gap as retry;
`_merged` drops a carried staff gap and keeps a carried not_stated one; today's disk gap is kept.
