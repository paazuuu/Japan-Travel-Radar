"""Car parks next to places to eat."""

from test_db_api import client, pytestmark  # noqa: F401
from test_restaurants_db import AT, store  # noqa: F401


def _park(conn, name, north_m, **kw):
    conn.execute("INSERT INTO car_parks (name, kind, location, fee, source_url, license_note, as_of) VALUES (%s, %s, ST_SetSRID("
                 "ST_MakePoint(%s, %s), 4326)::geography, %s, 'https://a.jp', 'test', '2027-01-01')",
                 (name, kw.get("kind", "public"), AT["lng"], AT["lat"] + north_m / 111_000, kw.get("fee")))


def test_the_nearest_car_park_within_a_walk(client, store):  # noqa: F811
    store("facilities:t", "食べ放題の店", extra={"price": (1500, 1500), "buffet": True})
    store("facilities:t", "離れた店", lat=AT["lat"] - 0.02, extra={"price": (900, 900)})
    try:
        _park(store.conn, "遠い駐車場", 700)
        _park(store.conn, "近い駐車場", 300, kind="mall", fee="30分200円")
        store.conn.commit()

        def names(**query):
            found = client.get("/api/v1/restaurants", params={"prefecture": "30", "limit": 200, **query}).json()
            return [r["name"] for r in found if r["name"] in ("食べ放題の店", "離れた店")]

        rows = {r["name"]: r for r in client.get("/api/v1/restaurants?prefecture=30&limit=200").json()}
        near = rows["食べ放題の店"]["car_park"]
        assert (near["name"], near["kind"], near["fee"], round(near["distance_m"], -1)) == ("近い駐車場", "mall", "30分200円", 300)
        assert rows["離れた店"]["car_park"] is None
        assert names(car_park=True) == ["食べ放題の店"] == names(over_price=1000) == names(flag="buffet")
        assert names(max_price=1000) == ["離れた店"]

        far = f"{AT['lat'] - 0.02},{AT['lng']}"
        both = client.get("/api/v1/restaurants/car-parks", params={"at": [far, f"{AT['lat']},{AT['lng']}"]}).json()
        assert [p and p["name"] for p in both] == [None, "近い駐車場"]
        assert client.get("/api/v1/restaurants/car-parks?at=x").status_code == 422
    finally:
        store.conn.rollback()
        store.conn.execute("DELETE FROM car_parks WHERE source_url = 'https://a.jp'")
        store.conn.commit()
