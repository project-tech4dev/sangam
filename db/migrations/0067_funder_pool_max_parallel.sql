-- A category's max_parallel defaults to 5, so POOL_MAX_JOBS on each machine is what normally limits a worker.
-- Rows still at the old default of 2 move to 5; a row someone set to anything else keeps its value.

ALTER TABLE funder_ingest_settings ALTER COLUMN max_parallel SET DEFAULT 5;

UPDATE funder_ingest_settings SET max_parallel = 5, updated_by = 'migration', updated_at = now()
 WHERE max_parallel = 2;
