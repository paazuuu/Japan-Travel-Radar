"""Rate limiter middleware unit test (no DB)."""

import os
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.middleware import CacheHeadersMiddleware, RateLimiterMiddleware  # noqa: E402


def _client(limit: int) -> TestClient:
    os.environ.pop("RATE_LIMIT_PER_MIN", None)  # let the constructor arg win
    app = FastAPI()
    app.add_middleware(RateLimiterMiddleware, limit_per_min=limit)

    @app.get("/ping")
    def ping():
        return {"ok": True}

    return TestClient(app)


def test_allows_under_limit_then_429():
    client = _client(3)
    for _ in range(3):
        assert client.get("/ping").status_code == 200
    r = client.get("/ping")
    assert r.status_code == 429
    assert r.headers.get("Retry-After") == "60"


def test_disabled_when_zero():
    client = _client(0)
    for _ in range(10):
        assert client.get("/ping").status_code == 200


def test_internal_key_skips_the_limit(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "secret")
    client = _client(1)
    for _ in range(3):
        assert client.get("/ping", headers={"X-Internal-Key": "secret"}).status_code == 200
    assert client.get("/ping", headers={"X-Internal-Key": "wrong"}).status_code == 200
    assert client.get("/ping", headers={"X-Internal-Key": "wrong"}).status_code == 429


def test_empty_internal_key_exempts_nobody(monkeypatch):
    monkeypatch.delenv("INTERNAL_API_KEY", raising=False)
    client = _client(1)
    assert client.get("/ping", headers={"X-Internal-Key": ""}).status_code == 200
    assert client.get("/ping", headers={"X-Internal-Key": ""}).status_code == 429


def test_only_public_reads_are_cacheable():
    app = FastAPI()
    app.add_middleware(CacheHeadersMiddleware)

    @app.get("/api/v1/spots")
    @app.get("/api/v1/me/favorites")
    @app.post("/api/v1/spots")
    def ok():
        return {}

    client = TestClient(app)
    assert client.get("/api/v1/spots").headers["cache-control"] == "public, max-age=60"
    assert client.post("/api/v1/spots").headers["cache-control"] == "no-store"
    assert client.get("/api/v1/me/favorites").headers["cache-control"] == "no-store"
    assert client.get("/api/v1/spots/missing").headers["cache-control"] == "no-store"
