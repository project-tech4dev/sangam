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
from app.ingest.catalog import identity
from app.ingest.catalog import save as catalog_save
from app.ingest.catalog.matcher import Match
from app.ingest.catalog.writer import UNWRITTEN
from app.ingest.research.source_guards import PRIVATE_SOURCE_DOMAIN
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
        monkeypatch.setattr(catalog_save, "_link_filings", _no_filings)
        with pytest.raises(catalog_save.SaveRefused, match="15% complete"):
            await catalog_save.save_to_catalog("ambuja", STAFF, floor=0.30)
        assert recorded == [] and published == []

    @pytest.mark.parametrize(("spend", "pool_save"), [(True, True), (False, True), (True, False)])
    async def test_filings_link_before_the_floor_and_lift_it_only_for_the_pool(self, monkeypatch, spend, pool_save):
        pool = ScriptPool()
        patch_catalog(monkeypatch, "get_pool", lambda: pool)
        seen = []

        async def research_rows(p, slug, caller, *, vault=False):
            return [{"id": 32, "slug": "northwind", "entity_kind": "funder", "entity_name": "Northwind Foundation"}]

        async def start(conn, rid, slug, user):
            return 88

        async def finish(conn, pid):
            return True

        async def promote(conn, row, *, gate):
            return {"slug": row["slug"], "entity": {"kind": "funder", "id": 9, "name": "Northwind"}}

        async def link_filings(conn, report, slug):
            seen.append("link")
            return spend

        async def rows_now(conn, kind, entity_id):
            seen.append("floor")
            return thirteen(2)

        async def record_save(conn, row, report):
            seen.append("record")

        async def publish_states(p, slug, states):
            pass
        monkeypatch.setattr(catalog_save, "research_rows", research_rows)
        monkeypatch.setattr(catalog_save.undo, "start", start)
        monkeypatch.setattr(catalog_save.undo, "finish", finish)
        patch_catalog(monkeypatch, "promote", promote)
        monkeypatch.setattr(catalog_save, "_link_filings", link_filings)
        monkeypatch.setattr(catalog_save, "_rows_now", rows_now)
        monkeypatch.setattr(catalog_save, "_record_save", record_save)
        monkeypatch.setattr(catalog_save, "_publish_states", publish_states)
        if spend and pool_save:
            await catalog_save.save_to_catalog("northwind", STAFF, floor=0.30, filed_lifts_floor=True)
            assert seen == ["link", "record"]
        else:  # a chat's funder matches a filer by name only, so its spend lines never excuse a thin profile
            with pytest.raises(catalog_save.SaveRefused, match="15% complete"):
                await catalog_save.save_to_catalog("northwind", STAFF, floor=0.30, filed_lifts_floor=pool_save)
            assert seen == ["link", "floor"]


async def _no_filings(conn, report, slug):
    return False


@pytest.fixture
def run(monkeypatch):
    """autosave with research, the dry run, the save and the record all faked."""
    state = SimpleNamespace(row=dict(FUNDER), plan={}, match=None, asked=[], saved=None, refused=None,
                            recorded=[], on=True, verdict=None, decisions=None, compared=[], parent=None,
                            parent_match=Match("exact", 2))
    pool = ScriptPool()
    pool.conn.on("FROM funders f", [{"name": "Indian Oil", "cin": "L23201MH1959GOI011388"}])
    pool.conn.on("FROM orgs o", [{"name": "Arpan Trust", "identifiers": {"darpan": "MH/2019/1"}}])

    async def research_rows(p, slug, caller, *, vault=False):
        return [state.row] if state.row else []

    async def promote(conn, row, *, gate):
        gate.items.extend({**i, "outcome": "asked"} for i in state.asked)
        return state.plan

    async def org_match(conn, row, asking):
        asking.items.extend({**i, "outcome": "asked"} for i in state.asked)
        return state.match

    async def save_to_catalog(slug, caller, decisions, *, floor, filed_lifts_floor):
        state.decisions, state.lifts = decisions, filed_lifts_floor
        if state.refused:
            raise catalog_save.SaveRefused(state.refused)
        return [state.saved]

    async def record(row_id, outcome):
        state.recorded.append((row_id, outcome))

    async def decide(research, stored):
        state.compared.append((research["name"], stored["name"]))
        return state.verdict

    def record_of(row, findings):
        return SimpleNamespace(model_dump=lambda: {"name": row["entity_name"], "cin": "L11101AS1959GOI001148"},
                               parent_name=state.parent)
    monkeypatch.setattr(auto.identity, "decide", decide)
    monkeypatch.setattr(auto, "funder_from", record_of)
    monkeypatch.setattr(auto, "org_from", record_of)
    monkeypatch.setattr(auto, "get_settings", lambda: SimpleNamespace(scout_auto_save=state.on, auto_save_floor=0.30))
    monkeypatch.setattr(auto, "get_pool", lambda: pool)
    monkeypatch.setattr(identity, "get_pool", lambda: pool)

    async def resolve_org(conn, name):
        return state.parent_match
    monkeypatch.setattr(auto, "resolve_org", resolve_org)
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
        assert run.lifts is False  # only the pool's caller lets filed spend lift the floor
        await auto.autosave("ambuja", STAFF, filed_lifts_floor=True)
        assert run.lifts is True

    async def test_a_funder_sangam_holds_waits(self, run):
        run.plan = {"entity": {"kind": "funder", "id": 12, "name": "HDFC Bank"}, "reasons": []}
        out = await auto.autosave("hdfc", STAFF)
        assert out == auto.Outcome("held", "already in Sangam as HDFC Bank [funder:12].")

    async def test_the_placeholder_a_pool_row_fills_is_saved_onto(self, run):
        run.plan = {"entity": {"kind": "funder", "id": 12, "name": "Acme Foundation"}, "reasons": []}
        run.saved = {"entity": {"kind": "funder", "id": 12, "name": "Acme Foundation"}}
        out = await auto.autosave("acme", STAFF, stub=12)
        assert out == auto.Outcome("saved", "saved as Acme Foundation.") and run.decisions == {}

    async def test_a_stub_never_excuses_another_funder(self, run):
        run.plan = {"entity": {"kind": "funder", "id": 13, "name": "Zenith Trust"}, "reasons": []}
        out = await auto.autosave("acme", STAFF, stub=12)
        assert out == auto.Outcome("held", "already in Sangam as Zenith Trust [funder:13].")

    async def test_a_funder_with_no_entity_and_no_question_waits_with_the_reasons(self, run):
        run.plan = {"entity": None, "reasons": ["no identity finding to build a funder from"]}
        out = await auto.autosave("ambuja", STAFF)
        assert out == auto.Outcome("held", "no identity finding to build a funder from")

    @pytest.fixture
    def close(self, run):
        run.row = {**FUNDER, "entity_name": "Oil India Ltd"}
        run.plan = {"entity": None, "reasons": ["resembles Indian Oil"]}
        run.asked = [{"id": "q1", "case": 4, "table": "funders", "row": "[funder:12]", "stored_name": "Indian Oil"}]
        run.saved = {"entity": {"kind": "funder", "id": 41, "name": "Oil India Ltd"}}
        return run

    async def test_a_close_name_the_model_calls_different_is_saved_as_new(self, close):
        close.verdict = identity.Verdict(decision="DIFFERENT", reason="CINs differ.")
        out = await auto.autosave("oil-india", STAFF)
        assert out == auto.Outcome("saved", "saved as Oil India Ltd.")
        assert close.decisions == {"q1": "new"}
        assert close.compared == [("Oil India Ltd", "Indian Oil")]

    async def test_a_close_name_the_model_calls_same_waits(self, close):
        close.verdict = identity.Verdict(decision="SAME", reason="same CIN.")
        out = await auto.autosave("oil-india", STAFF)
        assert out == auto.Outcome("held", "same as Indian Oil [funder:12], already in Sangam: same CIN.")
        assert close.decisions is None

    async def test_a_close_name_the_model_is_unsure_of_waits(self, close):
        close.verdict = identity.Verdict(decision="UNSURE", reason="no CIN on either.")
        out = await auto.autosave("oil-india", STAFF)
        assert out == auto.Outcome("held", "might be Indian Oil [funder:12]; a person decides. no CIN on either.")

    async def test_the_model_never_sees_a_private_finding(self, close, monkeypatch):
        """Its reason is stored on the shared research row, so a vault CIN must not reach it."""
        seen = []
        monkeypatch.setattr(auto, "funder_from", lambda row, findings: seen.append(findings))
        close.row = {**close.row, "findings": [
            {"concept": "identity", "source_url": "https://oilindia.com/about"},
            {"concept": "identity", "source_url": f"https://{PRIVATE_SOURCE_DOMAIN}/vault/7/cin.pdf"}]}
        await auto.autosave("oil-india", STAFF)
        assert seen == [[{"concept": "identity", "source_url": "https://oilindia.com/about"}]]

    async def test_a_close_name_saves_as_new_only_when_it_differs_from_every_candidate(self, close, monkeypatch):
        close.asked = [{**close.asked[0], "candidates": [12, 13]}]
        verdicts = iter([identity.Verdict(decision="DIFFERENT", reason="CINs differ."),
                         identity.Verdict(decision="SAME", reason="same CIN.")])

        async def decide(research, stored):
            return next(verdicts)
        monkeypatch.setattr(identity, "decide", decide)
        out = await auto.autosave("oil-india", STAFF)
        assert out == auto.Outcome("held", "same as Indian Oil [funder:13], already in Sangam: same CIN.")
        assert close.decisions is None

    async def test_a_funder_whose_parent_is_not_in_sangam_saves_without_the_link(self, run):
        run.plan = {"entity": {"kind": "funder", "id": UNWRITTEN, "name": "Axis Bank Foundation"}, "reasons": [],
                    "held": [("parent 'Axis Bank' of 'Axis Bank Foundation' is not in the catalog, so the link "
                              "is not stored. Research the parent and promote it first.")]}
        run.saved = {"entity": {"kind": "funder", "id": 40, "name": "Axis Bank Foundation"}, "held": run.plan["held"]}
        out = await auto.autosave("axis-bank-foundation", STAFF)
        assert out == auto.Outcome("saved", "saved as Axis Bank Foundation. Its parent is not in Sangam, so it is "
                                            "saved without the link.")
        assert run.decisions == {}

    async def test_a_funder_whose_parent_resembles_a_stored_name_waits(self, run):
        run.plan = {"entity": {"kind": "funder", "id": UNWRITTEN, "name": "Axis Bank Foundation"}, "reasons": [],
                    "held": [("parent 'Axis Bank' of 'Axis Bank Foundation' resembles Axis Bank Ltd without "
                              "matching. Not linked — a person decides which, if either, it is.")]}
        out = await auto.autosave("axis-bank-foundation", STAFF)
        assert out.outcome == "held" and out.reason.startswith("its parent might be in Sangam under another name")
        assert run.decisions is None

    async def test_an_ngo_whose_parent_is_not_in_sangam_saves_without_the_link(self, run):
        run.row, run.match, run.parent, run.parent_match = dict(NGO), Match("none"), "Arpan Network", Match("none")
        run.saved = {"entity": {"kind": "org", "id": 41, "name": "Arpan"},
                     "held": [("parent 'Arpan Network' of 'Arpan' is not an organisation Sangam holds, so the link "
                               "is not stored. Research the parent and promote it first.")]}
        assert await auto.autosave("arpan", STAFF) == auto.Outcome(
            "saved", "saved as Arpan. Its parent is not in Sangam, so it is saved without the link.")
        assert run.decisions == {}

    async def test_an_ngo_whose_parent_resembles_a_stored_name_waits(self, run):
        run.row, run.match, run.parent = dict(NGO), Match("none"), "Arpan Network"
        run.parent_match = Match("trigram", None, 0.6, [{"id": 7, "name": "Arpan Networks"}])
        out = await auto.autosave("arpan", STAFF)
        assert out.outcome == "held" and out.reason.startswith("its parent Arpan Network might be in Sangam")
        assert run.decisions is None

    async def test_a_close_name_with_no_record_to_compare_waits(self, close, monkeypatch):
        monkeypatch.setattr(auto, "funder_from", lambda row, findings: None)
        out = await auto.autosave("oil-india", STAFF)
        assert out == auto.Outcome("held", "might be Indian Oil [funder:12]; a person decides.")
        assert close.compared == []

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
        run.match = None
        run.asked = [{"id": "q2", "case": 4, "table": "orgs", "row": "[org:7]", "stored_name": "Arpan Trust"}]
        run.verdict = identity.Verdict(decision="DIFFERENT", reason="different Darpan ids.")
        assert (await auto.autosave("arpan", STAFF)).outcome == "saved"
        assert run.decisions == {"q2": "new"} and run.compared == [("Arpan", "Arpan Trust")]
        run.verdict = identity.Verdict(decision="UNSURE", reason="no ids.")
        assert await auto.autosave("arpan", STAFF) == auto.Outcome(
            "held", "might be Arpan Trust [org:7]; a person decides. no ids.")

    async def test_an_ngo_nobody_can_place_waits(self, run):
        run.row = dict(NGO)
        assert await auto.autosave("arpan", STAFF) == auto.Outcome("held", "Sangam could not place this NGO.")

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


class TestIdentity:
    @pytest.fixture
    def model(self, monkeypatch):
        seen = SimpleNamespace(messages=None, reply=None, scores=[], spec="anthropic:claude-sonnet-5-5")

        class Model:
            def with_structured_output(self, schema, method):
                return self

            async def ainvoke(self, messages):
                seen.messages = messages
                if isinstance(seen.reply, Exception):
                    raise seen.reply
                return seen.reply
        monkeypatch.setattr(identity, "get_settings", lambda: SimpleNamespace(identity_model=seen.spec))
        monkeypatch.setattr(identity, "resolve_model", lambda spec: Model())
        monkeypatch.setattr(identity, "score_answer", lambda name, value, comment=None: seen.scores.append(
            (name, value)))
        return seen

    async def test_the_verdict_and_a_score(self, model):
        model.reply = identity.Verdict(decision="DIFFERENT", reason="CINs differ.")
        out = await identity.decide({"name": "Oil India", "cin": "L1", "profile": "long text", "aliases": []},
                                    {"name": "Indian Oil", "cin": "L2"})
        assert out.decision == "DIFFERENT" and model.scores == [("identity_verdict", 0.0)]
        user = model.messages[1][1]
        assert '"cin": "L1"' in user and "profile" not in user and "aliases" not in user

    async def test_off_and_a_failed_call_are_unsure(self, model):
        model.spec = ""
        assert (await identity.decide({"name": "a"}, {"name": "b"})).decision == "UNSURE"
        model.spec, model.reply = "anthropic:claude-sonnet-5-5", RuntimeError("overloaded")
        out = await identity.decide({"name": "a"}, {"name": "b"})
        assert out == identity.Verdict(decision="UNSURE", reason="the identity check failed.")
        assert model.scores == []

    def test_the_setting_follows_the_research_tier_and_off_disables(self):
        from app.core.config import Settings
        assert Settings(identity_model="").identity_model == Settings().research_model
        assert Settings(identity_model="off").identity_model == ""
