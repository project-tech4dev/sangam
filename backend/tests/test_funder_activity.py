"""Activity lines by id, any kind: what names an [activity:N] chip in Ask."""

from app.api.routes import funder_activity as funder_activity_api
from app.repositories.funder_activity import list_activity_lines


async def test_the_lookup_reads_every_kind_but_only_public_lines(recording_pool):
    pool = recording_pool([{"id": 11, "total": 1}])
    rows, total = await list_activity_lines(pool, ids=[11], limit=100, offset=0)
    assert ([r["id"] for r in rows], total) == ([11], 1)
    assert pool.params["ids"] == [11]
    assert "a.is_public" in pool.sql and "a.kind =" not in pool.sql


async def test_the_route_answers_a_spend_line(client_for, monkeypatch):
    calls = []

    async def fake_list(pool, **kw):
        calls.append(kw)
        return [{"id": 5, "funder_id": 29, "funder_slug": "ongc", "funder_name": "ONGC", "kind": "spend",
                 "fiscal_year": "FY2024-25", "amount": 1.5e7}], 1

    monkeypatch.setattr("app.api.routes.funder_activity.repo.list_activity_lines", fake_list)
    async with client_for(funder_activity_api.router) as client:
        body = (await client.get("/api/funder-activity?ids=5&ids=6")).json()
    assert body["items"][0]["kind"] == "spend" and body["items"][0]["partner_name"] is None
    assert calls[0]["ids"] == [5, 6]


async def test_the_route_needs_ids(client_for):
    async with client_for(funder_activity_api.router) as client:
        assert (await client.get("/api/funder-activity")).status_code == 422
