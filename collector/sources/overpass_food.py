"""OpenStreetMap restaurants via Overpass (real data, tier 2, ODbL).

Restaurants, cafes and fast food that state their opening hours, per Kansai
prefecture, the best described first. The `cuisine` tag becomes food attributes.
Writes to the restaurants table. Degrades like the spot Overpass source.
"""

from __future__ import annotations

import os

from facts import clean_hours
from polite import error_type
from records import RawRecord
from sources.base import SourceAdapter
from sources.overpass import CREDIT, KANSAI, _website, ask, point

PER_PREFECTURE = 300


def parse_restaurants(elements: list[dict], prefecture_code: str) -> list[RawRecord]:
    out: list[RawRecord] = []
    for el in elements:
        tags = el.get("tags") or {}
        name, where = tags.get("name"), point(el)
        if not name or where is None:
            continue
        cuisine = tags.get("cuisine") or tags.get("amenity") or ""
        cuisine += "".join(f";{diet}" for diet in ("vegetarian", "vegan") if tags.get(f"diet:{diet}") in ("yes", "only"))
        if tags.get("buffet") == "yes" or tags.get("self_service") == "buffet":
            cuisine += ";buffet"
        out.append(RawRecord(
            source_key="osm_restaurants",
            external_id=f"{el.get('type')}/{el.get('id')}",
            name=name,
            url=f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}",
            description=None,
            lat=where[0], lng=where[1],
            category=cuisine.replace(";", ","),
            prefecture_code=prefecture_code,
            official_url=_website(tags),
            license_note=CREDIT,
            extra={"opening_hours": clean_hours(tags.get("opening_hours"))},
        ))
    return out


def pick(elements: list[dict]) -> list[dict]:
    """The best described ones, without the chains found in every town."""
    def described(el: dict) -> int:
        return sum(k in el.get("tags", {}) for k in ("cuisine", "website", "phone", "name:en", "payment:cash"))

    local = [el for el in elements if not {"brand", "brand:wikidata"} & el.get("tags", {}).keys()]
    return sorted(local, key=lambda el: (-described(el), el["id"]))[:PER_PREFECTURE]


def _query(pref_name: str) -> str:
    return f"""
[out:json][timeout:90][maxsize:268435456];
area["name"="{pref_name}"]["admin_level"="4"]->.a;
nwr["amenity"~"^(restaurant|cafe|fast_food)$"]["name"]["opening_hours"](area.a);
out center;
""".strip()


class OverpassRestaurantSource(SourceAdapter):
    key = "osm_restaurants"
    name = "OpenStreetMap Restaurants (Overpass API)"
    source_type = "opendata"
    tier = 2
    writes_restaurants = True
    source_url = "https://www.openstreetmap.org/copyright"
    license_note = CREDIT

    def __init__(self) -> None:
        self.disabled = os.environ.get("COLLECTOR_DISABLE_NETWORK") == "1"
        self.errors: list[tuple[str, str]] = []
        self.complete: dict[str, set[str]] = {}

    def fetch(self) -> list[RawRecord]:
        records: list[RawRecord] = []
        for pref_name, code in () if self.disabled else KANSAI.items():
            try:
                records += parse_restaurants(pick(ask(_query(pref_name))), code)
            except Exception as exc:  # noqa: BLE001
                self.errors.append((error_type(exc), f"overpass-food {pref_name}: {exc}"))
        if records and not self.errors:  # every prefecture answered: what is missing has closed
            self.complete = {self.key: {r.external_id for r in records}}
        return records
