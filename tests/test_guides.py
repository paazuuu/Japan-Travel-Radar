"""The bundled guides: what to see and do, and the story of a place."""

import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "collector"))

import guides  # noqa: E402

DATA = guides.read()
GUIDES = DATA["guides"]


def test_every_guide_names_its_sources_and_says_something():
    assert len(GUIDES) > 90 and len({g["name"] for g in GUIDES}) == len(GUIDES)
    for g in GUIDES:
        assert 33.4 < g["lat"] < 35.8 and 134.2 < g["lng"] < 136.5, g["name"]
        assert g["lead"] and (g.get("highlights") or g.get("activities")), g["name"]
        assert g["sources"] and all(re.match(r"https?://", s["url"]) and s["label"] for s in g["sources"]), g["name"]
        assert all(set(p) == {"name", "text"} and p["text"] for k in ("highlights", "activities") for p in g.get(k, [])), g["name"]
        assert bool(g.get("story")) == bool(g.get("story_en")), g["name"]  # the history in both languages or not at all


def test_every_topic_has_its_place_on_a_page():
    with open(os.path.join(ROOT, "frontend", "lib", "guides.ts"), encoding="utf-8") as fh:
        page = fh.read()
    shown = set(re.findall(r'\["(\w+:\w+)", "', page)) | set(re.findall(r'theme: "(\w+)", title: "[^"]+", about: "[^"]+",\n    topics: \[\],', page))
    assert shown == {t for g in GUIDES for t in g["topics"]}


def test_history_has_a_story():
    assert all(g.get("story") for g in GUIDES if "history" in g["topics"])


def test_every_guide_finds_a_bundled_place():
    """Those of the sample places (database/seeds) are in the checked facts too."""
    def rows(name):
        with open(os.path.join(ROOT, "collector", "sources", "data", name), encoding="utf-8") as fh:
            return json.load(fh)

    spots = [(r.get("shown", r["name"]), r["lat"], r["lng"]) for f in ("sights.json", "sights_osm.json") for r in rows(f)["sights"]]
    spots += [(r["name"], r["lat"], r["lng"]) for f in ("tourism.json", "government.json") for r in rows(f)]
    spots += [(f["names"][0], f["lat"], f["lng"]) for f in rows("checked.json")["facts"]]
    found = guides.match(GUIDES, [(str(i), *s) for i, s in enumerate(spots)])
    assert {g["name"] for g in GUIDES} == {g["name"] for g in found.values()}


def test_the_spot_of_the_same_name_comes_first():
    guide = [{"name": "東福寺", "lat": 34.9766, "lng": 135.7743}]
    near, far = ("a", "東福寺 通天橋", 34.9766, 135.7743), ("b", "東福寺", 34.9790, 135.7743)
    assert list(guides.match(guide, [near, far])) == ["b"]
    assert guides.match(guide, [("c", "東福寺", 34.5, 135.7743)]) == {}


def test_every_craft_says_what_it_costs_and_can_be_found_in_each_prefecture():
    places = [s for f in ("sights.json", "sights_osm.json")
              for s in json.load(open(os.path.join(ROOT, "collector/sources/data", f), encoding="utf-8"))["sights"]]
    sights = {s.get("shown", s["name"]): s["prefecture"] for s in places}
    crafts = [g for g in GUIDES if any(t.startswith("craft:") for t in g["topics"])]
    assert len(crafts) >= 24 and {sights[g["name"]] for g in crafts} == {"25", "26", "27", "28", "29", "30"}
    for g in crafts:
        assert any("円" in a["text"] for a in g["activities"]), g["name"]


def test_every_place_by_the_sea_says_what_it_costs():
    sea = [g for g in GUIDES if any(t.startswith("sea:") for t in g["topics"])]
    assert len(sea) >= 30 and sum("sea:inn" in g["topics"] for g in sea) >= 3
    for g in sea:
        text = " ".join(a["text"] for a in g["activities"])
        assert "円" in text or "無料" in text or "料金" in " ".join(a["name"] for a in g["activities"]) or "料理代" in str(g["activities"]), g["name"]
