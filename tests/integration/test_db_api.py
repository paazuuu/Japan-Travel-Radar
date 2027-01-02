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


def _every_spot(client):
    pages = [client.get(f"/api/v1/spots?limit=200&offset={n}").json() for n in range(0, 1000, 200)]
    return [s for page in pages for s in page]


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
    # Positions, for drawing the route: every stop at a known place has one.
    assert 34 < plan["origin_lat"] < 35 and 135 < plan["origin_lng"] < 136
    stops = [i for i in plan["items"] if i["spot_id"] or i["restaurant_id"]]
    assert stops and all(33 < i["lat"] < 36 and 134 < i["lng"] < 137 for i in stops)
    assert plan["total_cost"] is not None


@pytest.mark.parametrize("body", [
    {"origin": "東京"}, {"origin": "東京都"}, {"days": 0}, {"days": 6}, {"party_size": 0}, {"party_size": 10**12},
    {"budget": -1}, {"max_spots": 0}, {"transport": "plane"}, {"start_date": "あした"},
])
def test_planner_refuses_what_it_cannot_plan(client, body):
    assert client.post("/api/v1/planner/generate", json=body).status_code == 422


def test_plan_says_when_a_price_is_unknown(client):
    # No town says what lunch at its market costs.
    plan = client.post("/api/v1/planner/generate", json={
        "origin": "大阪駅", "purpose": "市場", "budget": 1_000_000, "start_date": "2027-04-01"}).json()
    assert any(i["estimated_cost"] is None for i in plan["items"])
    assert plan["within_budget"] is None and "料金不明" in plan["summary"]
    assert client.get(f"/api/v1/planner/{plan['id']}").json() == plan


def _plan(client, **body):
    r = client.post("/api/v1/planner/generate", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_plan_keeps_to_the_budget(client):
    body = {"origin": "大阪", "party_size": 2, "purpose": "絶景", "food": "魚"}
    tight = _plan(client, **body, budget=8000)
    assert tight["total_cost"] <= 8000 and tight["within_budget"] is True and "選び直しました" in tight["summary"]
    none = _plan(client, **body, budget=0)
    assert none["within_budget"] is False and "予算に収まる組み合わせが見つからなかった" in none["summary"]


def test_plan_over_several_days(client):
    plan = _plan(client, origin="京都", days=3, budget=None, purpose="歴史", start_date="2027-04-01")
    assert plan["start_date"] == "2027-04-01" and "2泊3日" in plan["summary"]
    for day in (1, 2, 3):
        items = [i for i in plan["items"] if i["day"] == day]
        assert items[0]["kind"] == "depart" and items[-1]["kind"] == ("stay" if day < 3 else "return")
        assert any(i["kind"] == "spot" for i in items)
    spots = [i["spot_id"] for i in plan["items"] if i["kind"] == "spot"]
    assert len(spots) == len(set(spots)) == 9
    assert client.get(f"/api/v1/planner/{plan['id']}").json() == plan


def test_plan_says_when_a_wish_is_not_met(client):
    plan = _plan(client, food="宇宙食", budget=None)
    assert "「宇宙食」のお店が1人1,500円までで見つからなかった" in plan["summary"]
    assert "に合う場所は入っていません" in _plan(client, purpose="宇宙", budget=None)["summary"]
    lunch = str(_plan(client, origin="京都", food="湯豆腐", purpose="歴史", meal_budget=4000, budget=None)["items"])
    assert "奥丹" in lunch or "順正" in lunch


def test_day_trip_is_home_by_22(client):
    for origin in ("和歌山", "大津", "姫路"):
        for transport in ("train", "car"):
            items = client.post("/api/v1/planner/generate", json={
                "origin": origin, "transport": transport, "max_spots": 4}).json()["items"]
            assert "08:00" < items[-1]["end_time"] <= "22:00"


def test_approved_draft_is_not_overwritten(client, admin):
    spot = client.get("/api/v1/spots?limit=1&offset=3").json()[0]["id"]
    review = f"/api/v1/content/drafts/{spot}/wechat/review"

    def status():
        client.post("/api/v1/content/chinese", json={"spot_id": spot})
        drafts = client.get(f"/api/v1/content/drafts/{spot}").json()
        return next(d["status"] for d in drafts if d["platform"] == "wechat")

    client.post("/api/v1/content/chinese", json={"spot_id": spot})
    assert admin("POST", review, json={"approve": True}).status_code == 200
    assert status() == "approved"
    admin("POST", review, json={"approve": False})
    assert status() == "draft"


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
    located = [s for s in _every_spot(client) if s["lat"] is not None]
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
    wakayama = get("rankings/trending", limit=100, prefecture="30")
    assert wakayama and len(wakayama) < len(every) and {i["prefecture"] for i in wakayama} == {"和歌山県"}
    assert {p["id"] for p in get("spots/pins", prefecture="30")} == {i["id"] for i in wakayama}

    cheap = get("rankings/trending", limit=100, max_budget=1000)
    assert cheap and all(i["estimated_budget_min"] <= 1000 for i in cheap)  # unknown is left out
    free = get("rankings/trending", limit=100, max_budget=0)
    assert free and all(i["estimated_budget_min"] == 0 for i in free)

    couples = {i["id"] for i in get("spots/pins", travel_type="couple")}
    typed = {s["id"] for s in _every_spot(client) if "couple" in s["travel_types"]}
    assert couples == typed and couples

    both = get("rankings/trending", limit=100, prefecture="30", travel_type="solo", category="sightseeing")
    assert both and all(i["category"] == "sightseeing" and i["prefecture"] == "和歌山県" for i in both)

    for bad in ({"travel_type": "nope"}, {"prefecture": "Kyoto"}, {"max_budget": -1}):
        assert client.get("/api/v1/rankings/trending", params=bad).status_code == 422


def test_popular_places_near_a_point(client):
    where = {"lat": 34.7025, "lng": 135.4959, "radius": 60000, "limit": 6}
    near = client.get("/api/v1/spots/nearby", params=where).json()
    popular = client.get("/api/v1/spots/nearby", params={**where, "sort": "popular"}).json()
    assert [s["distance_m"] for s in near] == sorted(s["distance_m"] for s in near)
    names = [s["name"] for s in popular]
    ranked = [i["name"] for i in client.get("/api/v1/rankings/trending?limit=100").json()]
    assert len(names) == 6 and names != [s["name"] for s in near]
    assert names == sorted(names, key=ranked.index) and all(s["distance_m"] <= 60000 for s in popular)


def test_theme_food_and_transport_filters(client):
    def get(**params):
        r = client.get("/api/v1/spots/pins", params=params)
        assert r.status_code == 200, r.text
        return {i["name"] for i in r.json()}

    everything = get()
    assert "箕面大滝" in get(theme="紅葉") < everything
    # fish restaurants are a short walk from 道頓堀, not from the castle
    assert "道頓堀" in get(food="fish") and "大阪城" not in get(food="fish")
    assert "錦市場" in get(food="meat")
    assert "道頓堀" in get(transport="station") <= get(transport="transit") < everything
    assert "東大寺" in get(transport="transit") - get(transport="station")   # 奈良駅よりバス
    ranked = {p["name"] for p in client.get("/api/v1/rankings/trending", params={"theme": "紅葉", "limit": 100}).json()}
    assert ranked == get(theme="紅葉")
    for bad in ({"theme": "宇宙"}, {"food": "x"}, {"transport": "car"}, {"period": "year"}):
        assert client.get("/api/v1/rankings/trending", params=bad).status_code == 422


def test_ranking_over_a_period_uses_the_average(client):
    from sqlalchemy import text
    from app.db import SessionLocal

    near = {"prefecture": "30"}   # few enough places that a halved score still makes the list
    top = client.get("/api/v1/rankings/trending", params=near).json()[0]
    with SessionLocal() as db:
        add = text("""INSERT INTO trend_scores (spot_id, score_date, trend_score, growth_score, engagement_score, recency_score,
                      seasonality_score, source_diversity_score, novelty_score, data_confidence_score, sample_size, is_reference)
                      SELECT spot_id, score_date - CAST(:ago AS int), 0, 0, 0, 0, 0, 0, 0, 0, 0, true FROM trend_scores
                      WHERE spot_id = :id AND score_date = (SELECT max(score_date) FROM trend_scores)""")
        for ago in (3, 20, 40):
            db.execute(add, {"id": top["id"], "ago": ago})
        db.commit()
    try:
        def score(period):
            items = client.get("/api/v1/rankings/trending", params={"limit": 100, "period": period, **near}).json()
            found = next(i for i in items if i["id"] == top["id"])
            assert found["score_date"] == top["score_date"]
            return found["trend_score"]

        assert score("day") == top["trend_score"]
        assert score("week") == pytest.approx(top["trend_score"] / 2, abs=0.01)
        assert score("month") == pytest.approx(top["trend_score"] / 3, abs=0.01)
    finally:
        with SessionLocal() as db:
            db.execute(text("DELETE FROM trend_scores WHERE spot_id = :id AND trend_score = 0"), {"id": top["id"]})
            db.commit()


def test_facets_match_the_filters(client):
    facets = client.get("/api/v1/spots/facets").json()
    assert facets["total"] >= facets["with_budget"] > 0
    for field, param in (("prefectures", "prefecture"), ("categories", "category"),
                         ("travel_types", "travel_type"), ("themes", "theme"), ("foods", "food"),
                         ("transports", "transport")):
        assert facets[field]
        for f in facets[field]:
            rows = client.get("/api/v1/spots/pins", params={param: f["value"]}).json()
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


@pytest.fixture()
def admin(client):
    from functools import partial

    return partial(client.request, headers={"X-Admin-Key": os.environ["ADMIN_API_KEY"]})


def _run_collector_and_worker():
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    env = {**os.environ, "RUN_MODE": "once", "COLLECTOR_DISABLE_NETWORK": "1"}
    for service in ("collector", "worker"):
        subprocess.run([sys.executable, "main.py"], cwd=root / service, env=env, check=True, capture_output=True)


def test_hidden_spot_cannot_be_seen_anywhere(client, admin):
    spot = client.get("/api/v1/spots?limit=1").json()[0]["id"]
    url = f"/api/v1/admin/spots/{spot}"
    try:
        assert admin("PATCH", url, json={"status": "hidden"}).status_code == 200
        for path in ("", "/analysis", "/similar"):
            assert client.get(f"/api/v1/spots/{spot}{path}").status_code == 404
        assert client.post("/api/v1/content/wechat", json={"spot_id": spot}).status_code == 404
        assert all(s["id"] != spot for s in client.get("/api/v1/spots?limit=200").json())
        assert admin("GET", url).json()["status"] == "hidden"  # still editable
        listed = admin("GET", "/api/v1/admin/spots?status=hidden").json()
        assert spot in [s["id"] for s in listed["items"]]
    finally:
        admin("PATCH", url, json={"status": "published"})
    assert client.get(f"/api/v1/spots/{spot}").status_code == 200


def test_edit_survives_collection_and_unlock_undoes_it(client, admin):
    _run_collector_and_worker()  # a spot unlocked earlier must be back to its source first
    item = next(s for s in admin("GET", "/api/v1/admin/spots?limit=200").json()["items"]
                if s["source_key"] and not s["locked"])
    url = f"/api/v1/admin/spots/{item['id']}"
    before = admin("GET", url).json()
    r = admin("PATCH", url, json={"name": "編集した名前", "estimated_budget_min": 100, "estimated_budget_max": 200,
                                  "analysis": {"summary": "編集した要約", "tags": ["穴場"]}})
    assert r.json()["updated"] == ["analysis.summary", "analysis.tags", "estimated_budget_max",
                                   "estimated_budget_min", "name"]
    _run_collector_and_worker()
    shown = client.get(f"/api/v1/spots/{item['id']}").json()
    assert (shown["name"], shown["ai_summary"], shown["tags"]) == ("編集した名前", "編集した要約", ["穴場"])
    assert shown["estimated_budget_min"] == 100

    assert admin("POST", f"{url}/unlock").json()["unlocked"] is True
    _run_collector_and_worker()
    after = admin("GET", url).json()
    assert after["name"] == before["name"] and after["locked"] is False
    assert after["analysis"]["summary"] == before["analysis"]["summary"]
    assert after["analysis"]["reviewed"] is False
    actions = [a["action"] for a in admin("GET", "/api/v1/admin/audit-log").json() if a["entity_id"] == item["id"]]
    assert {"spot.edit", "spot.unlock"} <= set(actions)


@pytest.mark.parametrize("body", [
    {}, {"status": "nonsense"}, {"name": "  "}, {"name": None}, {"official_url": "javascript:alert(1)"},
    {"locked": False}, {"estimated_budget_min": -1}, {"estimated_budget_min": 900, "estimated_budget_max": 100},
    {"analysis": {}}, {"analysis": {"tags": None}}, {"analysis": {"travel_types": ["alien"]}},
])
def test_spot_edit_rejects_bad_values(admin, body):
    item = admin("GET", "/api/v1/admin/spots?limit=1").json()["items"][0]["id"]
    before = admin("GET", f"/api/v1/admin/spots/{item}").json()
    assert admin("PATCH", f"/api/v1/admin/spots/{item}", json=body).status_code == 422
    assert admin("GET", f"/api/v1/admin/spots/{item}").json() == before


def test_spot_edit_can_clear_a_field(admin):
    item = next(s for s in admin("GET", "/api/v1/admin/spots?q=清水寺").json()["items"] if not s["source_key"])
    url = f"/api/v1/admin/spots/{item['id']}"
    before = admin("GET", url).json()
    admin("PATCH", url, json={"description": None})
    assert admin("GET", url).json()["description"] is None
    admin("PATCH", url, json={"description": before["description"]})


def test_event_editing(client, admin):
    item = admin("GET", "/api/v1/admin/events?q=天神").json()["items"][0]
    url = f"/api/v1/admin/events/{item['id']}"
    before = admin("GET", url).json()
    assert admin("PATCH", url, json={"venue": "新会場", "start_at": "2999-01-01", "end_at": "2999-01-02"}).status_code == 200
    shown = next(e for e in client.get("/api/v1/events?upcoming=true&limit=200").json() if e["id"] == item["id"])
    assert (shown["venue"], shown["start_at"], shown["end_at"]) == ("新会場", "2999-01-01", "2999-01-02")
    assert admin("PATCH", url, json={"end_at": "2998-01-01"}).status_code == 422
    admin("PATCH", url, json={"status": "hidden"})
    assert all(e["id"] != item["id"] for e in client.get("/api/v1/events?limit=200").json())
    admin("PATCH", url, json={k: before[k] for k in ("status", "venue", "start_at", "end_at")})
    assert admin("GET", url).json()["locked"] is True
    admin("POST", f"{url}/unlock")
    assert admin("GET", url).json()["locked"] is False


def test_draft_review(client, admin):
    spot = client.get("/api/v1/spots?limit=1").json()[0]["id"]
    admin("POST", f"/api/v1/content/drafts/{spot}/wechat/review", json={"approve": False})  # from an earlier run
    client.post("/api/v1/content/chinese", json={"spot_id": spot})
    mine = [d for d in admin("GET", "/api/v1/admin/drafts?status=draft").json()["items"] if d["spot_id"] == spot]
    assert {d["platform"] for d in mine} == {"xiaohongshu", "wechat", "video_script"} and mine[0]["body"]
    admin("POST", f"/api/v1/content/drafts/{spot}/wechat/review", json={"approve": True})
    approved = admin("GET", "/api/v1/admin/drafts?status=approved").json()["items"]
    assert (spot, "wechat") in [(d["spot_id"], d["platform"]) for d in approved]


def test_admin_search_treats_wildcards_literally(admin):
    everything = admin("GET", "/api/v1/admin/spots").json()["total"]
    assert everything > 0 and admin("GET", "/api/v1/admin/spots?q=%25").json()["total"] == 0
    assert 0 < admin("GET", "/api/v1/admin/spots?q=城").json()["total"] < everything
