-- section_135_bound becomes india_csr: true when the money counts as Section 135 CSR spend, so the NGO needs CSR-1;
-- NULL is unknown (#324). A corporate funder's NULL becomes true and its false NULL, to be re-checked; a foreign
-- funder's NULL or false becomes false. Helper names differ from 0064's: the runner applies every file on one session.

CREATE FUNCTION pg_temp.india_csr_now(funder_type text, money_origin text, v boolean) RETURNS boolean
LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN v IS NOT TRUE AND money_origin = 'foreign' THEN false
              WHEN funder_type IN ('csr_company', 'csr_foundation') THEN CASE WHEN v IS FALSE THEN NULL ELSE true END
              ELSE v END $$;

ALTER TABLE funders RENAME COLUMN section_135_bound TO india_csr;

UPDATE funders SET india_csr = pg_temp.india_csr_now(funder_type, money_origin, india_csr)
 WHERE india_csr IS DISTINCT FROM pg_temp.india_csr_now(funder_type, money_origin, india_csr);

-- Undo compares a funder with the row a save logged, so every logged funder row gets the same rename and backfill.
CREATE FUNCTION pg_temp.india_csr_row(r jsonb) RETURNS jsonb LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN r ? 'section_135_bound'
              THEN (r - 'section_135_bound') || jsonb_build_object('india_csr', pg_temp.india_csr_now(
                     r->>'funder_type', r->>'money_origin', (r->>'section_135_bound')::boolean))
              ELSE r END $$;

UPDATE catalog_writes SET new_row = pg_temp.india_csr_row(new_row), old_row = pg_temp.india_csr_row(old_row)
 WHERE table_name = 'funders';
