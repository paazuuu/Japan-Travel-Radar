"""The texts about what a place means, in the API."""

from test_db_api import client, pytestmark  # noqa: F401


def test_places_to_learn_from(client):  # noqa: F811
    places = client.get("/api/v1/learn").json()
    assert len(places) >= 100
    assert sum(p["heritage"] for p in places) >= 35
    for p in places:
        assert p["charm"] and p["units"] and p["who"] and p["prefecture"], p["name"]


def test_a_spot_tells_what_it_means(client):  # noqa: F811
    listed = next(p for p in client.get("/api/v1/learn").json() if p["name"] == "東大寺")
    lesson = client.get(f"/api/v1/spots/{listed['id']}").json()["lesson"]
    assert "聖武天皇" in lesson["meaning"] and lesson["heritage"] and lesson["world"].startswith("世界文化遺産")
    assert lesson["units"][0]["label"] == "奈良時代" and lesson["sources"] and lesson["as_of"]
