"""Per-route request-rate limits (M2), after AuthMiddleware so the caller is known.

Report mode logs what it would refuse and lets it through; enforce mode answers 429 with Retry-After.
Plain ASGI, not BaseHTTPMiddleware, which buffers responses and would break the chat's streaming.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from limits import RateLimitItemPerMinute
from limits.aio.storage import MemoryStorage
from limits.aio.strategies import MovingWindowRateLimiter
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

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
        self._limiter = MovingWindowRateLimiter(MemoryStorage())
        self._agent = _item(settings.rate_limit_agent_per_min)
        self._signed_in = _item(settings.rate_limit_signed_in_per_min)
        self._public = _item(settings.rate_limit_public_per_min)

    def classify(self, path: str, principal, client_ip: str) -> Decision | None:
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
            return _decide("public", f"ip:{client_ip}", self._public)
        return None

    async def allow(self, decision: Decision) -> bool:
        """Records the request and returns False once the window is full."""
        return await self._limiter.hit(decision.item, decision.key)

    async def retry_after(self, decision: Decision) -> int:
        reset, _remaining = await self._limiter.get_window_stats(decision.item, decision.key)
        return max(1, int(reset - time.time()))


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
        decision = self.limiter.classify(scope["path"], principal, client[0] if client else "unknown")
        if decision is not None and not await self.limiter.allow(decision):
            logger.warning(
                "rate-limit %s key=%s path=%s mode=%s", decision.group, decision.key, scope["path"], self.limiter.mode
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
