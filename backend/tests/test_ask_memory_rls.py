"""ask_memory under RLS: who reads and writes which rows, and what a chat's readers may be shown."""

from __future__ import annotations

import uuid

import psycopg
import pytest

from app.core.security import CurrentUser, _db_identity
from app.repositories import ask_memory as repo
from tests.test_cov_promote import org, tag
from tests.test_storage import _PoolOf

pytestmark = pytest.mark.integration


async def _person(db, *, staff: bool = False, roles: dict[int, str] | None = None) -> tuple[str, str]:
    uid, auth = uuid.uuid4(), uuid.uuid4()
    await db.execute("INSERT INTO users (id, email, auth_user_id, is_staff) VALUES (%s, %s, %s, %s)",
                     (uid, f"zz-{auth.hex[:8]}@zz.test", auth, staff))
    for org_id, role in (roles or {}).items():
        await db.execute("INSERT INTO org_members (user_id, org_id, role) VALUES (%s, %s, %s)", (uid, org_id, role))
    return _db_identity(CurrentUser(id=uid, is_staff=staff, auth_user_id=auth, email="zz@zz.test"))


async def _save(db, caller, **kw):
    try:
        return await repo.save(_PoolOf(db), caller, thread_id=None, **{"org_id": None, **kw})
    finally:
        await db.execute("RESET ROLE")  # set_caller outlives the savepoint; the next step runs as the owner


async def _visible(db, caller) -> set[str]:
    async with db.transaction():
        await db.execute("SELECT set_config('role', %s, true), set_config('request.jwt.claims', %s, true)", caller)
        texts = {r["text"] for r in await (await db.execute("SELECT text FROM ask_memory")).fetchall()}
        await db.execute("RESET ROLE")
    return texts


async def _changeable(db, caller) -> dict[str, bool]:
    async with db.transaction():
        await db.execute("SELECT set_config('role', %s, true), set_config('request.jwt.claims', %s, true)", caller)
        rows = await repo.list_mine(_PoolOf(db))
        await db.execute("RESET ROLE")
    return {r["text"]: r["can_change"] for r in rows}


async def test_org_memory_is_read_by_members_and_written_only_by_stewards_and_admins(db):
    x = await org(db, f"Zz Mem Org {tag()}")
    steward = await _person(db, roles={x: "steward"})
    member = await _person(db, roles={x: "member"})
    stranger, staff = await _person(db), await _person(db, staff=True)

    assert await _save(db, steward, kind="org_profile", text="health camps in Udalguri", org_id=x)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        await _save(db, member, kind="org_profile", text="planted", org_id=x)
    assert await _save(db, member, kind="preference", text="member's own note")

    assert await _visible(db, member) == {"health camps in Udalguri", "member's own note"}
    assert await _visible(db, steward) == {"health camps in Udalguri"}
    # Settings offers Edit and Delete only where the update and delete policies allow them.
    assert await _changeable(db, member) == {"health camps in Udalguri": False, "member's own note": True}
    assert await _changeable(db, steward) == {"health camps in Udalguri": True}
    # Someone's memory is not catalogue data: staff and strangers see none of it.
    assert await _visible(db, stranger) == set() and await _visible(db, staff) == set()


async def test_a_shared_chat_is_shown_only_its_own_orgs_rows(db):
    x, y = await org(db, f"Zz Mem X {tag()}"), await org(db, f"Zz Mem Y {tag()}")
    me = await _person(db, roles={x: "steward", y: "steward"})
    for kind, text, org_id in (("preference", "short tables", None), ("org_profile", "X works in Assam", x),
                               ("org_profile", "Y works in Bihar", y)):
        assert await _save(db, me, kind=kind, text=text, org_id=org_id)
    owner = (await (await db.execute("SELECT user_id FROM ask_memory WHERE text = 'short tables'")).fetchone())["user_id"]
    private, team = f"zz-private-{tag()}", f"zz-team-{tag()}"
    await db.execute("INSERT INTO threads (thread_id, user_id) VALUES (%s, %s)", (private, owner))
    await db.execute("INSERT INTO threads (thread_id, user_id, visibility, org_id) VALUES (%s, %s, 'team', %s)",
                     (team, owner, x))

    seen = {}
    for name, thread in (("private", private), ("team", team), ("new", f"zz-new-{tag()}")):
        async with db.transaction(force_rollback=True):
            shared, rows = await repo.for_turn(_PoolOf(db), me, thread)
        seen[name] = (shared, {r["text"] for r in rows})
    assert seen["private"] == (False, {"short tables", "X works in Assam", "Y works in Bihar"})
    assert seen["team"] == (True, {"X works in Assam"})
    assert seen["new"] == seen["private"]


async def test_the_cap_holds_at_fifty_rows_a_person(db, monkeypatch):
    me = await _person(db)
    monkeypatch.setattr(repo, "MAX_ROWS", 2)
    assert await _save(db, me, kind="preference", text="one")
    assert await _save(db, me, kind="preference", text="two")
    assert await _save(db, me, kind="preference", text="three") is None


async def test_an_edit_cannot_move_a_row_to_another_author(db):
    x = await org(db, f"Zz Mem Org {tag()}")
    steward = await _person(db, roles={x: "steward"})
    member = await _person(db, roles={x: "member"})
    await _save(db, steward, kind="org_profile", text="runs health camps", org_id=x)
    other = await (await db.execute("SELECT id FROM users WHERE auth_user_id::text = %s::jsonb->>'sub'",
                                    (member[1],))).fetchone()
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        async with db.transaction():
            await db.execute("SELECT set_config('role', %s, true), set_config('request.jwt.claims', %s, true)", steward)
            await db.execute("UPDATE ask_memory SET user_id = %s WHERE org_id = %s", (other["id"], x))
