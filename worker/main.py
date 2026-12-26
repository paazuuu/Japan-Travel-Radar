"""Worker service entrypoint: runs AI analysis (MVP3) and, later, ranking (MVP4).

Modes:
  RUN_MODE=once      -> run the pending jobs a single time and exit
  RUN_MODE=schedule  -> run, then repeat every WORKER_INTERVAL_SECONDS
"""

import os
import time

import db as dbmod
from analyzer import MODEL_ID
from llm import analyze_best, llm_available
from places import update_places
from ranking import run_ranking_once


def run_analysis_once() -> int:
    conn = dbmod.connect()
    done: set = set()
    # Refresh results of older rules, unless each one would be a paid LLM call.
    rules = None if llm_available() else MODEL_ID
    try:
        while True:
            # Skipping ids already done guarantees this ends even for a row that
            # keeps looking stale (e.g. an updated_at in the future).
            pending = dbmod.fetch_spots_needing_analysis(conn, current_rules=rules)
            spots = [s for s in pending if s[0] not in done]
            for spot_id, name, description, category, subcategory in spots:
                # LLM when AI_API_KEY is set, else deterministic rule-based fallback.
                result = analyze_best(name, description, category, subcategory)
                dbmod.upsert_analysis(conn, spot_id, result)
                done.add(spot_id)
            # The free rule-based path clears the whole backlog; the paid LLM
            # path keeps to one batch per run so cost stays bounded.
            if not spots or llm_available():
                break
        print(f"[worker] analysis done. analyzed={len(done)}", flush=True)
        return len(done)
    finally:
        conn.close()


def run_places_once() -> None:
    conn = dbmod.connect()
    try:
        print(f"[worker] places done. updated={update_places(conn)}", flush=True)
    finally:
        conn.close()


JOBS = (run_analysis_once, run_places_once, run_ranking_once)


def run(jobs) -> None:
    """Every job once. One failing does not keep the others from running."""
    for job in jobs:
        try:
            job()
        except Exception as exc:
            print(f"[worker] {job.__name__} failed: {exc}", flush=True)


def spots_waiting() -> bool:
    """Whether there are spots the site cannot rank yet, e.g. just collected ones."""
    try:
        conn = dbmod.connect()
        try:
            return dbmod.has_new_spots(conn, need_analysis=not llm_available())
        finally:
            conn.close()
    except Exception as exc:
        print(f"[worker] check failed: {exc}", flush=True)
        return False


def main() -> None:
    mode = os.environ.get("RUN_MODE", "schedule")
    interval = int(os.environ.get("WORKER_INTERVAL_SECONDS", str(3600)))
    # New spots do not wait for the hour: on a new server the first run finds an
    # empty database, and the rankings would stay empty until the next one.
    check_every = int(os.environ.get("WORKER_CHECK_SECONDS", "60"))
    min_gap = int(os.environ.get("WORKER_MIN_GAP_SECONDS", "300"))

    if mode == "once":  # used by scripts and CI: a failure must show
        for job in JOBS:
            job()
        return

    while True:
        run(JOBS)
        last_run = started = time.monotonic()
        while time.monotonic() - started < interval:
            time.sleep(min(check_every, interval))
            if time.monotonic() - last_run >= min_gap and spots_waiting():
                print("[worker] new spots found", flush=True)
                # With an LLM each analysis is a paid call, so those stay hourly.
                run(JOBS[1:] if llm_available() else JOBS)
                last_run = time.monotonic()


if __name__ == "__main__":
    main()
