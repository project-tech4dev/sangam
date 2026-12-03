-- Every US organisation that e-filed a Form 990-PF, from the IRS e-file index: a lookup, not funders. 144k rows in
-- funders would bury the researched ones; a funder joins here on funders.external_ids->>'ein'. Refilled whole by
-- `make foreign-load`, so nothing else writes it.

CREATE TABLE us_foundations (
  ein                 text PRIMARY KEY CHECK (ein ~ '^\d{2}-\d{7}$'),  -- as funders.external_ids spells it
  name                text NOT NULL,                                   -- as the latest filing gives it
  latest_tax_period   text NOT NULL CHECK (latest_tax_period ~ '^\d{6}$'),  -- YYYYMM, the IRS's TAX_PERIOD
  tax_periods         text[] NOT NULL,                                 -- every period it filed in the index years
  latest_object_id    text NOT NULL,                                   -- the filing's XML, for a later grants pull
  latest_xml_batch_id text,                                            -- NULL in the 2022 and 2023 indexes
  source_url          text NOT NULL,                                   -- the IRS index file the latest row is in
  fetched_at          timestamptz NOT NULL
);
CREATE INDEX us_foundations_name_trgm ON us_foundations USING gin (name gin_trgm_ops);

-- Public, like funders: an IRS index is open data.
GRANT SELECT ON us_foundations TO anon, authenticated;
ALTER TABLE us_foundations ENABLE ROW LEVEL SECURITY;
CREATE POLICY us_foundations_read ON us_foundations FOR SELECT TO anon, authenticated USING (true);
