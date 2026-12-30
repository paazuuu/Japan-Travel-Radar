"""Restaurant food inference + Overpass restaurant parsing (offline)."""

import os
import sys

COLLECTOR = os.path.join(os.path.dirname(__file__), "..", "collector")
sys.path.insert(0, COLLECTOR)

from food import infer_food  # noqa: E402
from sources import build_sources  # noqa: E402
from sources.overpass_food import parse_restaurants, pick  # noqa: E402


def test_infer_food_sushi_is_fish_and_seafood():
    f = infer_food("sushi;seafood", "海鮮寿司 なんば")
    assert f["fish"] and "寿司" in f["tags"] and "海鮮" in f["tags"]
    assert f["category"] == "sushi"


def test_infer_food_yakiniku_is_meat_local():
    f = infer_food("yakiniku", "焼肉 大阪")
    assert f["meat"] and "肉" in f["tags"]


def test_infer_food_ramen_is_noodles_local():
    f = infer_food("ramen", "和歌山ラーメン")
    assert "麺" in f["tags"] and f["local_specialty"] and f["category"] == "ramen"


def test_the_first_cuisine_is_the_main_one():
    assert infer_food("japanese;sushi", "X")["category"] == "japanese"
    assert infer_food("steak_house", "X")["category"] == "steak"
    assert infer_food("eel", "X")["fish"] and not infer_food("cafe", "FEEL EASY cafe")["fish"]
    assert not infer_food("japanese", "X")["local_specialty"]


def test_infer_food_unknown_defaults():
    f = infer_food(None, "レストラン")
    assert f["category"] == "restaurant"
    assert not any([f["fish"], f["meat"], f["vegetarian"], f["vegan"]])


def test_parse_restaurants_extracts_points():
    els = [
        {"type": "node", "id": 10, "lat": 34.66, "lon": 135.50,
         "tags": {"name": "かに料理", "amenity": "restaurant", "cuisine": "seafood"}},
        {"type": "node", "id": 11, "lat": 34.6, "lon": 135.5, "tags": {"amenity": "restaurant"}},  # no name
    ]
    recs = parse_restaurants(els, "27")
    assert [r.name for r in recs] == ["かに料理"]
    assert recs[0].url == "https://www.openstreetmap.org/node/10"
    assert recs[0].source_key == "osm_restaurants" and recs[0].prefecture_code == "27"


def test_restaurant_source_registered_as_writer():
    by_key = {s.key: s for s in build_sources()}
    assert "osm_restaurants" in by_key
    assert by_key["osm_restaurants"].writes_restaurants is True


def test_local_places_come_first_and_chains_are_left_out():
    def el(i, **tags):
        return {"type": "node", "id": i, "lat": 35.0, "lon": 135.7, "tags": {"name": str(i), "opening_hours": "11:00-20:00", **tags}}

    elements = [el(1), el(2, cuisine="ramen", website="https://example.jp"), el(3, cuisine="burger", brand="チェーン")]
    assert [e["id"] for e in pick(elements)] == [2, 1]
    assert parse_restaurants(pick(elements), "26")[0].extra["opening_hours"] == "11:00-20:00"


def test_vegetarian_is_only_claimed_when_stated():
    assert not infer_food("japanese", "おばんざい 湯葉")["vegetarian"]
    assert infer_food("vegan", "X")["vegetarian"]  # vegan food is vegetarian
    tags = {"name": "X", "opening_hours": "24/7", "cuisine": "ramen", "diet:vegan": "yes", "diet:vegetarian": "no"}
    (r,) = parse_restaurants([{"type": "node", "id": 1, "lat": 35.0, "lon": 135.7, "tags": tags}], "26")
    food = infer_food(r.category, r.name)
    assert food["vegan"] and food["category"] == "ramen"
