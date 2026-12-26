"""Well-known places from Wikidata (real data, tier 1, CC0).

For each Kansai prefecture: the places to visit that Wikipedia covers in the most
languages, with coordinates, other names, website and photo. "Places to visit" is
decided by what Wikidata says a thing is (temple, castle, museum, waterfall…).

Three small queries per prefecture instead of one large one, which the public
service cuts off after a minute. Failures are recorded, never raised.
"""

from __future__ import annotations

import os
import re

from facts import OTHER_NAMES, WIKIDATA, Fact
from polite import error_type, request_json
from records import RawRecord
from sources.base import SourceAdapter
from sources.commons import file_name

DEFAULT_ENDPOINT = "https://query.wikidata.org/sparql"
PREFECTURES = {"27": "Q122723", "26": "Q120730", "28": "Q130290", "29": "Q131287", "25": "Q131358", "30": "Q131314"}
PER_PREFECTURE = 120
_MIN_LANGUAGES = 3
CREDIT = "Wikidata, CC0 1.0"

# What a place can be -> our category and kind. The first that fits wins.
KINDS: dict[str, tuple[str, str]] = {
    "Q2281788": ("sightseeing", "aquarium"), "Q43501": ("sightseeing", "zoo"),
    "Q194195": ("sightseeing", "theme_park"), "Q23413": ("sightseeing", "castle"),
    "Q845945": ("sightseeing", "shrine"), "Q5393308": ("sightseeing", "temple"),
    "Q33506": ("culture", "museum"), "Q177380": ("onsen", "onsen"),
    "Q1440300": ("sightseeing", "viewpoint"), "Q6017969": ("sightseeing", "viewpoint"),
    "Q34038": ("nature", "waterfall"), "Q40080": ("nature", "beach"), "Q23397": ("nature", "lake"),
    "Q35509": ("nature", "cave"), "Q23442": ("nature", "island"), "Q8502": ("nature", "peak"),
    "Q1107656": ("nature", "garden"), "Q22698": ("nature", "park"),
    "Q39715": ("sightseeing", "lighthouse"), "Q839954": ("sightseeing", "ruins"),
    "Q570116": ("sightseeing", "attraction"),
}
# …unless it is one of these: gone, or not somewhere to visit.
_NOT_A_PLACE_TO_VISIT = {"Q3917681", "Q16917", "Q3914", "Q3918", "Q55488", "Q19860854"}  # embassy, hospital, schools, station, lost building


def _ids(ids) -> str:
    return " ".join(f"wd:{i}" for i in ids)


def places_query(prefecture: str) -> str:
    return f"""
SELECT ?item ?links (GROUP_CONCAT(DISTINCT STRAFTER(STR(?type), "entity/"); separator=" ") AS ?types) WHERE {{
  ?item wdt:P131+ wd:{prefecture} ; wdt:P625 [] ; wikibase:sitelinks ?links ; wdt:P31 ?type .
  FILTER(?links >= {_MIN_LANGUAGES})
}} GROUP BY ?item ?links ORDER BY DESC(?links) ?item"""


def kinds_query(types) -> str:
    wanted = [*KINDS, *sorted(_NOT_A_PLACE_TO_VISIT)]
    return f"SELECT ?type ?kind WHERE {{ VALUES ?type {{ {_ids(types)} }} VALUES ?kind {{ {_ids(wanted)} }} ?type wdt:P279* ?kind }}"


def details_query(items) -> str:
    return f"""
SELECT ?item ?name ?lat ?lng (SAMPLE(?img) AS ?image) (SAMPLE(?web) AS ?site) (SAMPLE(?text) AS ?about)
       (GROUP_CONCAT(DISTINCT ?alias; separator="|") AS ?aliases) WHERE {{
  VALUES ?item {{ {_ids(items)} }}
  ?item p:P625/psv:P625 [ wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lng ] ; rdfs:label ?name .
  FILTER(lang(?name) = "ja")
  FILTER NOT EXISTS {{ ?item wdt:P576 [] }}
  OPTIONAL {{ ?item wdt:P18 ?img }}
  OPTIONAL {{ ?item wdt:P856 ?web }}
  OPTIONAL {{ ?item schema:description ?text FILTER(lang(?text) = "ja") }}
  OPTIONAL {{ ?item skos:altLabel ?alias FILTER(lang(?alias) = "ja") }}
}} GROUP BY ?item ?name ?lat ?lng"""


def _rows(payload: dict) -> list[dict[str, str]]:
    return [{k: v["value"] for k, v in b.items()} for b in payload["results"]["bindings"]]


def _qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def pick_places(places: list[dict], kinds: list[dict]) -> dict[str, tuple[str, int]]:
    """{item: (what it is, languages)} for the best-known places to visit (pure)."""
    is_a: dict[str, set[str]] = {}
    for row in kinds:
        is_a.setdefault(_qid(row["type"]), set()).add(_qid(row["kind"]))
    out: dict[str, tuple[str, int]] = {}
    for row in places:
        kind_ids = set().union(*(is_a.get(t, set()) for t in row["types"].split()))
        kind = next((k for k in KINDS if k in kind_ids), None)
        if kind and not kind_ids & _NOT_A_PLACE_TO_VISIT and len(out) < PER_PREFECTURE:
            out[_qid(row["item"])] = (kind, int(row["links"]))
    return out


def parse_details(rows: list[dict], picked: dict[str, tuple[str, int]],
                  prefecture_code: str) -> tuple[list[RawRecord], list[Fact]]:
    """Records and facts of the picked places, best known first (pure)."""
    records, facts, seen = [], [], set()
    for row in sorted(rows, key=lambda r: -picked[_qid(r["item"])][1]):
        qid, name = _qid(row["item"]), row["name"].strip()
        if qid in seen or not name:  # two coordinates give two rows
            continue
        seen.add(qid)
        kind, fame = picked[qid]
        category, subcategory = KINDS[kind]
        aliases = [a for a in row.get("aliases", "").split("|") if a and a != name]
        # Chinese-only and romanised names do not help Japanese readers.
        shown = [a for a in aliases if re.search(r"[ぁ-ヺ一-鿿]", a)][:3]
        about = row.get("about", "").strip()
        description = "。".join(p for p in (about, f"{OTHER_NAMES}{'、'.join(shown)}" if shown else "") if p) or None
        lat, lng = float(row["lat"]), float(row["lng"])
        site = row.get("site")
        page = f"https://www.wikidata.org/wiki/{qid}"
        records.append(RawRecord(
            source_key="wikidata", external_id=qid, name=name, url=page, description=description,
            lat=lat, lng=lng, category=category, subcategory=subcategory,
            prefecture_code=prefecture_code, official_url=site, license_note=CREDIT,
            extra={"wikidata": qid, "aliases": aliases},
        ))
        facts.append(Fact(names=[name, *aliases], lat=lat, lng=lng, source=CREDIT, url=page, priority=WIKIDATA,
                          wikidata_id=qid, official_url=site, photo=file_name(row.get("image")), fame=fame))
    return records, facts


class WikidataSource(SourceAdapter):
    key = "wikidata"
    name = "Wikidata (SPARQL)"
    source_type = "opendata"
    tier = 1
    source_url = "https://www.wikidata.org/"
    license_note = CREDIT

    def __init__(self) -> None:
        self.endpoint = os.environ.get("WIKIDATA_URL") or DEFAULT_ENDPOINT
        self.disabled = os.environ.get("COLLECTOR_DISABLE_NETWORK") == "1"
        self.errors: list[tuple[str, str]] = []
        self.facts: list[Fact] = []

    def _ask(self, query: str) -> list[dict]:
        return _rows(request_json("POST", self.endpoint, data={"query": query},
                                  headers={"Accept": "application/sparql-results+json"}))

    def fetch(self) -> list[RawRecord]:
        records: list[RawRecord] = []
        for code, prefecture in () if self.disabled else PREFECTURES.items():
            try:
                places = self._ask(places_query(prefecture))
                types = sorted({t for p in places for t in p["types"].split()})
                picked = pick_places(places, self._ask(kinds_query(types))) if types else {}
                if not picked:
                    self.errors.append(("parse", f"wikidata {code}: no places found"))
                    continue
                found, facts = parse_details(self._ask(details_query(picked)), picked, code)
            except Exception as exc:  # noqa: BLE001
                self.errors.append((error_type(exc), f"wikidata {code}: {exc}"))
                continue
            records += found
            self.facts += facts
        return records
