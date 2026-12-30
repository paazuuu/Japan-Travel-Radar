"""HTTP for free public services: say who we are, wait when told to, don't hammer."""

from __future__ import annotations

import os
import time

_BUSY = {429, 502, 503, 504}
_MAX_WAIT = 120.0
_closed: dict[str, float] = {}   # server -> when it may be asked again


def user_agent() -> str:
    return os.environ.get("COLLECTOR_USER_AGENT") or (
        "JapanTravelRadar/0.1 (collector; +https://github.com/paazuuu/japan-travel-radar)")


def _wait_seconds(resp, default: float) -> float:
    try:
        return float(resp.headers["retry-after"]) + 1
    except (KeyError, ValueError):
        return default


def request_json(method: str, urls: str | list[str], *, tries: int = 5, wait: float = 15.0,
                 timeout: float = 100.0, headers: dict | None = None, usable=lambda payload: True, **kwargs):
    """The JSON answer, trying again when the service is busy, drops the connection
    or sends something broken (or not `usable`).

    `urls` may list servers with the same data; each further try uses the next one.
    A server that wants to be left alone for longer is not asked again before then.
    Raises the last problem when every try failed.
    """
    import httpx

    urls = [urls] if isinstance(urls, str) else urls
    problem: Exception = ConnectionError("asked us to come back later")
    for n in range(tries):
        urls = [u for u in urls if _closed.get(u, 0) <= time.monotonic()]
        if not urls:
            raise problem
        url = urls[n % len(urls)]
        pause = wait * (n // len(urls) + 1)
        try:
            resp = httpx.request(method, url, timeout=timeout, follow_redirects=True,
                                 headers={"User-Agent": user_agent(), **(headers or {})}, **kwargs)
            if resp.status_code not in _BUSY:
                resp.raise_for_status()
                payload = resp.json()
                if usable(payload):
                    return payload
                problem = ValueError("incomplete answer")
            else:
                problem = httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
                pause = _wait_seconds(resp, pause)
                if pause > _MAX_WAIT:
                    _closed[url] = time.monotonic() + pause
                    problem = httpx.HTTPStatusError(f"HTTP {resp.status_code}, not before {pause / 60:.0f} minutes",
                                                    request=resp.request, response=resp)
                    continue
        except (httpx.TransportError, httpx.DecodingError, ValueError) as exc:
            problem = exc
        if n + 1 < tries:
            # Another server can be asked at once; the same one gets a rest.
            time.sleep(1.0 if (n + 1) % len(urls) else pause)
    raise problem


def error_type(exc: Exception) -> str:
    if isinstance(exc, ValueError):
        return "parse"
    return "timeout" if "Timeout" in type(exc).__name__ else "http"
