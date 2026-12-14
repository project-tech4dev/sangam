-- A research tag the funder's filings contradict is kept as 'stated': shown, but not read as focus by Funder Match.
ALTER TABLE funder_tags DROP CONSTRAINT IF EXISTS funder_tags_role_check,
  ADD CONSTRAINT funder_tags_role_check CHECK (role IN ('primary', 'secondary', 'stated'));
