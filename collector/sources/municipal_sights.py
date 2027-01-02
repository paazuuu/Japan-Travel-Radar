"""The sights that come with the site (tier 1, no network needed).

`data/sights.json` holds well-known places from the municipal 観光施設一覧 lists
on BODIK (CC BY 4.0, credited in every record), chosen by hand because the lists
do not tell a temple from a souvenir shop, together with what the lists say about
visiting them. So a new site has places to rank and plan with at once. Rows
marked `known` only add facts to places that other bundled files already have.

`shown` is the everyday name (銀閣寺 for 慈照寺) and `at` a position that corrects
a misprint in the list. A list marked `fixed` (cultural properties, public
buildings, an Excel file) is not read again; its rows are kept as they are, and
`name` is the place where the list names only a hall or a statue in it.

Refresh the file from the current lists (the choice of places stays):
    python -m sources.municipal_sights
"""

from __future__ import annotations

import json
import os
import re
from datetime import date

from facts import Fact
from records import RawRecord
from sources.base import SourceAdapter

FILE = os.path.join(os.path.dirname(__file__), "data", "sights.json")
# kind of place -> category
KINDS = {
    "temple": "sightseeing", "shrine": "sightseeing", "castle": "sightseeing", "castle-ruins": "sightseeing", "ruins": "sightseeing",
    "museum": "culture", "art-museum": "culture", "architecture": "culture",
    "park": "nature", "garden": "nature", "scenery": "nature", "waterfall": "nature", "mountain": "nature", "lake": "nature",
    "beach": "nature", "island": "nature", "camp": "nature", "ski": "nature",
    "viewpoint": "sightseeing", "tower": "sightseeing", "street": "sightseeing", "waterfront": "sightseeing", "market": "gourmet",
    "zoo": "sightseeing", "aquarium": "sightseeing", "theme_park": "sightseeing", "hotspring": "onsen",
    "worship": "culture", "workshop": "culture", "sports": "sightseeing",
    "fishing": "nature", "inn": "sightseeing",
}
_FACTS = ("price", "price_text", "opening_hours", "hours_note", "access_text", "description", "official_url")


def _aliases(name: str) -> list[str]:
    """慈照寺（銀閣寺） is also 慈照寺 and 銀閣寺."""
    m = re.fullmatch(r"(.+?)\s*[（(]([^（）()]+)[）)]", name)
    return [m[1], m[2]] if m else []


def read(path: str = FILE) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _page(row: dict, source: dict) -> str:
    """The page about the place itself where there is one, else that of the list."""
    return f"{source['page']}/{row['osm']}" if "osm" in row else source["page"]


def to_records(data: dict, source_key: str = "municipal_sights") -> list[RawRecord]:
    out = []
    for row in data["sights"]:
        if row["kind"] == "known":
            continue
        source = data["lists"][row["list"]]
        shown = row.get("shown", row["name"])
        others = [n for n in dict.fromkeys([row["name"], *_aliases(shown), *_aliases(row["name"])]) if n != shown]
        out.append(RawRecord(
            source_key=source_key, external_id=row.get("osm") or f"{row['list']}/{row['name']}", name=shown, url=_page(row, source),
            lat=row["lat"], lng=row["lng"], category=KINDS[row["kind"]], subcategory=row["kind"],
            prefecture_code=row["prefecture"], license_note=source["credit"],
            extra={"aliases": others, "other_names": others, **({"wikidata": row["wikidata"]} if "wikidata" in row else {})},
        ))
    return out


def to_facts(data: dict, today: date | None = None) -> list[Fact]:
    from sources.bodik_facilities import priority

    out = []
    for row in data["sights"]:
        source = data["lists"][row["list"]]
        values = {k: row[k] for k in _FACTS if row.get(k) is not None}
        if "price" in values:
            values["price"] = tuple(values["price"])
        out.append(Fact(names=[row["name"], *([row["shown"]] if "shown" in row else [])], lat=row["lat"], lng=row["lng"],
                        source=source["credit"], url=_page(row, source), as_of=source["as_of"],
                        priority=priority(source["as_of"], today), bundled=True, wikidata_id=row.get("wikidata"), **values))
    return out


def rebuild(old: dict, lists: list[tuple[dict, list[Fact]]]) -> tuple[dict, list[str]]:
    """`old` with the current contents of the lists, and the names no longer in them."""
    found = {ds["key"]: (ds, {f.names[0]: f for f in facts}) for ds, facts in lists}
    new: dict = {"lists": {}, "sights": []}
    missing = []
    for row in old["sights"]:
        if old["lists"].get(row["list"], {}).get("fixed"):    # not a 観光施設一覧: nothing to read again
            new["lists"][row["list"]] = old["lists"][row["list"]]
            new["sights"].append(row)
            continue
        ds, facts = found.get(row["list"], (None, {}))
        if (fact := facts.get(row["name"])) is None:
            missing.append(row["name"])
            continue
        new["lists"][row["list"]] = {k: ds[k] for k in ("credit", "page", "as_of")}
        new["sights"].append({
            **{k: row[k] for k in ("list", "name", "shown", "kind", "prefecture", "at") if k in row},
            **dict(zip(("lat", "lng"), row.get("at") or (round(fact.lat, 6), round(fact.lng, 6)))),
            **{k: v for k in _FACTS if (v := getattr(fact, k)) is not None}})
    return new, missing


def write(data: dict, path: str = FILE) -> None:
    def line(value) -> str:
        return json.dumps(value, ensure_ascii=False)

    lists = ",\n".join(f"{line(k)}: {line(v)}" for k, v in data["lists"].items())
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"lists": {\n' + lists + '\n}, "sights": [\n' + ",\n".join(line(r) for r in data["sights"]) + "\n]}\n")


class MunicipalSightsSource(SourceAdapter):
    key = "municipal_sights"
    name = "自治体の観光施設一覧から選んだ観光地（同梱）"
    source_type = "opendata"
    tier = 1
    prunes = True
    source_url = "https://data.bodik.jp/"
    file = FILE
    license_note = "各自治体のオープンデータ（CC BY 4.0）を加工して作成"

    def __init__(self) -> None:
        #: Older than what the lists say today: used only where a list was not read.
        self.bundled_facts: list[Fact] = []

    def fetch(self) -> list[RawRecord]:
        data = read(self.file)
        self.bundled_facts = to_facts(data)
        return to_records(data, self.key)


def main() -> None:
    from sources.bodik_facilities import BodikFacilitiesSource

    source = BodikFacilitiesSource()
    source.fetch()
    data, missing = rebuild(read(), source.read_lists)
    if source.errors or missing:
        raise SystemExit(f"not written: {source.errors} no longer listed: {missing}")
    write(data)
    print(f"{len(data['sights'])} sights written")


if __name__ == "__main__":
    main()
