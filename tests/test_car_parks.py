"""The bundled list of car parks, and how a restaurant's all-you-can-eat is read."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import car_parks  # noqa: E402
from food import infer_food  # noqa: E402


def test_every_car_park_has_a_source_and_a_place_in_kansai():
    data = car_parks.read()
    parks = car_parks.rows(data)
    assert len(parks) > 50 and len({p["name"] for p in parks}) == len(parks)
    for p in parks:
        assert p["kind"] in ("public", "mall") and 33.4 < p["lat"] < 35.8 and 134.2 < p["lng"] < 136.5, p["name"]
        assert p["license"] and p["source_url"].startswith("https://") and p["as_of"], p["name"]
    assert set(data["lists"]) == {p["list"] for p in data["car_parks"]}


def test_all_you_can_eat():
    assert infer_food(None, "焼肉食べ放題 たむら")["buffet"]
    assert not infer_food(None, "焼肉 たむら")["buffet"]
