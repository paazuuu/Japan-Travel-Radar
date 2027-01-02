"""The texts about what a place means: complete, sourced, and tied to the course of study."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import learn  # noqa: E402

DATA = learn.read()
ROOT = os.path.join(os.path.dirname(__file__), "..")


def test_every_place_is_told_in_full():
    assert len({p["name"] for p in DATA["places"]}) == len(DATA["places"]) >= 100
    for p in DATA["places"]:
        assert 33.4 < p["lat"] < 35.8 and 134.2 < p["lng"] < 136.5, p["name"]
        assert all(len(p[k]) >= 12 and not p[k].endswith("。") for k in ("meaning", "charm", "see")), p["name"]
        assert p["units"] and set(p["units"]) <= set(DATA["units"]) and p["who"] and set(p["who"]) <= set(DATA["who"]), p["name"]
        assert p["sources"] and all(s["label"] and s["url"].startswith("http") and "openstreetmap" not in s["url"] for s in p["sources"]), p["name"]


def test_world_heritage_has_its_list_behind_it():
    listed = [p for p in DATA["places"] if p["heritage"]]
    assert len(listed) >= 40
    for p in listed:
        assert "世界" in p["world"] and any("whc.unesco.org" in s["url"] or "asukamura.com" in s["url"] for s in p["sources"]), p["name"]
    # Put forward, not listed.
    assert next(p for p in DATA["places"] if p["name"] == "彦根城")["heritage"] is False


def test_units_are_used_and_name_the_course_of_study():
    assert {u for p in DATA["places"] for u in p["units"]} == set(DATA["units"])
    assert {w for p in DATA["places"] for w in p["who"]} == set(DATA["who"])
    assert all(u["url"].startswith("https://www.mext.go.jp/") and u["kind"] in ("era", "topic") for u in DATA["units"].values())


def test_the_page_offers_every_unit_and_reader():
    with open(os.path.join(ROOT, "frontend", "app", "learn", "page.tsx"), encoding="utf-8") as fh:
        page = fh.read()
    assert all(f'"{id_}"' in page for id_ in [*DATA["units"], *DATA["who"]])


def test_the_table_for_people_is_up_to_date():
    with open(os.path.join(ROOT, "docs", "LEARN.md"), encoding="utf-8") as fh:
        assert fh.read() == learn.table(DATA)
