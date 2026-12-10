-- How far a promoted fact's source can be trusted (#512): 1 an official record, 2 the funder's own word, 3 a third
-- party. Computed by code from the source URL, never by the model. NULL is a row written before this column.
-- A class 3 value is stored so it is not lost, and marked so nothing reads it as confirmed.
ALTER TABLE funder_csr_years ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));
ALTER TABLE funder_activity  ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));
ALTER TABLE funder_locations ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));
ALTER TABLE programs         ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));
ALTER TABLE metrics          ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));
ALTER TABLE contacts         ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));
ALTER TABLE documents        ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));
ALTER TABLE rfps             ADD COLUMN source_class smallint CHECK (source_class IN (1, 2, 3));

-- One funders row is built from many identity facts, so it names the fields only a third party gave, with that
-- source's host: {"founded_year": "finanvo.in"}. A field leaves it when a class 1 or 2 source states it.
ALTER TABLE funders
  ADD COLUMN claimed_fields jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(claimed_fields) = 'object');

-- Undo matches to_jsonb(row) with the logged row, so every logged row gets the new columns at their defaults (0071).
UPDATE catalog_writes
   SET new_row = '{"claimed_fields": {}}'::jsonb || new_row,
       old_row = '{"claimed_fields": {}}'::jsonb || old_row
 WHERE table_name = 'funders';
UPDATE catalog_writes
   SET new_row = '{"source_class": null}'::jsonb || new_row,
       old_row = '{"source_class": null}'::jsonb || old_row
 WHERE table_name IN ('funder_csr_years', 'funder_activity', 'funder_locations', 'programs', 'metrics', 'contacts',
                      'documents', 'rfps');
