"""What one research pool is: its tables and the columns its rows fill. Its tables carry funder_pool's and
funder_ingest_settings' worker columns (status, attempts, locks, runs, rank), which the queue reads by name."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from app.ingest.funder_data import sectors


@dataclass(frozen=True)
class PoolSpec:
    name: str  # the advisory-lock prefix, the run's source and the worker's logger
    table: str
    settings: str
    key: str  # the export's id for a row, unique in table
    entity: str  # the column linking a row to what Sangam holds
    fill: tuple[str, ...]  # columns finish() fills in and never clears
    claim_filter: str  # extra SQL on p (the pool row) and s (its settings)
    thread: str
    columns: tuple[str, ...]  # what the loader reads from the export
    refresh: str  # what a newer export overwrites on a row already loaded
    on_complete: Callable[[Any, int], Awaitable[Any]] | None = None


FUNDER = PoolSpec(
    name="funder_pool",
    table="funder_pool",
    settings="funder_ingest_settings",
    key="pool_funder_id",
    entity="funder_id",
    fill=("funder_id", "cin"),
    claim_filter="AND (s.min_csr_spend_cr IS NULL OR p.csr_spend_3y_avg_cr >= s.min_csr_spend_cr)",
    thread="funder-pool",
    columns=("pool_funder_id", "category", "name", "cin", "rank_in_category", "score_total",
             "csr_spend_3y_avg_cr", "in_sangam_at_load", "ingest_status", "export_version", "signals"),
    refresh="name = EXCLUDED.name, rank_in_category = EXCLUDED.rank_in_category, score_total = EXCLUDED.score_total,\n"
            "  csr_spend_3y_avg_cr = EXCLUDED.csr_spend_3y_avg_cr, signals = EXCLUDED.signals,\n"
            "  export_version = EXCLUDED.export_version",
    on_complete=lambda conn, funder_id: sectors.sync(conn, funder_id),  # looked up per call, so it can be patched
)
