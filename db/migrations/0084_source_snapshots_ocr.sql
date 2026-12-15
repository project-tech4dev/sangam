-- Scanned PDF pages transcribed by OCR_MODEL, kept per file version and reused by the file's bytes hash (#551).
ALTER TABLE source_snapshots ADD COLUMN IF NOT EXISTS ocr jsonb;
CREATE INDEX IF NOT EXISTS source_snapshots_ocr_sha256 ON source_snapshots ((ocr->>'sha256')) WHERE ocr IS NOT NULL;
