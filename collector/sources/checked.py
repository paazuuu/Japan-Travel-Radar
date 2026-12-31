"""What was checked by hand because the open data is behind.

`data/checked.json` lists places that have closed for good (the map keeps them
for months) and what the places themselves say about admission and hours. Each
entry names the page it was checked on and when. A notice is shown until its
last day, and a price rise that has been announced (`later`) applies from its
first day. Remove an entry once the open data has caught up. `unread` names the
pages that no program can read, so that a person looks now and then.

docs/CHECKED_PLACES.md is the same as a table to read:
    python -m sources.checked > ../docs/CHECKED_PLACES.md
"""

from __future__ import annotations

import json
import os
from datetime import date

from facts import MUNICIPAL, Fact
from records import RawRecord

FILE = os.path.join(os.path.dirname(__file__), "data", "checked.json")


def read() -> dict:
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)


def is_closed(record: RawRecord, closed: list[dict]) -> bool:
    ids = {record.external_id, record.extra.get("wikidata")}
    return any(c["wikidata"] in ids or c["name"] == record.name for c in closed)


def facts(data: dict, today: date | None = None) -> list[Fact]:
    """What was checked, with those notices that are not over and prices that have started."""
    day = (today or date.today()).isoformat()

    def current(row: dict) -> dict:
        for change in row.get("later", ()):
            if change["from"] <= day:
                row = row | change
        return row

    def text(row: dict, column: str) -> str | None:
        notices = [n["text"] for n in row.get("notices", ()) if n.get("on", "hours_note") == column and n["until"] >= day]
        return "。".join(filter(None, [row.get(column), *notices])) or None

    return [Fact(names=row["names"], lat=row["lat"], lng=row["lng"], source=row["credit"], url=row["page"], priority=MUNICIPAL,
                 price=tuple(row["price"]) if "price" in row else None, price_text=row.get("price_text"),
                 opening_hours=row.get("opening_hours"), hours_note=text(row, "hours_note"),
                 access_text=text(row, "access_text"), official_url=row.get("official_url"), as_of=row["as_of"])
            for row in map(current, data["facts"])]


def table(data: dict) -> str:
    """Everything that was checked, for people."""
    def cell(value) -> str:
        return str(value or "—").replace("|", "／").replace("\n", " ")

    def link(row: dict) -> str:
        return f"[{row['names'][0] if 'names' in row else row['name']}]({row['page']})"

    out = ["# 公式ページで確かめた記録", "",
           "`collector/sources/data/checked.json` から作った表。直すのは JSON のほうで、そのあと次で作り直す。", "",
           "```bash", "cd collector && python -m sources.checked > ../docs/CHECKED_PLACES.md", "```", "",
           "名前を押すと、確かめたページが開く。サイトを動かしていれば、管理画面の「公式ページ」（`/admin/pages`）で、変わったページが分かる。", "",
           f"## 料金と営業時間（{len(data['facts'])}か所）", "", "| 場所 | 料金 | 営業時間 | 注意 | 確かめた日 |", "|---|---|---|---|---|"]
    for row in data["facts"]:
        low, high = row.get("price", (None, None))
        price = row.get("price_text") or (None if low is None else "無料" if high == 0 else f"{high:,}円")
        notes = [row.get("hours_note"), *(f"{n['text']}（{n['until']} まで表示）" for n in row.get("notices", ())),
                 *(f"{c['from']} から: {c['price_text']}" for c in row.get("later", ()))]
        out.append(f"| {link(row)} | {cell(price)} | {cell(row.get('opening_hours'))} | {cell('。'.join(filter(None, notes)))} | {row['as_of']} |")
    out += ["", f"## プログラムでは読めないページ（{len(data['unread'])}か所）", "", "人が開いて確かめる。", "",
            "| 場所 | 理由 | 試した日 |", "|---|---|---|"]
    out += [f"| {link(row)} | {cell(row['why'])} | {row['as_of']} |" for row in data["unread"]]
    out += ["", f"## 閉まった場所（{len(data['closed'])}か所）", "", "どの情報源から来ても載せない。", "", "| 場所 |", "|---|"]
    out += [f"| {link(row)} |" for row in data["closed"]]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(table(read()), end="")
