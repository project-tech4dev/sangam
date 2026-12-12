from contextlib import asynccontextmanager
from types import SimpleNamespace

from app.ingest.pool import resave as rs


class _Pool:
    def __init__(self, rows):
        self.rows, self.sql = rows, []

    @asynccontextmanager
    async def connection(self):
        pool = self

        class Conn:
            async def execute(self, sql, params=None):
                pool.sql.append((sql, params))

                async def fetchall():
                    return pool.rows
                return SimpleNamespace(fetchall=fetchall)

        yield Conn()


def _row(i, slug, **signals):
    return {"id": i, "name": slug.title(), "cin": None, "signals": signals, "research_slug": slug}


ROWS = [_row(1, "northwind"), _row(2, "acme"), _row(3, "contoso")]


async def test_a_dry_run_counts_the_thin_rows_and_saves_nothing(monkeypatch):
    async def never(*a, **k):
        raise AssertionError("a dry run saved")
    monkeypatch.setattr(rs, "autosave", never)
    pool = _Pool(ROWS)
    assert await rs.resave(pool, dry_run=True) == {"found": 3}
    assert "not_saved" in pool.sql[0][0] and "complete (" in pool.sql[0][0]


async def test_each_row_goes_through_autosave_and_one_failure_never_stops_the_rest(monkeypatch):
    seen = []

    async def autosave(slug, caller, stub=None, filed_lifts_floor=False):
        seen.append((slug, caller, filed_lifts_floor))
        if slug == "acme":
            raise RuntimeError("boom")
        return SimpleNamespace(outcome="saved") if slug == "northwind" else None
    monkeypatch.setattr(rs, "autosave", autosave)
    tally = await rs.resave(_Pool(ROWS), dry_run=False)
    assert tally == {"found": 3, "saved": 1, "failed": 1, "skipped": 1}
    assert [s for s, _, _ in seen] == ["northwind", "acme", "contoso"]
    assert all(c is rs.WORKER and lifts for _, c, lifts in seen)


async def test_a_row_held_again_records_its_new_reason_on_the_pool_row(monkeypatch):
    async def autosave(slug, caller, stub=None, filed_lifts_floor=False):
        return SimpleNamespace(outcome="held", reason="might be Acme Ltd")
    monkeypatch.setattr(rs, "autosave", autosave)
    pool = _Pool([_row(7, "acme")])
    assert await rs.resave(pool, dry_run=False) == {"found": 1, "held": 1}
    assert pool.sql[-1] == (rs.HELD, ("held for Review: might be Acme Ltd", 7))


async def test_a_row_loaded_to_fill_a_placeholder_saves_onto_it(monkeypatch):
    stubs = []

    async def autosave(slug, caller, stub=None, filed_lifts_floor=False):
        stubs.append(stub)
        return SimpleNamespace(outcome="saved")

    async def resolve_funder(conn, name, **k):
        return SimpleNamespace(resolved=True, entity_id=41)

    async def fills_stub(conn, row, funder_id):
        return funder_id == 41
    monkeypatch.setattr(rs, "autosave", autosave)
    monkeypatch.setattr(rs, "resolve_funder", resolve_funder)
    monkeypatch.setattr(rs, "fills_stub", fills_stub)
    await rs.resave(_Pool([_row(1, "northwind", research_existing=True), _row(2, "acme")]), dry_run=False)
    assert stubs == [41, None]


async def test_the_script_refuses_when_auto_save_is_off(monkeypatch, capsys):
    monkeypatch.setattr(rs, "get_settings", lambda: SimpleNamespace(scout_auto_save=False))
    assert await rs.main(dry_run=False) == 1
    assert "SCOUT_AUTO_SAVE is off" in capsys.readouterr().out
