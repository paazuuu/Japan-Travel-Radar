"""The cycling routes in the API, with what lies on the way and the file for a bike computer."""

from xml.etree import ElementTree

from test_db_api import client, pytestmark  # noqa: F401


def test_routes_and_views_are_listed(client):  # noqa: F811
    data = client.get("/api/v1/rides").json()
    assert len(data["rides"]) >= 30 and len(data["views"]) >= 20 and data["as_of"]
    assert data["rides"][0]["id"] == "biwaichi" and "line" not in data["rides"][0]
    assert all(v["why"] and v["rides"] for v in data["views"])
    assert next(v for v in data["views"] if v["name"].startswith("流れ橋"))["care"]


def test_sights_come_in_riding_order(client):  # noqa: F811
    ride = client.get("/api/v1/rides/biwaichi").json()
    km = [s["km"] for s in ride["spots"]]
    assert len(km) > 5 and km == sorted(km) and 0 <= km[0] and km[-1] <= 198
    at = {s["name"]: s["km"] for s in ride["spots"]}
    assert 60 < at["彦根城"] < 75 if "彦根城" in at else True
    assert all(s["off_m"] <= 600 for s in ride["spots"] + ride["food"])
    other = client.get("/api/v1/rides/nara-heritage").json()
    stops = [s["stop"] for s in other["spots"]]
    assert other["line"] is None and stops and stops == sorted(stops) and all(s["km"] is None for s in other["spots"])


def test_gpx_only_where_there_is_a_line(client):  # noqa: F811
    res = client.get("/api/v1/rides/awaichi.gpx")
    assert res.status_code == 200 and "attachment" in res.headers["content-disposition"]
    root = ElementTree.fromstring(res.content)
    ns = {"g": "http://www.topografix.com/GPX/1/1"}
    assert len(root.findall(".//g:trkpt", ns)) > 500 and len(root.findall("g:wpt", ns)) > 5
    assert client.get("/api/v1/rides/nara-horyuji.gpx").status_code == 404
    assert client.get("/api/v1/rides/none").status_code == 404
