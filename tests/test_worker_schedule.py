"""When the worker runs: hourly, and soon after new spots come in."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "worker"))


@pytest.fixture
def worker(monkeypatch):
    import importlib.util

    # `main` is also the collector's module name
    path = os.path.join(os.path.dirname(__file__), "..", "worker", "main.py")
    spec = importlib.util.spec_from_file_location("worker_main", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.clock, m.log = 0.0, []
    monkeypatch.setattr(m.time, "monotonic", lambda: m.clock)

    def sleep(seconds):
        m.clock += seconds
        if m.clock > 2 * 3600:
            raise KeyboardInterrupt

    monkeypatch.setattr(m.time, "sleep", sleep)
    for key in ("RUN_MODE", "WORKER_INTERVAL_SECONDS", "WORKER_CHECK_SECONDS", "WORKER_MIN_GAP_SECONDS"):
        monkeypatch.delenv(key, raising=False)

    def job(name, fails=False):
        def run():
            m.log.append((name, round(m.clock / 60)))
            if fails:
                raise RuntimeError(name)
        return run

    m.job = job
    m.JOBS = (job("analysis"), job("places", fails=True), job("ranking"))
    monkeypatch.setattr(m, "llm_available", lambda: False)
    return m


def _times(m, name):
    with pytest.raises(KeyboardInterrupt):
        m.main()
    return [t for n, t in m.log if n == name]


def test_hourly_and_a_failing_job_does_not_stop_the_ranking(worker):
    worker.spots_waiting = lambda: False
    assert _times(worker, "ranking") == [0, 60, 120]


def test_new_spots_are_ranked_within_minutes(worker):
    # collected 12 minutes after the start, on an empty database
    worker.spots_waiting = lambda: worker.clock >= 12 * 60 and ("ranking", 12) not in worker.log
    assert _times(worker, "ranking")[:3] == [0, 12, 60]


def test_paid_analyses_stay_hourly(worker, monkeypatch):
    monkeypatch.setattr(worker, "llm_available", lambda: True)
    worker.spots_waiting = lambda: True
    assert _times(worker, "analysis") == [0, 60, 120]
    assert [t for n, t in worker.log if n == "ranking"][:3] == [0, 5, 10]
