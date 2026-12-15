-- Every bucket holds up to 100 MB, one limit with storage.MAX_ARCHIVE_BYTES and fetch_document's download cap,
-- so whatever research reads is archived and every reader takes the same ceiling. 0020 set 50 MB; 0032 set staff-sources at 100.
-- Guarded like 0020: the local container has no storage schema, so locally this is a no-op.

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'storage') THEN
    RAISE NOTICE 'no storage schema (not Supabase) - skipping the bucket limits';
    RETURN;
  END IF;

  UPDATE storage.buckets SET file_size_limit = 104857600
  WHERE id IN ('source-archive', 'org-vault', 'staff-sources',
               'source-archive-local', 'org-vault-local', 'staff-sources-local');
END
$$;
