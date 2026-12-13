"""make link-partners' entry point: scope, promotion and output, with the matcher steps stubbed."""

from __future__ import annotations

import collections
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from app.ingest.catalog import link


class Conn:
    def __init__(self, org):
        self.org, self.sql = org, []

    @asynccontextmanager
    async def transaction(self):
        yield

    async def execute(self, sql, params=None):
        self.sql.append((sql, params))
        return SimpleNamespace(fetchone=self._one)

    async def _one(self):
        return self.org


@pytest.fixture
def run(monkeypatch):
    calls: dict = {"promotions": [], "scopes": []}

    async def link_lines(conn, org_ids, apply=False):
        calls["scopes"].append((org_ids, apply))
        return collections.Counter({"linked: exact": 2, "unlinked: proposed only": 1})

    async def recheck(conn, org_ids):
        return [({"id": 7, "partner_org_id": 3, "partner_name": "Acme"}, None, "no match")]

    async def start(conn, research_id, slug, user_id):
        calls["promotions"].append(("start", slug))
        return 11

    async def finish(conn, promotion_id):
        calls["promotions"].append(("finish", promotion_id))

    async def go(org=None, *, apply=False, check=False, found=None):
        conn = Conn(found)

        class Pool:
            async def open(self):
                calls["open"] = True

            async def close(self):
                calls["closed"] = True

            @asynccontextmanager
            async def connection(self):
                yield conn

        monkeypatch.setattr(link, "make_pool", lambda *a, **k: Pool())
        monkeypatch.setattr(link, "get_settings", lambda: SimpleNamespace(database_url="postgresql://x"))
        monkeypatch.setattr(link, "link_lines", link_lines)
        monkeypatch.setattr(link, "recheck", recheck)
        monkeypatch.setattr(link.undo, "start", start)
        monkeypatch.setattr(link.undo, "finish", finish)
        await link.main(org, apply, check)
        return calls

    return go


async def test_a_dry_run_opens_no_promotion_and_says_so(run, capsys):
    calls = await run()
    assert calls["promotions"] == [] and calls["scopes"] == [(None, False)] and calls["closed"]
    out = capsys.readouterr().out
    assert "dry run: nothing written" in out and "2  linked: exact" in out


async def test_an_apply_runs_under_a_promotion(run, capsys):
    calls = await run(apply=True)
    assert calls["promotions"] == [("start", "link-partners"), ("finish", 11)]
    assert "applied" in capsys.readouterr().out


async def test_one_org_scopes_the_run_and_recheck_lists_links_it_would_not_make(run, capsys):
    calls = await run("acme", check=True, found={"id": 3})
    assert calls["scopes"] == [([3], False)]
    assert "1 existing links the matcher would not make" in capsys.readouterr().out


async def test_an_unknown_org_stops_the_run_and_closes_the_pool(run):
    with pytest.raises(SystemExit, match="no org nope"):
        await run("nope")
