"""The sights of Hyogo chosen from the map, and what was checked by hand."""

import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import facts as F  # noqa: E402
from deduplicator import _haversine_m, match_key, place_key  # noqa: E402
from normalizer import normalize  # noqa: E402
from records import RawRecord  # noqa: E402
from sources import checked  # noqa: E402
from sources import map_sights as mp  # noqa: E402
from sources import municipal_sights as ms  # noqa: E402
from validator import validate  # noqa: E402


def test_the_file_is_complete_credited_and_within_hyogo():
    records = ms.to_records(ms.read(mp.FILE), mp.MapSightsSource.key)
    assert len(records) >= 140
    for r in records:
        assert 34.15 < r.lat < 35.68 and 134.25 < r.lng < 135.47 and r.prefecture_code == "28", r.name
        assert "ODbL" in r.license_note and r.url == f"https://www.openstreetmap.org/{r.external_id}"
        assert r.source_key == "map_sights" and validate(normalize(r, 2))[1] == "published"
    assert len({match_key(r.name) for r in records}) == len({r.external_id for r in records}) == len(records)
    hours = [f.opening_hours for f in ms.to_facts(ms.read(mp.FILE)) if f.opening_hours]
    assert len(hours) >= 30 and all(F.clean_hours(h) == h for h in hours)


def test_no_place_is_in_both_files():
    towns = ms.to_records(ms.read())
    both = [(a.name, b.name) for a in ms.to_records(ms.read(mp.FILE)) for b in towns
            if place_key(a.name) == place_key(b.name) and _haversine_m(a.lat, a.lng, b.lat, b.lng) < 1500]
    assert both == []


def test_refreshing_keeps_the_choice_and_leaves_out_what_the_map_has_wrong():
    old = {"lists": {}, "sights": [
        {"list": "osm", "osm": "way/1", "name": "城", "shown": "お城", "kind": "castle", "prefecture": "28", "ignore": ["price"], "price": [1, 1]},
        {"list": "osm", "osm": "node/2", "name": "閉まった館", "kind": "museum", "prefecture": "28"}]}
    elements = [{"type": "way", "id": 1, "center": {"lat": 34.8, "lon": 134.6}, "tags": {
        "name": "城", "charge": "1000 JPY", "fee": "yes", "opening_hours": "Mo-Su 09:00-16:00", "wikidata": "Q1"}}]
    new, missing = mp.rebuild(old, elements, date(2026, 12, 31))
    assert missing == ["閉まった館"] and new["lists"]["osm"]["as_of"] == "2026-12-31"
    assert new["sights"] == [{"list": "osm", "osm": "way/1", "name": "城", "shown": "お城", "kind": "castle", "prefecture": "28",
                              "ignore": ["price"], "lat": 34.8, "lng": 134.6, "wikidata": "Q1", "opening_hours": "Mo-Su 09:00-16:00"}]


def test_refreshing_the_town_lists_keeps_the_rows_of_other_lists():
    old = {"lists": {"p": {"credit": "町", "page": "p", "as_of": "2023-10-27", "fixed": True}},
           "sights": [{"list": "p", "name": "洞", "kind": "scenery", "prefecture": "28", "lat": 35.5, "lng": 134.8}]}
    assert ms.rebuild(old, []) == (old, [])


def test_closed_places_are_recognised_by_id_or_name():
    closed = [{"name": "遊園地", "wikidata": "Q7"}]

    def record(name, external_id, **extra):
        return RawRecord(source_key="x", external_id=external_id, name=name, url="u", extra=extra)

    assert checked.is_closed(record("遊園地", "way/1"), closed) and checked.is_closed(record("Park", "Q7"), closed)
    assert checked.is_closed(record("Park", "way/1", wikidata="Q7"), closed)
    assert not checked.is_closed(record("遊園地前公園", "way/2", wikidata=None), closed)
    names = {c["name"] for c in checked.read()["closed"]}
    assert not names & {r.name for r in ms.to_records(ms.read(mp.FILE))}
    assert all(c["wikidata"] and c["page"].startswith("https://") for c in checked.read()["closed"])
