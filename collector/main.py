"""Collector service entrypoint.

Modes:
  RUN_MODE=once      -> run the pipeline a single time and exit (used by scripts/cron)
  RUN_MODE=schedule  -> run once, then every COLLECT_INTERVAL_SECONDS (default daily)
Default is 'schedule' so the compose service stays up and runs the daily job.
In between it looks every half minute whether /admin asks for an update at once.
"""

import os
import time

import db as dbmod
from runner import main as run_once

_LOOK_EVERY = 30


def wait_for_request(seconds: float) -> bool:
    """Waits until the next daily run, or less if an update is asked for."""
    until = time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        try:
            with dbmod.connect() as conn:
                if conn.execute("SELECT 1 FROM collect_requests WHERE started_at IS NULL LIMIT 1").fetchone():
                    return True
        except Exception as exc:  # the database may be restarting
            print(f"[collector] cannot look for requests: {type(exc).__name__}", flush=True)
        time.sleep(min(_LOOK_EVERY, left))
    return False


def run_requested() -> None:
    with dbmod.connect() as conn:
        ids = [i for i, in conn.execute("UPDATE collect_requests SET started_at = now() WHERE started_at IS NULL RETURNING id")]
    try:
        run_once(everything=True)
    finally:
        with dbmod.connect() as conn:
            conn.execute("UPDATE collect_requests SET finished_at = now() WHERE id = ANY(%s)", (ids,))


def main() -> None:
    mode = os.environ.get("RUN_MODE", "schedule")
    interval = int(os.environ.get("COLLECT_INTERVAL_SECONDS", str(24 * 3600)))

    if mode == "once":
        run_once()
        return

    requested = False
    while True:
        try:
            run_requested() if requested else run_once()
        except Exception as exc:  # never let the loop die
            print(f"[collector] run failed: {exc}", flush=True)
        requested = wait_for_request(interval)


if __name__ == "__main__":
    main()
