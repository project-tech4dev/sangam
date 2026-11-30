-- What Scout's automatic save did with this research: {outcome: saved | held, reason, at}. NULL when it never ran.
ALTER TABLE entity_research ADD COLUMN IF NOT EXISTS auto_save jsonb;
