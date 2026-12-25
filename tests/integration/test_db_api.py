"""DB-backed integration test — runs in CI against a real Postgres/PostGIS.

Skipped unless RUN_DB_TESTS=1 (so the unit job stays DB-free). The CI
integration job applies all migrations + seeds and runs the collector/worker
once, then this exercises the real API end-to-end.
"""

import os
import sys

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_DB_TESTS") != "1", reason="requires a live database (RUN_DB_TESTS=1)"
)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def test_health_ok(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["database"] is True and body["postgis"] is True


def test_spots_and_nearby(client):
    spots = client.get("/api/v1/spots?limit=100").json()
    assert len(spots) >= 20
    near = client.get("/api/v1/spots/nearby", params={"lat": 34.6873, "lng": 135.5259, "radius": 5000}).json()
    assert len(near) >= 1
    assert near[0]["distance_m"] is not None


def test_events_seeded(client):
    events = client.get("/api/v1/events").json()
    assert len(events) >= 5


def test_rankings_after_worker(client):
    # worker ran once in CI -> trend scores exist
    trending = client.get("/api/v1/rankings/trending").json()
    assert isinstance(trending, list) and len(trending) >= 1
    assert "trend_score" in trending[0]


def test_planner_generates_grounded_plan(client):
    resp = client.post("/api/v1/planner/generate", json={
        "origin": "大阪", "days": 1, "budget": 5000, "party_size": 2,
        "transport": "train", "purpose": "絶景", "food": "魚", "max_spots": 3,
    })
    assert resp.status_code == 200
    plan = resp.json()
    assert plan["items"] and plan["items"][0]["kind"] == "depart"
    assert plan["total_cost"] is not None


def test_content_chinese_draft(client):
    spot_id = client.get("/api/v1/spots?limit=1").json()[0]["id"]
    resp = client.post("/api/v1/content/chinese", json={"spot_id": spot_id})
    assert resp.status_code == 200
    assert "xiaohongshu" in resp.json()["drafts"]


def test_auth_register_login_favorite_flow(client):
    email = "ci-user@example.com"
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": "pw123456"})
    assert reg.status_code in (200, 409)
    token = client.post("/api/v1/auth/login", json={"email": email, "password": "pw123456"}).json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}

    # protected route requires the token
    assert client.get("/api/v1/me/favorites").status_code == 401
    assert client.get("/api/v1/auth/me", headers=auth).json()["email"] == email

    spot_id = client.get("/api/v1/spots?limit=1").json()[0]["id"]
    assert client.put(f"/api/v1/me/favorites/{spot_id}", headers=auth).json()["favorited"] is True
    favs = client.get("/api/v1/me/favorites", headers=auth).json()
    assert any(s["id"] == spot_id for s in favs)
    client.delete(f"/api/v1/me/favorites/{spot_id}", headers=auth)
    assert all(s["id"] != spot_id for s in client.get("/api/v1/me/favorites", headers=auth).json())


def test_admin_requires_key(client):
    # ADMIN_API_KEY is set in CI; without header -> 401
    assert client.get("/api/v1/admin/stats").status_code == 401
    key = os.environ["ADMIN_API_KEY"]
    stats = client.get("/api/v1/admin/stats", headers={"X-Admin-Key": key}).json()
    assert stats["spots"] >= 20


def test_search_relevance_and_enrichment(client):
    first = client.get("/api/v1/spots?limit=1").json()[0]
    frag = first["name"][:2]  # a real fragment of a seeded spot name
    results = client.get("/api/v1/search", params={"q": frag}).json()
    assert isinstance(results, list) and len(results) >= 1
    # the source spot is found by a fragment of its own name (substring branch)
    assert any(s["id"] == first["id"] for s in results)
    # results are AI-enriched (analysis joined), not bare scalar columns
    assert "tags" in results[0] and "ai_summary" in results[0]
    # a nonsense query returns an empty list, not an error
    assert client.get("/api/v1/search", params={"q": "zzzqqxx"}).json() == []


def test_similar_excludes_self_and_handles_missing(client):
    import uuid as _uuid

    first = client.get("/api/v1/spots?limit=1").json()[0]
    similar = client.get(f"/api/v1/spots/{first['id']}/similar", params={"limit": 5}).json()
    assert isinstance(similar, list) and len(similar) <= 5
    assert all(s["id"] != first["id"] for s in similar)  # never recommends itself
    # unknown spot id -> 404
    assert client.get(f"/api/v1/spots/{_uuid.uuid4()}/similar").status_code == 404


def test_search_typo_tag_and_wildcards(client):
    def names(q, **params):
        return [s["name"] for s in client.get("/api/v1/search", params={"q": q, **params}).json()]

    assert names("有馬温線")[0] == "有馬温泉"  # one wrong character
    tagged = next(s for s in client.get("/api/v1/spots?limit=100").json() if s["tags"])
    assert tagged["name"] in names(tagged["tags"][0], limit=200)
    assert names("%") == []  # not a wildcard
    assert names("　") == []  # blank after normalisation


def test_pins_cover_every_located_spot(client):
    pins = client.get("/api/v1/spots/pins").json()
    located = [s for s in client.get("/api/v1/spots?limit=200").json() if s["lat"] is not None]
    assert {p["id"] for p in pins} == {s["id"] for s in located}
    assert any(p["trend_score"] is not None for p in pins)


def test_growth_uses_the_previous_observation(client):
    """With 3+ observations the baseline is the latest earlier one, once per spot."""
    import importlib.util
    from pathlib import Path

    from sqlalchemy import text

    from app.db import engine

    worker = Path(__file__).resolve().parents[2] / "worker"
    sys.path.insert(0, str(worker))
    saved = {m: sys.modules.pop(m, None) for m in ("db", "scorer", "analyzer")}
    try:
        spec = importlib.util.spec_from_file_location("worker_ranking", worker / "ranking.py")
        ranking = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ranking)
    finally:
        sys.path.remove(str(worker))
        for name, module in saved.items():
            sys.modules.pop(name, None)
            if module is not None:
                sys.modules[name] = module

    with engine.connect() as conn:  # rolled back on exit
        sid = conn.execute(text("SELECT id FROM spots WHERE status = 'published' LIMIT 1")).scalar_one()
        conn.execute(text("DELETE FROM observations WHERE entity_id = :i"), {"i": sid})
        for days, value in ((30, 100), (7, 500), (0, 550)):
            conn.execute(text(
                "INSERT INTO observations (entity_type, entity_id, metric, value, observed_at) "
                "VALUES ('spot', :i, 'social_mentions', :v, current_date - :d)"
            ), {"i": sid, "v": value, "d": days})
        rows = [r for r in conn.execute(text(ranking._features_sql())).mappings() if r["id"] == sid]
    assert [(int(r["current_val"]), int(r["previous_val"])) for r in rows] == [(550, 500)]


def _token(client, email):
    body = {"email": email, "password": "pw123456"}
    client.post("/api/v1/auth/register", json=body)
    token = client.post("/api/v1/auth/login", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_saved_plans_per_account(client):
    alice, bob = _token(client, "alice@example.com"), _token(client, "bob@example.com")
    plan = client.post("/api/v1/planner/generate", json={"origin": "大阪", "max_spots": 1}).json()["id"]

    def saved(auth):
        return [p["id"] for p in client.get("/api/v1/me/plans", headers=auth).json()]

    assert client.put(f"/api/v1/me/plans/{plan}").status_code == 401
    for auth in (alice, bob):  # a shared plan can be saved by both, repeatedly
        for _ in range(2):
            assert client.put(f"/api/v1/me/plans/{plan}", headers=auth).status_code == 200
        assert saved(auth).count(plan) == 1
    client.delete(f"/api/v1/me/plans/{plan}", headers=alice)
    assert plan not in saved(alice) and plan in saved(bob)
    assert client.get(f"/api/v1/planner/{plan}").status_code == 200  # the plan itself stays
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.put(f"/api/v1/me/plans/{missing}", headers=alice).status_code == 404


def test_human_override_changes_what_is_shown(client):
    key = {"X-Admin-Key": os.environ["ADMIN_API_KEY"]}
    spot = next(s for s in client.get("/api/v1/spots?limit=100").json() if s["ai_summary"])
    url = f"/api/v1/admin/spots/{spot['id']}/review"
    assert client.post(url, headers=key, json={"unknown": 1}).status_code == 422
    r = client.post(url, headers=key, json={"summary": "人が直した要約", "tags": ["穴場"]})
    assert r.json()["updated"] == ["summary", "tags"]
    shown = client.get(f"/api/v1/spots/{spot['id']}").json()
    assert shown["ai_summary"] == "人が直した要約" and shown["tags"] == ["穴場"]
    assert shown["travel_types"] == spot["travel_types"]  # untouched fields stay


def test_events_update_removal_and_last_day(client):
    """Collector writes -> API: refresh, removal, return, admin lock, day boundary in Japan."""
    import subprocess
    from pathlib import Path

    script = """
import db
from records import RawRecord
from datetime import datetime, timedelta, timezone
today = datetime.now(timezone(timedelta(hours=9))).date()
conn = db.connect(); prefs = db.prefecture_map(conn)
sid = db.upsert_source(conn, source_type="opendata", source_name="test events", source_url=None,
                       license_note=None, collection_method="opendata")
def put(ext, start, end, **extra):
    return db.upsert_event(conn, RawRecord(source_key="bodik:test", external_id=ext, name="T-" + ext,
        prefecture_code="27", start_at=str(today + timedelta(start)), end_at=str(today + timedelta(end)),
        license_note="credit", extra=extra), source_id=sid, tier=1, pref_map=prefs)
{body}
conn.close()
"""

    def collect(body):
        root = Path(__file__).resolve().parents[2] / "collector"
        subprocess.run([sys.executable, "-c", script.replace("{body}", body)], cwd=root, check=True)

    def shown(params="?upcoming=true&limit=200"):
        return {e["name"]: e for e in client.get(f"/api/v1/events{params}").json() if e["name"].startswith("T-")}

    collect("""
put("today", 0, 0, venue="会場", time_text="10:00〜", price_text="無料")
put("long", -30, 60); put("later", 5, 5); put("past", -3, -1)
""")
    events = shown()
    assert list(events) == ["T-today", "T-long", "T-later"]  # on its last day; short before long
    assert events["T-today"]["venue"] == "会場" and events["T-today"]["prefecture"] == "大阪府"
    assert events["T-today"]["license_note"] == "credit"

    collect('''
assert put("today", 0, 0, venue="新会場") == "updated"
conn.execute("UPDATE events SET locked = true WHERE external_id = 'later'"); conn.commit()
assert db.prune_events(conn, "bodik:test", {"today"}) == 1
''')
    assert set(shown()) == {"T-today", "T-later"}  # long is gone, the locked one stays
    assert shown()["T-today"]["venue"] == "新会場"
    assert "T-past" in shown("?limit=200")  # history is kept

    collect('put("long", -30, 60)')
    assert "T-long" in shown()  # listed again


def test_ranking_and_map_filters(client):
    def get(path, **params):
        r = client.get(f"/api/v1/{path}", params=params)
        assert r.status_code == 200, r.text
        return r.json()

    every = get("rankings/trending", limit=100)
    kyoto = get("rankings/trending", limit=100, prefecture="26")
    assert kyoto and len(kyoto) < len(every) and {i["prefecture"] for i in kyoto} == {"京都府"}
    assert {p["id"] for p in get("spots/pins", prefecture="26")} == {i["id"] for i in kyoto}

    cheap = get("rankings/trending", limit=100, max_budget=1000)
    assert cheap and all(i["estimated_budget_min"] <= 1000 for i in cheap)  # unknown is left out
    free = get("rankings/trending", limit=100, max_budget=0)
    assert free and all(i["estimated_budget_min"] == 0 for i in free)

    couples = {i["id"] for i in get("rankings/rising", limit=100, travel_type="couple")}
    typed = {s["id"] for s in client.get("/api/v1/spots?limit=200").json() if "couple" in s["travel_types"]}
    assert couples == typed and couples

    both = get("rankings/trending", limit=100, prefecture="26", travel_type="solo", category="sightseeing")
    assert both and all(i["category"] == "sightseeing" and i["prefecture"] == "京都府" for i in both)

    for bad in ({"travel_type": "nope"}, {"prefecture": "Kyoto"}, {"max_budget": -1}):
        assert client.get("/api/v1/rankings/trending", params=bad).status_code == 422


def test_facets_match_the_filters(client):
    facets = client.get("/api/v1/spots/facets").json()
    assert facets["total"] >= facets["with_budget"] > 0
    for field, param in (("prefectures", "prefecture"), ("categories", "category"),
                         ("travel_types", "travel_type")):
        assert facets[field]
        for f in facets[field]:
            rows = client.get("/api/v1/rankings/trending", params={param: f["value"], "limit": 100}).json()
            assert len(rows) == f["count"], (param, f)


def test_restaurant_pins(client):
    pins = client.get("/api/v1/restaurants/pins").json()
    assert pins and all(p["lat"] and p["lng"] for p in pins)
    osaka = client.get("/api/v1/restaurants/pins?prefecture=27").json()
    assert 0 < len(osaka) < len(pins)


def test_admin_sees_backup_state(client):
    from sqlalchemy import text

    from app.db import engine

    key = {"X-Admin-Key": os.environ["ADMIN_API_KEY"]}
    assert client.get("/api/v1/admin/backups").status_code == 401

    def state(age, status):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM backup_runs"))
            if age is not None:
                conn.execute(text("INSERT INTO backup_runs (finished_at, status, file) "
                                  "VALUES (now() - make_interval(hours => :h), :s, 'x.dump')"),
                             {"h": age, "s": status})
        return client.get("/api/v1/admin/backups", headers=key).json()

    assert state(None, "")["overdue"] is True
    assert state(1, "failed")["overdue"] is True  # only a success counts
    assert state(72, "ok")["overdue"] is True
    fresh = state(1, "ok")
    assert fresh["overdue"] is False and fresh["runs"][0]["file"] == "x.dump"
