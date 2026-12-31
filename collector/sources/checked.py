"""What was checked by hand because the open data is behind.

`data/checked.json` lists places that have closed for good (the map keeps them
for months) and prices that have changed. Each entry names the page it was
checked on. Remove an entry once the open data has caught up.
"""

from __future__ import annotations

import json
import os

from facts import MUNICIPAL, Fact
from records import RawRecord

FILE = os.path.join(os.path.dirname(__file__), "data", "checked.json")


def read() -> dict:
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)


def is_closed(record: RawRecord, closed: list[dict]) -> bool:
    ids = {record.external_id, record.extra.get("wikidata")}
    return any(c["wikidata"] in ids or c["name"] == record.name for c in closed)


def price_facts(data: dict) -> list[Fact]:
    return [Fact(names=[p["name"]], lat=p["lat"], lng=p["lng"], source=p["credit"], url=p["page"], priority=MUNICIPAL,
                 price=tuple(p["price"]), price_text=p["price_text"], as_of=p["as_of"]) for p in data["prices"]]
