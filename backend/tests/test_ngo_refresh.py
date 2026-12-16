"""make ngo-refresh: which saved NGOs a scanned page blocked, what Scout is asked, and the save after it."""

from __future__ import annotations

import sys
from types import SimpleNamespace

from app.ingest.ngo_pool import refresh
from app.ingest.ngo_pool.spec import NGO
from tests.cov_ingest_fakes import ScriptConn, ScriptPool

SCANNED = {"concept": "org_financials", "field": "total_income", "fiscal_year": "FY2023-24", "reason": "blocked",
           "detail": "the audit report is scanned with no text layer"}
OTHER = {"concept": "org_financials", "field": "total_income", "fiscal_year": "FY2022-23", "reason": "blocked",
         "detail": "the site returned HTTP 429"}


def row(slug="example-trust", gaps=(SCANNED,)):
    return {"slug": slug, "name": "Example Trust", "resolved_org_id": 7, "gaps": list(gaps)}


def test_only_ngos_a_scanned_page_blocked_are_due():
    due = refresh.due([row(), row("other-trust", [OTHER])])
    assert [d["slug"] for d in due] == ["example-trust"] and due[0]["reopened"] == [SCANNED]


def test_scout_is_asked_for_a_top_up_naming_the_blocked_fields():
    text = refresh.ask(refresh.due([row(gaps=[SCANNED, {**SCANNED, "fiscal_year": "FY2024-25"}])])[0])
    assert "Top up the saved research for the NGO Example Trust (example-trust)" in text
    assert "[org:7]" in text and "check_changes as asked" in text
    assert "org_financials total_income FY2023-24; org_financials total_income FY2024-25" in text


def test_a_retired_field_is_never_reopened():
    parent = {**SCANNED, "concept": "org_identity", "field": "parent_name"}
    assert refresh.due([row(gaps=[parent])]) == []


def fakes(monkeypatch, summaries, saved_at=None):
    seen, saved = [], []

    async def research(r):
        seen.append(r[NGO.key])
        return summaries

    async def rows(pool, slug, caller):
        return [{"slug": slug, "saved_at": saved_at, "researched_at": 1}]

    async def save(slug, caller):
        saved.append((slug, caller.is_staff))
    monkeypatch.setattr(refresh, "research_rows", rows)
    monkeypatch.setattr(refresh, "save_to_catalog", save)
    monkeypatch.setattr(refresh.db_pool, "get_pool", lambda: None)
    return research, seen, saved


async def test_each_ngo_is_researched_then_saved_onto_itself(monkeypatch):
    research, seen, saved = fakes(monkeypatch, [{"slug": "example-trust"}])
    assert await refresh.refresh_one(refresh.due([row()])[0], research) == "saved"
    assert seen == ["refresh-example-trust"] and saved == [("example-trust", True)]


async def test_nothing_is_saved_when_the_researcher_saved_nothing(monkeypatch):
    for summaries in ([], [{"slug": "example-trust", "saved": False}], [{"slug": "another-trust"}]):
        research, _, saved = fakes(monkeypatch, summaries)
        assert await refresh.refresh_one(row(), research) == "nothing new saved by the researcher" and saved == []


async def test_research_autosave_already_saved_is_not_saved_twice(monkeypatch):
    research, _, saved = fakes(monkeypatch, [{"slug": "example-trust"}], saved_at=2)
    assert await refresh.refresh_one(row(), research) == "saved" and saved == []


async def test_a_refused_save_keeps_the_research_and_says_why(monkeypatch):
    research, _, _ = fakes(monkeypatch, [{"slug": "example-trust"}])

    async def refuse(slug, caller):
        raise ValueError("under the floor")
    monkeypatch.setattr(refresh, "save_to_catalog", refuse)
    assert await refresh.refresh_one(row(), research) == "researched, not saved (ValueError: under the floor)"


class Pool(ScriptPool):
    async def open(self):
        pass

    async def close(self):
        pass


def offline(monkeypatch, rows):
    """run() with no database, model or tracing: LATEST answers `rows`, and refresh_one is recorded."""
    pool = Pool(ScriptConn([("DISTINCT ON (slug)", rows)]))
    done = []

    async def one(row, research):
        done.append(row["slug"])
        if row["slug"] == "broken-trust":
            raise RuntimeError("model down")
        return "saved"
    monkeypatch.setattr(refresh, "make_pool", lambda url: pool)
    monkeypatch.setattr(refresh, "configure_logging", lambda: None)
    monkeypatch.setattr(refresh, "configure_langfuse", lambda settings: None)
    monkeypatch.setattr(refresh, "flush_traces", lambda: None)
    monkeypatch.setattr(refresh, "Scout", lambda settings, spec, ask: SimpleNamespace(research=None))
    monkeypatch.setattr(refresh, "refresh_one", one)
    return done


async def test_a_dry_run_lists_and_researches_nothing(monkeypatch, capsys):
    done = offline(monkeypatch, [row(), row("other-trust", [OTHER])])
    assert await refresh.run(False, None, None, 2) == {"due": 1}
    assert done == [] and "example-trust [org:7]: 1 gaps" in capsys.readouterr().out


async def test_apply_runs_each_due_ngo_and_one_failure_never_stops_the_rest(monkeypatch, capsys):
    done = offline(monkeypatch, [row("broken-trust"), row(), row("third-trust")])
    tally = await refresh.run(True, 2, None, 2)
    assert sorted(done) == ["broken-trust", "example-trust"]  # LIMIT 2
    assert tally == {"due": 2, "saved": 1, "not saved": 1}
    assert "broken-trust: failed (RuntimeError: model down)" in capsys.readouterr().out


def test_main_passes_its_flags(monkeypatch):
    seen = []

    async def fake(apply, limit, slugs, jobs):
        seen.append((apply, limit, slugs, jobs))
        return {}
    monkeypatch.setattr(refresh, "run", fake)
    monkeypatch.setattr(sys, "argv", ["refresh", "--apply", "--limit", "3", "--slugs", "a, b", "--jobs", "4"])
    assert refresh.main() == 0 and seen == [(True, 3, ["a", "b"], 4)]
