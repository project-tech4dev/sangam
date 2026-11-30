-- Close names answered in Review before the answer requeued its pool rows: back to pending, so the worker
-- skips an accepted one and researches a rejected one as its own funder.

UPDATE funder_pool p SET ingest_status = 'pending', last_error = NULL, attempts = greatest(p.attempts - 1, 0),
       updated_at = now()
  FROM resolution_queue q
 WHERE q.source = 'funder_pool' AND q.entity_kind = 'funder' AND q.status IN ('accepted', 'rejected')
   AND q.raw_name = p.name
   AND p.ingest_status = 'needs_review' AND p.last_error LIKE 'a close name in Sangam%';
