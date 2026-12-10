# Funders matchable from their MCA filed sectors (#560): short design

**Why.** 869 funders have no theme Funder Match can read, so they never score; 529 have neither a theme nor a place.
724 of the 869 have the sectors they filed with MCA, kept on their `funder_pool` row (`signals.themes`), and nothing
uses them.

**Approaches.**
1. *Picked:* a fixed table from each MCA sector name to its Schedule VII clause, written as clause tags.
2. `taxonomy.clause_for` (the keyword matcher): files "training to promote sports" under education (541 funders) and
   misses senior citizens and socio-economic equalities; fixing its words would change how Import files spend lines.
3. Sub-theme tags: a sector does not name one ("education" spreads over 14), so only the clause is honest.

**Design.**
- `funder_data/sectors.py`: `CLAUSE_OF`, every sector name seen in the pool mapped to a clause slug or `None`
  ("nec/not mentioned", "other", and the four central government funds give nothing).
- `sync(conn, funder_id)`: when the funder holds no theme Match reads (a theme-kind tag not written by this module,
  or a theme on a line), it adds the clauses of its pool sectors as `funder_tags` rows, `tagged_by='mca-filed-sector'`,
  `is_inferred`, note naming the filed sector. When it does hold one, it deletes this module's rows. Never touches
  another writer's tag.
- On save: `_promote_funder` calls `sync` after `write_facts`, except in a plan. The pool row is not linked to the
  funder until the worker finishes, so `sync` also finds it by the saving run (`funder_pool.last_run_id`).
- Backfill: a `sectors` step of `make csr-funder-data` (dry run unless `APPLY=1`, inside an undo promotion); with
  `OUT=` it writes `funders_without_theme_or_place.csv` for staff (id, name, filed sectors).

**Not doing.** Places (#559); a staff page (CSV for now); sub-theme tags.

**Tests.** No theme → clause tags; a theme → none; research's theme arriving drops ours; excluded names give nothing;
every pool sector name is in the table.
