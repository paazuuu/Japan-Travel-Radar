"""A site that has never reached the network, and one that has places already."""

import os
import sys

import pytest

from test_db_api import client, pytestmark  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "collector"))


@pytest.fixture
def conn():
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"].replace("+psycopg", "")) as c:
        yield c


def _one(conn, sql, *args):
    return conn.execute(sql, args).fetchone()


def _collect(conn, source):
    import db
    import runner

    return runner.run_source(conn, source, db.prefecture_map(conn), db.load_known_keys(conn))


@pytest.fixture
def cleanup(conn):
    yield
    conn.rollback()
    conn.execute("DELETE FROM spots WHERE source_key LIKE 'test_%%'")
    conn.execute("DELETE FROM raw_items WHERE source_id IN (SELECT id FROM sources WHERE source_name = 'test sights')")
    conn.execute("DELETE FROM collector_runs WHERE source_key LIKE 'test_%%'")
    conn.execute("DELETE FROM sources WHERE source_name = 'test sights'")
    conn.commit()


def test_enough_places_with_hours_in_every_prefecture(client, conn):  # noqa: F811
    rows = conn.execute("""
        SELECT p.code, count(*), count(opening_hours) FROM spots s JOIN prefectures p ON p.id = s.prefecture_id
        WHERE s.status = 'published' GROUP BY 1""").fetchall()
    assert len(rows) == 6 and sum(n for _, n, _ in rows) >= 200 and min(n for _, n, _ in rows) >= 15
    assert sum(h for *_, h in rows) >= 80
    twice = conn.execute("""
        SELECT a.name FROM spots a JOIN spots b ON a.id < b.id AND a.name = b.name AND ST_DWithin(a.location, b.location, 1500)
        WHERE a.status = 'published' AND b.status = 'published'""").fetchall()
    assert twice == []


def test_collecting_again_changes_nothing(conn):
    import runner
    from sources.municipal_sights import MunicipalSightsSource

    seen = "SELECT count(*), md5(string_agg(concat(name, opening_hours, price_text, description, updated_at), '|' ORDER BY id)) FROM spots"
    before = _one(conn, seen)
    source = MunicipalSightsSource()
    result = _collect(conn, source)
    assert (result["inserted"], result["updated"], result["pruned"], result["errors"]) == (0, 0, 0, 0)
    runner.add_facts(conn, source.bundled_facts, "bundled_facts")
    assert _one(conn, seen) == before


def test_the_same_place_under_its_formal_name_is_not_added_twice(conn, cleanup):
    import db
    import runner
    from records import RawRecord
    from sources.base import SourceAdapter
    from sources.municipal_sights import MunicipalSightsSource

    class Other(SourceAdapter):
        key, name, source_type, tier = "test_osm", "test sights", "test", 2

        def fetch(self):
            return [RawRecord(self.key, "a", "慈照寺", lat=35.0271, lng=135.7981, prefecture_code="26"),
                    RawRecord(self.key, "b", "名もない寺", lat=35.0271, lng=135.7981, prefecture_code="26")]

    known, prefectures = db.load_known_keys(conn), db.prefecture_map(conn)
    runner.run_source(conn, MunicipalSightsSource(), prefectures, known)
    result = runner.run_source(conn, Other(), prefectures, known)
    assert (result["inserted"], result["skipped"]) == (1, 1)


def test_checkup_is_content_without_a_network(conn):
    from app.checkup import _facts, _spots
    from app.db import SessionLocal

    with SessionLocal() as db:
        checks = [c for part in (_spots(db), _facts(db)) for c in (part if isinstance(part, list) else [part])]
    assert {c["state"] for c in checks} <= {"ok", "wait"}, checks


def test_hours_credit_the_town_and_say_how_old_they_are(client):  # noqa: F811
    spot_id = next(p["id"] for p in client.get("/api/v1/spots/pins").json() if p["name"] == "銀閣寺")
    spot = client.get(f"/api/v1/spots/{spot_id}").json()
    assert spot["hours_week"] and spot["estimated_budget_min"] == 500
    assert "京都府" in spot["facts"]["hours"]["source"] and spot["facts"]["hours"]["as_of"] < "2027"


@pytest.mark.parametrize("origin, purpose, within_km", [("奈良", "歴史", 15), ("和歌山", "歴史", 15), ("神戸", "歴史", 15), ("姫路", "歴史", 15), ("和歌山", "絶景", 25), ("京都", "お寺", 15),
                                                        ("近江八幡", "歴史", 20), ("彦根", "歴史", 25), ("白浜", "絶景", 40), ("紀伊勝浦", "絶景", 45)])
def test_a_day_trip_stays_in_the_area(client, origin, purpose, within_km):  # noqa: F811
    from app.planner.engine import haversine_m

    plan = client.post("/api/v1/planner/generate", json={"origin": origin, "purpose": purpose, "budget": 10000}).json()
    spots = [i for i in plan["items"] if i["kind"] == "spot"]
    home = plan["origin_lat"], plan["origin_lng"]
    assert len(spots) == 3 and max(haversine_m(*home, i["lat"], i["lng"]) for i in spots) < within_km * 1000, [i["label"] for i in spots]
