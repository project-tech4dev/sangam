-- What Ask remembers about the person (docs/features/2026-12-04-ask-research-analyst.md §4.6). Written only by
-- the remember tool after the person clicks Save, read as the caller. Numbered 0076: 0075 is taken on a branch.

CREATE TABLE ask_memory (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id    uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  org_id     bigint REFERENCES orgs(id) ON DELETE CASCADE,  -- NULL: personal, its author's alone
  kind       text NOT NULL CHECK (kind IN ('org_profile', 'funder_status', 'preference')),
  text       varchar(500) NOT NULL CHECK (btrim(text) <> ''),
  thread_id  text,  -- where it was saved; no FK, so deleting a chat keeps the memory
  saved_at   timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ask_memory_user ON ask_memory (user_id, saved_at DESC);
CREATE INDEX ask_memory_org ON ask_memory (org_id, saved_at DESC) WHERE org_id IS NOT NULL;

GRANT SELECT, INSERT, DELETE ON ask_memory TO authenticated;
-- An edit changes the text only: a row's author, org and dates stay as saved.
GRANT UPDATE (text, updated_at) ON ask_memory TO authenticated;
GRANT USAGE ON SEQUENCE ask_memory_id_seq TO authenticated;
ALTER TABLE ask_memory ENABLE ROW LEVEL SECURITY;

-- Someone's memory is not catalogue data: staff get no bypass here.
CREATE POLICY ask_memory_read ON ask_memory FOR SELECT TO authenticated
  USING ((org_id IS NULL AND user_id = (SELECT app.user_id())) OR org_id IN (SELECT app.my_org_ids()));
-- A member reads an organisation's memory; only its stewards and admins write it.
CREATE POLICY ask_memory_insert ON ask_memory FOR INSERT TO authenticated
  WITH CHECK (user_id = (SELECT app.user_id())
              AND (org_id IS NULL OR org_id IN (SELECT app.my_match_org_ids())));
CREATE POLICY ask_memory_update ON ask_memory FOR UPDATE TO authenticated
  USING ((org_id IS NULL AND user_id = (SELECT app.user_id())) OR org_id IN (SELECT app.my_match_org_ids()))
  WITH CHECK ((org_id IS NULL AND user_id = (SELECT app.user_id())) OR org_id IN (SELECT app.my_match_org_ids()));
CREATE POLICY ask_memory_delete ON ask_memory FOR DELETE TO authenticated
  USING ((org_id IS NULL AND user_id = (SELECT app.user_id())) OR org_id IN (SELECT app.my_match_org_ids()));
