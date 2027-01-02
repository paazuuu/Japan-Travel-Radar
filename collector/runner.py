"""Collector runner: Fetch -> Normalize -> Deduplicate -> Validate -> DB (04).

Entry point for the daily job. Each source runs independently so one failing
source never aborts the others; every error is logged to collection_errors.
"""

from __future__ import annotations

import sys

import car_parks
import checked_eateries
import db as dbmod
import deduplicator as dedup
import guides
import learn
import rides
from facts import Fact, apply
from normalizer import normalize, normalize_name
from pages import watch
from presets import load_presets
from sources import checked
from sources import build_sources
from sources.base import SourceAdapter
from sources.commons import find_photos
from validator import validate


def run_source(conn, source: SourceAdapter, pref_map, known) -> dict:
    source_id = dbmod.upsert_source(
        conn,
        source_type=source.source_type,
        source_name=source.name,
        source_url=getattr(source, "source_url", None),
        license_note=getattr(source, "license_note", None),
        collection_method=source.source_type,
    )
    run_id = dbmod.start_run(conn, source_id, source.key)

    # Event / restaurant sources write to their own tables, not spots.
    if getattr(source, "writes_events", False):
        return _run_entity_source(conn, source, source_id, run_id, pref_map, dbmod.upsert_event)
    if getattr(source, "writes_restaurants", False):
        return _run_entity_source(conn, source, source_id, run_id, pref_map, dbmod.upsert_restaurant)

    fetched = inserted = updated = skipped = errors = pruned = 0
    seen_ext: set[str] = set()
    try:
        records = source.fetch()
    except Exception as exc:  # source-level failure
        dbmod.log_error(conn, run_id, source.key, "fetch", str(exc))
        dbmod.finish_run(conn, run_id, status="failed", fetched=0, inserted=0, skipped=0, error_count=1)
        return {"source": source.key, "status": "failed", "inserted": 0, "errors": 1}

    # Adapter-level soft errors (network/parse) collected without aborting.
    for etype, msg in getattr(source, "errors", []):
        dbmod.log_error(conn, run_id, source.key, etype, msg)
        errors += 1

    closed = checked.read()["closed"]
    for record in records:
        fetched += 1
        if checked.is_closed(record, closed):    # not "seen", so one we have is hidden below
            skipped += 1
            continue
        try:
            spot = normalize(record, source.tier)
            if spot.external_id:
                seen_ext.add(spot.external_id)
            key = dedup.ext_key(spot.source_key, spot.external_id)

            ok, status, verr = validate(spot)
            if not ok:
                dbmod.log_error(conn, run_id, source.key, "validation", verr or "invalid")
                errors += 1
                continue

            if key and key in known.ext_ids:
                # Same source item seen before -> UPDATE (refresh) instead of skip.
                if spot.content_hash in known.hashes:
                    skipped += 1  # unchanged since last collection
                else:
                    res = dbmod.update_spot(conn, spot, source_id=source_id, pref_map=pref_map)
                    updated += 1 if res == "updated" else 0
                    skipped += 1 if res == "locked" else 0
                    known.hashes.add(spot.content_hash)
                continue

            if dedup.is_known_place(record, known) or dedup.is_duplicate(spot, known):
                if source.key == "wikidata":  # the next sources may know the place by this id only
                    known.wikidata_ids.add(record.external_id)
                skipped += 1
                continue
            created = dbmod.insert_spot(conn, spot, source_id=source_id, status=status, pref_map=pref_map)
            if created:
                dedup.register(spot, known)
                if qid := record.extra.get("wikidata"):
                    known.wikidata_ids.add(qid)
                if key:
                    known.ext_ids.add(key)
                inserted += 1
            else:
                skipped += 1
        except Exception as exc:
            conn.rollback()
            dbmod.log_error(conn, run_id, source.key, "db", str(exc))
            errors += 1

    # 慈照寺 must not be added next to 銀閣寺 by a source that does not know both names.
    for record in records:
        for name in record.extra.get("other_names", ()):
            known.add_point(normalize_name(name), record.lat, record.lng)

    # Deletion detection for full-snapshot sources (12): hide items no longer present.
    if getattr(source, "prunes", False) and fetched > 0:
        try:
            pruned = dbmod.prune_missing(conn, source.key, seen_ext)
        except Exception as exc:
            conn.rollback()
            dbmod.log_error(conn, run_id, source.key, "db", f"prune: {exc}")
            errors += 1

    dbmod.finish_run(conn, run_id, status="success", fetched=fetched, inserted=inserted,
                     skipped=skipped, error_count=errors, updated=updated, pruned=pruned)
    return {"source": source.key, "status": "success", "fetched": fetched, "inserted": inserted,
            "updated": updated, "skipped": skipped, "pruned": pruned, "errors": errors}


def _run_entity_source(conn, source, source_id, run_id, pref_map, upsert_fn) -> dict:
    """Collect a source into a dedicated table (events / restaurants) via upsert_fn."""
    fetched = inserted = updated = skipped = errors = 0
    try:
        records = source.fetch()
    except Exception as exc:
        dbmod.log_error(conn, run_id, source.key, "fetch", str(exc))
        dbmod.finish_run(conn, run_id, status="failed", fetched=0, inserted=0, skipped=0, error_count=1)
        return {"source": source.key, "status": "failed", "inserted": 0, "errors": 1}

    for etype, msg in getattr(source, "errors", []):
        dbmod.log_error(conn, run_id, source.key, etype, msg)
        errors += 1

    for rec in records:
        fetched += 1
        if not rec.name:
            skipped += 1
            continue
        try:
            res = upsert_fn(conn, rec, source_id=source_id, tier=source.tier, pref_map=pref_map)
            inserted += 1 if res == "inserted" else 0
            updated += 1 if res == "updated" else 0
            skipped += 1 if res in ("locked", "known") else 0
        except Exception as exc:
            conn.rollback()
            dbmod.log_error(conn, run_id, source.key, "db", str(exc))
            errors += 1

    pruned = 0
    for dataset_key, listed in getattr(source, "complete", {}).items():
        try:
            pruned += (dbmod.prune_restaurants if source.writes_restaurants else dbmod.prune_events)(conn, dataset_key, listed)
        except Exception as exc:
            conn.rollback()
            dbmod.log_error(conn, run_id, source.key, "db", f"prune {dataset_key}: {exc}")
            errors += 1

    dbmod.finish_run(conn, run_id, status="success", fetched=fetched, inserted=inserted,
                     skipped=skipped, error_count=errors, updated=updated, pruned=pruned)
    return {"source": source.key, "status": "success", "fetched": fetched, "inserted": inserted,
            "updated": updated, "skipped": skipped, "pruned": pruned, "errors": errors}


def add_facts(conn, facts: list[Fact], key: str = "place_facts") -> dict:
    """Opening hours, admission and photos for the spots, from what the sources know."""
    run_id = dbmod.start_run(conn, None, key)
    errors: list[tuple[str, str]] = []
    counts: dict = {}
    status = "success"
    try:
        counts = apply(conn, facts, lambda files: find_photos(files, errors))
    except Exception as exc:
        conn.rollback()
        errors.append(("db", str(exc)))
        status = "failed"
    for etype, msg in errors:
        dbmod.log_error(conn, run_id, key, etype, msg)
    dbmod.finish_run(conn, run_id, status=status, fetched=len(facts), inserted=0, skipped=0,
                     error_count=len(errors), updated=counts.get("spots", 0))
    return {"source": key, "status": status, "facts": len(facts), **counts, "errors": len(errors)}


def watch_pages(conn, everything: bool) -> dict:
    run_id = dbmod.start_run(conn, None, "official_pages")
    try:
        counts = watch(conn, everything=everything)
        dbmod.finish_run(conn, run_id, status="success", fetched=counts["read"], inserted=0, skipped=0,
                         error_count=0, updated=counts["changed"])
        return {"source": "official_pages", "status": "success", **counts}
    except Exception as exc:
        conn.rollback()
        dbmod.log_error(conn, run_id, "official_pages", "db", str(exc))
        dbmod.finish_run(conn, run_id, status="failed", fetched=0, inserted=0, skipped=0, error_count=1)
        return {"source": "official_pages", "status": "failed", "errors": 1}


def main(everything: bool = False) -> int:
    """`everything`: also read the official pages whose turn has not come."""
    conn = dbmod.connect()
    try:
        pref_map = dbmod.prefecture_map(conn)
        known = dbmod.load_known_keys(conn)
        # First of all, so that a new site has places to eat at once and without a network.
        print(f"[collector] bundled restaurants added: {load_presets(conn, pref_map)}", flush=True)
        print(f"[collector] eateries checked by hand: {checked_eateries.load(conn, pref_map)}", flush=True)
        print(f"[collector] car parks: {car_parks.load(conn)}", flush=True)
        results = []
        print(f"[collector] rides: {rides.load(conn)}", flush=True)
        facts: list[Fact] = checked.facts(checked.read())    # first: they come before equals
        for source in build_sources():
            res = run_source(conn, source, pref_map, known)
            results.append(res)
            facts += getattr(source, "facts", [])
            print(f"[collector] {res}", flush=True)
            # At once, so that they are there even if the network is slow or down.
            if bundled := getattr(source, "bundled_facts", []):
                print(f"[collector] {add_facts(conn, bundled, 'bundled_facts')}", flush=True)
                print(f"[collector] guides: {guides.load(conn)}, lessons: {learn.load(conn)}", flush=True)
        # Last, so that spots found today get theirs today.
        if facts:
            print(f"[collector] {add_facts(conn, facts)}", flush=True)
        print(f"[collector] guides: {guides.load(conn)}, lessons: {learn.load(conn)}", flush=True)
        print(f"[collector] {watch_pages(conn, everything)}", flush=True)
        total_inserted = sum(r.get("inserted", 0) for r in results)
        total_updated = sum(r.get("updated", 0) for r in results)
        total_pruned = sum(r.get("pruned", 0) for r in results)
        print(f"[collector] done. inserted={total_inserted} updated={total_updated} "
              f"pruned={total_pruned}", flush=True)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
