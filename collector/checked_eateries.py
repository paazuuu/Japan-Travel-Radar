"""Places to eat that were looked up one by one.

`sources/data/checked_eateries.json` holds what the towns' tourism sites and the
places themselves say about the food, the hours, the price and the parking, each
with the page it was read on and the day. The descriptions are our own words.
What a page does not say is left out, never guessed.

The table follows the file on every run: what is taken out of the file goes.
docs/CHECKED_EATERIES.md is the same as a table to read:
    python checked_eateries.py > ../docs/CHECKED_EATERIES.md
"""

from __future__ import annotations

import json
import os

import db as dbmod
from records import RawRecord

FILE = os.path.join(os.path.dirname(__file__), "sources", "data", "checked_eateries.json")
KEY = "checked:eateries"
_EXTRA = ("price_text", "parking", "parking_text", "as_of")


def read() -> dict:
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)


def records(data: dict) -> list[RawRecord]:
    return [RawRecord(source_key=KEY, external_id=e["id"], name=e["name"], url=e["page"], official_url=e.get("site"),
                      description=e["about"] + "。", category=e["kind"], prefecture_code=e["pref"], lat=e.get("lat"), lng=e.get("lng"),
                      license_note=data["lists"][e["list"]],
                      extra={**{k: e.get(k) for k in _EXTRA}, "access_text": e.get("address"), "opening_hours": e.get("hours"),
                             "price": e.get("price"), "buffet": e.get("buffet", False)})
            for e in data["eateries"]]


def load(conn, pref_map: dict[str, str]) -> int:
    found = records(read())
    source_id = dbmod.upsert_source(conn, source_type="manual", source_name="公式ページで確かめた飲食店", source_url=None,
                                    license_note=None, collection_method="manual")
    for record in found:
        dbmod.upsert_restaurant(conn, record, source_id=source_id, tier=1, pref_map=pref_map)
    dbmod.prune_restaurants(conn, KEY, {r.external_id for r in found})
    return len(found)


def table(data: dict) -> str:
    """Everything that was checked, for people."""
    def cell(value) -> str:
        return str(value or "—").replace("|", "／")

    names = {"25": "滋賀県", "26": "京都府", "27": "大阪府", "28": "兵庫県", "29": "奈良県", "30": "和歌山県"}
    eateries = data["eateries"]
    out = ["# 1軒ずつ確かめた飲食店の記録", "",
           "`collector/sources/data/checked_eateries.json` から作った表。直すのは JSON のほうで、そのあと次で作り直す。", "",
           "```bash", "cd collector && python checked_eateries.py > ../docs/CHECKED_EATERIES.md", "```", "",
           "店名を押すと、確かめたページが開く。「—」は、そのページに書かれていなかったもの。"
           "サイトを動かしていれば、管理画面の「公式ページ」（`/admin/pages`）で、変わったページが分かる。", ""]
    for code, name in names.items():
        rows = [e for e in eateries if e["pref"] == code]
        out += [f"## {name}（{len(rows)}軒）", "", "| 店 | 料金 | 営業時間 | 駐車場 | 食べ放題 | 確かめた日 |", "|---|---|---|---|---|---|"]
        out += [f"| [{cell(e['name'])}]({e['page']}) | {cell(e.get('price_text'))} | {cell(e.get('hours'))} | {cell(e.get('parking_text'))} | "
                f"{'あり' if e.get('buffet') else '—'} | {e['as_of']} |" for e in rows]
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    print(table(read()), end="")
