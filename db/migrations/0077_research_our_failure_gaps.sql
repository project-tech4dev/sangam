-- A saved gap that blamed a staff file nobody chose loses that clause, and a pool row whose newest research hit a
-- full disk goes back to pending, flagged to fill its stub. Restart the pool worker only once the backend that stops
-- carrying such gaps is live.

UPDATE entity_research r
   SET gaps = (
       SELECT jsonb_agg(CASE WHEN e.g->>'detail' ~* '\mstaff\M[^.;]*\m(selected|chosen)\M|no staff (file|workbook|sheet)'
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
                  '\s*(?:[^.;,]|\.(?=\S))*?(\mstaff\M(?:[^.;]|\.(?=\S))*?\m(selected|chosen)\M|no staff (file|workbook|sheet))'
                  '(?:[^.;]|\.(?=\S))*(?:[.;](?=\s|$))?', '', 'gi')),
                  '[\s;,]+$', '') AS c) x)
 WHERE jsonb_typeof(r.gaps) = 'array'
   AND EXISTS (SELECT 1 FROM jsonb_array_elements(r.gaps) g
                WHERE g->>'detail' ~* '\mstaff\M[^.;]*\m(selected|chosen)\M|no staff (file|workbook|sheet)');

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
-- disk-gap rows are flagged; rows from before research_slug match their research by name.
UPDATE funder_pool p SET signals = p.signals || '{"research_existing": true}', updated_at = now()
 WHERE p.ingest_status = 'pending'
   AND NOT coalesce((p.signals->>'research_existing')::boolean, false)
   AND EXISTS (
       SELECT 1
         FROM (SELECT DISTINCT ON (r.slug) r.slug, r.entity_name, r.gaps FROM entity_research r
                WHERE r.status <> 'wrong_entity' AND (r.slug = p.research_slug
                      OR (p.research_slug IS NULL AND lower(r.entity_name) = lower(p.name)))
                ORDER BY r.slug, r.researched_on DESC, r.researched_at DESC) newest,
              jsonb_array_elements(CASE WHEN jsonb_typeof(newest.gaps) = 'array' THEN newest.gaps ELSE '[]' END) g
        WHERE g->>'detail' ~* 'disk space|no space left|enospc');
