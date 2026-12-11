-- The MCA filing replaces another source's line on its key and drops a filed line that left the sheet. Both deletes
-- are logged under the promotion that made them, so undo can put the rows back.
DO $$
DECLARE c text;
BEGIN
    SELECT conname INTO c FROM pg_constraint
     WHERE conrelid = 'catalog_writes'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%action%';
    EXECUTE format('ALTER TABLE catalog_writes DROP CONSTRAINT %I', c);
END $$;
ALTER TABLE catalog_writes ADD CONSTRAINT catalog_writes_action_check CHECK (action IN ('insert', 'update', 'delete'));

CREATE FUNCTION app.log_catalog_delete() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    promotion bigint := nullif(current_setting('sangam.promotion_id', true), '')::bigint;
BEGIN
    IF promotion IS NOT NULL THEN
        INSERT INTO catalog_writes (promotion_id, table_name, action, old_row, new_row)
        VALUES (promotion, TG_TABLE_NAME, 'delete', to_jsonb(OLD), to_jsonb(OLD));
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER log_catalog_delete AFTER DELETE ON funder_activity
  FOR EACH ROW EXECUTE FUNCTION app.log_catalog_delete();
