"""make ngo-pool-worker: the pool worker on the NGO pool, as the funder pool's worker user."""

from __future__ import annotations

import asyncio

from app.ingest.ngo_pool import job
from app.ingest.ngo_pool.request import request
from app.ingest.ngo_pool.spec import NGO
from app.ingest.pool import worker

if __name__ == "__main__":
    raise SystemExit(asyncio.run(worker.main(NGO, job.process, request)))
