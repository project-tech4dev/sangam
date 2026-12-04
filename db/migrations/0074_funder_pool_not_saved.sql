-- A pool row whose research was not saved as a funder is not_saved, not done; done always carries its funder_id.
-- research_slug names the row's own research, so a later save of it from Review finds the row.

ALTER TABLE funder_pool DROP CONSTRAINT funder_pool_ingest_status_check;
ALTER TABLE funder_pool ADD CONSTRAINT funder_pool_ingest_status_check
  CHECK (ingest_status IN ('pending', 'running', 'done', 'not_saved', 'failed', 'skipped', 'needs_review'));
ALTER TABLE funder_pool ADD COLUMN research_slug text;
CREATE INDEX funder_pool_research_slug_idx ON funder_pool (research_slug) WHERE research_slug IS NOT NULL;

-- One research per done row: its run's research by name, else the sole research in its run, else the newest by name.
-- Plain equality joins, one per way of matching, so each can hash; an OR join timed out on production.
WITH done AS (SELECT id, lower(name) AS name, last_run_id FROM funder_pool WHERE ingest_status = 'done'),
cand AS (
  SELECT d.id, e.slug, e.run_id IS NOT DISTINCT FROM d.last_run_id AS in_run, true AS by_name, e.researched_at
    FROM done d JOIN entity_research e ON lower(e.entity_name) = d.name
  UNION ALL
  SELECT d.id, e.slug, e.run_id IS NOT DISTINCT FROM d.last_run_id, true, e.researched_at
    FROM done d JOIN entity_research e ON lower(e.canonical_name) = d.name
  UNION ALL
  SELECT d.id, e.slug, true, false, e.researched_at
    FROM done d JOIN entity_research e ON e.run_id = d.last_run_id
   WHERE d.last_run_id IN (SELECT run_id FROM entity_research WHERE run_id IS NOT NULL
                            GROUP BY run_id HAVING count(DISTINCT slug) = 1))
UPDATE funder_pool p SET research_slug = own.slug
  FROM (SELECT DISTINCT ON (id) id, slug FROM cand ORDER BY id, in_run DESC, by_name DESC, researched_at DESC) own
 WHERE p.id = own.id;

-- Research a person saved from Review after the worker finished: link the row to the funder it made.
UPDATE funder_pool p SET funder_id = e.resolved_funder_id, last_error = NULL, updated_at = now()
  FROM (SELECT DISTINCT ON (slug) slug, resolved_funder_id, saved_at
          FROM entity_research ORDER BY slug, researched_at DESC) e
 WHERE e.slug = p.research_slug AND e.resolved_funder_id IS NOT NULL AND e.saved_at IS NOT NULL
   AND p.ingest_status = 'done' AND p.funder_id IS NULL;

-- The rest were never saved as a funder; the automatic save's reason on the row's own research says why, if it ran.
UPDATE funder_pool p SET ingest_status = 'not_saved', updated_at = now(),
       last_error = coalesce(p.last_error, (
         SELECT CASE e.auto_save->>'outcome' WHEN 'held' THEN 'held for Review: '
                                             ELSE 'automatic save: ' END || (e.auto_save->>'reason')
           FROM entity_research e WHERE e.slug = p.research_slug AND e.auto_save IS NOT NULL
          ORDER BY e.researched_at DESC LIMIT 1), 'research saved; not saved to Sangam')
 WHERE p.ingest_status = 'done' AND p.funder_id IS NULL;
