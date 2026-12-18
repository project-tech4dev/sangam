"""Saving a Funder Match run: the rows a run writes, who the route lets run one, and the chat gate."""

from __future__ import annotations

import json
from uuid import UUID, uuid4

import httpx
from psycopg.errors import ForeignKeyViolation

from app.api.routes import funder_matches
from app.ask.tools import matching_tools
from app.core.security import ANONYMOUS, CurrentUser, chat_user_id, get_principal
from app.db.pool import agent_caller
from app.matching import service
from app.matching.match import match
from app.matching.rules import FunderProfile, Location, OrgProfile, Places, Program, Themes
from app.repositories import funder_matches as repo
from app.repositories import matching
from tests.conftest import make_app

PLACES = Places([Location(1, "country", "India", None), Location(2, "state", "Assam", 1),
                 Location(3, "district", "Udalguri", 2), Location(4, "state", "Bihar", 1)])
LIVELIHOODS = Themes(frozenset({"theme-shg-empowerment"}), frozenset(), frozenset({"domain-livelihoods"}))
HEALTH = Themes(frozenset({"theme-mch-nutrition"}), frozenset(), frozenset({"domain-health"}))
ORG = OrgProfile(id=9, name="KABIL", location_ids={3}, themes=LIVELIHOODS,
                 programs=[Program(12, "Women's collectives", LIVELIHOODS)])
SHARED = FunderProfile(id=7, name="HDFC Bank Parivartan", funder_type="csr_company", india_csr=True,
                       location_ids={3},
                       themes=LIVELIHOODS)
NOTHING = FunderProfile(id=8, name="Infosys Foundation", funder_type="csr_company", india_csr=True,
                        location_ids={4},
                        themes=HEALTH)
MEMBER = CurrentUser(id=uuid4(), is_staff=False, auth_user_id=uuid4())


class TestRows:
    def test_a_scored_row_carries_the_score_card_and_all_six_criteria(self):
        [row] = service.rows([match(ORG, SHARED, PLACES)], [SHARED])
        assert row["score"] == row["detail"]["score"]["of_100"]
        assert [c["code"] for c in row["detail"]["criteria"]][:2] == ["theme", "geography"]
        assert len(row["detail"]["criteria"]) == 6
        assert {r["kind"] for r in row["card"]["reasons"]} <= {"fit", "gap"}
        assert row["card"]["judged"] == row["detail"]["score"]["judged_max"]
        assert row["card"]["checks"][0] == {"key": "12a", "state": "not_recorded"}
        assert row["detail"]["checks"][0]["label"] == "12A"

    def test_an_unscored_row_has_one_card_line_and_no_criteria(self):
        [row] = service.rows([match(ORG, NOTHING, PLACES)], [NOTHING])
        assert row["score"] is None
        assert row["card"]["reasons"] == [{"kind": "gap", "criterion": "overlap",
                                           "text": "No shared place or theme earns points"}]
        assert row["card"]["judged"] is None
        assert row["detail"]["criteria"] == [] and row["detail"]["improve"] == []

    def test_a_row_notes_whether_the_funder_has_any_place_or_theme(self):
        bare = FunderProfile(id=11, name="Bare Trust", funder_type=None, india_csr=False)
        rows = [service.rows([match(ORG, f, PLACES)], [f])[0] for f in (NOTHING, bare)]
        assert [r["detail"]["recorded"] for r in rows] == [True, False]

    def test_the_place_unknown_flag_is_saved_on_the_card(self):
        flagged = match(ORG, SHARED, PLACES)
        flagged.look = "place_unknown"
        assert service.rows([flagged], [SHARED])[0]["card"]["look"] == "place_unknown"
        assert service.rows([match(ORG, SHARED, PLACES)], [SHARED])[0]["card"]["look"] is None

    def test_the_rows_are_json(self):
        json.dumps(service.rows([match(ORG, SHARED, PLACES), match(ORG, NOTHING, PLACES)], [SHARED, NOTHING]))


async def _post(monkeypatch, found, principal=None):
    async def find_org(pool, slug):
        return found

    async def run_and_save(reader, writer, org_id, run_by):
        return {"run_id": UUID(int=1), "run_at": "2026-10-10T02:30:00Z", "org_id": org_id,
                "rubric_version": "match-v1", "funders_checked": 43,
                "tiers": {"strong": 1, "medium": 2, "weak": 30, "not_scored": 10}}

    monkeypatch.setattr(repo, "find_org", find_org)
    monkeypatch.setattr(service, "run_and_save", run_and_save)
    app = make_app(funder_matches.router)
    if principal is not None:
        app.dependency_overrides[get_principal] = lambda: principal
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post("/api/funder-matches/runs?org=kabil")


class TestRunRoute:
    async def test_a_steward_admin_or_staff_run_is_saved(self, monkeypatch):
        r = await _post(monkeypatch, {"id": 9, "slug": "kabil", "name": "KABIL", "may_run": True})
        assert r.status_code == 201
        assert r.json()["funders_checked"] == 43

    async def test_a_member_is_refused(self, monkeypatch):
        r = await _post(monkeypatch, {"id": 9, "slug": "kabil", "name": "KABIL", "may_run": False},
                        MEMBER)
        assert r.status_code == 403

    async def test_an_org_the_caller_cannot_see_is_not_found(self, monkeypatch):
        assert (await _post(monkeypatch, None)).status_code == 404

    async def test_signed_out_is_unauthorised(self, monkeypatch):
        assert (await _post(monkeypatch, None, ANONYMOUS)).status_code == 401


class TestCompareFitGate:
    @staticmethod
    async def _run(monkeypatch, *, may_run, caller):
        seen = {}

        async def allowed(pool, user_id, org_id):
            return may_run

        async def load(pool, org_id, funder_ids, *, timeout_ms, caller=None):
            seen["caller"] = caller
            return None, [], None

        monkeypatch.setattr(matching_tools, "get_pool", lambda: None)
        monkeypatch.setattr(matching, "may_run", allowed)
        monkeypatch.setattr(matching, "load", load)
        user, who = chat_user_id.set(MEMBER.id), agent_caller.set(caller)
        try:
            out = await matching_tools.compare_fit.ainvoke({"org_id": 9})
        finally:
            chat_user_id.reset(user)
            agent_caller.reset(who)
        return out, seen

    async def test_a_steward_reads_as_the_owner(self, monkeypatch):
        _, seen = await self._run(monkeypatch, may_run=True, caller=("authenticated", "{}"))
        assert seen == {"caller": None}

    async def test_a_member_without_a_role_runs_it_as_themselves(self, monkeypatch):
        member = ("authenticated", '{"sub": "m"}')
        _, seen = await self._run(monkeypatch, may_run=False, caller=member)
        assert seen == {"caller": member}

    async def test_signed_out_is_refused_before_anything_is_read(self, monkeypatch):
        for caller in (None, ("anon", "{}")):
            out, seen = await self._run(monkeypatch, may_run=False, caller=caller)
            assert out.startswith("compare_fit refused") and "signed-in" in out and seen == {}

    async def test_no_chat_user_is_never_a_steward(self):
        assert not await matching.may_run(None, None, 9)


KABIL = {"id": 9, "slug": "kabil", "name": "KABIL", "may_read": True, "may_run": False}
RUN = {"run_id": UUID(int=2), "run_at": "2026-10-10T02:30:00Z", "rubric_version": "match-v1",
       "funders_checked": 2, "earlier_runs": 1, "prev_run_id": UUID(int=1)}


def _row(id_, score, prev=None):
    return {"id": id_, "score": score, "prev_score": prev, "card": {"reasons": []}, "funder_id": id_,
            "funder_slug": f"f{id_}", "funder_name": f"F{id_}", "funder_type": None,
            "hidden": False, "hidden_by": None, "hidden_at": None}


async def _get(monkeypatch, found, run=None, rows=(), path="/api/funder-matches?org=kabil"):
    asked = []

    async def read_latest(pool, org):
        asked.append(org)
        return found, run, list(rows)

    monkeypatch.setattr(repo, "read_latest", read_latest)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=make_app(funder_matches.router)),
                                 base_url="http://test") as client:
        res = await client.get(path)
    res.asked = asked
    return res


class TestListRoute:
    async def test_an_org_never_run_has_no_run_and_no_matches(self, monkeypatch):
        body = (await _get(monkeypatch, KABIL)).json()
        assert body["run"] is None and body["matches"] == [] and body["may_run"] is False

    async def test_matches_order_by_tier_then_score_then_name_and_carry_the_previous_score(self, monkeypatch):
        body = (await _get(monkeypatch, KABIL, RUN, [_row(7, 80, 73), _row(8, None)])).json()
        assert [(m["score"], m["tier"], m["prev_score"]) for m in body["matches"]] == [
            (80, "strong", 73), (None, "not_scored", None)]
        assert body["counts"] == {"strong": 1, "medium": 0, "weak": 0, "not_scored": 1, "hidden": 0}
        assert body["run"]["earlier_runs"] == 1

    async def test_the_judged_floor_demotes_a_strong_score_and_the_list_orders_by_tier_then_score(self, monkeypatch):
        rows = [_row(1, 86), _row(2, 78), _row(3, 70)]
        for r, judged in zip(rows, (50, 70, 80)):
            r["card"] = {"reasons": [], "judged": judged, "checks": [{"key": "12a", "state": "held"}]}
        body = (await _get(monkeypatch, KABIL, RUN, rows)).json()
        assert [(m["score"], m["tier"], m["held_back"]) for m in body["matches"]] == [
            (78, "strong", False), (86, "medium", True), (70, "medium", False)]
        assert body["counts"] == {"strong": 1, "medium": 2, "weak": 0, "not_scored": 0, "hidden": 0}
        assert body["matches"][0]["card"]["checks"] == [{"key": "12a", "state": "held"}]

    async def test_the_counts_cover_the_whole_run_when_it_stored_its_totals(self, monkeypatch):
        row = _row(7, 80)
        row["card"]["run"] = {"checked": 900, "strong": 1, "medium": 0, "weak": 850, "not_scored": 49}
        body = (await _get(monkeypatch, KABIL, RUN, [row])).json()
        assert body["counts"] == {"strong": 1, "medium": 0, "weak": 850, "not_scored": 49, "hidden": 0}

    async def test_a_hidden_weak_or_unscored_funder_counts_only_as_hidden(self, monkeypatch):
        totals = {"checked": 900, "strong": 1, "medium": 0, "weak": 850, "not_scored": 49}
        rows = [_row(7, 80), {**_row(8, 40), "hidden": True}, {**_row(9, None), "hidden": True}]
        for r in rows:
            r["card"]["run"] = totals
        body = (await _get(monkeypatch, KABIL, RUN, rows)).json()
        assert body["counts"] == {"strong": 1, "medium": 0, "weak": 849, "not_scored": 48, "hidden": 2}

    async def test_a_v2_row_has_no_floor_and_no_checks(self, monkeypatch):
        [m] = (await _get(monkeypatch, KABIL, RUN, [_row(1, 86)])).json()["matches"]
        assert (m["card"]["judged"], m["card"]["checks"], m["tier"], m["held_back"]) == (None, [], "strong", False)

    async def test_a_card_saved_before_v5_reads_back_with_no_look(self, monkeypatch):
        flagged = {**_row(2, 40), "card": {"reasons": [], "look": "place_unknown"}}
        old, new = (await _get(monkeypatch, KABIL, RUN, [_row(1, 86), flagged])).json()["matches"]
        assert old["card"]["look"] is None and new["card"]["look"] == "place_unknown"

    async def test_an_org_the_caller_cannot_read_is_not_found(self, monkeypatch):
        assert (await _get(monkeypatch, None)).status_code == 404
        assert (await _get(monkeypatch, {**KABIL, "may_read": False})).status_code == 404

    async def test_without_an_org_the_repository_picks_the_callers_own(self, monkeypatch):
        res = await _get(monkeypatch, KABIL, RUN, [_row(7, 80)], path="/api/funder-matches")
        assert res.status_code == 200 and res.asked == [None] and res.json()["org"]["slug"] == "kabil"
        none = await _get(monkeypatch, None, path="/api/funder-matches")
        assert none.status_code == 404 and none.json()["detail"] == "You are not a member of an organisation"


STEWARD = {**KABIL, "may_run": True}


async def _hide(monkeypatch, method, found):
    calls = []

    async def find_org(pool, slug):
        return found

    async def hide(pool, org_id, funder_id):
        calls.append(("hide", org_id, funder_id))

    async def restore(pool, org_id, funder_id):
        calls.append(("restore", org_id, funder_id))

    monkeypatch.setattr(repo, "find_org", find_org)
    monkeypatch.setattr(repo, "hide", hide)
    monkeypatch.setattr(repo, "restore", restore)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=make_app(funder_matches.router)),
                                 base_url="http://test") as client:
        res = await client.request(method, "/api/funder-matches/hidden/5?org=kabil")
    res.calls = calls
    return res


class TestHideRoutes:
    async def test_a_steward_hides_and_restores(self, monkeypatch):
        put = await _hide(monkeypatch, "PUT", STEWARD)
        assert put.status_code == 204 and put.calls == [("hide", 9, 5)]
        delete = await _hide(monkeypatch, "DELETE", STEWARD)
        assert delete.status_code == 204 and delete.calls == [("restore", 9, 5)]

    async def test_a_member_is_refused_and_nothing_is_written(self, monkeypatch):
        for method in ("PUT", "DELETE"):
            res = await _hide(monkeypatch, method, KABIL)
            assert res.status_code == 403 and res.calls == []

    async def test_an_unknown_funder_is_not_found(self, monkeypatch):
        async def hide(pool, org_id, funder_id):
            raise ForeignKeyViolation()

        async def find_org(pool, slug):
            return STEWARD

        monkeypatch.setattr(repo, "find_org", find_org)
        monkeypatch.setattr(repo, "hide", hide)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=make_app(funder_matches.router)),
                                     base_url="http://test") as client:
            assert (await client.put("/api/funder-matches/hidden/5?org=kabil")).status_code == 404

    async def test_an_org_the_caller_cannot_see_is_not_found(self, monkeypatch):
        assert (await _hide(monkeypatch, "PUT", None)).status_code == 404

    async def test_the_list_marks_a_hidden_match_and_counts_it_apart_from_the_tiers(self, monkeypatch):
        hidden = {**_row(1, 90), "hidden": True, "hidden_by": "Asha", "hidden_at": "2026-11-30T05:00:00Z"}
        body = (await _get(monkeypatch, KABIL, RUN, [hidden, _row(2, 80)])).json()
        assert [(m["funder"]["id"], m["hidden"], m["hidden_by"]) for m in body["matches"]] == [
            (1, True, "Asha"), (2, False, None)]
        assert body["counts"] == {"strong": 1, "medium": 0, "weak": 0, "not_scored": 0, "hidden": 1}
        assert body["matches"][0]["hidden_at"] == "2026-11-30T05:00:00Z"


class _Rows:
    def __init__(self, rows):
        self.rows = rows

    async def fetchall(self):
        return self.rows


class _Conn:
    def __init__(self, rows):
        self.rows = rows

    async def execute(self, *_):
        return _Rows(self.rows)


class TestLatestRun:
    async def test_the_score_change_skips_a_run_under_another_rubric(self):
        runs = [{"run_id": UUID(int=3), "run_at": 3, "rubric_version": "match-v3", "funders_checked": 2},
                {"run_id": UUID(int=2), "run_at": 2, "rubric_version": "match-v2", "funders_checked": 2},
                {"run_id": UUID(int=1), "run_at": 1, "rubric_version": "match-v3", "funders_checked": 2}]
        assert (await repo._latest_run(_Conn(runs), 9))["prev_run_id"] == UUID(int=1)
        assert (await repo._latest_run(_Conn(runs[:2]), 9))["prev_run_id"] is None
