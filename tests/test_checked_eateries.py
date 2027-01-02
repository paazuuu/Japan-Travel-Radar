"""The list of places to eat that were looked up one by one."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import checked_eateries  # noqa: E402
import pages  # noqa: E402
from food import infer_food  # noqa: E402

from app.hours import is_valid  # noqa: E402

DATA = checked_eateries.read()
EATERIES = DATA["eateries"]


def test_every_eatery_says_where_it_was_read():
    assert len(EATERIES) > 300
    for key in ("id", "name"):
        values = [e[key] for e in EATERIES]
        assert len(set(values)) == len(values), key
    for e in EATERIES:
        name = e["name"]
        assert e["page"].startswith("https://") and e["as_of"] >= "2022" and e["about"] and e["list"] in DATA["lists"], name
        assert e["pref"] in ("25", "26", "27", "28", "29", "30"), name
        assert "lat" not in e or (33.4 < e["lat"] < 35.8 and 134.2 < e["lng"] < 136.5), name
        assert "lat" in e or e["address"], name
        assert "hours" not in e or is_valid(e["hours"]), name
        assert ("price" in e) == ("price_text" in e) and ("price" not in e or 0 < e["price"][0] <= e["price"][1]), name
        assert ("parking" in e) == ("parking_text" in e) and e.get("parking") in (None, "own", "partner", "none"), name
        assert e["kind"] == "restaurant" or infer_food(e["kind"])["category"] != "restaurant", name
    assert {e["list"] for e in EATERIES} == set(DATA["lists"])


def test_each_prefecture_has_places_and_buffets():
    for code in ("25", "28", "29", "30"):
        assert sum(e["pref"] == code for e in EATERIES) > 50, code
        assert any(e.get("buffet") for e in EATERIES if e["pref"] == code), code


def test_a_salad_bar_is_not_all_you_can_eat():
    found = {r.name: r for r in checked_eateries.records(DATA)}
    assert found["ミモザキッチン"].extra["buffet"] is False and found["とれとれ亭"].extra["buffet"] is True


def test_the_table_for_people_is_up_to_date():
    path = os.path.join(os.path.dirname(__file__), "..", "docs", "CHECKED_EATERIES.md")
    with open(path, encoding="utf-8") as fh:
        assert fh.read() == checked_eateries.table(DATA), "cd collector && python checked_eateries.py > ../docs/CHECKED_EATERIES.md"


def test_their_pages_are_watched():
    class Connection:
        def execute(self, *_):
            return self

        def fetchall(self):
            return []

    found = pages.wanted(Connection(), {"facts": []}, EATERIES)
    assert set(found) == {e["page"] for e in EATERIES} and {p["kind"] for p in found.values()} == {"eatery"}
