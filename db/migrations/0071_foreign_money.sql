-- A foreign funder's registry numbers, and a foreign amount as printed beside its INR conversion (#492, #324).
-- Both are additive: no stored row changes. Undo compares a row with what a save logged, so logged rows get the new keys (below).

ALTER TABLE funders ADD COLUMN IF NOT EXISTS external_ids jsonb NOT NULL DEFAULT '{}'
  CONSTRAINT funders_external_ids_keys CHECK (
    jsonb_typeof(external_ids) = 'object'
    AND external_ids - ARRAY['ein', 'uk_charity_no', 'oscr_no', 'rsin', 'iati_org_id', 'oecd_donor_code'] = '{}'::jsonb);

-- One EIN is one US organisation, so a re-run finds the funder rather than adding "Ford Foundation (2)".
CREATE UNIQUE INDEX IF NOT EXISTS funders_ein_key ON funders ((external_ids->>'ein')) WHERE external_ids ? 'ein';

-- amount stays INR for every reader; these keep what the source printed, and the rate is in notes. Any ISO code
-- is allowed: which currencies convert, and at what rate, is core/fx.py's list, not this CHECK.
ALTER TABLE funder_activity
  ADD COLUMN IF NOT EXISTS amount_original numeric CONSTRAINT funder_activity_amount_original_check
    CHECK (amount_original >= 0),
  ADD COLUMN IF NOT EXISTS currency char(3) CONSTRAINT funder_activity_currency_check
    CHECK (currency ~ '^[A-Z]{3}$' AND currency <> 'INR'),
  ADD CONSTRAINT funder_activity_currency_pair CHECK ((amount_original IS NULL) = (currency IS NULL));

-- Undo matches to_jsonb(row) with the logged row, so every logged row gets the new columns at their defaults.
UPDATE catalog_writes SET new_row = jsonb_build_object('external_ids', '{}'::jsonb) || new_row,
                          old_row = jsonb_build_object('external_ids', '{}'::jsonb) || old_row
 WHERE table_name = 'funders';

UPDATE catalog_writes SET new_row = jsonb_build_object('amount_original', NULL, 'currency', NULL) || new_row,
                          old_row = jsonb_build_object('amount_original', NULL, 'currency', NULL) || old_row
 WHERE table_name = 'funder_activity';
