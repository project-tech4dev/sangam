"""make match: save a run for every org, or one, written as the owner with run_by NULL."""

from __future__ import annotations

import argparse
import asyncio

import psycopg

from app.core.config import get_settings
from app.db.checkpointer import make_pool
from app.matching.service import run_and_save

RETRY_AFTER_S = 5


async def main(org: str | None) -> None:
    pool = make_pool(get_settings().database_url, max_size=2)
    await pool.open()
    try:
        async with pool.connection() as conn:
            where = " WHERE slug = %(v)s OR id::text = %(v)s" if org else ""
            sql = f"SELECT id, slug FROM orgs{where} ORDER BY id"
            orgs = await (await conn.execute(sql, {"v": org})).fetchall()
        if org and not orgs:
            raise SystemExit(f"no org {org}")
        failed = []
        for o in orgs:
            try:
                run = await save(pool, o["id"])
            except Exception as exc:  # noqa: BLE001 - one org failing must not stop the rest; a run is all or nothing
                failed.append(o["slug"])
                print(f"{o['slug']}: FAILED {type(exc).__name__}: {exc}")
                continue
            print(f"{o['slug']}: {run['funders_checked']} funders, {run['tiers']} run {run['run_id']}")
        if failed:
            raise SystemExit(f"{len(failed)} of {len(orgs)} orgs failed; rerun each with make match ORG=<slug>: "
                             + ", ".join(failed))
    finally:
        await pool.close()


async def save(pool, org_id: int) -> dict:
    """One run, retried once on a dropped connection, timeout or deadlock; never on a bug or a refusal."""
    try:
        return await run_and_save(pool, pool, org_id, None)
    except psycopg.OperationalError:
        await asyncio.sleep(RETRY_AFTER_S)
        return await run_and_save(pool, pool, org_id, None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--org", help="one org's slug or id; every org when omitted")
    asyncio.run(main(parser.parse_args().org))
