"""check_changes: the supervisor runs the free change check before any researcher, and follows its NEXT line."""

from __future__ import annotations

from datetime import date
from uuid import UUID

import pytest

from app.ingest.refresh import decision, service
from app.ingest.research.contract import MCA_LOADED, UNRECORDED
from app.ingest.research.saved import Saved
from app.ingest.tools import catalog_tools
from tests.cov_ingest_fakes import ScriptPool, running_as
from tests.test_import_roles import MEMBER, STAFF

RUN = UUID(int=42)
CSR = "https://hcltech.com/csr"


def saved(gaps=(), unanswered=()):
    return Saved("hcl-technologies-limited", "HCL Technologies Limited", "funder", date(2026, 11, 26), 104, list(gaps), list(unanswered))


def run_row(verdict, checks=(), error=None):
    return {"decision": verdict, "error": error, "checks": [{"url": u, "status": s} for u, s in checks]}


@pytest.fixture
def check(monkeypatch):
    state = {"saved": saved(), "run": run_row(decision.NOTHING, [(CSR, "unchanged")]), "raise": None, "runs": []}

    async def latest(conn, names, kind, wanted):
        return state["saved"]

    async def run(pool, slug, depth, refresh, user_id, user_email=None):
        state["runs"].append((slug, depth, refresh, user_id))
        if state["raise"]:
            raise state["raise"]
        return RUN

    async def get_run(conn, run_id):
        return state["run"]

    monkeypatch.setattr(catalog_tools, "get_pool", lambda: ScriptPool())
    monkeypatch.setattr(catalog_tools.saved_research, "latest", latest)
    monkeypatch.setattr(catalog_tools.service, "run", run)
    monkeypatch.setattr(catalog_tools.source_checks, "get_run", get_run)
    return state


async def ask(scope=STAFF):
    with running_as(scope):
        return await catalog_tools.check_changes.ainvoke({"name": "HCL Technologies"})


async def test_it_is_for_staff(check):
    assert (await ask(MEMBER)).startswith("REFUSED: check_changes is for the Sangam team only")
    assert check["runs"] == []


async def test_nothing_researched_is_a_full_research(check):
    check["saved"] = None
    assert "NEXT: research it in full" in await ask() and check["runs"] == []


async def test_nothing_changed_and_nothing_open_launches_no_researcher(check):
    out = await ask()
    assert out.startswith("Change check of the saved research for HCL Technologies Limited (hcl-technologies-limited, "
                          "saved 26 Nov 2026, 104 findings): nothing to do. Sources: 1 unchanged.")
    assert "Launch no researcher; report that the research is current." in out
    assert check["runs"] == [("hcl-technologies-limited", service.FREE, False, STAFF.user_id)]


async def test_what_a_new_run_can_fill_is_a_top_up(check):
    check["saved"] = saved(gaps=[{"concept": "csr_spend", "reason": "not_reached"}, {"concept": "rfp"}],
                           unanswered=["csr_year FY2025-26: no finding and no gap"])
    out = await ask()
    assert "Open: 2 gaps, of which 1 were not reached; 1 fields unanswered." in out
    assert "NEXT: nothing changed; launch ONE entity-researcher, its task naming 'HCL Technologies Limited'" in out
    assert "a top-up with top_up='hcl-technologies-limited' of the 2 items" in out


async def test_gaps_already_tried_launch_no_researcher(check):
    check["saved"] = saved(gaps=[{"concept": "rfp", "reason": "not_stated"}, {"concept": "csr_spend",
                                                                               "reason": "blocked"}])
    assert "Launch no researcher" in await ask()


async def test_fields_the_person_asked_for_top_up_even_when_already_tried(check):
    check["saved"] = saved(gaps=[{"concept": "identity", "field": "registration_number", "reason": "not_stated"}])
    with running_as(STAFF):
        out = await catalog_tools.check_changes.ainvoke(
            {"name": "HCL Technologies", "asked": ["registration number", "FY2023-24 income"]})
    assert "Launch no researcher" not in out
    assert "a top-up with top_up='hcl-technologies-limited' of what the person asked for " \
           "(registration number; FY2023-24 income)" in out
    assert "even where a saved gap says not stated or blocked" in out
    assert "the 0 items" not in out and "and what research_goals lists as open" in out


async def ask_for(fields):
    with running_as(STAFF):
        return await catalog_tools.check_changes.ainvoke({"name": "HCL Technologies", "asked": fields})


async def test_a_full_disk_gap_alone_still_names_what_to_top_up(check, monkeypatch):
    monkeypatch.setattr(catalog_tools.saved_research.Saved, "worth_a_run", property(lambda self: ["disk"]))
    assert "of what research_goals lists as open" in await ask()


async def test_blank_asked_fields_launch_no_researcher(check):
    assert "Launch no researcher" in await ask_for(["", "  "])


async def test_a_changed_page_with_asked_fields_tops_up_and_reports(check):
    check["run"] = run_row(decision.REFRESH, [(CSR, "changed")])
    out = await ask_for(["FY2023-24 income"])
    assert "of what the person asked for (FY2023-24 income)" in out and "In your report, name what changed" in out


@pytest.mark.parametrize("fault", ["no_baseline", "failed"])
async def test_asked_fields_survive_a_check_that_could_not_compare(check, fault):
    if fault == "no_baseline":
        check["raise"] = service.NoBaseline("hcl")
    else:
        check["run"] = run_row(decision.NOTHING, error="timeout")
    out = await ask_for(["registration number"])
    assert "of what the person asked for (registration number)" in out
    assert "and what research_goals lists as open" in out


async def test_fields_the_save_filled_launch_no_researcher_alone(check):
    unrecorded = {"concept": "identity", "field": "lenses", "reason": "not_reached", "detail": UNRECORDED}
    check["saved"] = saved(gaps=[unrecorded])
    assert "Launch no researcher" in await ask()
    check["saved"] = saved(gaps=[unrecorded, {"concept": "csr_spend", "reason": "not_reached", "detail": "stopped"}])
    assert "a top-up with top_up='hcl-technologies-limited' of the 2 items" in await ask()


async def test_years_loaded_from_mca_launch_no_researcher(check):
    mca = [{"concept": "csr_spend", "fiscal_year": y, "reason": "not_reached", "detail": MCA_LOADED}
           for y in ("FY2023-24", "FY2024-25")]
    check["saved"] = saved(gaps=mca)
    assert "Launch no researcher" in await ask()
    assert check["saved"].to_try == []
    check["saved"] = saved(gaps=[*mca, {"concept": "rfp", "reason": "not_reached", "detail": "stopped"}])
    assert "a top-up with top_up='hcl-technologies-limited' of the 1 items" in await ask()


async def test_a_changed_page_goes_to_the_check_screen(check):
    check["run"] = run_row(decision.REFRESH, [(CSR, "changed"), ("https://hcltech.com/about", "unchanged")])
    out = await ask()
    assert f"NEXT: launch no researcher. In your report, name what changed ({CSR} (changed))" in out
    assert "/import/check/hcl-technologies-limited updates the saved facts" in out


async def test_a_changed_page_with_open_fields_also_tops_up(check):
    check["run"] = run_row(decision.REFRESH, [(CSR, "changed")])
    check["saved"] = saved(unanswered=["rfp: no finding and no gap"])
    out = await ask()
    assert "top_up='hcl-technologies-limited' of the 1 items" in out and "In your report, name what changed" in out


async def test_a_page_that_only_differs_is_named_too(check):
    check["run"] = run_row(service.NEEDS_JUDGE, [(CSR, "differs")])
    assert f"({CSR} (differs))" in await ask()


async def test_a_redesign_is_a_full_research(check):
    check["run"] = run_row(decision.FULL_PULL, [(CSR, "changed")] * 4)
    assert "research it in full as usual" in await ask()


async def test_research_with_no_recorded_versions(check):
    check["raise"] = service.NoBaseline("hcl")
    check["saved"] = saved(gaps=[{"concept": "rfp"}])
    assert "nothing to compare. NEXT: launch ONE entity-researcher" in (out := await ask())
    assert "top_up='hcl-technologies-limited'" in out


async def test_a_check_already_running(check):
    check["raise"] = service.Busy("hcl")
    out = await ask()
    # No sleep tool exists, so "wait and call again" looped the supervisor through paid calls.
    assert "a check of it is already running" in out and "do not call check_changes again this turn" in out


async def test_a_failed_check_falls_back_to_the_gaps(check):
    check["run"] = run_row(None, error="ReadTimeout: stalled")
    out = await ask()
    assert "the check failed (ReadTimeout: stalled). NEXT: launch ONE entity-researcher" in out
    assert "top_up='hcl-technologies-limited'" in out


async def test_an_error_is_returned_not_raised(check, monkeypatch):
    async def broken(*a, **k):
        raise RuntimeError("database down")

    monkeypatch.setattr(catalog_tools.saved_research, "latest", broken)
    assert (await ask()) == "check_changes failed: RuntimeError: database down"


async def test_no_source_opened_is_never_current(check):
    check["run"] = run_row(decision.NOTHING, [(CSR, "unverified"), ("https://hcltech.com/about", "unverified")])
    out = await ask()
    assert "NEXT: none of its 2 sources could be opened" in out and "research it in full" in out
    assert "current." not in out.split("NEXT:")[1]


async def test_some_sources_unopened_is_not_called_current(check):
    check["run"] = run_row(decision.NOTHING, [(CSR, "unverified"), ("https://hcltech.com/about", "unchanged")])
    out = await ask()
    assert "NEXT: 1 sources could not be opened" in out and "not all of it is known current" in out
    check["saved"] = saved(unanswered=["rfp: no finding and no gap"])
    assert "top_up='hcl-technologies-limited'" in await ask()


async def test_a_gap_page_is_not_counted_as_a_source(check):
    check["run"] = run_row(decision.NOTHING, [(CSR, "unchanged"), ("https://news.example/x", "gap")])
    assert "Sources: 1 unchanged." in await ask()


async def test_a_match_by_name_says_so(check):
    # "HCL Technologies" is not the slug hcl-technologies-limited, so the supervisor is told to confirm it.
    assert "It matched by name, not slug" in await ask()
    with running_as(STAFF):
        out = await catalog_tools.check_changes.ainvoke({"name": "hcl-technologies-limited"})
    assert "matched by name" not in out


@pytest.mark.parametrize("verdict,unread", [(decision.FULL_PULL, 0), (decision.NOTHING, 3)])
async def test_a_full_research_names_what_the_person_asked_for(verdict, unread):
    out = catalog_tools._changes_next("hcl", verdict, [], saved(), unread=unread, asked=["registration number"])
    assert "research it in full as usual" in out and "the person asked for (registration number)" in out
    assert "asked for" not in catalog_tools._changes_next("hcl", verdict, [], saved(), unread=unread)


async def test_a_running_check_still_tops_up_what_the_person_asked_for(check):
    check["raise"] = service.Busy("hcl")
    out = await ask_for(["registration number"])
    assert "a check of it is already running" in out and "of what the person asked for (registration number)" in out
    check["raise"] = service.Busy("hcl")
    assert "asked for" not in await ask()
