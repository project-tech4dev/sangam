"""insert_run against the compose Postgres, as the caller, in a transaction that is rolled back."""

import json
from contextlib import asynccontextmanager
from uuid import uuid4

import psycopg
import pytest
from psycopg.errors import InsufficientPrivilege
from psycopg.rows import dict_row

from app.matching.rubric import RUBRIC_VERSION
from app.repositories import funder_matches, matching, proposals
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


def _recorded(rows):
    return [r | {"detail": r["detail"] | {"recorded": False}} for r in rows]


async def test_a_run_saved_before_rows_noted_recorded_is_not_read(world):
    conn, org, people, funders = world
    await insert_run(_OwnerPool(conn), org, uuid4(), None, RUBRIC_VERSION, _rows(funders))
    member = "authenticated", json.dumps({"sub": people["member"]["sub"], "role": "authenticated"})
    assert await matching.saved_run(_OwnerPool(conn), member, org, RUBRIC_VERSION, None) is None


async def test_the_saved_run_is_the_latest_under_this_rubric_and_read_as_the_caller(world):
    conn, org, people, funders = world
    owner = _OwnerPool(conn)
    runs = {name: uuid4() for name in ("old", "new", "other_rubric")}
    await insert_run(owner, org, runs["old"], None, RUBRIC_VERSION, _recorded(_rows(funders[:2])))
    await insert_run(owner, org, runs["new"], None, RUBRIC_VERSION,
                     _recorded(_rows(funders)))
    await insert_run(owner, org, runs["other_rubric"], None, "match-v0", _recorded(_rows(funders)))
    for name, shift in (("old", "-1 day"), ("other_rubric", "1 day")):
        await conn.execute("UPDATE funder_matches SET run_at = run_at + %s::interval WHERE run_id = %s",
                           (shift, runs[name]))
    stranger = uuid4()
    await conn.execute("INSERT INTO users (email, auth_user_id) VALUES (%s, %s)", (f"s-{stranger.hex[:8]}@fm.test", stranger))

    def caller(sub):
        return "authenticated", json.dumps({"sub": str(sub), "role": "authenticated"})

    pool, member = _OwnerPool(conn), caller(people["member"]["sub"])
    run = await matching.saved_run(pool, member, org, RUBRIC_VERSION, None)
    by_id = {r["funder_id"]: r for r in run.rows}
    assert run.org_name == "O" and sorted(by_id) == sorted(funders)
    assert by_id[funders[0]]["card"] == {"n": 0}
    assert by_id[funders[0]]["detail"] == {"funder": funders[0], "recorded": False}
    # Unscored: only the flag comes back.
    assert by_id[funders[2]]["card"] is None and by_id[funders[2]]["detail"] == {"recorded": False}
    named = await matching.saved_run(pool, member, org, RUBRIC_VERSION, [funders[1]])
    assert [r["funder_id"] for r in named.rows] == [funders[1]]
    assert await matching.saved_run(pool, member, org, "match-v9", None) is None
    assert await matching.saved_run(pool, caller(stranger), org, RUBRIC_VERSION, None) is None


async def test_a_prune_keeps_the_latest_two_runs_under_one_rubric(world):
    conn, org, _, funders = world
    owner = _OwnerPool(conn)
    runs = [uuid4() for _ in range(4)]
    for days, run_id in enumerate(runs):
        await insert_run(owner, org, run_id, None, RUBRIC_VERSION, _rows(funders))
        await conn.execute("UPDATE funder_matches SET run_at = run_at + %s * interval '1 day' WHERE run_id = %s",
                           (days, run_id))
    other = uuid4()
    await insert_run(owner, org, other, None, "match-v0", _rows(funders))
    await funder_matches.prune_runs(owner, org, RUBRIC_VERSION)
    left = await (await conn.execute(
        "SELECT DISTINCT run_id FROM funder_matches WHERE org_id = %s", (org,))).fetchall()
    assert {r["run_id"] for r in left} == {runs[2], runs[3], other}
    orphans = await (await conn.execute(
        """SELECT count(*) AS n FROM funder_match_details d
           WHERE NOT EXISTS (SELECT 1 FROM funder_matches m WHERE m.id = d.match_id)""")).fetchone()
    assert orphans["n"] == 0


async def test_a_member_cannot_prune_runs(world):
    conn, org, people, funders = world
    owner = _OwnerPool(conn)
    runs = [uuid4() for _ in range(3)]
    for run_id in runs:
        await insert_run(owner, org, run_id, None, RUBRIC_VERSION, _rows(funders))
    with pytest.raises(InsufficientPrivilege):
        await funder_matches.prune_runs(_OnePool(conn, people["member"]["sub"]), org, RUBRIC_VERSION)
    left = await (await conn.execute("SELECT count(DISTINCT run_id) AS n FROM funder_matches WHERE org_id = %s",
                                     (org,))).fetchone()
    assert left["n"] == 3


async def test_the_latest_run_counts_the_funders_checked_from_its_stored_totals(world):
    conn, org, _, funders = world
    owner = _OwnerPool(conn)
    rows = [r | {"card": r["card"] | {"run": {"checked": 3800}}} for r in _rows(funders[:1])]
    await insert_run(owner, org, uuid4(), None, RUBRIC_VERSION, rows)
    run = await funder_matches._latest_run(conn, org)
    assert run["funders_checked"] == 3800


async def test_a_run_saved_with_every_row_counts_its_rows(world):
    conn, org, _, funders = world
    await insert_run(_OwnerPool(conn), org, uuid4(), None, RUBRIC_VERSION, _rows(funders))
    assert (await funder_matches._latest_run(conn, org))["funders_checked"] == 3


async def test_the_hidden_funders_are_read_for_one_org(world):
    conn, org, _, funders = world
    await conn.execute("INSERT INTO funder_match_hidden (org_id, funder_id) VALUES (%s, %s), (%s, %s)",
                       (org, funders[0], org, funders[2]))
    assert await funder_matches.hidden_ids(_OwnerPool(conn), org) == {funders[0], funders[2]}


async def test_an_org_has_a_run_once_one_is_saved(world):
    conn, org, _, funders = world
    owner = _OwnerPool(conn)
    assert await proposals.has_run(owner, org) is False
    await insert_run(owner, org, uuid4(), None, RUBRIC_VERSION, _rows(funders[:1]))
    assert await proposals.has_run(owner, org) is True
