"""What was checked by hand because the open data is behind.

`data/checked.json` lists places that have closed for good (the map keeps them
for months) and what the places themselves say about admission and hours. Each
entry names the page it was checked on and when. A notice is shown until its
last day, and a price rise that has been announced (`later`) applies from its
first day. Remove an entry once the open data has caught up.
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
