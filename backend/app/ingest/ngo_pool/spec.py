"""The NGO pool: NGOs funders name as partners, researched in waves ngo_p1 to ngo_p4 (0082_ngo_pool.sql)."""

from __future__ import annotations

from app.ingest.pool.spec import PoolSpec

NGO = PoolSpec(
    name="ngo_pool",
    table="ngo_pool",
    settings="ngo_ingest_settings",
    key="pool_ngo_id",
    entity="org_id",
    fill=("org_id",),
    claim_filter="",
    thread="ngo-pool",
    columns=("pool_ngo_id", "category", "name", "csr1", "state", "rank_in_category", "ingest_status",
             "export_version", "signals"),
    refresh="name = EXCLUDED.name, category = EXCLUDED.category, rank_in_category = EXCLUDED.rank_in_category,\n"
            "  csr1 = EXCLUDED.csr1, state = EXCLUDED.state, signals = EXCLUDED.signals,\n"
            "  export_version = EXCLUDED.export_version",
)
