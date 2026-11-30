"""Scout's automatic save: a new organisation is saved; one Sangam holds, a close name or a thin profile is held."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from app.ingest import middleware
from app.ingest.catalog import autosave as auto
from app.ingest.catalog import save as catalog_save
from app.ingest.catalog.matcher import Match
from app.ingest.catalog.writer import UNWRITTEN
from tests.cov_ingest_fakes import ScriptPool, patch_catalog
from tests.test_import_roles import MEMBER, STAFF

FUNDER = {"id": 31, "slug": "ambuja", "entity_kind": "funder", "entity_name": "Ambuja Foundation"}
NGO = {"id": 32, "slug": "arpan", "entity_kind": "org", "entity_name": "Arpan"}


def thirteen(filled: int) -> dict[str, int]:
    return {f"c{i}": int(i < filled) for i in range(13)}


class TestFloor:
    def test_share_counts_topics_with_anything(self):
        assert catalog_save.profile_share(thirteen(4)) == pytest.approx(4 / 13)
        assert catalog_save.profile_share({}) == 0.0

    @pytest.mark.parametrize(("filled", "thin"), [(3, True), (4, False)])
    async def test_under_thirty_percent_is_refused(self, monkeypatch, filled, thin):
        async def rows_now(conn, kind, entity_id):
            return thirteen(filled)
        monkeypatch.setattr(catalog_save, "_rows_now", rows_now)
        why = await catalog_save._under_floor(None, {"entity": {"kind": "funder", "id": 9}}, 0.30)
        assert (why == "23% complete (3 of 13 topics), under the 30% an automatic save needs.") if thin else why is None

    async def test_nothing_written_is_not_the_floors_call(self):
        assert await catalog_save._under_floor(None, {"entity": None}, 0.30) is None

    async def test_a_thin_save_raises_before_it_is_recorded(self, monkeypatch):
        pool = ScriptPool()
        patch_catalog(monkeypatch, "get_pool", lambda: pool)
        recorded, published = [], []

        async def research_rows(p, slug, caller, *, vault=False):
            return [FUNDER]

        async def start(conn, rid, slug, user):
            return 88

        async def promote(conn, row, *, gate):
            return {"slug": row["slug"], "entity": {"kind": "funder", "id": 9, "name": "Ambuja"}}

        async def rows_now(conn, kind, entity_id):
            return thirteen(2)

        async def record_save(conn, row, report):
            recorded.append(report)

        async def publish_states(p, slug, states):
            published.append(slug)
        monkeypatch.setattr(catalog_save, "research_rows", research_rows)
        monkeypatch.setattr(catalog_save.undo, "start", start)
        patch_catalog(monkeypatch, "promote", promote)
        monkeypatch.setattr(catalog_save, "_rows_now", rows_now)
        monkeypatch.setattr(catalog_save, "_record_save", record_save)
        monkeypatch.setattr(catalog_save, "_publish_states", publish_states)
        with pytest.raises(catalog_save.SaveRefused, match="15% complete"):
            await catalog_save.save_to_catalog("ambuja", STAFF, floor=0.30)
        assert recorded == [] and published == []


@pytest.fixture
def run(monkeypatch):
    """autosave with research, the dry run, the save and the record all faked."""
    state = SimpleNamespace(row=dict(FUNDER), plan={}, match=None, asked=[], saved=None, refused=None,
                            recorded=[], on=True)
    pool = ScriptPool()

    async def research_rows(p, slug, caller, *, vault=False):
        return [state.row] if state.row else []

    async def promote(conn, row, *, gate):
        return state.plan

    async def org_match(conn, row, asking):
        asking.items.extend({**i, "outcome": "asked"} for i in state.asked)
        return state.match

    async def save_to_catalog(slug, caller, decisions, *, floor):
        if state.refused:
            raise catalog_save.SaveRefused(state.refused)
        return [state.saved]

    async def record(row_id, outcome):
        state.recorded.append((row_id, outcome))
    monkeypatch.setattr(auto, "get_settings", lambda: SimpleNamespace(scout_auto_save=state.on, auto_save_floor=0.30))
    monkeypatch.setattr(auto, "get_pool", lambda: pool)
    monkeypatch.setattr(auto, "research_rows", research_rows)
    monkeypatch.setattr(auto, "promote", promote)
    monkeypatch.setattr(auto, "org_match", org_match)
    monkeypatch.setattr(auto, "save_to_catalog", save_to_catalog)
    monkeypatch.setattr(auto, "_record", record)
    return state


class TestAutosave:
    async def test_a_new_funder_is_saved(self, run):
        run.plan = {"entity": {"kind": "funder", "id": UNWRITTEN, "name": "Ambuja Foundation"}, "reasons": []}
        run.saved = {"entity": {"kind": "funder", "id": 40, "name": "Ambuja Foundation"}}
        out = await auto.autosave("ambuja", STAFF)
        assert out == auto.Outcome("saved", "saved as Ambuja Foundation.")
        assert run.recorded == [(31, out)]

    async def test_a_funder_sangam_holds_waits(self, run):
        run.plan = {"entity": {"kind": "funder", "id": 12, "name": "HDFC Bank"}, "reasons": []}
        out = await auto.autosave("hdfc", STAFF)
        assert out == auto.Outcome("held", "already in Sangam as HDFC Bank [funder:12].")

    async def test_a_close_funder_name_waits_with_the_reason(self, run):
        run.plan = {"entity": None, "reasons": ["'Oil India' resembles Indian Oil without matching."]}
        out = await auto.autosave("oil-india", STAFF)
        assert out.outcome == "held" and "resembles Indian Oil" in out.reason

    async def test_a_thin_profile_waits(self, run):
        run.plan = {"entity": {"kind": "funder", "id": UNWRITTEN, "name": "Ambuja"}, "reasons": []}
        run.refused = "15% complete (2 of 13 topics), under the 30% an automatic save needs."
        out = await auto.autosave("ambuja", STAFF)
        assert out == auto.Outcome("held", run.refused)

    async def test_a_save_that_wrote_no_entity_waits(self, run):
        run.plan = {"entity": {"kind": "funder", "id": UNWRITTEN, "name": "Ambuja"}, "reasons": []}
        run.saved = {"entity": None, "reasons": ["changed underneath"]}
        assert await auto.autosave("ambuja", STAFF) == auto.Outcome("held", "changed underneath")

    async def test_a_new_ngo_is_saved_and_a_close_one_waits(self, run):
        run.row = dict(NGO)
        run.match = Match("none")
        run.saved = {"entity": {"kind": "org", "id": 5, "name": "Arpan"}}
        assert (await auto.autosave("arpan", STAFF)).outcome == "saved"
        run.match, run.asked = None, [{"stored_name": "Arpan Trust"}]
        assert await auto.autosave("arpan", STAFF) == auto.Outcome("held", "might be Arpan Trust; a person decides.")

    async def test_an_ngo_sangam_holds_waits(self, run):
        run.row = dict(NGO)
        run.match = Match("exact", 7)
        assert await auto.autosave("arpan", MEMBER) == auto.Outcome("held", "already in Sangam [org:7].")

    async def test_an_unknown_kind_waits(self, run):
        run.row = {**FUNDER, "entity_kind": "unknown"}
        assert (await auto.autosave("x", STAFF)).outcome == "held"

    async def test_off_no_user_no_research_or_already_saved_does_nothing(self, run):
        run.on = False
        assert await auto.autosave("ambuja", STAFF) is None
        run.on = True
        assert await auto.autosave("ambuja", SimpleNamespace(user_id=None)) is None
        now = datetime.now(UTC)
        run.row = {**FUNDER, "saved_at": now, "researched_at": now - timedelta(minutes=1)}
        assert await auto.autosave("ambuja", STAFF) is None
        run.row = None
        assert await auto.autosave("ambuja", STAFF) is None
        assert run.recorded == []

    def test_the_supervisor_line(self):
        assert auto.Outcome("saved", "x").line() == "Saved to Sangam automatically."
        assert auto.Outcome("held", "why").line() == "Held for Review: why"


def researcher_result(summary: dict) -> Command:
    return Command(update={"messages": [ToolMessage(json.dumps(summary), tool_call_id="t1")]})


def task_request(kind: str = "entity-researcher") -> SimpleNamespace:
    return SimpleNamespace(tool_call={"name": "task", "args": {"subagent_type": kind}})


class TestAutoSaveMiddleware:
    @pytest.fixture
    def saves(self, monkeypatch):
        seen = []

        async def autosave(slug, caller):
            seen.append(slug)
            return auto.Outcome("held", "already in Sangam.")
        monkeypatch.setattr(middleware, "autosave", autosave)
        return seen

    async def test_a_saved_researcher_summary_carries_the_outcome(self, saves):
        async def handler(request):
            return researcher_result({"slug": "hdfc", "saved": True, "fact_count": 3})
        out = await middleware.AutoSave().awrap_tool_call(task_request(), handler)
        summary = json.loads(out.update["messages"][-1].content)
        assert saves == ["hdfc"]
        assert summary["auto_save"] == {"outcome": "held", "reason": "already in Sangam.",
                                        "note": "Held for Review: already in Sangam."}
        assert summary["fact_count"] == 3

    @pytest.mark.parametrize("summary", [{"slug": "hdfc", "saved": False}, {"saved": True}, "not json"])
    async def test_an_unsaved_or_unreadable_summary_is_left_alone(self, saves, summary):
        result = Command(update={"messages": [ToolMessage(
            summary if isinstance(summary, str) else json.dumps(summary), tool_call_id="t1")]})

        async def handler(request):
            return result
        assert await middleware.AutoSave().awrap_tool_call(task_request(), handler) is result
        assert saves == []

    async def test_other_tools_and_subagents_are_left_alone(self, saves):
        result = researcher_result({"slug": "hdfc", "saved": True})

        async def handler(request):
            return result
        assert await middleware.AutoSave().awrap_tool_call(task_request("catalog-writer"), handler) is result
        other = SimpleNamespace(tool_call={"name": "read_page", "args": {}})
        assert await middleware.AutoSave().awrap_tool_call(other, handler) is result
        assert saves == []

    async def test_a_failed_save_never_breaks_the_run(self, monkeypatch):
        async def autosave(slug, caller):
            raise RuntimeError("pool closed")
        monkeypatch.setattr(middleware, "autosave", autosave)
        result = researcher_result({"slug": "hdfc", "saved": True})

        async def handler(request):
            return result
        assert await middleware.AutoSave().awrap_tool_call(task_request(), handler) is result

    async def test_nothing_to_do_keeps_the_summary(self, monkeypatch):
        async def autosave(slug, caller):
            return None
        monkeypatch.setattr(middleware, "autosave", autosave)
        result = researcher_result({"slug": "hdfc", "saved": True})

        async def handler(request):
            return result
        assert await middleware.AutoSave().awrap_tool_call(task_request(), handler) is result


class TestWiring:
    def test_auto_save_runs_outside_chosen_sources(self, build_import):
        # Outside it, AutoSave reads `saved` as corrected from the real save, not as the model claimed it.
        kinds = [type(m) for m in build_import()["middleware"]]
        assert kinds.index(middleware.AutoSave) < kinds.index(middleware.ChosenSources)

    def test_off_leaves_it_out(self, build_import):
        assert middleware.AutoSave not in [type(m) for m in build_import(scout_auto_save=False)["middleware"]]
