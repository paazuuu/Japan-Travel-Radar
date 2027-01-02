"""What to see, what to do and the story of a place.

`sources/data/guides.json` was written from the official pages each entry names,
on the day the file gives. `name`, `lat` and `lng` find the place among the
spots, as with the checked facts; a place that is not (or no longer) published
is left out. `topics` say on which pages it is listed (frontend/lib/guides.ts).
"""

from __future__ import annotations

import json
import os

from facts import _OTHER_NAME_M, _SAME_NAME_M, _haversine_m, name_keys

FILE = os.path.join(os.path.dirname(__file__), "sources", "data", "guides.json")


def read() -> dict:
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)


def match(guides: list[dict], spots: list[tuple[str, str, float, float]]) -> dict[str, dict]:
    """Spot id -> guide: the spot of that very name before one that only shares a name, then the nearest."""
    known = [(id_, *name_keys([name]), lat, lng) for id_, name, lat, lng in spots]
    found: dict[str, dict] = {}
    for guide in guides:
        main, keys = name_keys([guide["name"]])
        near = []
        for id_, spot_main, spot_keys, lat, lng in known:
            limit = _SAME_NAME_M if spot_main == main else _OTHER_NAME_M if keys & spot_keys else 0
            if limit and (d := _haversine_m(guide["lat"], guide["lng"], lat, lng)) <= limit:
                near.append((spot_main != main, d, id_))
        if near:
            found.setdefault(min(near)[2], guide)
    return found


def load(conn) -> int:
    """The table holds what the file says, nothing else."""
    data = read()
    with conn.cursor() as cur:
        cur.execute("SELECT id::text, name, ST_Y(location::geometry), ST_X(location::geometry) FROM spots "
                    "WHERE status = 'published' AND location IS NOT NULL")
        found = match(data["guides"], cur.fetchall())
        cur.execute("DELETE FROM guides")
        cur.executemany(
            """
            INSERT INTO guides (spot_id, topics, lead, highlights, activities, story, story_en, sources, as_of)
            VALUES (%(id)s, %(topics)s, %(lead)s, %(highlights)s, %(activities)s, %(story)s, %(story_en)s, %(sources)s, %(as_of)s)
            """,
            [{"id": id_, "topics": g["topics"], "lead": g["lead"], "story": g.get("story"), "story_en": g.get("story_en"), "as_of": data["as_of"],
              **{k: json.dumps(g.get(k, []), ensure_ascii=False) for k in ("highlights", "activities", "sources")}} for id_, g in found.items()])
    conn.commit()
    return len(found)
