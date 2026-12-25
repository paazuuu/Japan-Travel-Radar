"""Real-data source parsers: Overpass + Wikidata (offline, no network).

Validates parsing against real-shaped API payloads and that the registry
includes the new sources. Live fetching runs in the docker deployment.
"""

import os
import sys

COLLECTOR = os.path.join(os.path.dirname(__file__), "..", "collector")
sys.path.insert(0, COLLECTOR)

from sources import build_sources  # noqa: E402
from sources.overpass import parse_elements, parse_facts, pick_spots  # noqa: E402
from sources import wikidata as wd  # noqa: E402


OVERPASS_SAMPLE = {
    "elements": [
        {"type": "node", "id": 1, "lat": 34.6873, "lon": 135.5259,
         "tags": {"name": "大阪城", "historic": "castle", "website": "https://osakacastle.net",
                  "wikimedia_commons": "File:Osaka Castle 02bs3200.jpg"}},
        {"type": "way", "id": 2, "center": {"lat": 34.6851, "lon": 135.843},
         "tags": {"name": "奈良公園", "leisure": "park"}},
        {"type": "node", "id": 3, "lat": 34.9, "lon": 135.7, "tags": {"tourism": "museum", "name": "博物館"}},
        {"type": "node", "id": 4, "lat": 34.9, "lon": 135.7, "tags": {"historic": "castle"}},  # no name -> skipped
        {"type": "node", "id": 5, "tags": {"name": "座標なし"}},  # no coords -> skipped
    ]
}

def test_overpass_parse_maps_category_and_skips_bad_rows():
    recs = parse_elements(OVERPASS_SAMPLE["elements"], "27")
    names = [r.name for r in recs]
    assert names == ["大阪城", "奈良公園", "博物館"]
    castle = next(r for r in recs if r.name == "大阪城")
    assert castle.category == "sightseeing" and castle.subcategory == "castle"
    assert castle.prefecture_code == "27"
    assert castle.external_id == "node/1"
    assert "ODbL" in (castle.license_note or "")
    assert castle.official_url == "https://osakacastle.net" and castle.url.endswith("node/1")
    assert castle.image_url is None  # a photo comes with its credit or not at all
    park = next(r for r in recs if r.name == "奈良公園")
    assert park.category == "nature" and (park.lat, park.lng) == (34.6851, 135.843)


def test_overpass_sights_with_information_are_picked():
    def el(i, **tags):
        return {"type": "node", "id": i, "lat": 35.0, "lon": 135.7, "tags": {k.replace("__", ":"): v for k, v in tags.items()}}

    elements = [
        el(1, name="石碑", historic="memorial"),
        el(2, name="寺", amenity="place_of_worship", wikidata="Q1", opening_hours="Mo-Su 09:00-17:00", fee="yes",
           charge="500 JPY", wikimedia_commons="File:Tera.jpg"),
        el(3, name="展望台", tourism="viewpoint", wikidata="Q2", wikipedia="ja:展望台"),
        el(4, wikidata="Q3", opening_hours="24/7", fee="no"),
    ]
    assert [e["id"] for e in pick_spots(elements)] == [2, 3]
    (fact,) = parse_facts(elements)
    assert (fact.price, fact.opening_hours, fact.photo, fact.wikidata_id) == (
        (500, 500), "Mo-Su 09:00-17:00", "Tera.jpg", "Q1")


def _uri(qid):
    return f"http://www.wikidata.org/entity/{qid}"


def test_wikidata_picks_places_to_visit_and_keeps_other_names():
    places = [{"item": _uri("Q1"), "links": "62", "types": "Q5393308 Q9"}, {"item": _uri("Q2"), "links": "40", "types": "Q55488"},
              {"item": _uri("Q3"), "links": "5", "types": "Q34038"}]
    kinds = [{"type": _uri("Q5393308"), "kind": _uri("Q5393308")}, {"type": _uri("Q9"), "kind": _uri("Q570116")},
             {"type": _uri("Q55488"), "kind": _uri("Q55488")}, {"type": _uri("Q55488"), "kind": _uri("Q570116")},
             {"type": _uri("Q34038"), "kind": _uri("Q34038")}]
    picked = wd.pick_places(places, kinds)
    assert picked == {"Q1": ("Q5393308", 62), "Q3": ("Q34038", 5)}  # the station is no sight
    row = {"item": _uri("Q1"), "name": "鹿苑寺", "lat": "35.0395", "lng": "135.7285", "about": "京都市の寺院",
           "aliases": "金閣寺|Kinkaku", "image": "http://commons.wikimedia.org/wiki/Special:FilePath/Kinkaku.jpg"}
    records, facts = wd.parse_details([{**row, "item": _uri("Q3"), "name": "滝", "aliases": ""}, row, row], picked, "26")
    assert [r.name for r in records] == ["鹿苑寺", "滝"]
    r, f = records[0], facts[0]
    assert (r.subcategory, r.prefecture_code, r.description) == ("temple", "26", "京都市の寺院。別名: 金閣寺")
    assert r.official_url is None and r.image_url is None and "CC0" in r.license_note
    assert (f.names, f.photo, f.fame) == (["鹿苑寺", "金閣寺", "Kinkaku"], "Kinkaku.jpg", 62)


def test_same_place_under_another_name_is_not_added_twice():
    from deduplicator import KnownKeys, is_known_place
    from records import RawRecord

    known = KnownKeys(hashes=set(), urls=set(), name_points=[("金閣寺", 35.0394, 135.7292)], wikidata_ids={"Q7"})
    here = dict(external_id="x", lat=35.042, lng=135.7285)
    assert is_known_place(RawRecord("wikidata", name="鹿苑寺", extra={"aliases": ["金閣寺"]}, **here), known)
    assert not is_known_place(RawRecord("wikidata", name="鹿苑寺", **here), known)
    assert is_known_place(RawRecord("osm_overpass", name="別", extra={"wikidata": "Q7"}, **here), known)


def test_registry_includes_real_sources():
    keys = {s.key for s in build_sources()}
    assert {"osm_overpass", "wikidata", "opendata_url", "bodik_facilities"} <= keys
    assert len(keys) >= 7
