"""compare_fit answers from the org's latest saved run, and judges live only when there is none to use."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.ask.tools import matching_tools
from app.db.pool import agent_caller
from app.matching import service
from app.matching.match import match
from app.repositories import matching
from app.repositories.matching import SavedRun
from tests.test_matching_rules import PLACES, TODAY, funder, org, themes

CALLER = ("authenticated", '{"sub": "00000000-0000-0000-0000-000000000001", "role": "authenticated"}')
RUN_AT = datetime(2026, 12, 1, 6, 30, tzinfo=UTC)
FUNDERS = [
    funder(),
    funder(id=8, name="Elsewhere Trust", location_ids={5}, themes=themes({"theme-health"})),
    funder(id=11, name="Bare Trust", location_ids=set(), themes=themes()),
    funder(id=12, name="Partial Fund", location_ids={4}),
]


def _saved_rows(funders=FUNDERS) -> list[dict]:
    """service.rows as the database hands them back: through JSON, joined to the funder's name and type."""
    matches = [match(org(), f, PLACES, today=TODAY) for f in funders]
    rows = json.loads(json.dumps(service.rows(matches, funders), default=str))
    by_id = {f.id: f for f in funders}
    rows = [r | {"funder_name": by_id[r["funder_id"]].name, "funder_type": by_id[r["funder_id"]].funder_type}
            for r in rows]
    # saved_run sends an unscored row's `recorded` flag and nothing else.
    return [r if r["score"] is not None else r | {"card": None, "detail": {"recorded": r["detail"]["recorded"]}}
            for r in rows]


def _run() -> SavedRun:
    rows = _saved_rows()
    return SavedRun(RUN_AT, "KABIL", rows, rows[0]["card"]["run"])


def _live(org_, funder_ids, places):
    return org_, [f for f in FUNDERS if funder_ids is None or f.id in funder_ids], places


@pytest.fixture
def tool(monkeypatch):
    """compare_fit with the run and the live load stubbed; records which one answered."""
    seen = {"live": 0, "saved": 0, "metadata": None}

    def use(run: SavedRun | None, *, caller=CALLER):
        async def saved_run(pool, caller_, org_id, rubric_version, funder_ids, **kw):
            seen["saved"] += 1
            if run is None:
                return None
            return SavedRun(run.run_at, run.org_name,
                            [r for r in run.rows if not funder_ids or r["funder_id"] in funder_ids], run.totals)

        async def load(pool, org_id, funder_ids, **kw):
            seen["live"] += 1
            return _live(org(), funder_ids, PLACES)

        async def may_run(*a):
            return True

        monkeypatch.setattr(matching_tools, "get_pool", lambda: None)
        monkeypatch.setattr(matching_tools, "match", lambda o, f, p: match(o, f, p, today=TODAY))
        monkeypatch.setattr(matching, "may_run", may_run)
        monkeypatch.setattr(matching, "saved_run", saved_run)
        monkeypatch.setattr(matching, "load", load)
        observation = SimpleNamespace(update=lambda metadata: seen.update(metadata=metadata["compare_fit"]))
        monkeypatch.setattr(matching_tools, "current_observation", lambda: observation)

        async def ask(args):
            token = agent_caller.set(caller)
            try:
                return await matching_tools.compare_fit.ainvoke({"org_id": 9, **args})
            finally:
                agent_caller.reset(token)

        return ask, seen

    return use


def test_a_saved_entry_is_the_live_entry():
    by_id = {f.id: f for f in FUNDERS}
    for row in _saved_rows():
        live = matching_tools._entry(match(org(), by_id[row["funder_id"]], PLACES, today=TODAY))
        if live["score"] is not None:
            assert matching_tools._saved_entry(row, 9) == live


def test_a_saved_run_keeps_only_the_fits():
    assert [r["funder_id"] for r in _saved_rows()] == [7, 12]


def test_a_saved_shortlist_lists_the_live_fits_and_counts_from_the_run_totals():
    saved = matching_tools.compare_saved(_run(), 9, shortlist=True)
    live = matching_tools.compare(org(), FUNDERS, PLACES, shortlist=True)
    assert saved["matches"] == live["matches"]
    assert saved["funders_checked"] == live["funders_checked"] == 4
    assert saved["totals"] == {"checked": 4, "strong": 2, "medium": 0, "weak": 0, "not_scored": 2}


def test_a_saved_shortlist_header_counts_the_whole_run_and_says_what_was_not_kept():
    reply = matching_tools.render(matching_tools.compare_saved(_run(), 9, shortlist=True), shortlist=True)
    lines = reply.splitlines()
    assert lines[0] == "Funder comparison · KABIL [org:9] · 4 funders checked"
    assert lines[1] == "scored 2: 2 strong · not scored 2"
    assert lines[2] == ("funders under 55 and those not scored are not saved with the run; "
                        "compare_fit(org_id, funder_ids) judges any of them by name")


def test_named_funders_from_a_saved_run_count_only_themselves():
    reply = matching_tools.render(matching_tools.compare_saved(_run(), 9, shortlist=False), shortlist=False)
    assert "· 2 funders checked" in reply and "not saved with the run" not in reply


async def test_an_org_with_a_saved_run_is_answered_from_it_with_its_date(tool):
    ask, seen = tool(_run())
    reply = await ask({})
    assert reply.startswith("From the saved Funder Match run of 01 Dec 2026")
    assert "HDFC Bank Parivartan [funder:7]" in reply
    assert seen["live"] == 0
    assert seen["metadata"]["source"] == "saved_run" and seen["metadata"]["funders"] == 2


async def test_an_org_with_no_saved_run_is_judged_live(tool):
    ask, seen = tool(None)
    reply = await ask({})
    assert not reply.startswith("From the saved") and "HDFC Bank Parivartan [funder:7]" in reply
    assert seen["live"] == 1 and seen["metadata"]["source"] == "live"


@pytest.mark.parametrize("caller", [None, ("anon", "")])
async def test_no_signed_in_caller_never_reads_a_run(tool, caller):
    ask, seen = tool(_run(), caller=caller)
    await ask({})
    assert seen["saved"] == 0 and seen["live"] == 1


async def test_a_run_that_cannot_be_read_is_judged_live(tool, monkeypatch):
    ask, seen = tool(None)

    async def broken(*a, **k):
        raise RuntimeError("canceling statement due to statement timeout")

    monkeypatch.setattr(matching, "saved_run", broken)
    assert "HDFC Bank Parivartan [funder:7]" in await ask({})
    assert seen["live"] == 1


def test_the_run_date_is_the_day_in_india():
    late_utc = datetime(2026, 12, 1, 20, 30, tzinfo=UTC)
    assert "run of 02 Dec 2026" in matching_tools._saved_header(late_utc)


async def test_an_unknown_org_is_not_traced_as_a_match(tool, monkeypatch):
    ask, seen = tool(None)

    async def no_org(pool, org_id, funder_ids, **kw):
        return None, [], PLACES

    monkeypatch.setattr(matching, "load", no_org)
    assert (await ask({})).startswith("compare_fit failed: no organisation")
    assert seen["metadata"] is None


async def test_named_funders_all_scored_in_the_run_come_from_it(tool):
    ask, seen = tool(_run())
    reply = await ask({"funder_ids": [7, 12]})
    assert reply.startswith("From the saved") and seen["live"] == 0


@pytest.mark.parametrize("named", [[7, 99], [7, 8]], ids=["missing from the run", "unscored in the run"])
async def test_named_funders_the_run_cannot_answer_in_full_are_judged_live(tool, named):
    ask, seen = tool(_run())
    await ask({"funder_ids": named})
    assert seen["live"] == 1


async def test_telemetry_that_fails_never_fails_the_tool(tool, monkeypatch):
    ask, _ = tool(None)

    def broken():
        raise RuntimeError("no handler")

    monkeypatch.setattr(matching_tools, "current_observation", broken)
    assert "HDFC Bank Parivartan [funder:7]" in await ask({})
