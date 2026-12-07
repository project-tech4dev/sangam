-- One row per quick scan search Ask ran, found or not, so the daily cap counts every search
-- and no research save can replace the count. Staff-only, like entity_research.
CREATE TABLE quick_scan_attempts (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug text NOT NULL,
  outcome text NOT NULL CHECK (outcome IN ('found', 'not_found', 'wrong_entity', 'failed')),
  attempted_on date NOT NULL DEFAULT current_date,
  attempted_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX quick_scan_attempts_day ON quick_scan_attempts (attempted_on);

ALTER TABLE quick_scan_attempts ENABLE ROW LEVEL SECURITY;
CREATE POLICY quick_scan_attempts_staff ON quick_scan_attempts FOR SELECT USING ((SELECT app.is_staff()));
