"""Database access for the collector (psycopg 3).

Kept separate from the pipeline logic so normalizer/deduplicator/validator stay
pure and unit-testable without a database.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

import psycopg

from deduplicator import KnownKeys, UrlOwner
from normalizer import normalize_name
from records import NormalizedSpot


def _dsn() -> str:
    url = os.environ.get("DATABASE_URL", "postgresql://travel:CHANGE_ME@postgres:5432/japan_travel")
    # psycopg accepts postgresql:// ; strip any SQLAlchemy driver suffix.
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def connect() -> psycopg.Connection:
    return psycopg.connect(_dsn())


def upsert_source(conn: psycopg.Connection, *, source_type: str, source_name: str,
                  source_url: str | None, license_note: str | None,
                  collection_method: str) -> str:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM sources WHERE source_name = %s LIMIT 1", (source_name,))
        row = cur.fetchone()
        if row:
            cur.execute("UPDATE sources SET last_collected_at = now() WHERE id = %s", (row[0],))
            return row[0]
        cur.execute(
            """
            INSERT INTO sources (source_type, source_name, source_url, license_note,
                                 collection_method, last_collected_at)
            VALUES (%s, %s, %s, %s, %s, now()) RETURNING id
            """,
            (source_type, source_name, source_url, license_note, collection_method),
        )
        return cur.fetchone()[0]


def prefecture_map(conn: psycopg.Connection) -> dict[str, str]:
    with conn.cursor() as cur:
        cur.execute("SELECT code, id FROM prefectures")
        return {code: pid for code, pid in cur.fetchall()}


def load_known_keys(conn: psycopg.Connection) -> KnownKeys:
    hashes: set[str] = set()
    urls: set[str] = set()
    name_points: list[tuple[str, float, float]] = []
    ext_ids: set[str] = set()
    url_owners: dict[str, list[UrlOwner]] = {}
    wikidata_ids: set[str] = set()
    with conn.cursor() as cur:
        cur.execute("SELECT content_hash FROM raw_items")
        hashes.update(h for (h,) in cur.fetchall() if h)
        cur.execute(
            """
            SELECT name, official_url,
                   ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lng,
                   content_hash, source_key, external_id, wikidata_id
            FROM spots
            """
        )
        for name, official_url, lat, lng, chash, skey, ext, qid in cur.fetchall():
            if qid or skey == "wikidata":
                wikidata_ids.add(qid or ext)
            if chash:
                hashes.add(chash)
            if official_url:
                urls.add(official_url)
                url_owners.setdefault(official_url, []).append(
                    UrlOwner(skey, normalize_name(name), lat, lng)
                )
            if lat is not None and lng is not None:
                name_points.append((normalize_name(name), float(lat), float(lng)))
            if skey and ext:
                ext_ids.add(f"{skey}\x01{ext}")
    return KnownKeys(hashes=hashes, urls=urls, name_points=name_points,
                     ext_ids=ext_ids, url_owners=url_owners, wikidata_ids=wikidata_ids)


def start_run(conn: psycopg.Connection, source_id: str | None, source_key: str) -> str:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO collector_runs (source_id, source_key) VALUES (%s, %s) RETURNING id",
            (source_id, source_key),
        )
        rid = cur.fetchone()[0]
    conn.commit()
    return rid


def finish_run(conn: psycopg.Connection, run_id: str, *, status: str,
               fetched: int, inserted: int, skipped: int, error_count: int,
               updated: int = 0, pruned: int = 0) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE collector_runs
               SET finished_at = now(), status = %s, fetched = %s,
                   inserted = %s, skipped = %s, error_count = %s,
                   updated = %s, pruned = %s
             WHERE id = %s
            """,
            (status, fetched, inserted, skipped, error_count, updated, pruned, run_id),
        )
    conn.commit()


def log_error(conn: psycopg.Connection, run_id: str | None, source_key: str,
              error_type: str, message: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO collection_errors (run_id, source_key, error_type, message)
            VALUES (%s, %s, %s, %s)
            """,
            (run_id, source_key, error_type, message[:2000]),
        )
    conn.commit()


def _insert_raw_item(cur, spot: NormalizedSpot, source_id: str) -> None:
    cur.execute(
        """
        INSERT INTO raw_items (source_id, source_key, external_id, url, title,
                               content_hash, collected_at, processed)
        VALUES (%s, %s, %s, %s, %s, %s, now(), false)
        ON CONFLICT (content_hash) DO NOTHING
        """,
        (source_id, spot.source_key, spot.external_id, spot.url, spot.name, spot.content_hash),
    )


def insert_spot(conn: psycopg.Connection, spot: NormalizedSpot, *, source_id: str,
                status: str, pref_map: dict[str, str]) -> bool:
    """Insert a NEW spot + its raw_item. Returns True if a row was created."""
    pref_id = pref_map.get(spot.prefecture_code) if spot.prefecture_code else None
    collected = datetime.now(timezone.utc)
    with conn.cursor() as cur:
        _insert_raw_item(cur, spot, source_id)
        geo = ("ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326)::geography"
               if spot.lat is not None and spot.lng is not None else "NULL")
        cur.execute(
            f"""
            INSERT INTO spots (name, description, prefecture_id, location, category,
                               subcategory, official_url, image_url, image_license,
                               source_id, source_url, status,
                               content_hash, collected_at, last_collected_at, published_at,
                               license_note, data_class, source_key, external_id)
            VALUES (%(name)s, %(description)s, %(pref_id)s, {geo}, %(category)s,
                    %(subcategory)s, %(official_url)s, %(image_url)s, %(image_license)s,
                    %(source_id)s, %(source_url)s,
                    %(status)s, %(content_hash)s, %(collected)s, %(collected)s, %(published)s,
                    %(license)s, %(data_class)s, %(source_key)s, %(external_id)s)
            ON CONFLICT (content_hash) WHERE content_hash IS NOT NULL DO NOTHING
            RETURNING id
            """,
            _spot_params(spot, pref_id, source_id, status, collected),
        )
        created = cur.fetchone() is not None
    conn.commit()
    return created


def update_spot(conn: psycopg.Connection, spot: NormalizedSpot, *, source_id: str,
                pref_map: dict[str, str]) -> str:
    """Refresh an existing spot identified by (source_key, external_id).

    Returns 'updated', or 'locked' when the row was locked by a human override
    (05/12: human edits must survive re-collection). Also records the raw_item.
    """
    pref_id = pref_map.get(spot.prefecture_code) if spot.prefecture_code else None
    collected = datetime.now(timezone.utc)
    with conn.cursor() as cur:
        _insert_raw_item(cur, spot, source_id)
        geo = ("ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326)::geography"
               if spot.lat is not None and spot.lng is not None else "location")
        cur.execute(
            f"""
            UPDATE spots SET
                name = %(name)s,
                description = COALESCE(%(description)s, description),
                prefecture_id = COALESCE(%(pref_id)s, prefecture_id),
                location = {geo},
                category = COALESCE(%(category)s, category),
                subcategory = COALESCE(%(subcategory)s, subcategory),
                official_url = COALESCE(%(official_url)s, official_url),
                image_url = COALESCE(%(image_url)s, image_url),
                image_license = COALESCE(%(image_license)s, image_license),
                source_url = %(source_url)s,
                content_hash = %(content_hash)s,
                license_note = %(license)s,
                collected_at = %(collected)s,
                last_collected_at = %(collected)s,
                updated_at = now()
            WHERE source_key = %(source_key)s AND external_id = %(external_id)s
              AND locked = false
            RETURNING id
            """,
            _spot_params(spot, pref_id, source_id, None, collected),
        )
        updated = cur.fetchone() is not None
    conn.commit()
    return "updated" if updated else "locked"


def _spot_params(spot: NormalizedSpot, pref_id, source_id, status, collected) -> dict:
    return {
        "name": spot.name, "description": spot.description, "pref_id": pref_id,
        "lat": spot.lat, "lng": spot.lng, "category": spot.category,
        "subcategory": spot.subcategory, "official_url": spot.official_url,
        "image_url": spot.image_url, "image_license": spot.image_license,
        "source_id": source_id, "source_url": spot.url, "status": status,
        "content_hash": spot.content_hash, "collected": collected,
        "published": spot.published_at, "license": spot.license_note,
        "data_class": spot.data_class, "source_key": spot.source_key,
        "external_id": spot.external_id,
    }


def upsert_event(conn: psycopg.Connection, rec, *, source_id: str, tier: int,
                 pref_map: dict[str, str]) -> str:
    """Insert/refresh an event by (source_key, external_id). Returns inserted/updated/locked."""
    from records import content_hash
    from normalizer import normalize_name

    pref_id = pref_map.get(rec.prefecture_code) if rec.prefecture_code else None
    chash = content_hash(rec.source_key, rec.external_id, normalize_name(rec.name), rec.lat, rec.lng)
    data_class = {1: "A", 2: "B", 3: "C"}.get(tier, "B")
    geo = ("ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326)::geography"
           if rec.lat is not None and rec.lng is not None else "NULL")
    params = {
        "name": rec.name, "description": rec.description, "pref_id": pref_id,
        "lat": rec.lat, "lng": rec.lng, "category": rec.category or "event",
        "subcategory": rec.subcategory, "official_url": rec.official_url,
        "image_url": rec.image_url, "image_license": rec.image_license,
        "start_at": rec.start_at, "end_at": rec.end_at, "source_id": source_id,
        "source_url": rec.url, "content_hash": chash, "license": rec.license_note,
        "data_class": data_class, "source_key": rec.source_key, "external_id": rec.external_id,
        "venue": rec.extra.get("venue"), "time_text": rec.extra.get("time_text"),
        "price_text": rec.extra.get("price_text"),
    }
    with conn.cursor() as cur:
        cur.execute(
            f"""
            INSERT INTO events (name, description, prefecture_id, location, category, subcategory,
                                official_url, image_url, image_license, start_at, end_at,
                                source_id, source_url, content_hash, collected_at, license_note,
                                data_class, source_key, external_id, venue, time_text, price_text)
            VALUES (%(name)s, %(description)s, %(pref_id)s, {geo}, %(category)s, %(subcategory)s,
                    %(official_url)s, %(image_url)s, %(image_license)s, %(start_at)s, %(end_at)s,
                    %(source_id)s, %(source_url)s, %(content_hash)s, now(), %(license)s,
                    %(data_class)s, %(source_key)s, %(external_id)s, %(venue)s,
                    %(time_text)s, %(price_text)s)
            ON CONFLICT (source_key, external_id)
                WHERE source_key IS NOT NULL AND external_id IS NOT NULL
            DO UPDATE SET
                name = EXCLUDED.name, description = COALESCE(EXCLUDED.description, events.description),
                location = EXCLUDED.location, subcategory = EXCLUDED.subcategory,
                official_url = COALESCE(EXCLUDED.official_url, events.official_url),
                image_url = COALESCE(EXCLUDED.image_url, events.image_url),
                venue = EXCLUDED.venue, time_text = EXCLUDED.time_text,
                price_text = EXCLUDED.price_text, license_note = EXCLUDED.license_note,
                source_url = EXCLUDED.source_url,
                -- back in its source: show it again (but not what an admin hid)
                status = CASE WHEN events.status = 'removed' THEN 'published' ELSE events.status END,
                start_at = EXCLUDED.start_at, end_at = EXCLUDED.end_at,
                content_hash = EXCLUDED.content_hash, collected_at = now(), updated_at = now()
            WHERE events.locked = false
            RETURNING (xmax = 0) AS inserted
            """,
            params,
        )
        row = cur.fetchone()
    conn.commit()
    if row is None:
        return "locked"
    return "inserted" if row[0] else "updated"


def prune_events(conn: psycopg.Connection, source_key: str, listed: set[str]) -> int:
    """Hide upcoming events their source no longer lists (cancelled, rescheduled).

    Past events also drop out of the source and stay as history. Rows edited by
    an admin (locked) are left alone.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE events SET status = 'removed', updated_at = now()
            WHERE source_key = %s AND NOT (external_id = ANY(%s))
              AND locked = false AND status = 'published'
              AND COALESCE(end_at, start_at)::date >= (now() AT TIME ZONE 'Asia/Tokyo')::date
            """,
            (source_key, list(listed)),
        )
        n = cur.rowcount
    conn.commit()
    return n


def _same_eatery(a: str, b: str, metres: float) -> bool:
    """松葉 and 総本家にしんそば松葉 next to each other are one place."""
    from deduplicator import match_key
    from normalizer import normalize_name

    a, b = match_key(normalize_name(a)), match_key(normalize_name(b))
    return a == b or (metres <= 60 and min(len(a), len(b)) >= 2 and (a in b or b in a))


_LISTED = ("facilities:", "checked:")   # sources whose words win: a town's list, and what was checked by hand


def _known_eatery(cur, rec) -> tuple | None:
    """The same place from another source: (id, whether a town listed it, locked, hours, website)."""
    cur.execute(
        """
        SELECT id, name, ST_Distance(location, p.g), source_key LIKE 'facilities:%%' OR source_key LIKE 'checked:%%', locked, opening_hours, official_url
        FROM restaurants, (SELECT ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography AS g) p
        WHERE ST_DWithin(location, p.g, 300) AND source_key IS DISTINCT FROM %s
        ORDER BY ST_Distance(location, p.g)
        """, (rec.lng, rec.lat, rec.source_key))
    return next(((r[0], *r[3:]) for r in cur.fetchall() if _same_eatery(rec.name, r[1], r[2])), None)


def upsert_restaurant(conn: psycopg.Connection, rec, *, source_id: str, tier: int,
                      pref_map: dict[str, str]) -> str:
    """Insert/refresh a restaurant by (source_key, external_id); returns
    inserted/updated/locked, or known when another source already has it.

    A town's own words win over OpenStreetMap, which then fills in the blanks.
    """
    from food import infer_food
    from normalizer import normalize_name
    from records import content_hash

    listing = rec.source_key.startswith(_LISTED)
    price = rec.extra.get("price") or (None, None)
    told = {"hours": rec.extra.get("opening_hours"), "website": rec.official_url, "price_min": price[0], "price_max": price[1],
            "price_text": rec.extra.get("price_text"), "parking": rec.extra.get("parking"), "parking_text": rec.extra.get("parking_text")}
    hours, website = told["hours"], told["website"]
    with conn.cursor() as cur:
        if rec.lat is not None and rec.lng is not None and (other := _known_eatery(cur, rec)):
            other_id, listed, locked, other_hours, other_website = other
            if listed or locked or not listing:
                # A price and its words belong together, and so do the two about parking.
                cur.execute("""
                    UPDATE restaurants SET opening_hours = COALESCE(opening_hours, %(hours)s), official_url = COALESCE(official_url, %(website)s),
                        price_min = CASE WHEN p THEN %(price_min)s ELSE price_min END, price_max = CASE WHEN p THEN %(price_max)s ELSE price_max END,
                        price_text = CASE WHEN p THEN %(price_text)s ELSE price_text END,
                        parking_text = CASE WHEN parking IS NULL THEN %(parking_text)s ELSE parking_text END, parking = COALESCE(parking, %(parking)s)
                    FROM (SELECT price_min IS NULL AND price_text IS NULL AS p FROM restaurants WHERE id = %(id)s) blank
                    WHERE id = %(id)s AND locked = false""", {**told, "id": other_id})
                conn.commit()
                return "known"
            hours, website = hours or other_hours, website or other_website
            cur.execute("DELETE FROM restaurants WHERE id = %s", (other_id,))

        about = " ".join(t for t in ((rec.description or "")[:120], rec.extra.get("price_text")) if t)
        f = infer_food(rec.category, rec.name, about)
        geo = ("ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326)::geography"
               if rec.lat is not None and rec.lng is not None else "NULL")
        cur.execute(
            f"""
            INSERT INTO restaurants (name, prefecture_id, location, category, fish, meat, vegetarian, vegan, local_specialty, buffet,
                                     description, price_min, price_max, price_text, access_text, opening_hours, hours_note, as_of,
                                     official_url, image_url, parking, parking_text, source_id, source_url, content_hash, collected_at,
                                     license_note, data_class, source_key, external_id)
            VALUES (%(name)s, %(pref_id)s, {geo}, %(category)s, %(fish)s, %(meat)s, %(vegetarian)s, %(vegan)s, %(local)s, %(buffet)s,
                    %(description)s, %(price_min)s, %(price_max)s, %(price_text)s, %(access)s, %(hours)s, %(hours_note)s, %(as_of)s,
                    %(official_url)s, %(image_url)s, %(parking)s, %(parking_text)s, %(source_id)s, %(source_url)s, %(content_hash)s, now(),
                    %(license)s, %(data_class)s, %(source_key)s, %(external_id)s)
            ON CONFLICT (source_key, external_id)
                WHERE source_key IS NOT NULL AND external_id IS NOT NULL
            DO UPDATE SET
                name = EXCLUDED.name, prefecture_id = EXCLUDED.prefecture_id, location = EXCLUDED.location,
                category = EXCLUDED.category, fish = EXCLUDED.fish, meat = EXCLUDED.meat, vegetarian = EXCLUDED.vegetarian,
                vegan = EXCLUDED.vegan, local_specialty = EXCLUDED.local_specialty, buffet = EXCLUDED.buffet, description = EXCLUDED.description,
                price_min = EXCLUDED.price_min, price_max = EXCLUDED.price_max, price_text = EXCLUDED.price_text,
                access_text = EXCLUDED.access_text, parking = EXCLUDED.parking, parking_text = EXCLUDED.parking_text, hours_note = EXCLUDED.hours_note, as_of = EXCLUDED.as_of,
                official_url = COALESCE(EXCLUDED.official_url, restaurants.official_url),
                image_url = COALESCE(EXCLUDED.image_url, restaurants.image_url),
                opening_hours = COALESCE(EXCLUDED.opening_hours, restaurants.opening_hours),
                source_id = EXCLUDED.source_id, source_url = EXCLUDED.source_url, license_note = EXCLUDED.license_note,
                content_hash = EXCLUDED.content_hash, collected_at = now(), updated_at = now()
            WHERE restaurants.locked = false
            RETURNING (xmax = 0) AS inserted, id
            """,
            {
                "name": rec.name, "pref_id": pref_map.get(rec.prefecture_code or ""), "lat": rec.lat, "lng": rec.lng,
                "category": f["category"], "fish": f["fish"], "meat": f["meat"],
                "vegetarian": f["vegetarian"], "vegan": f["vegan"], "local": f["local_specialty"], "buffet": rec.extra.get("buffet", f["buffet"]),
                "description": rec.description, **{k: told[k] for k in ("price_min", "price_max", "price_text", "parking", "parking_text")},
                "access": rec.extra.get("access_text"),
                "hours": hours, "hours_note": rec.extra.get("hours_note"), "as_of": rec.extra.get("as_of"),
                "official_url": website, "image_url": rec.image_url, "source_id": source_id, "source_url": rec.url,
                "content_hash": content_hash(rec.source_key, rec.external_id, normalize_name(rec.name), rec.lat, rec.lng),
                "license": rec.license_note, "data_class": {1: "A", 2: "B", 3: "C"}.get(tier, "B"),
                "source_key": rec.source_key, "external_id": rec.external_id,
            },
        )
        row = cur.fetchone()
        if row is not None:
            cur.executemany(
                """
                INSERT INTO food_tags (restaurant_id, tag, confidence, source_url) VALUES (%s, %s, 0.7, %s)
                ON CONFLICT (restaurant_id, tag) DO NOTHING
                """, [(row[1], tag, rec.url) for tag in f["tags"]])
    conn.commit()
    if row is None:
        return "locked"
    return "inserted" if row[0] else "updated"


def prune_restaurants(conn: psycopg.Connection, source_key: str, listed: set[str]) -> int:
    """Remove restaurants their source no longer lists; edited ones (locked) stay."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM restaurants WHERE source_key = %s AND NOT (external_id = ANY(%s)) AND locked = false",
                    (source_key, list(listed)))
        n = cur.rowcount
    conn.commit()
    return n


def prune_missing(conn: psycopg.Connection, source_key: str, seen_external_ids: set[str]) -> int:
    """Hide spots from a full-snapshot source that were not seen this run.

    Deletion detection (12): source removed the item -> soft-hide it. Never
    touches locked (human-managed) rows. Returns the number hidden.
    """
    if not seen_external_ids:
        return 0
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE spots SET status = 'hidden', updated_at = now()
            WHERE source_key = %s AND external_id IS NOT NULL
              AND NOT (external_id = ANY(%s))
              AND locked = false AND status <> 'hidden'
            """,
            (source_key, list(seen_external_ids)),
        )
        n = cur.rowcount
        # Listed again: show it again. (What an admin hid is locked.)
        cur.execute(
            """
            UPDATE spots SET status = 'published', updated_at = now()
            WHERE source_key = %s AND external_id = ANY(%s) AND locked = false
              AND status = 'hidden' AND location IS NOT NULL
            """,
            (source_key, list(seen_external_ids)),
        )
    conn.commit()
    return n
