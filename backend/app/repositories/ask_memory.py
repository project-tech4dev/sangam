"""What Ask remembers about the person. Every query runs as the caller, so RLS decides who reads and writes."""

from __future__ import annotations

from typing import Any

from psycopg_pool import AsyncConnectionPool

from app.db.pool import set_caller

KINDS = ("org_profile", "funder_status", "preference")
MAX_TEXT = 500
MAX_ROWS = 50  # a person's saved rows, personal and organisation
SHARED = ("team", "team_and_stewards")

# can_change mirrors the update and delete policies, so Settings offers only what RLS allows.
COLUMNS = ("m.id, m.org_id, o.name AS org_name, m.kind, m.text, m.saved_at, m.updated_at, "
           "(m.org_id IS NULL OR m.org_id IN (SELECT app.my_match_org_ids())) AS can_change")
FROM = "FROM ask_memory m LEFT JOIN orgs o ON o.id = m.org_id"


async def _rows(conn: Any, sql: str, params: Any = None) -> list[dict]:
    return await (await conn.execute(sql, params)).fetchall()


async def _thread(conn: Any, thread_id: str | None) -> tuple[str, int | None]:
    """(visibility, org_id) of the chat; one with no row yet is private, as every new chat is."""
    row = (await _rows(conn, "SELECT visibility, org_id FROM threads WHERE thread_id = %s", (thread_id,))
           if thread_id else [])
    return (row[0]["visibility"], row[0]["org_id"]) if row else ("private", None)


async def for_turn(pool: AsyncConnectionPool, caller: tuple[str, str], thread_id: str | None
                   ) -> tuple[bool, list[dict]]:
    """Whether the chat is shared, and the rows its readers may already read: personal rows never on a shared chat."""
    async with pool.connection() as conn, conn.transaction():
        await conn.execute("SET TRANSACTION READ ONLY")
        await set_caller(conn, *caller)
        visibility, org_id = await _thread(conn, thread_id)
        shared = visibility in SHARED
        if shared and org_id is None:
            return True, []
        rows = await _rows(conn, f"""
            SELECT {COLUMNS} {FROM}
            WHERE %(shared)s IS FALSE OR m.org_id = %(org)s
            ORDER BY m.saved_at DESC, m.id DESC LIMIT %(max)s""", {"shared": shared, "org": org_id, "max": MAX_ROWS})
    return shared, rows


async def save(pool: AsyncConnectionPool, caller: tuple[str, str], *, kind: str, text: str, org_id: int | None,
               thread_id: str | None) -> dict | None:
    """The new row's id and kind; None at the cap. RLS refuses an org row from anyone but its stewards and admins."""
    async with pool.connection() as conn, conn.transaction():
        await set_caller(conn, *caller)
        rows = await _rows(conn, """
            INSERT INTO ask_memory (user_id, org_id, kind, text, thread_id)
            SELECT app.user_id(), %(org)s, %(kind)s, %(text)s, %(thread)s
            WHERE (SELECT count(*) FROM ask_memory WHERE user_id = app.user_id()) < %(max)s
            RETURNING id, kind""", {"org": org_id, "kind": kind, "text": text, "thread": thread_id, "max": MAX_ROWS})
    return rows[0] if rows else None


async def is_shared(pool: AsyncConnectionPool, caller: tuple[str, str], thread_id: str | None) -> bool:
    async with pool.connection() as conn, conn.transaction():
        await set_caller(conn, *caller)
        return (await _thread(conn, thread_id))[0] in SHARED


# REST: the pool is already the caller's (PoolDep), so these need no set_caller.

async def list_mine(pool: AsyncConnectionPool) -> list[dict]:
    async with pool.connection() as conn:
        return await _rows(conn, f"SELECT {COLUMNS} {FROM} ORDER BY m.saved_at DESC, m.id DESC")


async def update_text(pool: AsyncConnectionPool, memory_id: int, text: str) -> dict | None:
    async with pool.connection() as conn:
        rows = await _rows(conn, "UPDATE ask_memory SET text = %s, updated_at = now() WHERE id = %s RETURNING id",
                           (text, memory_id))
        if not rows:
            return None
        return (await _rows(conn, f"SELECT {COLUMNS} {FROM} WHERE m.id = %s", (memory_id,)))[0]


async def delete(pool: AsyncConnectionPool, memory_id: int) -> bool:
    async with pool.connection() as conn:
        return bool(await _rows(conn, "DELETE FROM ask_memory WHERE id = %s RETURNING id", (memory_id,)))
