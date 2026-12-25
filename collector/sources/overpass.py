"""OpenStreetMap via the Overpass API (real data, tier 2).

License: © OpenStreetMap contributors, ODbL 1.0.

Asks, per Kansai prefecture, for sights that are noteworthy (they have a Wikidata
entry) or that say when they open or what they cost. Everything found serves as
facts about spots we already have; the sights with the most information also
become spots. Network and parse failures go to `self.errors`, never raised.
"""

from __future__ import annotations

import os

from facts import OSM, Fact, clean_hours, parse_charge
from polite import error_type, request_json
from records import RawRecord
from sources.base import SourceAdapter
from sources.commons import file_name

CREDIT = "© OpenStreetMap contributors, ODbL 1.0"
# Kansai prefectures: name (for Overpass area) -> JIS code (our prefectures.code)
KANSAI = {
    "大阪府": "27", "京都府": "26", "兵庫県": "28",
    "奈良県": "29", "滋賀県": "25", "和歌山県": "30",
}

DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
# Public servers are often busy, and some networks cannot reach the main one.
MIRROR = "https://overpass.private.coffee/api/interpreter"
SPOTS_PER_PREFECTURE = 100


def endpoints() -> list[str]:
    """OVERPASS_URL (comma separated); the usual server is backed by a mirror."""
    urls = [u.strip() for u in os.environ.get("OVERPASS_URL", "").split(",") if u.strip()] or [DEFAULT_ENDPOINT]
    return [*urls, MIRROR] if urls == [DEFAULT_ENDPOINT] else urls


def ask(query: str) -> list[dict]:
    # A "remark" says the server ran out of time or memory: the answer is cut short.
    return request_json("POST", endpoints(), data={"data": query}, tries=10, wait=20.0, timeout=170.0,
                        usable=lambda payload: "elements" in payload and not payload.get("remark"))["elements"]


def point(el: dict) -> tuple[float, float] | None:
    place = el if el.get("type") == "node" else el.get("center") or {}
    lat, lng = place.get("lat"), place.get("lon")
    return (float(lat), float(lng)) if lat is not None and lng is not None else None


def _category(tags: dict) -> tuple[str, str | None]:
    t = tags
    if t.get("historic") in {"castle", "castle_wall", "fort"}:
        return "sightseeing", "castle"
    if t.get("historic") in {"ruins", "archaeological_site"}:
        return "sightseeing", "ruins"
    if t.get("amenity") == "place_of_worship" or t.get("historic") in {"temple", "shrine"}:
        return "sightseeing", t.get("religion") or "temple"
    if t.get("tourism") in {"museum", "gallery", "artwork"}:
        return "culture", t.get("tourism")
    if t.get("tourism") in {"zoo", "aquarium", "theme_park"}:
        return "sightseeing", t.get("tourism")
    if t.get("tourism") == "viewpoint":
        return "sightseeing", "viewpoint"
    if t.get("natural") in {"peak", "waterfall", "beach", "bay", "cape"}:
        return "nature", t.get("natural")
    if t.get("leisure") == "park":
        return "nature", "park"
    if t.get("tourism") == "attraction":
        return "sightseeing", "attraction"
    return "sightseeing", t.get("tourism") or t.get("historic") or t.get("natural")


def parse_elements(elements: list[dict], prefecture_code: str) -> list[RawRecord]:
    """Convert Overpass JSON elements to RawRecords (pure; unit-tested)."""
    out: list[RawRecord] = []
    for el in elements:
        tags = el.get("tags") or {}
        name, where = tags.get("name"), point(el)
        if not name or where is None:
            continue
        category, subcategory = _category(tags)
        osm_url = f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}"
        out.append(RawRecord(
            source_key="osm_overpass",
            external_id=f"{el.get('type')}/{el.get('id')}",
            name=name,
            url=osm_url,
            description=tags.get("description:ja") or tags.get("description"),
            lat=where[0], lng=where[1],
            category=category, subcategory=subcategory,
            prefecture_code=prefecture_code,
            official_url=_website(tags),
            license_note=CREDIT,
            extra={"wikidata": tags.get("wikidata")},
        ))
    return out


def _website(tags: dict) -> str | None:
    url = tags.get("website") or tags.get("contact:website") or ""
    return url if url.startswith(("http://", "https://")) else None


def parse_facts(elements: list[dict]) -> list[Fact]:
    """What the elements say about hours, admission and photos (pure)."""
    out: list[Fact] = []
    for el in elements:
        tags = el.get("tags") or {}
        name, where = tags.get("name"), point(el)
        if not name or where is None:
            continue
        price = parse_charge(tags.get("fee"), tags.get("charge"))
        fact = Fact(
            names=[name, *(n for k in ("name:ja", "alt_name", "official_name") for n in tags.get(k, "").split(";") if n)],
            lat=where[0], lng=where[1], source=CREDIT, priority=OSM,
            url=f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}",
            wikidata_id=tags.get("wikidata"), price=price,
            opening_hours=clean_hours(tags.get("opening_hours")),
            official_url=_website(tags), photo=file_name(tags.get("wikimedia_commons")),
        )
        if fact.price or fact.opening_hours or fact.official_url or fact.photo:
            out.append(fact)
    return out


def _informative(el: dict) -> int:
    tags = el["tags"]
    return sum(2 if k in ("opening_hours", "fee", "charge") else 1
               for k in ("opening_hours", "fee", "charge", "website", "wikipedia", "wikidata", "tourism") if k in tags)


def pick_spots(elements: list[dict]) -> list[dict]:
    """The sights we know enough about to be worth a page of their own."""
    named = [el for el in elements if (el.get("tags") or {}).get("name") and _informative(el) >= 3
             # "attraction" marks the rides and enclosures inside a park or zoo
             and ("attraction" not in el["tags"] or "wikidata" in el["tags"])]
    return sorted(named, key=lambda el: (-_informative(el), el["id"]))[:SPOTS_PER_PREFECTURE]


_SIGHTS = {
    "tourism": "attraction|viewpoint|museum|gallery|zoo|aquarium|theme_park",
    "historic": "castle|ruins|archaeological_site|temple|shrine",
    "natural": "peak|waterfall|beach|cape|hot_spring",
    "leisure": "park|garden",
    "amenity": "place_of_worship",
}


def _query(pref_name: str) -> str:
    sights = "\n".join(
        f'  nwr["{key}"~"^({kinds})$"]["name"][~"^(wikidata|opening_hours|charge)$"~"."](area.a);'
        for key, kinds in _SIGHTS.items())
    return f"""
[out:json][timeout:150];
area["name"="{pref_name}"]["admin_level"="4"]->.a;
(
{sights}
);
out center;
""".strip()


class OverpassSource(SourceAdapter):
    key = "osm_overpass"
    name = "OpenStreetMap (Overpass API)"
    source_type = "opendata"
    tier = 2
    source_url = "https://www.openstreetmap.org/copyright"
    license_note = CREDIT

    def __init__(self) -> None:
        self.disabled = os.environ.get("COLLECTOR_DISABLE_NETWORK") == "1"
        self.errors: list[tuple[str, str]] = []
        self.facts: list[Fact] = []

    def fetch(self) -> list[RawRecord]:
        records: list[RawRecord] = []
        for pref_name, code in () if self.disabled else KANSAI.items():
            try:
                elements = ask(_query(pref_name))
                records += parse_elements(pick_spots(elements), code)
                self.facts += parse_facts(elements)
            except Exception as exc:  # noqa: BLE001
                self.errors.append((error_type(exc), f"overpass {pref_name}: {exc}"))
        # Only with every prefecture answered is a missing sight really gone. This
        # also clears the memorial stones that earlier versions collected.
        self.prunes = bool(records) and not self.errors
        return records
