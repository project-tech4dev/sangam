-- The NGO pool: candidate NGOs named in funders' partner lines, researched in rank order by the same worker
-- shape as funder_pool (0065, 0074). A queue, not a second orgs table: once a row is researched, orgs is the truth.

CREATE TABLE ngo_pool (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  pool_ngo_id text NOT NULL UNIQUE,
  org_id bigint REFERENCES orgs(id) ON DELETE SET NULL,
  category text NOT NULL,
  name text NOT NULL,
  csr1 text,
  state text,
  rank_in_category integer,
  signals jsonb NOT NULL DEFAULT '{}'::jsonb,
  ingest_status text NOT NULL DEFAULT 'pending'
    CHECK (ingest_status IN ('pending', 'running', 'done', 'not_saved', 'failed', 'skipped', 'needs_review')),
  priority_override integer,
  attempts smallint NOT NULL DEFAULT 0,
  locked_at timestamptz,
  locked_by text,
  last_attempt_at timestamptz,
  last_completed_at timestamptz,
  last_error text,
  last_run_id bigint REFERENCES ingest_runs(id) ON DELETE SET NULL,
  research_slug text,
  export_version text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ngo_pool_queue_idx ON ngo_pool (category, ingest_status, priority_override, rank_in_category);
CREATE INDEX ngo_pool_csr1_idx ON ngo_pool (csr1);
CREATE INDEX ngo_pool_org_idx ON ngo_pool (org_id);
CREATE INDEX ngo_pool_research_slug_idx ON ngo_pool (research_slug) WHERE research_slug IS NOT NULL;

CREATE TABLE ngo_ingest_settings (
  category text PRIMARY KEY,
  enabled boolean NOT NULL DEFAULT false,
  max_parallel smallint NOT NULL DEFAULT 2 CHECK (max_parallel BETWEEN 0 AND 20),
  daily_cap integer CHECK (daily_cap >= 0),
  max_attempts smallint NOT NULL DEFAULT 3 CHECK (max_attempts >= 1),
  lock_timeout_min integer NOT NULL DEFAULT 60 CHECK (lock_timeout_min >= 1),
  updated_by text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- Every wave starts off.
INSERT INTO ngo_ingest_settings (category, updated_by) VALUES
  ('ngo_p1', 'migration'), ('ngo_p2', 'migration'), ('ngo_p3', 'migration'), ('ngo_p4', 'migration');

-- Every org, pooled or not, with its pull status. orgs has no updated_at, so fetched_at stands in.
CREATE VIEW ngo_pool_status AS
SELECT coalesce(o.id, p.org_id) AS org_id, coalesce(o.name, p.name) AS name, p.category,
       p.rank_in_category, coalesce(p.ingest_status, 'in_sangam') AS ingest_status,
       p.last_completed_at, p.last_error, o.fetched_at AS org_fetched_at
  FROM ngo_pool p
  FULL JOIN orgs o ON o.id = p.org_id;

-- Staff read; the worker and loader write as the owner. The view runs as its caller so RLS still applies.
ALTER VIEW ngo_pool_status SET (security_invoker = true);
GRANT SELECT ON ngo_pool, ngo_ingest_settings, ngo_pool_status TO authenticated;
ALTER TABLE ngo_pool ENABLE ROW LEVEL SECURITY;
ALTER TABLE ngo_ingest_settings ENABLE ROW LEVEL SECURITY;
CREATE POLICY ngo_pool_read ON ngo_pool FOR SELECT TO authenticated USING ((SELECT app.is_staff()));
CREATE POLICY ngo_ingest_settings_read ON ngo_ingest_settings FOR SELECT TO authenticated
    USING ((SELECT app.is_staff()));
