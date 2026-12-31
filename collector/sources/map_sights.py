"""Sights of Hyogo that come with the site (tier 2, no network needed).

Most towns of Hyogo publish no 観光施設一覧, so `data/sights_osm.json` holds
well-known places from OpenStreetMap, chosen by hand. The file is a separate
one because it is licensed differently: © OpenStreetMap contributors, ODbL 1.0.

The columns are those of `municipal_sights`; `osm` is the element on the map
and `ignore` names what the map has wrong.

Refresh the file from the current map (the choice of places stays):
    python -m sources.map_sights
"""

from __future__ import annotations

import os
from datetime import date

from sources.municipal_sights import MunicipalSightsSource, read, write
from sources.overpass import CREDIT, _query, ask, parse_facts, point

FILE = os.path.join(os.path.dirname(__file__), "data", "sights_osm.json")
_KEPT = ("list", "osm", "name", "shown", "kind", "prefecture", "ignore")


def rebuild(old: dict, elements: list[dict], today: date) -> tuple[dict, list[str]]:
    """`old` with what the map says now, and the names that are no longer on it."""
    found = {f"{e['type']}/{e['id']}": e for e in elements}
    lists = {"osm": {"credit": CREDIT, "page": "https://www.openstreetmap.org", "as_of": today.isoformat()}}
    rows, missing = [], []
    for row in old["sights"]:
        element = found.get(row["osm"])
        if element is None or (where := point(element)) is None:
            missing.append(row["name"])
            continue
        fact = next(iter(parse_facts([element])), None)
        new = {**{k: row[k] for k in _KEPT if k in row}, "name": element["tags"]["name"],
               "lat": round(where[0], 6), "lng": round(where[1], 6)}
        if qid := element["tags"].get("wikidata"):
            new["wikidata"] = qid
        for key in ("price", "opening_hours", "official_url") if fact else ():
            if key not in row.get("ignore", ()) and (value := getattr(fact, key)) is not None:
                new[key] = value
        rows.append(new)
    return {"lists": lists, "sights": rows}, missing


class MapSightsSource(MunicipalSightsSource):
    key = "map_sights"
    name = "OpenStreetMap から選んだ兵庫県の観光地（同梱）"
    tier = 2
    source_url = "https://www.openstreetmap.org/copyright"
    license_note = CREDIT
    file = FILE


def main() -> None:
    data, missing = rebuild(read(FILE), ask(_query("兵庫県")), date.today())
    if missing:
        raise SystemExit(f"not written, no longer on the map: {missing}")
    write(data, FILE)
    print(f"{len(data['sights'])} sights written")


if __name__ == "__main__":
    main()
