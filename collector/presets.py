"""The restaurants that come with the site.

`sources/data/restaurants.json` holds what `bodik_facilities` found in the
municipal lists (CC BY 4.0, credited in every record), so that a new site has
real places to eat before the first collection, or without a network. A list
that has been collected since is left alone.

Refresh the file from the current lists: python presets.py
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict

import db as dbmod
from records import RawRecord

FILE = os.path.join(os.path.dirname(__file__), "sources", "data", "restaurants.json")
_FIELDS = ("source_key", "external_id", "name", "url", "description", "lat", "lng", "category", "prefecture_code",
           "official_url", "license_note", "extra")


def read() -> list[RawRecord]:
    with open(FILE, encoding="utf-8") as fh:
        return [RawRecord(**row) for row in json.load(fh)]


def write(records: list[RawRecord]) -> None:
    rows = [{k: v for k, v in asdict(r).items() if k in _FIELDS and v is not None} for r in records]
    for row in rows:
        row["extra"] = {k: v for k, v in row["extra"].items() if v is not None}
    with open(FILE, "w", encoding="utf-8") as fh:
        fh.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")


def load_presets(conn, pref_map: dict[str, str]) -> int:
    from sources.bodik_facilities import BodikFacilitiesSource as Lists

    have = {key for (key,) in conn.execute("SELECT DISTINCT source_key FROM restaurants WHERE source_key IS NOT NULL")}
    new = [r for r in read() if r.source_key not in have]
    if not new:
        return 0
    source_id = dbmod.upsert_source(conn, source_type=Lists.source_type, source_name=Lists.name, source_url=Lists.source_url,
                                    license_note=Lists.license_note, collection_method=Lists.source_type)
    return sum(dbmod.upsert_restaurant(conn, r, source_id=source_id, tier=Lists.tier, pref_map=pref_map) == "inserted" for r in new)


if __name__ == "__main__":
    from sources.bodik_facilities import BodikFacilitiesSource

    source = BodikFacilitiesSource()
    found = source.fetch()
    if source.errors or not found:
        raise SystemExit(f"not written: {source.errors or 'nothing found'}")
    write(found)
    print(f"{len(found)} restaurants written")
