"""Per-route request-rate limits (M2), after AuthMiddleware so the caller is known.

Report mode logs what it would refuse and lets it through; enforce mode answers 429 with Retry-After.
Plain ASGI, not BaseHTTPMiddleware, which buffers responses and would break the chat's streaming.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import time
from dataclasses import dataclass

from limits import RateLimitItemPerMinute
from limits.aio.strategies import MovingWindowRateLimiter
from limits.storage import storage_from_string
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

DEFAULT_STORAGE_URI = "async+memory://"
# A shared store that hangs must not stall requests: past this the call counts as failed and the request goes through.
STORE_TIMEOUT_S = 0.5
FRONTEND_TOKEN_HEADER = b"x-sangam-frontend-token"
AGENT_PATHS = frozenset({"/agent", "/ingest", "/proposal"})
# Auth endpoints (the issue's per-IP group) live on the frontend/Supabase, not here, so they are not classified.


@dataclass(frozen=True)
class Decision:
    group: str
    key: str
    item: RateLimitItemPerMinute


class RateLimiter:
    """Classifies a request into a route group and holds the sliding-window counter for each."""

    def __init__(self, settings: Settings) -> None:
        self.mode = settings.rate_limit_mode
        self._limiter = _open_limiter(settings.rate_limit_storage_uri)
        self._agent = _item(settings.rate_limit_agent_per_min)
        self._signed_in = _item(settings.rate_limit_signed_in_per_min)
        self._public = _item(settings.rate_limit_public_per_min)
        self._frontend_token = settings.rate_limit_frontend_token

    def classify(
        self, path: str, principal, client_ip: str, trusted_frontend: bool = False
    ) -> Decision | None:
        """The group, key and limit for a request, or None when nothing limits it (exempt, or the group lifted)."""
        uid = getattr(principal, "id", None)
        signed_in = uid is not None and not getattr(principal, "is_anonymous", False)
        if path in AGENT_PATHS:
            if not signed_in:
                return None
            return _decide("agent", f"agent:{uid}", self._agent)
        if path.startswith("/api/"):
            if signed_in:
                return _decide("signed_in", f"user:{uid}", self._signed_in)
            # The frontend's server-side reads all arrive from its one address, so they have no visitor to count.
            return None if trusted_frontend else _decide("public", f"ip:{client_ip}", self._public)
        return None

    def is_trusted_frontend(self, scope: Scope) -> bool:
        """True when the request carries the shared token only the Next.js server holds."""
        if not self._frontend_token:
            return False
        sent = dict(scope.get("headers") or []).get(FRONTEND_TOKEN_HEADER, b"")
        return hmac.compare_digest(sent, self._frontend_token.encode())

    async def allow(self, decision: Decision) -> bool:
        """Records the request and returns False once the window is full; a store failure lets it through."""
        try:
            return await asyncio.wait_for(self._limiter.hit(decision.item, decision.key), STORE_TIMEOUT_S)
        except Exception as exc:  # noqa: BLE001 - a failing store must never fail the request
            logger.error("rate-limit store failed (%s); letting the request through", type(exc).__name__)
            return True

    async def retry_after(self, decision: Decision) -> int:
        try:
            stats = self._limiter.get_window_stats(decision.item, decision.key)
            reset, _remaining = await asyncio.wait_for(stats, STORE_TIMEOUT_S)
        except Exception as exc:  # noqa: BLE001 - a failing store must never fail the request
            logger.error("rate-limit store failed reading the window (%s)", type(exc).__name__)
            return 1
        return max(1, int(reset - time.time()))


def _open_limiter(uri: str) -> MovingWindowRateLimiter:
    """The limiter on the configured store, or on the per-process one when that store cannot be used.

    Never logs the URI (it may hold a password) or the error text, only the kind of error.
    """
    try:
        return MovingWindowRateLimiter(storage_from_string(uri))
    except Exception as exc:  # noqa: BLE001 - a store that cannot be used degrades to per process
        logger.error("rate-limit storage could not be used (%s); counting per process", type(exc).__name__)
        return MovingWindowRateLimiter(storage_from_string(DEFAULT_STORAGE_URI))


def _item(per_minute: int) -> RateLimitItemPerMinute | None:
    return RateLimitItemPerMinute(per_minute) if per_minute > 0 else None


def _decide(group: str, key: str, item: RateLimitItemPerMinute | None) -> Decision | None:
    return Decision(group, key, item) if item is not None else None


class RateLimitMiddleware:
    """Added before AuthMiddleware so it runs after it, with the caller resolved onto the scope state."""

    def __init__(self, app: ASGIApp, settings: Settings | None = None) -> None:
        self.app = app
        self.limiter = RateLimiter(settings or get_settings())

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        principal = (scope.get("state") or {}).get("principal")
        client = scope.get("client")
        decision = self.limiter.classify(
            scope["path"],
            principal,
            client[0] if client else "unknown",
            self.limiter.is_trusted_frontend(scope),
        )
        if decision is not None and not await self.limiter.allow(decision):
            logger.warning(
                "rate-limit %s key=%s path=%s mode=%s",
                decision.group,
                decision.key,
                scope["path"],
                self.limiter.mode,
            )
            if self.limiter.mode == "enforce":
                retry = await self.limiter.retry_after(decision)
                response = JSONResponse(
                    {"detail": "Too many requests. Please slow down and try again."},
                    status_code=429,
                    headers={"Retry-After": str(retry)},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
