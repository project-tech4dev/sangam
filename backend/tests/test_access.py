from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest
from fastapi import Depends, FastAPI
from fastapi.responses import StreamingResponse

from app.api.routes import contacts, ingest
from app.core import security
from app.core.security import (
    ANONYMOUS,
    DEV_USER,
    CurrentUser,
    ask_access,
    chat_access,
    chat_user_id,
    get_current_user,
    get_principal,
)
from app.db.pool import agent_caller
from tests.conftest import make_app

MEMBER = CurrentUser(id=UUID("11111111-2222-3333-4444-555555555555"), is_staff=False)
OTHER = UUID("99999999-8888-7777-6666-555555555555")


def client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def as_caller(app: FastAPI, principal: CurrentUser) -> FastAPI:
    app.dependency_overrides[get_principal] = lambda: principal
    app.dependency_overrides[get_current_user] = lambda: principal.id
    return app


async def test_saving_signed_out_is_401():
    app = as_caller(make_app(contacts.router), ANONYMOUS)
    async with client(app) as c:
        response = await c.post("/api/contacts", json={})
    assert response.status_code == 401
    assert response.json()["detail"] == "Sign in required"


def memberships(monkeypatch, *roles):
    rows = [{"org_id": i, "role": role, "org_name": f"Org {i}"} for i, role in enumerate(roles, 1)]

    async def fake(pool, user_id):
        return rows

    monkeypatch.setattr(security.me_repo, "list_memberships", fake)


@pytest.mark.parametrize(("principal", "status"), [(ANONYMOUS, 401), (MEMBER, 403)])
async def test_import_routes_need_staff(principal, status, monkeypatch):
    memberships(monkeypatch, "steward")
    app = as_caller(make_app(ingest.router), principal)
    async with client(app) as c:
        response = await c.get("/api/ingest/sources")
    assert response.status_code == status


@pytest.mark.parametrize("roles", [(), ("member",), ("admin",), ("member", "admin")],
                         ids=["no org", "member", "admin", "member and admin"])
async def test_scout_refuses_anyone_not_a_steward_or_staff(roles, monkeypatch):
    memberships(monkeypatch, *roles)
    app = as_caller(make_app(ingest.router), MEMBER)
    async with client(app) as c:
        response = await c.get("/api/ingest/research")
    assert response.status_code == 403
    assert response.json()["detail"] == "Scout is for stewards and Sangam staff"


@pytest.mark.parametrize(("roles", "status"), [(("member",), 403), (("member", "steward"), 422)])
async def test_the_scout_agent_route_lets_in_only_stewards_and_staff(roles, status, monkeypatch):
    from app.core.lifespan import AgentSlots, _add_agent_route

    memberships(monkeypatch, *roles)
    app = as_caller(make_app(), MEMBER)
    app.state.agent_slots = AgentSlots(0)
    _add_agent_route(app, "/ingest")
    async with client(app) as c:
        response = await c.post("/ingest", json={})
    assert response.status_code == status  # a steward gets past the gate, to the body's own 422


async def test_import_routes_open_to_staff():
    app = as_caller(make_app(ingest.router), DEV_USER)
    async with client(app) as c:
        response = await c.get("/api/ingest/sources")
    assert response.status_code == 200


@pytest.fixture
def owners(monkeypatch):
    """Thread ownership as a dict; claim_thread claims a thread no one owns yet."""
    table: dict[str, UUID] = {"theirs": OTHER}

    async def claim(pool, *, thread_id, user_id, **_):
        return table.setdefault(thread_id, user_id)

    async def memberships(pool, user_id):
        return [{"org_id": 7, "org_name": "Seven", "role": "member"}] if user_id == MEMBER.id else []

    monkeypatch.setattr(security.threads, "claim_thread", claim)
    monkeypatch.setattr(security.me_repo, "list_memberships", memberships)
    return table


def chat_app(principal: CurrentUser, access=chat_access) -> FastAPI:
    app = make_app()

    @app.post("/agent", dependencies=[Depends(access)])
    async def agent():
        async def stream():
            yield str(chat_user_id.get())

        return StreamingResponse(stream())

    return as_caller(app, principal)


async def run(app: FastAPI, thread_id: str, **extra) -> httpx.Response:
    async with client(app) as c:
        return await c.post("/agent", json={"threadId": thread_id, "runId": "r1", "messages": [], **extra})


def says(text, role="user"):
    return {"messages": [{"id": "m1", "role": role, "content": text}]}


async def test_an_old_long_message_does_not_block_a_short_new_one(owners):
    cap = security.get_settings().max_message_chars
    history = [
        {"id": "m1", "role": "user", "content": "x" * (cap + 1)},
        {"id": "m2", "role": "assistant", "content": "ok"},
        {"id": "m3", "role": "user", "content": "short"},
    ]
    assert (await run(chat_app(MEMBER), "history", messages=history)).status_code == 200


async def test_a_message_over_the_cap_is_413_before_the_thread_is_claimed(owners):
    cap = security.get_settings().max_message_chars
    response = await run(chat_app(MEMBER), "long", **says("x" * (cap + 1)))
    assert response.status_code == 413
    assert "long" not in owners


async def test_a_message_at_the_cap_is_accepted(owners):
    cap = security.get_settings().max_message_chars
    assert (await run(chat_app(MEMBER), "exact", **says("x" * cap))).status_code == 200


async def test_only_the_newest_user_message_counts_toward_the_cap(owners):
    cap = security.get_settings().max_message_chars
    assert (await run(chat_app(MEMBER), "agent-long", **says("x" * (cap + 1), role="assistant"))).status_code == 200


async def test_a_zero_cap_lifts_the_message_limit(owners, monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: SimpleNamespace(max_message_chars=0))
    assert (await run(chat_app(MEMBER), "unbounded", **says("x" * 50_000))).status_code == 200


async def test_a_new_thread_is_claimed_and_the_run_knows_who_asked(owners):
    response = await run(chat_app(MEMBER), "new")
    assert response.status_code == 200
    assert response.text == str(MEMBER.id)
    assert owners["new"] == MEMBER.id


async def test_the_run_knows_what_the_caller_may_reach(owners):
    app = make_app()

    @app.post("/agent", dependencies=[Depends(chat_access)])
    async def agent():
        async def stream():
            scope = security.chat_scope.get()
            yield f"{scope.is_staff} {dict(scope.org_roles)}"

        return StreamingResponse(stream())

    response = await run(as_caller(app, MEMBER), "new")
    assert response.text == "False {7: 'member'}"


@pytest.mark.parametrize(("access", "expected"), [(ask_access, "authenticated"), (chat_access, "None")])
async def test_ask_sangam_queries_as_the_caller_and_import_keeps_the_owner(owners, access, expected):
    app = make_app()

    @app.post("/agent", dependencies=[Depends(access)])
    async def agent():
        async def stream():
            caller = agent_caller.get()
            yield caller[0] if caller else "None"

        return StreamingResponse(stream())

    response = await run(as_caller(app, MEMBER), "new")
    assert response.text == expected


class TestCallerScope:
    member = security.CallerScope(UUID(int=2), False, {7: "member"})
    steward = security.CallerScope(UUID(int=3), False, {7: "steward", 8: "steward"})
    staff = security.CallerScope(UUID(int=1), True)

    def test_a_member_reads_its_own_org_and_researches_no_org(self):
        assert self.member.can_read_org(7) and not self.member.can_read_org(8)
        assert not self.member.can_research_org(7)
        assert self.member.can_save_funder()

    def test_a_steward_reads_and_researches_each_org_it_supports(self):
        assert self.steward.can_read_org(8) and self.steward.can_research_org(8)
        assert not self.steward.can_research_org(9)

    def test_staff_reach_everything_and_nobody_reaches_nothing(self):
        assert self.staff.can_read_org(99) and self.staff.can_research_org(99)
        nobody = security.CallerScope(None, False)
        assert not nobody.can_read_org(7) and not nobody.can_save_funder()


async def test_someone_elses_thread_is_404(owners):
    response = await run(chat_app(MEMBER), "theirs")
    assert response.status_code == 404


async def test_staff_may_not_post_in_someone_elses_thread(owners):
    response = await run(chat_app(DEV_USER), "theirs")
    assert response.status_code == 404


async def test_chat_signed_out_is_401(owners):
    response = await run(chat_app(ANONYMOUS), "new")
    assert response.status_code == 401
    assert "new" not in owners



@pytest.fixture
def ledger(monkeypatch):
    """claim_thread as a question count: the limit each call was given, and None once it is reached."""
    calls: list[int | None] = []

    async def claim(pool, *, thread_id, user_id, limit=None, **_):
        calls.append(limit)
        return None if limit is not None and len(calls) > limit else user_id

    monkeypatch.setattr(security.threads, "claim_thread", claim)
    monkeypatch.setattr(security, "get_settings", lambda: SimpleNamespace(free_questions=2, max_message_chars=8000))
    return calls


@pytest.mark.parametrize(("roles", "principal", "limit"), [
    ((), MEMBER, 2), (("member",), MEMBER, None), ((), DEV_USER, None),
], ids=["no org", "in an org", "staff"])
async def test_only_someone_outside_every_org_is_metered(ledger, monkeypatch, roles, principal, limit):
    memberships(monkeypatch, *roles)
    assert (await run(chat_app(principal, ask_access), "new")).status_code == 200
    assert ledger == [limit]


async def test_the_question_after_the_limit_is_refused_before_the_agent_runs(ledger, monkeypatch):
    memberships(monkeypatch)
    app = chat_app(MEMBER, ask_access)
    statuses = [(await run(app, "new")).status_code for _ in range(3)]
    assert statuses == [200, 200, 429]
    refused = await run(app, "new")
    assert refused.json()["detail"] == "You've used your 2 free questions. You can't ask new questions."


def paused_thread(app, *, writes=(("t1", "__interrupt__", ("remember",)),), saver=True):
    class Saver:
        async def aget_tuple(self, config):
            return SimpleNamespace(pending_writes=list(writes))

    app.state.checkpointer = Saver() if saver else None
    return app


RESUME = {"forwardedProps": {"command": {"resume": {"decisions": [{"type": "approve"}]}}}}


async def test_answering_an_open_interrupt_is_not_a_question(ledger, monkeypatch):
    memberships(monkeypatch)
    app = paused_thread(chat_app(MEMBER, ask_access))
    assert [(await run(app, "t", **RESUME)).status_code for _ in range(3)] == [200, 200, 200]
    assert ledger == [None, None, None]


def resume_of(payload):
    return {"forwardedProps": {"command": {"resume": payload}}}


EDIT = {"type": "edit", "edited_action": {"name": "remember", "args": {"kind": "preference", "text": "short", "org_id": None}}}


def test_the_card_checks_remembers_own_kinds():
    from app.integrations.tracing import MEMORY_KINDS

    assert security.REMEMBER_KINDS == MEMORY_KINDS


@pytest.mark.parametrize("extra", [
    resume_of({"decisions": [{"type": "reject"}]}),
    resume_of({"decisions": [{"type": "approve"}, EDIT]}),
    {"resume": [{"interruptId": "i1", "status": "resolved", "payload": {"decisions": [{"type": "approve"}]}}]},
], ids=["bare reject", "approve and edit", "AG-UI resume entry"])
async def test_the_save_cards_own_answers_are_free(ledger, monkeypatch, extra):
    memberships(monkeypatch)
    await run(paused_thread(chat_app(MEMBER, ask_access)), "t", **extra)
    assert ledger == [None]


@pytest.mark.parametrize("extra", [
    {}, {"forwardedProps": {"command": {}}},
    *(resume_of(v) for v in ("", 0, False, {}, None, "approve", {"decisions": []}, {"decisions": "approve"})),
    resume_of({"decisions": [{"type": "reject", "message": "a new question"}]}),
    resume_of({"decisions": [{"type": "approve", "message": "a new question"}]}),
    resume_of({"decisions": [{"type": "respond"}]}),
    resume_of({"decisions": [{"type": "approve"}], "extra": 1}),
    resume_of({"decisions": [{**EDIT, "edited_action": {"name": "db_query", "args": {"text": "x"}}}]}),
    resume_of({"decisions": [{**EDIT, "edited_action": {"name": "remember", "args": {"text": "x", "sql": "y"}}}]}),
    resume_of({"decisions": [{**EDIT, "edited_action": {"name": "remember", "args": {"text": "x" * 501}}}]}),
    resume_of({"decisions": [{**EDIT, "message": "a new question"}]}),
    *(resume_of({"decisions": [{"type": "edit", "edited_action": bad}]}) for bad in ([{}], ["name", "args"], None, "x", 7)),
    resume_of({"decisions": [{"type": "edit", "edited_action": {"name": ["remember"], "args": {"text": "x"}}}]}),
    resume_of({"decisions": [{**EDIT, "edited_action": {"name": "remember", "args": {"text": "x", "org_id": "9"}}}]}),
    resume_of({"decisions": [{"type": ["approve"]}]}),
    *(resume_of({"decisions": [{**EDIT, "edited_action": {"name": "remember", "args": args}}]})
      for args in ({"kind": "x", "text": "a new question"}, {"text": "no kind"}, {"kind": ["preference"], "text": "x"})),
    {"resume": [{"interruptId": "i1", "status": "cancelled"}]},
    {"resume": [{"interruptId": "i1", "status": "resolved", "payload": "a new question"}]},
], ids=lambda x: None)
async def test_a_request_that_is_not_the_save_cards_answer_is_counted(ledger, monkeypatch, extra):
    memberships(monkeypatch)
    await run(paused_thread(chat_app(MEMBER, ask_access)), "t", **extra)
    assert ledger == [2]


@pytest.mark.parametrize("pause", [{"writes": [("t1", "messages", [])]}, {"saver": False}],
                         ids=["no interrupt", "no checkpointer"])
async def test_a_resume_with_nothing_to_answer_is_counted(ledger, monkeypatch, pause):
    memberships(monkeypatch)
    await run(paused_thread(chat_app(MEMBER, ask_access), **pause), "t", **RESUME)
    assert ledger == [2]


async def test_import_chats_are_not_metered(ledger, monkeypatch):
    memberships(monkeypatch)
    await run(chat_app(MEMBER, chat_access), "import-1")
    assert ledger == [None]


def test_zero_free_questions_lifts_the_limit(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: SimpleNamespace(free_questions=0))
    assert security.free_question_limit(security.CallerScope(MEMBER.id, False)) is None


@pytest.mark.parametrize(("roles", "expected"), [((), {"used": 7, "limit": 2}), (("member",), None)])
async def test_me_reports_free_questions_only_to_someone_outside_every_org(monkeypatch, roles, expected):
    from app.api.routes import me

    rows = [{"org_id": 1, "org_slug": "one", "org_name": "One", "role": r} for r in roles]

    async def list_memberships(pool, user_id):
        return rows

    async def asked(pool, *, user_id):
        return 7

    monkeypatch.setattr(me.repo, "list_memberships", list_memberships)
    monkeypatch.setattr(me.threads, "asked", asked)
    monkeypatch.setattr(security, "get_settings", lambda: SimpleNamespace(free_questions=2))
    async with client(as_caller(make_app(me.router), MEMBER)) as c:
        assert (await c.get("/api/me")).json()["free_questions"] == expected
