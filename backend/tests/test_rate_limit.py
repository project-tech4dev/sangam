"""M2 request-rate limits: classification per route group and key, and report vs enforce behaviour."""

from __future__ import annotations

import logging
from types import SimpleNamespace

import httpx
from starlette.responses import JSONResponse

from app.core.rate_limit import RateLimiter, RateLimitMiddleware


def _settings(mode="report", public=120, signed_in=60, agent=10, token="", storage="async+memory://"):
    return SimpleNamespace(
        rate_limit_mode=mode,
        rate_limit_public_per_min=public,
        rate_limit_signed_in_per_min=signed_in,
        rate_limit_agent_per_min=agent,
        rate_limit_frontend_token=token,
        rate_limit_storage_uri=storage,
    )


USER = SimpleNamespace(id="u1", is_anonymous=False)


def test_classify_keys_agent_and_signed_in_by_user_and_public_by_ip():
    rl = RateLimiter(_settings())
    assert rl.classify("/agent", USER, "1.1.1.1").key == "agent:u1"
    assert rl.classify("/api/orgs", USER, "1.1.1.1").key == "user:u1"
    assert rl.classify("/api/registry", None, "1.1.1.1").key == "ip:1.1.1.1"


def test_classify_exempts_health_docs_and_anonymous_agent_calls():
    rl = RateLimiter(_settings())
    assert rl.classify("/health", None, "1.1.1.1") is None
    assert rl.classify("/docs", USER, "1.1.1.1") is None
    assert rl.classify("/agent", None, "1.1.1.1") is None  # the access check answers anonymous with 401


def test_a_zero_rate_lifts_only_that_group():
    rl = RateLimiter(_settings(public=0))
    assert rl.classify("/api/registry", None, "1.1.1.1") is None  # public lifted
    assert rl.classify("/api/orgs", USER, "1.1.1.1") is not None  # signed-in still limited


async def test_allow_refuses_once_the_window_is_full_and_gives_a_retry_after():
    rl = RateLimiter(_settings(signed_in=2))
    decision = rl.classify("/api/orgs", USER, "x")
    assert await rl.allow(decision) and await rl.allow(decision)  # two fit
    assert not await rl.allow(decision)  # the third is over
    assert await rl.retry_after(decision) >= 1


def _wrapped(settings, principal):
    async def inner(scope, receive, send):
        await JSONResponse({"ok": True})(scope, receive, send)

    mw = RateLimitMiddleware(inner, settings=settings)

    async def outer(scope, receive, send):
        if scope["type"] == "http":
            scope.setdefault("state", {})["principal"] = principal
        await mw(scope, receive, send)

    return outer


async def _get(app, path="/api/registry", client=("1.2.3.4", 1)):
    transport = httpx.ASGITransport(app=app, client=client, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        return await c.get(path)


async def test_report_mode_lets_an_over_limit_request_through_but_logs_it(caplog):
    app = _wrapped(_settings(mode="report", public=1), None)
    assert (await _get(app)).status_code == 200
    with caplog.at_level(logging.WARNING):
        second = await _get(app)
    assert second.status_code == 200 and "rate-limit" in caplog.text


async def test_enforce_mode_answers_429_with_retry_after():
    app = _wrapped(_settings(mode="enforce", public=1), None)
    assert (await _get(app)).status_code == 200
    blocked = await _get(app)
    assert blocked.status_code == 429 and "Retry-After" in blocked.headers


async def test_a_different_ip_keeps_its_own_window():
    app = _wrapped(_settings(mode="enforce", public=1), None)
    assert (await _get(app, client=("10.0.0.1", 1))).status_code == 200
    assert (await _get(app, client=("10.0.0.2", 1))).status_code == 200  # a different caller, own slot


def test_a_trusted_frontend_read_is_not_counted_per_ip_but_a_signed_in_user_still_is():
    rl = RateLimiter(_settings())
    assert rl.classify("/api/registry", None, "10.0.0.1", trusted_frontend=True) is None
    assert rl.classify("/api/orgs", USER, "10.0.0.1", trusted_frontend=True).key == "user:u1"


def test_the_frontend_token_must_match_and_be_configured():
    scope = {"headers": [(b"x-sangam-frontend-token", b"s3cret")]}
    assert RateLimiter(_settings(token="s3cret")).is_trusted_frontend(scope)
    assert not RateLimiter(_settings(token="other")).is_trusted_frontend(scope)
    assert not RateLimiter(_settings(token="")).is_trusted_frontend(scope)  # unset: no one is trusted
    assert not RateLimiter(_settings(token="s3cret")).is_trusted_frontend({"headers": []})


async def test_middleware_skips_the_public_cap_for_the_frontend_token_only():
    app = _wrapped(_settings(mode="enforce", public=1, token="s3cret"), None)
    headers = {"x-sangam-frontend-token": "s3cret"}
    transport = httpx.ASGITransport(app=app, client=("10.0.0.1", 1))
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        assert [(await c.get("/api/registry", headers=headers)).status_code for _ in range(3)] == [200] * 3
        assert (await c.get("/api/registry")).status_code == 200
        assert (await c.get("/api/registry")).status_code == 429


def test_the_storage_uri_picks_the_backing_store():
    from limits.aio.storage import MemoryStorage

    assert isinstance(RateLimiter(_settings())._limiter.storage, MemoryStorage)


async def test_a_failing_store_lets_requests_through_even_in_enforce_mode(caplog):
    rl = RateLimiter(_settings(mode="enforce", signed_in=1))

    class Broken:
        async def hit(self, *_):
            raise ConnectionError("down")

        async def get_window_stats(self, *_):
            raise ConnectionError("down")

    rl._limiter = Broken()
    decision = rl.classify("/api/orgs", USER, "x")
    with caplog.at_level(logging.ERROR):
        assert await rl.allow(decision)
        assert await rl.retry_after(decision) == 1
    assert "rate-limit store failed" in caplog.text


def test_an_unopenable_storage_uri_falls_back_to_per_process_counting():
    from limits.aio.storage import MemoryStorage

    rl = RateLimiter(_settings(storage="async+nonsense://nowhere"))
    assert isinstance(rl._limiter.storage, MemoryStorage)


def test_a_sync_storage_uri_the_async_limiter_refuses_also_falls_back():
    from limits.aio.storage import MemoryStorage

    assert isinstance(RateLimiter(_settings(storage="memory://"))._limiter.storage, MemoryStorage)


def test_the_fallback_log_never_holds_the_uri(caplog):
    with caplog.at_level(logging.ERROR):
        RateLimiter(_settings(storage="rediss://default:hunter2@host:6379"))
    assert "rate-limit storage could not be used" in caplog.text
    assert "hunter2" not in caplog.text and "host:6379" not in caplog.text


async def test_a_store_that_hangs_is_cut_off_and_the_request_goes_through(monkeypatch):
    import asyncio

    from app.core import rate_limit

    monkeypatch.setattr(rate_limit, "STORE_TIMEOUT_S", 0.05)
    rl = RateLimiter(_settings(mode="enforce", signed_in=1))

    class Hangs:
        async def hit(self, *_):
            await asyncio.sleep(5)

        async def get_window_stats(self, *_):
            await asyncio.sleep(5)

    rl._limiter = Hangs()
    decision = rl.classify("/api/orgs", USER, "x")
    assert await rl.allow(decision)
    assert await rl.retry_after(decision) == 1
