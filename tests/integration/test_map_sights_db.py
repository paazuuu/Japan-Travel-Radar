"""Sites that already collected from the map get the bundled sights of Hyogo."""

import os
import sys

from test_db_api import pytestmark  # noqa: F401
from test_municipal_sights_db import _collect, _one, cleanup, conn  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "collector"))


class _Map:
    key = "test_map"
    name = "test sights"
    source_type = "opendata"
    tier = 2
    prunes = True

    def __init__(self, *records):
        self.records = records

    def fetch(self):
        from records import RawRecord

        return [RawRecord(source_key=self.key, external_id=i, name=n, url="https://example.jp", lat=lat, lng=lng, category="sightseeing",
                          prefecture_code="28", license_note="test", extra={"wikidata": q}) for i, n, lat, lng, q in self.records]


def test_the_map_adds_no_second_copy(conn, cleanup):  # noqa: F811
    import db
    import runner
    from sources.map_sights import FILE, MapSightsSource
    from sources.municipal_sights import read

    rows = [r for r in read(FILE)["sights"] if r["kind"] != "known"]
    known = db.load_known_keys(conn)
    # As in every collection, the bundled sights come first and tell their other names.
    for source in (MapSightsSource(), _Map(*((r["osm"], r["name"], r["lat"], r["lng"], r.get("wikidata")) for r in rows))):
        result = runner.run_source(conn, source, db.prefecture_map(conn), known)
    assert (result["fetched"], result["inserted"], result["errors"]) == (len(rows), 0, 0)


def test_a_place_that_closed_disappears_and_stays_away(conn, cleanup, monkeypatch):  # noqa: F811
    from sources import checked

    park, other = ("way/901", "試験遊園地", 34.61, 134.51, "Q900000001"), ("way/902", "試験展望台", 34.62, 134.52, None)
    assert _collect(conn, _Map(park, other))["inserted"] == 2
    monkeypatch.setattr(checked, "read", lambda: {"closed": [{"name": "試験遊園地", "wikidata": "Q900000001"}], "facts": []})
    for _ in range(2):
        _collect(conn, _Map(park, other))
        states = dict(conn.execute("SELECT name, status FROM spots WHERE source_key = 'test_map'").fetchall())
        assert states["試験展望台"] == "published" and states["試験遊園地"] != "published"


def test_a_checked_price_replaces_the_one_from_the_map(conn, cleanup):  # noqa: F811
    from facts import OSM, Fact, apply
    from sources import checked

    now = "SELECT estimated_budget_max, facts->'price'->>'source', opening_hours FROM spots WHERE name = '姫路城'"
    old = Fact(names=["姫路城"], lat=34.8394, lng=134.6939, source="map", url="u", priority=OSM, price=(1000, 1000), opening_hours="09:00-16:00")
    conn.execute("UPDATE spots SET estimated_budget_max = 1000, facts = facts || '{\"price\": {\"source\": \"map\"}}' WHERE name = '姫路城'")
    assert _one(conn, now) [:2] == (1000, "map")
    for _ in range(2):
        apply(conn, [*checked.facts(checked.read()), old], lambda files: {})
        assert _one(conn, now) == (2500, "姫路城公式サイト", "09:00-17:00; Dec 29-30 off")


def test_a_checked_website_replaces_the_old_one_from_the_map(conn):  # noqa: F811
    assert _one(conn, "SELECT official_url, facts->'website'->>'source' FROM spots WHERE name = '薬師寺'") == ("https://yakushiji.or.jp/", "薬師寺公式サイト")


def test_every_checked_place_is_found_and_shows_what_its_own_page_says(conn):  # noqa: F811
    from sources import checked

    for fact in checked.facts(checked.read()):
        found = conn.execute("""SELECT name, estimated_budget_min, estimated_budget_max, price_text, opening_hours, hours_note, facts
                                FROM spots WHERE status = 'published' AND name = ANY(%s)""", (fact.names,)).fetchall()
        assert len(found) == 1, (fact.names, [f["name"] if isinstance(f, dict) else f[0] for f in found])
        name, low, high, price_text, hours, note, origin = found[0]
        assert fact.price_text in (None, price_text) and (not fact.price or (low, high) == fact.price), name
        assert (fact.opening_hours is None or hours == fact.opening_hours) and (hours is None or fact.opening_hours is None or note == fact.hours_note), name
        shown = "price" if fact.price else "price_text" if fact.price_text else "hours"
        assert origin[shown]["url"] == fact.url, name
