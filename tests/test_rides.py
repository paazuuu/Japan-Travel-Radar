"""The cycling routes: facts with a page behind them, and lines only where an official one exists."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import pages  # noqa: E402
import rides  # noqa: E402

DATA = rides.read()
ROUTES, VIEWS = DATA["rides"], DATA["views"]


def test_every_route_says_what_a_rider_needs():
    assert len({r["id"] for r in ROUTES}) == len(ROUTES) >= 30
    for r in ROUTES:
        assert r["page"].startswith("https://") and r["credit"] and r["about"] and r["start"], r["id"]
        assert 0 < r["km"] < 400 and r["level"] in rides.LEVELS and r["shape"] in ("loop", "oneway", "many"), r["id"]
        assert len(r["stops"]) >= 2 and set(r["prefs"]) <= {"25", "26", "27", "28", "29", "30"}, r["id"]
        for s in r["stops"]:
            assert "lat" not in s or (33.4 < s["lat"] < 35.8 and 134.2 < s["lng"] < 136.5), (r["id"], s["name"])


def test_the_official_lines_are_whole():
    for id_, km in (("biwaichi", 197), ("awaichi", 150)):
        r = next(r for r in ROUTES if r["id"] == id_)
        line = rides.decode(r["line"])
        metres = sum(pages_distance(a, b) for a, b in zip(line, line[1:]))
        assert abs(metres / 1000 - km) < 3 and pages_distance(line[0], line[-1]) < 100
        assert r["profile"][0][0] == 0 and abs(r["profile"][-1][0] - km) <= 1
        assert rides.wkt(r).startswith("LINESTRING(13")
    assert [r["id"] for r in ROUTES if r.get("line")] == ["biwaichi", "awaichi"]


def pages_distance(a, b):
    from facts import _haversine_m
    return _haversine_m(*a, *b)


def test_a_view_names_a_reason_and_its_routes():
    ids = {r["id"] for r in ROUTES}
    assert {v["kind"] for v in VIEWS} == {"carfree", "far", "stop"}
    for v in VIEWS:
        assert v["why"] and v["text"] and v["page"].startswith("https://") and v["rides"] and set(v["rides"]) <= ids, v["name"]
        assert v["kind"] != "far" or v.get("station_km", 99) >= 3, v["name"]


def test_points_and_pages():
    assert rides.wkt({"stops": [{"name": "a"}, {"name": "b", "lat": 34.5, "lng": 135.5}]}) == "MULTIPOINT((135.5 34.5))"
    assert rides.wkt({"stops": [{"name": "a"}]}) is None
    assert {p["page"] for p in rides.pages()} == {e["page"] for e in ROUTES + VIEWS}
    assert pages.telling_lines("<p>旧道は冬のあいだ通行止め</p><p>湖がきれい</p>") == ["旧道は冬のあいだ通行止め"]


def test_the_table_for_people_is_up_to_date():
    with open(os.path.join(os.path.dirname(__file__), "..", "docs", "CHECKED_RIDES.md"), encoding="utf-8") as fh:
        assert fh.read() == rides.table(DATA), "cd collector && python rides.py > ../docs/CHECKED_RIDES.md"
