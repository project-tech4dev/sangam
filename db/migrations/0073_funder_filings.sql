-- A funder's yearly totals as an official filing states them (a US 990-PF now; IATI, the UK Charity Commission
-- later), kept apart from funder_activity: Funder Match adds up 'spend' lines as money a funder gives in India, and a
-- worldwide total there would be counted as Indian money.
CREATE TABLE funder_filings (
  funder_id              bigint NOT NULL REFERENCES funders(id) ON DELETE CASCADE,
  fiscal_year            text NOT NULL CHECK (fiscal_year ~ '^FY[0-9]{4}-[0-9]{2}$'),  -- by the period's end date
  regime                 text NOT NULL CHECK (regime IN ('irs_990pf', 'iati_org', 'uk_cc', 'annual_report')),
  period_end             date,
  currency               char(3) NOT NULL,                       -- every amount below is in it
  total_grants           numeric CHECK (total_grants >= 0),      -- paid in the period, every country
  grants_to_india        numeric CHECK (grants_to_india >= 0),
  grants_to_india_count  integer CHECK (grants_to_india_count >= 0),
  grants_other_countries numeric CHECK (grants_other_countries >= 0),  -- outside India and the filer's own country
  countries_count        integer CHECK (countries_count >= 0),   -- other countries it gave in, India not counted
  assets                 numeric,
  figures                jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(figures) = 'object'),  -- one regime's own
  notes                  text,
  source_url             text,
  source_name            text,
  fetched_at             timestamptz,
  as_of                  text,
  PRIMARY KEY (funder_id, fiscal_year, regime)
);

-- What a money line is, so a total counts only money clearly given in India.
ALTER TABLE funder_activity
  ADD COLUMN external_ref      text,     -- the source's own ID: an IATI activity, an IRS return and grant number
  ADD COLUMN flow_type         text CHECK (flow_type IN ('grant', 'loan', 'equity', 'guarantee', 'unknown')),
  ADD COLUMN amount_basis      text CHECK (amount_basis IN ('india_only', 'india_share', 'share_unknown', 'worldwide')),
  ADD COLUMN india_share       numeric CHECK (india_share > 0 AND india_share <= 1),
  ADD COLUMN recipient_country char(2),  -- ISO, 'XX' when the source names none; NULL before 0073, which is India
  ADD COLUMN recipient_address text,     -- as the source prints it, so a place can be matched again
  -- The official line (a filing's grant) this one repeats: shown, never counted. Cleared if that line goes.
  ADD COLUMN duplicate_of      bigint REFERENCES funder_activity(id) ON DELETE SET NULL;

CREATE INDEX funder_activity_duplicate_idx ON funder_activity (duplicate_of) WHERE duplicate_of IS NOT NULL;

CREATE UNIQUE INDEX funder_activity_external_ref_key ON funder_activity (source_key, external_ref)
  WHERE external_ref IS NOT NULL;

-- A project that covers several countries without India's share keeps no amount rather than the whole one.
ALTER TABLE funder_activity DROP CONSTRAINT funder_activity_check;
ALTER TABLE funder_activity ADD CONSTRAINT funder_activity_check
  CHECK (kind <> 'spend' OR amount IS NOT NULL OR amount_basis = 'share_unknown');

-- Undo matches to_jsonb(row) with the logged row, so every logged row gets the new columns at their defaults (0071).
UPDATE catalog_writes
   SET new_row = jsonb_build_object('external_ref', NULL, 'flow_type', NULL, 'amount_basis', NULL, 'india_share', NULL,
                                    'recipient_country', NULL, 'recipient_address', NULL, 'duplicate_of', NULL)
                 || new_row,
       old_row = jsonb_build_object('external_ref', NULL, 'flow_type', NULL, 'amount_basis', NULL, 'india_share', NULL,
                                    'recipient_country', NULL, 'recipient_address', NULL, 'duplicate_of', NULL)
                 || old_row
 WHERE table_name = 'funder_activity';

-- A line a research save wrote says so, as a bulk source's line names its file: the save sets it from now on, and
-- older lines are found by the save that first wrote them. Lines older imports wrote stay NULL. The log is labelled
-- too, so undo still finds each row as it left it.
UPDATE funder_activity SET source_key = 'research'
 WHERE source_key IS NULL AND id IN (
   SELECT (w.new_row->>'id')::bigint FROM catalog_writes w JOIN promotions p ON p.id = w.promotion_id
    WHERE w.table_name = 'funder_activity' AND w.action = 'insert' AND p.research_id IS NOT NULL);
UPDATE catalog_writes
   SET new_row = new_row || '{"source_key": "research"}',
       old_row = CASE WHEN old_row IS NULL THEN NULL ELSE old_row || '{"source_key": "research"}' END
 WHERE table_name = 'funder_activity' AND new_row->>'source_key' IS NULL
   AND (new_row->>'id')::bigint IN (SELECT id FROM funder_activity WHERE source_key = 'research');

-- One funder per IATI organisation ID, as 0071 holds one per EIN.
CREATE UNIQUE INDEX IF NOT EXISTS funders_iati_org_id_key ON funders ((external_ids->>'iati_org_id'))
  WHERE external_ids ? 'iati_org_id';

-- Public, like funder_csr_years: a filing is open data.
GRANT SELECT ON funder_filings TO anon, authenticated;
ALTER TABLE funder_filings ENABLE ROW LEVEL SECURITY;
CREATE POLICY funder_filings_read ON funder_filings FOR SELECT TO anon, authenticated USING (true);
