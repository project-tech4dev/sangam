-- A funder an org's team has hidden from its Funder Match list. One row per org x funder, so a rerun never undoes it.
CREATE TABLE funder_match_hidden (
  org_id    bigint NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
  funder_id bigint NOT NULL REFERENCES funders(id) ON DELETE CASCADE,
  hidden_by uuid REFERENCES users(id) ON DELETE SET NULL,
  hidden_by_name text,  -- stored at hide time: a member cannot read a teammate's users row
  hidden_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (org_id, funder_id)
);
CREATE INDEX funder_match_hidden_funder_idx ON funder_match_hidden (funder_id);
CREATE INDEX funder_match_hidden_by_idx ON funder_match_hidden (hidden_by);

GRANT SELECT, INSERT, DELETE ON funder_match_hidden TO authenticated;
ALTER TABLE funder_match_hidden ENABLE ROW LEVEL SECURITY;

CREATE POLICY funder_match_hidden_read ON funder_match_hidden FOR SELECT TO authenticated
  USING (org_id IN (SELECT app.my_org_ids()) OR (SELECT app.is_staff()));
CREATE POLICY funder_match_hidden_insert ON funder_match_hidden FOR INSERT TO authenticated
  WITH CHECK (
    (org_id IN (SELECT app.my_match_org_ids()) OR (SELECT app.is_staff()))
    AND hidden_by = (SELECT app.user_id())
  );
CREATE POLICY funder_match_hidden_delete ON funder_match_hidden FOR DELETE TO authenticated
  USING (org_id IN (SELECT app.my_match_org_ids()) OR (SELECT app.is_staff()));
