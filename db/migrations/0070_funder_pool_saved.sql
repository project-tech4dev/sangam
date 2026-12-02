-- A done pool row whose own research was saved from Review names the funder it became.

-- A name with its parentheses, punctuation and case gone, '&' as 'and', Limited as Ltd and Private as Pvt:
-- 'J. K. Cement Limited (JKCL)' = 'J.K. CEMENT LTD'. NULL when nothing is left, so an empty name matches nothing.
CREATE FUNCTION funder_pool_name_key(name text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT nullif(regexp_replace(regexp_replace(regexp_replace(replace(
           lower(regexp_replace(coalesce(name, ''), '\([^)]*\)', '', 'g')), '&', 'and'),
           '\mlimited\M', 'ltd', 'g'), '\mprivate\M', 'pvt', 'g'), '[^a-z0-9]', '', 'g'), '')
$$;

-- Both readings of a bracket: dropped ('J. K. Cement Limited (JKCL)') or a plain word ('Jay Jay Mills (India) Pvt Ltd').
CREATE FUNCTION funder_pool_name_keys(name text) RETURNS text[] LANGUAGE sql IMMUTABLE AS $$
  SELECT array_remove(ARRAY[funder_pool_name_key(name), funder_pool_name_key(translate(name, '()', ''))], NULL)
$$;

UPDATE funder_pool p SET funder_id = r.resolved_funder_id, last_error = NULL, updated_at = now()
  FROM ingest_run_items i
  JOIN entity_research r ON r.slug = i.target_id
 WHERE i.run_id = p.last_run_id AND i.target_table = 'entity_research'
   AND p.ingest_status = 'done' AND p.funder_id IS NULL
   AND r.resolved_funder_id IS NOT NULL
   AND r.researched_on = (SELECT max(researched_on) FROM entity_research
                           WHERE slug = r.slug AND resolved_funder_id IS NOT NULL)
   AND funder_pool_name_keys(p.name) && (funder_pool_name_keys(r.entity_name) || funder_pool_name_keys(r.canonical_name))
   AND EXISTS (SELECT 1 FROM promotions pr WHERE pr.slug = r.slug AND pr.undone_at IS NULL);
