"""A saved run keeps only the fits and the Place unknown rows, stamps the run's totals, and prunes older runs."""

from __future__ import annotations

import logging
from uuid import uuid4

from app.matching import service
from app.matching.match import match
from app.matching.rubric import RUBRIC_VERSION
from app.repositories import funder_matches, matching
from tests.test_matching_rules import PLACES, TODAY, funder, org, themes

STRONG = funder()
MEDIUM = funder(id=13, name="Held Back Fund", themes=themes())
PLACE_UNKNOWN = funder(id=14, name="Nowhere Fund", location_ids=set())
WEAK = funder(id=15, name="Weak Fund", themes=themes({"theme-health"}))
UNSCORED = funder(id=8, name="Elsewhere Trust", location_ids={5}, themes=themes({"theme-health"}))
FUNDERS = [STRONG, MEDIUM, PLACE_UNKNOWN, WEAK, UNSCORED]


def _matches(funders=FUNDERS):
    return [match(org(), f, PLACES, today=TODAY) for f in funders]


def test_the_fixture_covers_every_tier():
    got = {m.funder_id: (m.tier, m.look) for m in _matches()}
    assert got[STRONG.id][0] == "strong" and got[MEDIUM.id][0] == "medium"
    assert got[PLACE_UNKNOWN.id] == ("weak", "place_unknown")
    assert got[WEAK.id] == ("weak", None) and got[UNSCORED.id][0] == "not_scored"


def test_only_fits_and_place_unknown_rows_are_kept():
    kept = service.rows(_matches(), FUNDERS)
    assert [r["funder_id"] for r in kept] == [STRONG.id, MEDIUM.id, PLACE_UNKNOWN.id]


def test_every_kept_row_carries_the_run_totals():
    kept = service.rows(_matches(), FUNDERS)
    totals = {"checked": 5, "strong": 1, "medium": 1, "weak": 2, "not_scored": 1}
    assert all(r["card"]["run"] == totals for r in kept)


def test_a_hidden_funder_is_kept_whatever_it_scores():
    kept = service.rows(_matches(), FUNDERS, keep={WEAK.id, UNSCORED.id})
    assert [r["funder_id"] for r in kept] == [STRONG.id, MEDIUM.id, PLACE_UNKNOWN.id, WEAK.id, UNSCORED.id]


def test_a_run_with_no_fit_still_keeps_its_best_row():
    kept = service.rows(_matches([UNSCORED, WEAK]), [UNSCORED, WEAK])
    assert [r["funder_id"] for r in kept] == [WEAK.id]
    assert kept[0]["card"]["run"]["checked"] == 2


async def _run(monkeypatch, prune):
    calls = {}

    async def load(pool, org_id, funder_ids):
        return org(), FUNDERS, PLACES

    async def insert_run(pool, org_id, run_id, run_by, rubric, rows):
        calls["inserted"] = (pool, [r["funder_id"] for r in rows])
        return {"run_id": run_id, "run_at": "now"}

    async def hidden_ids(pool, org_id):
        calls["hidden_read"] = pool
        return {WEAK.id}

    async def prune_runs(pool, org_id, rubric_version):
        calls["pruned"] = (pool, org_id, rubric_version)
        await prune()

    monkeypatch.setattr(matching, "load", load)
    monkeypatch.setattr(service, "match", lambda o, f, p: match(o, f, p, today=TODAY))
    monkeypatch.setattr(funder_matches, "insert_run", insert_run)
    monkeypatch.setattr(funder_matches, "prune_runs", prune_runs)
    monkeypatch.setattr(funder_matches, "hidden_ids", hidden_ids)
    out = await service.run_and_save("owner", "caller", 9, uuid4())
    return out, calls


async def test_a_run_keeps_hidden_funders_saves_as_the_writer_and_prunes_as_the_owner(monkeypatch):
    async def fine():
        return None

    out, calls = await _run(monkeypatch, fine)
    assert calls["inserted"] == ("caller", [STRONG.id, MEDIUM.id, PLACE_UNKNOWN.id, WEAK.id])
    assert calls["hidden_read"] == "owner"
    assert calls["pruned"] == ("owner", 9, RUBRIC_VERSION)
    assert out["funders_checked"] == 5
    assert out["tiers"] == {"strong": 1, "medium": 1, "weak": 2, "not_scored": 1}


async def test_a_prune_that_fails_never_fails_the_saved_run(monkeypatch, caplog):
    async def broken():
        raise RuntimeError("lock timeout")

    with caplog.at_level(logging.WARNING):
        out, _ = await _run(monkeypatch, broken)
    assert out["funders_checked"] == 5
    assert "could not prune" in caplog.text
