-- section_135_bound becomes india_csr: true when the money counts as Section 135 CSR spend, so the NGO needs CSR-1;
-- NULL is unknown (#324). A corporate funder's NULL becomes true, and its false becomes NULL to be re-checked.

CREATE FUNCTION pg_temp.india_csr_now(funder_type text, v boolean) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN funder_type IN ('csr_company', 'csr_foundation') THEN CASE WHEN v IS FALSE THEN NULL ELSE true END
              ELSE v END $$;

ALTER TABLE funders RENAME COLUMN section_135_bound TO india_csr;

UPDATE funders SET india_csr = pg_temp.india_csr_now(funder_type, india_csr)
 WHERE india_csr IS DISTINCT FROM pg_temp.india_csr_now(funder_type, india_csr);

-- Undo compares a funder with the row a save logged, so every logged funder row gets the same rename and backfill.
CREATE FUNCTION pg_temp.funder_row_now(r jsonb) RETURNS jsonb LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN r ? 'section_135_bound'
              THEN (r - 'section_135_bound') || jsonb_build_object('india_csr',
                     pg_temp.india_csr_now(r->>'funder_type', (r->>'section_135_bound')::boolean))
              ELSE r END $$;

UPDATE catalog_writes SET new_row = pg_temp.funder_row_now(new_row), old_row = pg_temp.funder_row_now(old_row)
 WHERE table_name = 'funders';
