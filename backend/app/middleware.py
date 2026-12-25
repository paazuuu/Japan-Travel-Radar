"""ASGI middleware: in-process rate limiting and HTTP cache headers.

Both are plain ASGI classes rather than Starlette's BaseHTTPMiddleware, which
adds a task and a stream hop to every request.
"""

from __future__ import annotations

import hmac
import os
import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse


class RateLimiterMiddleware:
    """Fixed-window per-client-IP counter (API_SPEC: rate limit).

    Suitable for a single-instance MVP; for multi-instance deployments move the
    counter to Redis. Disabled when RATE_LIMIT_PER_MIN <= 0. /health is exempt.

    The Next.js server renders pages for every visitor from one IP, so without
    an exemption all visitors would share a single bucket. It identifies itself
    with X-Internal-Key; nothing is exempt when INTERNAL_API_KEY is unset.
    """

    def __init__(self, app, limit_per_min: int | None = None) -> None:
        self.app = app
        env = os.environ.get("RATE_LIMIT_PER_MIN")
        self.limit = int(env) if env else (limit_per_min if limit_per_min is not None else 120)
        self.internal_key = os.environ.get("INTERNAL_API_KEY", "")
        self._window = 0
        self._counts: dict[str, int] = {}

    def _is_internal(self, headers: Headers) -> bool:
        sent = headers.get("x-internal-key", "")
        return bool(self.internal_key) and hmac.compare_digest(
            sent.encode(), self.internal_key.encode()
        )

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or self.limit <= 0 or scope["path"] in ("/health", "/"):
            return await self.app(scope, receive, send)

        headers = Headers(scope=scope)
        if self._is_internal(headers):
            return await self.app(scope, receive, send)

        fwd = headers.get("x-forwarded-for")
        client = scope.get("client")
        ip = fwd.split(",")[0].strip() if fwd else (client[0] if client else "unknown")

        window = int(time.time()) // 60
        if window != self._window:  # new minute: drop old IPs so memory stays bounded
            self._window, self._counts = window, {}
        count = self._counts[ip] = self._counts.get(ip, 0) + 1
        if count > self.limit:
            response = JSONResponse(
                {"detail": "rate limit exceeded"}, status_code=429, headers={"Retry-After": "60"}
            )
            return await response(scope, receive, send)
        await self.app(scope, receive, send)


# Read-only data that is identical for every visitor.
_PUBLIC_PREFIXES = tuple(
    f"/api/v1/{p}" for p in ("spots", "restaurants", "search", "rankings", "events")
)


class CacheHeadersMiddleware:
    """Let browsers reuse public reads briefly; keep everything else uncached.

    Rankings are rebuilt hourly at most, so a minute of reuse is not visible.
    """

    def __init__(self, app, max_age: int = 60) -> None:
        self.app = app
        self.public = f"public, max-age={max_age}"

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        cacheable = scope["method"] == "GET" and scope["path"].startswith(_PUBLIC_PREFIXES)

        async def send_with_header(message):
            if message["type"] == "http.response.start":
                value = self.public if cacheable and message["status"] == 200 else "no-store"
                MutableHeaders(scope=message).setdefault("Cache-Control", value)
            await send(message)

        await self.app(scope, receive, send_with_header)
