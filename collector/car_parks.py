"""Car parks near places to eat: public ones and those of shopping centres.

`sources/data/car_parks.json` was put together by hand from the towns' open data
and the official pages of the shopping centres, with the day each was read. Left
out are those for visitors of an office only, those rented by the month, and
those whose position the list gives too roughly.
"""

from __future__ import annotations

import json
import os

FILE = os.path.join(os.path.dirname(__file__), "sources", "data", "car_parks.json")
_OPTIONAL = ("capacity", "fee", "free", "hours", "note", "url")


def read() -> dict:
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)


def rows(data: dict) -> list[dict]:
    out = []
    for p in data["car_parks"]:
        source = data["lists"][p["list"]]
        out.append({**{k: p[k] for k in ("name", "kind", "lat", "lng")}, **{k: p.get(k) for k in _OPTIONAL},
                    "source_url": source["page"], "license": source["credit"], "as_of": source["as_of"]})
    return out


def load(conn) -> int:
    """The table holds what the file says, nothing else."""
    parks = rows(read())
    with conn.cursor() as cur:
        cur.execute("DELETE FROM car_parks")
        cur.executemany(
            """
            INSERT INTO car_parks (name, kind, location, capacity, fee, free, hours, note, url, source_url, license_note, as_of)
            VALUES (%(name)s, %(kind)s, ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326)::geography, %(capacity)s, %(fee)s, %(free)s,
                    %(hours)s, %(note)s, %(url)s, %(source_url)s, %(license)s, %(as_of)s)
            """, parks)
    conn.commit()
    return len(parks)
