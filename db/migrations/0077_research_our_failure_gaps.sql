-- A saved gap that blamed a staff file nobody chose loses that clause, and a pool row whose newest research hit a
-- full disk goes back to pending, flagged to fill its stub. The deploy restarts the worker; it claims these once a
-- category is on.

UPDATE entity_research r
   SET gaps = (
       SELECT jsonb_agg(CASE WHEN e.g->>'detail' ~* '\m(no|not|none|without)\M[^.;,]*\mstaff\M[^.;]*\m(selected|chosen)\M|\mstaff\M[^.;]*\m(not|none)\M[^.;]*\m(selected|chosen)\M|no staff (file|workbook|sheet)'
                             -- Nothing left: what a save writes for a field never looked at (contract.written_by_save).
                             THEN CASE WHEN length(x.c) < 3
                                       THEN e.g || '{"reason": "not_reached", "detail": "Not recorded by the researcher."}'
                                       ELSE jsonb_set(e.g, '{detail}',
                                                      to_jsonb(CASE WHEN x.c ~ '[.!?]$' THEN x.c ELSE x.c || '.' END)) END
                             ELSE e.g END ORDER BY e.ord)
         FROM jsonb_array_elements(r.gaps) WITH ORDINALITY e(g, ord),
              LATERAL (SELECT regexp_replace(btrim(regexp_replace(
                  coalesce(e.g->>'detail', ''),
                  -- A clause starts after ';', ',' or a '.' before a space, so 'csr.gov.in' stays whole.
                  '\s*(?:[^.;,]|\.(?=\S))*?(\m(?:no|not|none|without)\M(?:[^.;,]|\.(?=\S))*?\mstaff\M(?:[^.;]|\.(?=\S))*?\m(?:selected|chosen)\M'
                  '|\mstaff\M(?:[^.;]|\.(?=\S))*?\m(?:not|none)\M(?:[^.;]|\.(?=\S))*?\m(?:selected|chosen)\M|no staff (?:file|workbook|sheet))'
                  '(?:[^.;]|\.(?=\S))*(?:[.;](?=\s|$))?', '', 'gi')),
                  '[\s;,]+$', '') AS c) x)
 WHERE jsonb_typeof(r.gaps) = 'array'
   AND EXISTS (SELECT 1 FROM jsonb_array_elements(r.gaps) g
                WHERE g->>'detail' ~* '\m(no|not|none|without)\M[^.;,]*\mstaff\M[^.;]*\m(selected|chosen)\M|\mstaff\M[^.;]*\m(not|none)\M[^.;]*\m(selected|chosen)\M|no staff (file|workbook|sheet)');

UPDATE funder_pool p SET ingest_status = 'pending', last_error = NULL, attempts = greatest(p.attempts - 1, 0),
       updated_at = now()
 WHERE p.ingest_status IN ('done', 'not_saved')
   AND EXISTS (
       SELECT 1
         FROM (SELECT gaps FROM entity_research r
                WHERE r.slug = p.research_slug AND r.status <> 'wrong_entity'
                ORDER BY r.researched_on DESC, r.researched_at DESC LIMIT 1) newest,
              jsonb_array_elements(CASE WHEN jsonb_typeof(newest.gaps) = 'array' THEN newest.gaps ELSE '[]' END) g
        WHERE g->>'detail' ~* 'disk space|no space left|enospc');

-- A pending row whose funder is already a placeholder is skipped unless it fills a stub (job.fills_stub), so the
-- disk-gap rows are flagged: by research_slug, else (rows from before it) by name. One equality join each, so each
-- can hash; an OR join timed out on production (0074).
UPDATE funder_pool p SET signals = p.signals || '{"research_existing": true}', updated_at = now()
  FROM (SELECT DISTINCT ON (r.slug) r.slug, r.gaps FROM entity_research r WHERE r.status <> 'wrong_entity'
         ORDER BY r.slug, r.researched_on DESC, r.researched_at DESC) newest
 WHERE p.ingest_status = 'pending'
   AND NOT coalesce((p.signals->>'research_existing')::boolean, false)
   AND newest.slug = p.research_slug
   AND jsonb_typeof(newest.gaps) = 'array'
   AND EXISTS (SELECT 1 FROM jsonb_array_elements(newest.gaps) g WHERE g->>'detail' ~* 'disk space|no space left|enospc');

UPDATE funder_pool p SET signals = p.signals || '{"research_existing": true}', updated_at = now()
  -- The newest research of that name, so a newer clean run under another slug wins.
  FROM (SELECT DISTINCT ON (lower(r.entity_name)) lower(r.entity_name) AS name, r.gaps FROM entity_research r
         WHERE r.status <> 'wrong_entity'
         ORDER BY lower(r.entity_name), r.researched_on DESC, r.researched_at DESC) newest
 WHERE p.ingest_status = 'pending' AND p.research_slug IS NULL
   AND NOT coalesce((p.signals->>'research_existing')::boolean, false)
   AND newest.name = lower(p.name)
   AND jsonb_typeof(newest.gaps) = 'array'
   AND EXISTS (SELECT 1 FROM jsonb_array_elements(newest.gaps) g WHERE g->>'detail' ~* 'disk space|no space left|enospc');
