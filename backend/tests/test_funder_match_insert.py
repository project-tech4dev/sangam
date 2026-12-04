"""insert_run against the compose Postgres, as the caller, in a transaction that is rolled back."""

import json
from contextlib import asynccontextmanager
from uuid import uuid4

import psycopg
import pytest
from psycopg.errors import InsufficientPrivilege
from psycopg.rows import dict_row

from app.matching.rubric import RUBRIC_VERSION
from app.repositories import funder_matches
from app.repositories.funder_matches import insert_run
from tests.conftest import DSN

pytestmark = pytest.mark.integration


class _OnePool:
    """One connection as the pool; each use is a savepoint run as this caller, as CallerPool does."""

    def __init__(self, conn, sub: str):
        self.conn, self.claims = conn, json.dumps({"sub": sub})

    @asynccontextmanager
    async def connection(self):
        async with self.conn.transaction():
            await self.conn.execute("SELECT set_config('role', 'authenticated', true), "
                                    "set_config('request.jwt.claims', %s, true)", (self.claims,))
            yield self.conn


@pytest.fixture
async def world():
    try:
        conn = await psycopg.AsyncConnection.connect(DSN, connect_timeout=3, row_factory=dict_row)
    except psycopg.OperationalError:
        pytest.skip("compose Postgres not reachable on localhost:5433")
    async with conn, conn.transaction(force_rollback=True):
        tag = uuid4().hex[:8]

        async def one(sql, params=()):
            return await (await conn.execute(sql, params)).fetchone()

        org = (await one("INSERT INTO orgs (slug, name) VALUES (%s, 'O') RETURNING id", (f"fm-{tag}",)))["id"]
        people = {}
        for name, role in [("admin", "admin"), ("member", "member")]:
            auth = uuid4()
            uid = (await one("INSERT INTO users (email, auth_user_id) VALUES (%s, %s) RETURNING id",
                             (f"{name}-{tag}@fm.test", auth)))["id"]
            await conn.execute("INSERT INTO org_members (user_id, org_id, role) VALUES (%s, %s, %s)", (uid, org, role))
            people[name] = {"id": uid, "sub": str(auth)}
        funders = [(await one("INSERT INTO funders (slug, name) VALUES (%s, 'F') RETURNING id",
                              (f"fm-f{i}-{tag}",)))["id"] for i in range(3)]
        yield conn, org, people, funders


def _rows(funders):
    return [{"funder_id": f, "score": None if i == 2 else 40 + i, "card": {"n": i}, "detail": {"funder": f}}
            for i, f in enumerate(funders)]


async def test_every_row_and_its_detail_land_together(world):
    conn, org, people, funders = world
    run_id = uuid4()
    out = await insert_run(_OnePool(conn, people["admin"]["sub"]), org, run_id, people["admin"]["id"],
                           RUBRIC_VERSION, _rows(funders))
    saved = await (await conn.execute(
        """SELECT m.funder_id, m.score, m.card, m.run_at, m.run_by, d.detail
             FROM funder_matches m JOIN funder_match_details d ON d.match_id = m.id
            WHERE m.run_id = %s ORDER BY m.funder_id""", (run_id,))).fetchall()
    assert [(r["funder_id"], r["score"], r["card"], r["detail"]) for r in saved] == [
        (funders[0], 40, {"n": 0}, {"funder": funders[0]}),
        (funders[1], 41, {"n": 1}, {"funder": funders[1]}),
        (funders[2], None, {"n": 2}, {"funder": funders[2]}),
    ]
    assert {r["run_at"] for r in saved} == {out["run_at"]}
    assert {r["run_by"] for r in saved} == {people["admin"]["id"]}


async def test_a_member_cannot_save_a_run(world):
    conn, org, people, funders = world
    with pytest.raises(InsufficientPrivilege):
        await insert_run(_OnePool(conn, people["member"]["sub"]), org, uuid4(), people["member"]["id"],
                         RUBRIC_VERSION, _rows(funders))


async def test_an_empty_run_writes_nothing(world):
    conn, org, people, _ = world
    run_id = uuid4()
    await insert_run(_OnePool(conn, people["admin"]["sub"]), org, run_id, people["admin"]["id"], RUBRIC_VERSION, [])
    assert not await (await conn.execute("SELECT 1 FROM funder_matches WHERE run_id = %s", (run_id,))).fetchone()


class _OwnerPool:
    """One connection as the owner, as make match writes; each use is a savepoint."""

    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def connection(self):
        async with self.conn.transaction():
            yield self.conn


async def test_make_match_saves_with_no_runner(world):
    conn, org, _, funders = world
    run_id = uuid4()
    await insert_run(_OwnerPool(conn), org, run_id, None, RUBRIC_VERSION, _rows(funders))
    saved = await (await conn.execute(
        """SELECT m.run_by FROM funder_matches m JOIN funder_match_details d ON d.match_id = m.id
            WHERE m.run_id = %s""", (run_id,))).fetchall()
    assert [r["run_by"] for r in saved] == [None, None, None]


async def test_a_run_bigger_than_one_batch_keeps_every_detail_with_its_row(world, monkeypatch):
    conn, org, _, funders = world
    monkeypatch.setattr(funder_matches, "BATCH", 2)
    run_id = uuid4()
    await insert_run(_OwnerPool(conn), org, run_id, None, RUBRIC_VERSION, _rows(funders))
    saved = await (await conn.execute(
        """SELECT m.funder_id, d.detail->>'funder' AS detail_for, m.run_at
             FROM funder_matches m JOIN funder_match_details d ON d.match_id = m.id
            WHERE m.run_id = %s ORDER BY m.funder_id""", (run_id,))).fetchall()
    assert [(r["funder_id"], int(r["detail_for"])) for r in saved] == [(f, f) for f in funders]
    assert len({r["run_at"] for r in saved}) == 1
