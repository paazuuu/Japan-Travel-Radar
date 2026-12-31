"""The checkup (scripts/check.sh, /admin) and what the planner goes for."""

import os
import sys

import pytest

from test_db_api import client, pytestmark  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))


@pytest.fixture
def db():
    from app.db import SessionLocal
    with SessionLocal() as session:
        yield session
        session.rollback()


def _by_name(checks):
    return {c["name"].split("（")[0]: c for c in checks}


def test_the_trip_the_project_was_made_for(db):
    from sqlalchemy import text

    from app import checkup
    saved = text("SELECT count(*) FROM travel_plans")
    before = db.execute(saved).scalar_one()
    checks = _by_name(checkup.run(db))
    assert checks["旅行プラン"]["state"] == "ok", checks["旅行プラン"]
    assert checks["分類と順位"]["state"] == "ok"
    assert db.execute(saved).scalar_one() == before  # trying it out leaves nothing behind


def test_a_failing_source_is_named_without_its_key(db):
    from sqlalchemy import text

    from app import checkup
    run = db.execute(text("INSERT INTO collector_runs (source_key, status, fetched, error_count, started_at) "
                          "VALUES ('test_source', 'success', 0, 1, now() + interval '1 second') RETURNING id")).scalar_one()
    db.execute(text("INSERT INTO collection_errors (run_id, source_key, error_type, message) "
                    "VALUES (:id, 'test_source', 'http', '403 for url: https://api.example/v3?key=SECRET')"), {"id": run})
    checks = checkup.run(db)
    found = _by_name(checks)["情報源: test_source"]
    assert found["state"] == "fix" and "https://api.example/v3" in found["detail"]
    assert "SECRET" not in checkup.report(checks)


def test_an_empty_site_is_told_what_to_do(db):
    from sqlalchemy import text

    from app import checkup
    for table in ("watched_pages", "collection_errors", "collector_runs", "backup_runs", "trend_scores", "restaurants", "spots"):
        db.execute(text(f"TRUNCATE {table} CASCADE"))
    checks = checkup.run(db)
    assert all(c["action"] for c in checks), checks
    assert {c["state"] for c in checks} <= {"wait", "fix"}
    db.execute(text("TRUNCATE prefectures CASCADE"))
    assert "seed.sh" in _by_name(checkup.run(db))["最初のデータ"]["action"]


def test_checkup_is_for_admins(client):  # noqa: F811
    assert client.get("/api/v1/admin/checkup").status_code == 401
    body = client.get("/api/v1/admin/checkup", headers={"X-Admin-Key": os.environ["ADMIN_API_KEY"]}).json()
    assert body["checks"] and "の点検結果" in body["report"]


def test_famous_places_come_before_those_with_more_tags(client, db):  # noqa: F811
    """A history museum is 歴史 and 文化, Kiyomizu-dera only 歴史: that does not make it the better trip."""
    from app.routers import planner
    from app.schemas import PlanRequest

    req = PlanRequest(origin="京都", purpose="歴史")
    spots = planner._candidate_spots(db, req, planner.ORIGINS["京都"], 60000)
    names = [s.name for s in spots]
    assert "大阪市立科学館" not in names[:names.index("清水寺")]
    items = client.post("/api/v1/planner/generate", json={"origin": "京都", "purpose": "歴史", "budget": 8000}).json()["items"]
    assert any(name in i["label"] for i in items for name in ("清水寺", "伏見稲荷大社", "金閣寺"))


@pytest.mark.parametrize("purpose, expected", [
    ("お寺", ("寺",)), ("神社", ("神社", "大社", "神宮")), ("お城", ("城",)), ("水族館", ("海遊館", "水族館")), ("竹林", ("竹林",)),
])
def test_a_kind_of_place_can_be_asked_for(client, db, purpose, expected):  # noqa: F811
    from app.routers import planner
    from app.schemas import PlanRequest

    first = next(s for s in planner._candidate_spots(db, PlanRequest(origin="大阪", purpose=purpose), planner.ORIGINS["大阪"], 60000))
    assert first.match and any(word in first.name for word in expected), first.name
