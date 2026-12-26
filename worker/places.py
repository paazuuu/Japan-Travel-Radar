"""Fields of a spot that are worked out from others, for the filters.

`car_free` comes from the access text, `food_near` from the restaurants around.
"""

from __future__ import annotations

import re
import unicodedata

import psycopg

WALK_MINUTES = 15
FOOD_WALK_M = 1000

_STATION = r"(?:駅|停留場|電停)"
# From a station on foot, with nothing to ride in between.
_NO_RIDE = r"(?:(?!バス|車で|タクシー|自転車|乗り?換|ケーブル|ロープウ|船|徒歩)[^。]){0,40}?"
_STATION_WALK = re.compile(_STATION + _NO_RIDE + r"徒歩\s*(?:で)?\s*(?:約)?\s*(?:(\d+)\s*(?:[~〜-]\s*(\d+)\s*)?分|(?=$|[\s。、/)]))")
_NEAR_STATION = re.compile(_STATION + _NO_RIDE + r"(?:約)?(\d{1,4})\s*(?:m|メートル)", re.IGNORECASE)
_AT_STATION = re.compile(_STATION + r"[」』｣)]?(?:(?!バス|車|徒歩)[^。\d]){0,14}?\d{0,2}(?:(?!バス|車|徒歩)[^。\d]){0,6}?(?:すぐ|スグ|直結|直通|構内)")
_ONLY_STATION = re.compile(_STATION + r"[」』｣)]?$")
_BY_CAR = re.compile(r"(?:車|タクシー)\s*(?:で|に乗|約|\d)")
_RIDE = re.compile(r"バス|地下鉄|メトロ|Metro|モノレール|ケーブル|ロープウ|電鉄|電車|鉄道|JR|駅", re.IGNORECASE)
# Getting off and going on by anything but a car, or a bus at all.
_ARRIVES = re.compile(r"(?:下車|下船|徒歩)(?!(?:より|から|後|し|、|,|\s){0,3}(?:車|タクシー))|バス(?!(?:専用)?駐車)")
_NO_SERVICE = re.compile(r"(?:バス|電車|公共交通)[^。]{0,12}(?:なし|ありません|不便)")


def car_free(access: str | None) -> str | None:
    """How to get there without a car, going by the access text."""
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", access or "")).strip()
    if any(m[1] is None or int(m[2] or m[1]) <= WALK_MINUTES for m in _STATION_WALK.finditer(text)):
        return "station"
    if any(int(m[1]) <= FOOD_WALK_M for m in _NEAR_STATION.finditer(text)):
        return "station"
    if _AT_STATION.search(text) or len(text) <= 30 and _ONLY_STATION.search(text):
        return "station"
    if not _RIDE.search(text) or _NO_SERVICE.search(text):
        return None
    # "駅から車で10分" and nothing else: a car is needed after all.
    return "transit" if _ARRIVES.search(text) or not _BY_CAR.search(text) else None


def update_places(conn: psycopg.Connection) -> int:
    """Bring both fields up to date; returns how many spots changed."""
    with conn.cursor() as cur:
        cur.execute("SELECT id, access_text, car_free FROM spots")
        changed = [(new, id_) for id_, access, old in cur.fetchall() if (new := car_free(access)) != old]
        cur.executemany("UPDATE spots SET car_free = %s WHERE id = %s", changed)
        cur.execute(
            """
            UPDATE spots s SET food_near = n.kinds
            FROM (
                SELECT s.id, ARRAY(
                    SELECT kind FROM (
                        SELECT bool_or(r.fish) AS fish, bool_or(r.meat) AS meat, bool_or(r.local_specialty) AS local,
                               bool_or(r.vegetarian) AS vegetarian, bool_or(r.vegan) AS vegan
                        FROM restaurants r WHERE ST_DWithin(r.location, s.location, %s)
                    ) f, LATERAL (VALUES ('fish', fish), ('local', local), ('meat', meat),
                                         ('vegan', vegan), ('vegetarian', vegetarian)) k(kind, there)
                    WHERE there ORDER BY kind
                ) AS kinds
                FROM spots s
            ) n
            WHERE n.id = s.id AND s.food_near IS DISTINCT FROM n.kinds
            """,
            (FOOD_WALK_M,),
        )
        count = len(changed) + cur.rowcount
    conn.commit()
    return count
