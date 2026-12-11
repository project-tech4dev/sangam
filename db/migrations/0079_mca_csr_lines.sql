-- The MCA CSRAnalytics export as filed, every company in it: one row per company, fiscal year and CSR project.
-- A year is replaced whole when its rows change; mca_csr_loads keeps each year's hash.
CREATE TABLE mca_csr_lines (
  id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  -- (year, company, S_No, project, state, district) and the row's place among identical ones: no amount, so a
  -- revised amount keeps the key.
  line_key            text NOT NULL UNIQUE,
  fiscal_year         text NOT NULL CHECK (fiscal_year ~ '^FY[0-9]{4}-[0-9]{2}$'),
  company             text NOT NULL,
  company_class       text,
  registered_state    text,
  company_type        text,
  roc                 text,
  sub_category        text,
  listing_status      text,
  -- The company's figures for the year, in rupees; repeated on each of its project rows.
  average_net_profit  numeric,
  prescribed_csr      numeric,
  csr_spent           numeric,
  local_area_spent    numeric,
  s_no                text,
  project             text,
  development_sector  text,
  state               text,
  district            text,
  outlay              numeric,
  amount_spent        numeric,  -- rupees
  mode                text,     -- Mode_of_Implementation as printed
  source_name         text NOT NULL,
  source_url          text,
  fetched_at          timestamptz NOT NULL DEFAULT now(),
  content_hash        text NOT NULL,  -- the year's rows', as in mca_csr_loads
  extractor_version   text NOT NULL
);

CREATE INDEX mca_csr_lines_company_trgm ON mca_csr_lines USING gin (company gin_trgm_ops);
CREATE INDEX mca_csr_lines_company_year ON mca_csr_lines (lower(company), fiscal_year);
CREATE INDEX mca_csr_lines_year ON mca_csr_lines (fiscal_year);

CREATE TABLE mca_csr_loads (
  fiscal_year   text PRIMARY KEY CHECK (fiscal_year ~ '^FY[0-9]{4}-[0-9]{2}$'),
  content_hash  text NOT NULL,
  rows          integer NOT NULL,
  loaded_at     timestamptz NOT NULL DEFAULT now()
);

-- Public filings: anyone may read them, Ask included.
GRANT SELECT ON mca_csr_lines, mca_csr_loads TO anon, authenticated;
ALTER TABLE mca_csr_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE mca_csr_loads ENABLE ROW LEVEL SECURITY;
CREATE POLICY mca_csr_lines_read ON mca_csr_lines FOR SELECT TO anon, authenticated USING (true);
CREATE POLICY mca_csr_loads_read ON mca_csr_loads FOR SELECT TO anon, authenticated USING (true);
