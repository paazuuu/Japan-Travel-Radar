"""Restaurants from the towns, from OpenStreetMap, and from the bundled file."""

import os
import sys

import pytest

from test_db_api import client, pytestmark  # noqa: F401

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
AT = {"lat": 33.45, "lng": 135.77}   # nothing else is near


@pytest.fixture
def store():
    import psycopg

    sys.path.insert(0, os.path.join(ROOT, "collector"))
    import db
    from records import RawRecord

    conn = psycopg.connect(os.environ["DATABASE_URL"].replace("+psycopg", ""))
    prefectures = db.prefecture_map(conn)
    source = db.upsert_source(conn, source_type="test", source_name="test", source_url=None, license_note=None, collection_method="test")

    def put(key, name, **kw):
        extra = kw.pop("extra", {})
        rec = RawRecord(source_key=key, external_id=kw.pop("id", name), name=name, prefecture_code="30", extra=extra, **{**AT, **kw})
        return db.upsert_restaurant(conn, rec, source_id=source, tier=1, pref_map=prefectures)

    put.db, put.conn = db, conn
    yield put
    conn.rollback()
    conn.execute("DELETE FROM restaurants WHERE source_id = %s", (source,))
    conn.execute("DELETE FROM sources WHERE id = %s", (source,))
    conn.commit()
    conn.close()


def _there(client):  # noqa: F811
    return client.get("/api/v1/restaurants/nearby", params={**AT, "radius": 500}).json()


def test_no_invented_restaurants(client):  # noqa: F811
    everything = client.get("/api/v1/restaurants?limit=200").json()
    assert len(everything) > 100 and not [r["name"] for r in everything if "サンプル" in r["name"]]
    assert all(r["source_url"] and r["license_note"] for r in everything)


def test_a_town_and_openstreetmap_make_one_place(client, store):  # noqa: F811
    assert store("osm_restaurants", "松葉", id="node/1", official_url="https://a.jp", extra={"opening_hours": "11:00-20:00"}) == "inserted"
    assert store("facilities:t", "総本家にしんそば松葉", category="soba", description="にしんそばの元祖",
                 extra={"price": (1300, 1430), "price_text": "1,300円", "as_of": "2021-02-05"}) == "inserted"
    (r,) = _there(client)
    assert (r["name"], r["price_min"], r["official_url"], r["category"]) == ("総本家にしんそば松葉", 1300, "https://a.jp", "soba")
    assert r["hours_today"] == "11:00〜20:00" and r["prefecture"] == "和歌山県" and r["as_of"] == "2021-02-05"
    assert store("osm_restaurants", "松葉", id="node/1") == "known"
    assert store("osm_restaurants", "別の店", id="node/2") == "inserted"
    assert store.db.prune_restaurants(store.conn, "osm_restaurants", set()) == 1
    assert len(_there(client)) == 1


def test_an_edited_restaurant_is_left_alone(client, store):  # noqa: F811
    store("facilities:t", "食堂")
    store.conn.execute("UPDATE restaurants SET locked = true, price_min = 700 WHERE source_key = 'facilities:t'")
    store.conn.commit()
    assert store("facilities:t", "食堂", extra={"price": (900, 900)}) == "locked"
    assert store.db.prune_restaurants(store.conn, "facilities:t", set()) == 0
    assert _there(client)[0]["price_min"] == 700


def test_filters_and_their_choices(client):  # noqa: F811
    facets = client.get("/api/v1/restaurants/facets").json()
    assert facets["total"] >= facets["with_price"] > 0
    for f in facets["prefectures"]:
        rows = client.get(f"/api/v1/restaurants?limit=200&prefecture={f['value']}").json()
        assert len(rows) == min(f["count"], 200) and {r["prefecture"] for r in rows} == {f["label"]}
    for f in facets["kinds"]:
        param = "flag" if f["value"] in ("fish", "meat", "vegetarian") else "category"
        assert len(client.get(f"/api/v1/restaurants?limit=200&{param}={f['value']}").json()) == min(f["count"], 200)
    cheap = client.get("/api/v1/restaurants?limit=200&max_price=1000").json()
    assert cheap and all(r["price_min"] <= 1000 for r in cheap)
    pages = [r["id"] for o in (0, 20, 40) for r in client.get(f"/api/v1/restaurants?limit=20&offset={o}").json()]
    assert len(set(pages)) == 60
    assert client.get("/api/v1/restaurants?flag=x").status_code == 422


def _lunch(client, **body):  # noqa: F811
    plan = client.post("/api/v1/planner/generate", json={"origin": "京都", "budget": None, "purpose": "歴史", **body}).json()
    return plan, [i for i in plan["items"] if i["kind"] == "meal"]


def test_lunch_keeps_to_its_budget(client):  # noqa: F811
    for budget in (800, 1500, 5000):
        plan, meals = _lunch(client, meal_budget=budget, days=2, party_size=2)
        assert meals and all(m["estimated_cost"] <= 2 * budget for m in meals)
        for m in meals:
            if m["restaurant_id"]:
                r = client.get(f"/api/v1/restaurants/{m['restaurant_id']}").json()
                assert r["category"] not in ("cafe", "sweets") and m["cost_assumed"] == (r["price_min"] is None)
    assert _lunch(client, food="湯豆腐", meal_budget=5000)[1][0]["restaurant_id"]
    assert client.post("/api/v1/planner/generate", json={"meal_budget": 10}).status_code == 422


def test_lunch_is_planned_where_no_restaurant_is_known(client):  # noqa: F811
    plan, meals = _lunch(client, origin="和歌山", max_spots=1, transport="walk", party_size=2, purpose=None)
    assert [(m["restaurant_id"], m["cost_assumed"], m["estimated_cost"]) for m in meals] == [(None, True, 3000)]
    assert "の近くで" in meals[0]["label"] and "昼食の時間と予算だけ" in plan["summary"]
