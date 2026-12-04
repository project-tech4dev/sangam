-- A done pool row whose own research was saved from Review names the funder it became.

-- A name with its parentheses, punctuation and case gone, '&' as 'and', Limited as Ltd and Private as Pvt:
-- 'J. K. Cement Limited (JKCL)' = 'J.K. CEMENT LTD'. NULL when nothing is left, so an empty name matches nothing.
CREATE FUNCTION funder_pool_name_key(name text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT nullif(regexp_replace(regexp_replace(regexp_replace(replace(
           lower(regexp_replace(coalesce(name, ''), '\([^)]*\)', '', 'g')), '&', 'and'),
           '\mlimited\M', 'ltd', 'g'), '\mprivate\M', 'pvt', 'g'), '[^a-z0-9]', '', 'g'), '')
$$;

-- True when the first bracket abbreviates the rest, counting or skipping of/and/the/for: 'J. K. Cement Limited (JKCL)',
-- 'Steel Authority of India Limited (SAIL)', not '(Holdings)' or '(India)'.
CREATE FUNCTION funder_pool_abbreviates(name text) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT length(b) >= 2 AND (a.every LIKE b || '%' OR a.kept LIKE b || '%')
    FROM (SELECT regexp_replace(lower(coalesce((regexp_match(coalesce(name, ''), '\(([^)]*)\)'))[1], '')),
                                '[^a-z0-9]', '', 'g') AS b) s,
         LATERAL (SELECT coalesce(string_agg(left(w, 1), '' ORDER BY n), '') AS every,
                         coalesce(string_agg(left(w, 1), '' ORDER BY n) FILTER (WHERE w NOT IN ('of', 'and', 'the', 'for')), '') AS kept
                    FROM unnest(regexp_split_to_array(lower(regexp_replace(coalesce(name, ''), '\([^)]*\)', '', 'g')),
                                                      '[^a-z0-9]+')) WITH ORDINALITY AS t(w, n)
                   WHERE w <> '') a
$$;

-- Both readings of a bracket: dropped when it abbreviates the name, or a plain word ('Jay Jay Mills (India) Pvt Ltd').
CREATE FUNCTION funder_pool_name_keys(name text) RETURNS text[] LANGUAGE sql IMMUTABLE AS $$
  SELECT array_remove(ARRAY[CASE WHEN funder_pool_abbreviates(name) THEN funder_pool_name_key(name) END,
                            funder_pool_name_key(translate(name, '()', ''))], NULL)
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
