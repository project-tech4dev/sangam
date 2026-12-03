"""A scripted stand-in for the pool: rows come back by SQL prefix, and every write is recorded."""

from contextlib import asynccontextmanager
from types import SimpleNamespace


class Cur:
    def __init__(self, conn):
        self.conn, self.rowcount, self._rows = conn, 0, []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def execute(self, sql, params=None):
        self.conn.writes.append((sql, params))
        self.rowcount = self.conn.rowcount
        return self

    async def executemany(self, sql, rows, returning=False):
        rows = list(rows)
        self.conn.writes += [(sql, r) for r in rows]
        self._rows = [{"id": 100 + i} for i in range(len(rows) - self.conn.held)] if returning else []

    async def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def nextset(self):
        return bool(self._rows)

    @asynccontextmanager
    async def copy(self, sql):
        self.conn.writes.append((sql, None))
        yield SimpleNamespace(write_row=self._write_row)

    async def _write_row(self, row):
        self.conn.writes.append(("copy row", row))


class Conn:
    def __init__(self, reads, rowcount=0, held=0):
        self.reads, self.rowcount, self.held, self.writes = reads, rowcount, held, []

    def _match(self, sql):
        for prefix, rows in self.reads.items():
            if prefix in sql:
                return rows
        return []

    async def execute(self, sql, params=None):
        self.writes.append((sql, params))
        rows = self._match(sql)

        async def all_():
            return rows

        async def one():
            return rows[0] if rows else None

        return SimpleNamespace(fetchall=all_, fetchone=one, rowcount=self.rowcount)

    def cursor(self):
        return Cur(self)

    @asynccontextmanager
    async def transaction(self):
        yield


class Pool:
    def __init__(self, reads=None, rowcount=0, held=0):
        self.conn = Conn(reads or {}, rowcount, held)

    @asynccontextmanager
    async def connection(self):
        yield self.conn

    def sent(self, prefix):
        return [p for s, p in self.conn.writes if prefix in s]
