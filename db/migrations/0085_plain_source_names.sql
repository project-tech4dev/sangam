-- Source names a person reads become words: every public table with a source_name, matched by pattern only.
-- Dry run (counts per table and rule), before `make migrate`:
--   SELECT 'backfill', count(*) FROM funder_locations WHERE source_name LIKE '% (activity backfill)';
--   SELECT 'staff', count(*) FROM funder_activity WHERE source_name LIKE 'staff-sources%';
--   SELECT 'notes', count(*) FROM programs WHERE source_name ILIKE 'org-grant-intelligence%';
--   SELECT 'propublica', count(*) FROM documents WHERE source_name ILIKE '%propublica%'
--     AND source_name NOT LIKE 'ProPublica Nonprofit Explorer (US tax filings%';
-- (repeat per table: contacts, documents, funder_activity, funder_csr_years, funder_locations, funders, metrics,
--  org_financials, org_identifiers, org_locations, orgs, programs). A few thousand rows, so one UPDATE per table.
DO $$
DECLARE
  t record;
  owner text;
BEGIN
  FOR t IN
    SELECT c.table_name,
           bool_or(o.column_name = 'org_id') AS has_org,
           bool_or(o.column_name = 'funder_id') AS has_funder
      FROM information_schema.columns c
      JOIN information_schema.tables tb ON tb.table_schema = c.table_schema AND tb.table_name = c.table_name
      JOIN information_schema.columns o ON o.table_schema = c.table_schema AND o.table_name = c.table_name
     WHERE c.table_schema = 'public' AND c.column_name = 'source_name' AND tb.table_type = 'BASE TABLE'
     GROUP BY c.table_name
  LOOP
    EXECUTE format($q$UPDATE %I SET source_name = left(source_name, length(source_name) - length(' (activity backfill)'))
                     WHERE source_name LIKE '%% (activity backfill)'$q$, t.table_name);

    -- "staff-sources" or "staff-sources (MCA export 2024-25)": the bracket stays.
    EXECUTE format($q$UPDATE %I SET source_name = regexp_replace(source_name, '^staff-sources', 'Sangam vetted sources')
                     WHERE source_name LIKE 'staff-sources%%'$q$, t.table_name);

    -- The organisation the row is about names the notes; a hidden or missing owner leaves them unnamed (this runs past RLS).
    owner := concat_ws(', ',
      CASE WHEN t.has_org THEN $s$(SELECT o.name FROM orgs o WHERE o.id = x.org_id AND o.registry_status <> 'hidden')$s$ END,
      CASE WHEN t.has_funder THEN $s$(SELECT f.name FROM funders f WHERE f.id = x.funder_id AND f.registry_status <> 'hidden')$s$ END);
    EXECUTE format($q$UPDATE %I x SET source_name = coalesce('Sangam research notes on ' || coalesce(%s),
                                                        'Sangam research notes')
                     WHERE source_name ILIKE 'org-grant-intelligence%%'$q$,
                   t.table_name, CASE WHEN owner = '' THEN 'NULL::text' ELSE owner END);

    -- A staff workbook once named by its registry key; the unit now follows its folder.
    EXECUTE format($q$UPDATE %I SET source_name = 'MCA CSR Data (MCA CDM)' WHERE source_name = 'mca_csr'$q$, t.table_name);

    -- Every spelling of ProPublica's source; a tax year (TY2023) stays.
    EXECUTE format($q$UPDATE %I SET source_name = 'ProPublica Nonprofit Explorer (US tax filings'
                       || coalesce(', tax year ' || substring(source_name FROM 'TY(\d{4})'), '') || ')'
                     WHERE source_name ILIKE '%%propublica%%'
                       AND source_name NOT LIKE 'ProPublica Nonprofit Explorer (US tax filings%%'$q$, t.table_name);
  END LOOP;
END $$;
