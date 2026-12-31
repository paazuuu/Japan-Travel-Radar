"""Deduplication (04: 重複判定).

A new item is a duplicate when any of these hold:
  - its content_hash is already known
  - a known spot within 150 m has the same name, ignoring spacing/kana variants
  - it shares an official URL with a known spot AND that spot is plausibly the
    same place. A URL alone is not enough: municipal open data often gives every
    facility the city's home page.

Pure functions so they can be unit-tested without a DB; the runner supplies the
set of already-known keys pulled from the database.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import NamedTuple

from rapidfuzz import fuzz

from normalizer import normalize_name
from records import NormalizedSpot, RawRecord

# Grid cell in degrees; larger than the name-match radius anywhere in Japan, so
# a match is always in the same cell or one of its eight neighbours.
_CELL = 0.002
_URL_RADIUS_M = 1000.0
_URL_NAME_RATIO = 60.0

_IGNORED = re.compile(r"[\s・･]+")
_VARIANTS = str.maketrans({"ヶ": "ケ", "ヵ": "カ"})


class UrlOwner(NamedTuple):
    source_key: str | None
    name: str
    lat: float | None
    lng: float | None


def match_key(name: str) -> str:
    """Name reduced for comparison only (中央 公園 = 中央公園, 関ヶ原 = 関ケ原).

    Kept apart from normalize_name(), which feeds content_hash: changing that
    would make every stored spot look modified.
    """
    return _IGNORED.sub("", name).translate(_VARIANTS)


# 大阪城天守閣 = 大阪城, 元離宮二条城 = 二条城, 竹田城跡 = 竹田城: words that add no other place.
_AFFIXES = re.compile(r"^(?:元離宮|特別史跡|史跡|国宝|名勝|世界遺産)|(?:天守閣?|(?<=城)跡)$")


def place_key(name: str) -> str:
    """`match_key` for recognising a place under a slightly different name."""
    key = match_key(normalize_name(name))
    bare = _AFFIXES.sub("", key)
    return bare if len(bare) >= 3 else key


def _cell(lat: float, lng: float) -> tuple[int, int]:
    return math.floor(lat / _CELL), math.floor(lng / _CELL)


@dataclass
class KnownKeys:
    hashes: set[str]
    urls: set[str]
    # list of (name_normalized, lat, lng) for spatial-name matching
    name_points: list[tuple[str, float, float]]
    # existing (source_key, external_id) identities, joined by \x01
    ext_ids: set[str] = field(default_factory=set)
    # official URL -> the spots that use it
    url_owners: dict[str, list[UrlOwner]] = field(default_factory=dict)
    wikidata_ids: set[str] = field(default_factory=set)
    # grid cell -> name points, so matching does not scan every known spot
    _grid: dict[tuple[int, int], list[tuple[str, float, float]]] = field(
        default_factory=dict, init=False, repr=False
    )

    def __post_init__(self) -> None:
        for name, lat, lng in self.name_points:
            self._index(name, lat, lng)

    def _index(self, name: str, lat: float, lng: float) -> None:
        self._grid.setdefault(_cell(lat, lng), []).append((match_key(name), lat, lng))

    def add_point(self, name: str, lat: float, lng: float) -> None:
        self.name_points.append((name, lat, lng))
        self._index(name, lat, lng)

    def near(self, lat: float, lng: float, radius_m: float = 150.0):
        row, col = _cell(lat, lng)
        # A cell is over 150 m wide anywhere in Japan.
        reach = math.ceil(radius_m / 150.0)
        for r in range(row - reach, row + reach + 1):
            for c in range(col - reach, col + reach + 1):
                yield from self._grid.get((r, c), ())


def ext_key(source_key: str, external_id: str | None) -> str | None:
    return f"{source_key}\x01{external_id}" if external_id else None


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _same_place(spot: NormalizedSpot, owner: UrlOwner) -> bool:
    """Whether two spots with the same official URL are the same place."""
    if None in (spot.lat, spot.lng, owner.lat, owner.lng):
        return True  # nothing to tell them apart by
    if spot.external_id and spot.source_key == owner.source_key:
        return False  # the source itself lists them as separate items
    if _haversine_m(spot.lat, spot.lng, owner.lat, owner.lng) > _URL_RADIUS_M:
        return False
    return fuzz.ratio(match_key(spot.name_normalized), match_key(owner.name)) >= _URL_NAME_RATIO


_ALIAS_RADIUS_M = 600.0


def is_known_place(record: RawRecord, known: KnownKeys) -> bool:
    """Whether we have this place already, going by its Wikidata id or its other names."""
    qid = record.extra.get("wikidata")
    if qid and record.source_key != "wikidata" and qid in known.wikidata_ids:
        return True
    if record.lat is None or record.lng is None:
        return False
    names = {place_key(n) for n in (record.name, *record.extra.get("aliases", ()))}
    return any(place_key(name) in names and _haversine_m(record.lat, record.lng, lat, lng) <= _ALIAS_RADIUS_M
               for name, lat, lng in known.near(record.lat, record.lng, _ALIAS_RADIUS_M))


def is_duplicate(spot: NormalizedSpot, known: KnownKeys, radius_m: float = 150.0) -> bool:
    if spot.content_hash in known.hashes:
        return True
    if spot.official_url and spot.official_url in known.urls:
        owners = known.url_owners.get(spot.official_url)
        if not owners or any(_same_place(spot, o) for o in owners):
            return True
    if spot.lat is not None and spot.lng is not None:
        key = match_key(spot.name_normalized)
        for name, lat, lng in known.near(spot.lat, spot.lng):
            if name == key and _haversine_m(spot.lat, spot.lng, lat, lng) <= radius_m:
                return True
    return False


def register(spot: NormalizedSpot, known: KnownKeys) -> None:
    """Mutate `known` so subsequent items in the same batch dedup against this one."""
    known.hashes.add(spot.content_hash)
    if spot.official_url:
        known.urls.add(spot.official_url)
        known.url_owners.setdefault(spot.official_url, []).append(
            UrlOwner(spot.source_key, spot.name_normalized, spot.lat, spot.lng)
        )
    if spot.lat is not None and spot.lng is not None:
        known.add_point(spot.name_normalized, spot.lat, spot.lng)
