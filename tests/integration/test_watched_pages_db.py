"""A change on an official page is found, shown on /admin/pages and settled by a person."""

import os
import sys

import pytest

from test_db_api import client, pytestmark  # noqa: F401
from test_municipal_sights_db import conn  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "collector"))

KEY = {"X-Admin-Key": os.environ.get("ADMIN_API_KEY", "")}
FEE, HALL = "https://test.example.jp/fee", "https://test.example.jp/hall"


def _data(day="2026-12-31"):
    return {"facts": [{"names": ["東大寺"], "page": FEE, "as_of": day}, {"names": ["春日大社"], "page": FEE, "as_of": day}],
            "unread": [{"name": "金閣寺", "page": HALL, "why": "読めない", "as_of": day}], "closed": []}


@pytest.fixture
def pages(conn):  # noqa: F811
    import pages as module

    conn.rollback()
    conn.execute("DELETE FROM watched_pages")
    conn.execute("DELETE FROM collect_requests")
    conn.commit()
    yield module
    conn.rollback()
    conn.execute("DELETE FROM watched_pages")
    conn.execute("DELETE FROM collect_requests")
    conn.execute("DELETE FROM audit_log WHERE action IN ('page.seen', 'collect.request')")
    conn.execute("DELETE FROM events WHERE source_key = 'test_pages'")
    conn.commit()


def test_a_change_is_shown_until_a_person_has_seen_it(client, conn, pages):  # noqa: F811
    from app import checkup
    from app.db import SessionLocal

    asked = []

    def says(*lines):
        def read(urls):
            asked.append([u for u in urls if u == FEE])
            return {u: list(lines) for u in urls if u == FEE}
        return read

    def look():
        return {p["url"]: p for p in client.get("/api/v1/admin/pages", headers=KEY).json()["pages"]}

    assert pages.watch(conn, data=_data(), read=says("大人 800円", "9:00〜17:00"))["changed"] == 0
    pages.watch(conn, data=_data(), read=says("大人 900円"))
    assert [a for a in asked if a] == [[FEE]]      # not its turn again before a week is over
    assert not look()[FEE]["changed"] and look()[FEE]["names"] == ["東大寺", "春日大社"]
    assert {i["name"] for i in look()[FEE]["items"]} == {"東大寺", "春日大社"} and look()[HALL]["kind"] == "manual"

    for _ in range(2):    # noticed once, not again every time
        found = pages.watch(conn, data=_data(), read=says("9:00〜17:00", "大人 900円"), everything=True)["changed"]
        page = look()[FEE]
        assert (page["changed"], page["gone"], page["came"]) == (True, ["大人 800円"], ["大人 900円"])
    assert found == 0
    with SessionLocal() as db:
        assert checkup._pages(db)["state"] == "wait" and "東大寺" in checkup._pages(db)["detail"]

    assert client.post("/api/v1/admin/pages/seen", json={"url": FEE}).status_code == 401
    assert client.post("/api/v1/admin/pages/seen", json={"url": "https://x"}, headers=KEY).status_code == 404
    assert client.post("/api/v1/admin/pages/seen", json={"url": FEE}, headers=KEY).status_code == 200
    assert not look()[FEE]["changed"]
    assert pages.watch(conn, data=_data(), read=says("9:00〜17:00", "大人 900円"), everything=True)["changed"] == 0
    with SessionLocal() as db:
        assert checkup._pages(db)["state"] == "ok"


def test_a_page_that_goes_back_or_was_checked_again_is_settled(client, conn, pages):  # noqa: F811
    def once(line):
        return pages.watch(conn, data=_data(), read=lambda urls: {FEE: [line]}, everything=True)

    once("大人 800円")
    assert once("大人 900円")["changed"] == 1
    once("大人 800円")
    state = "SELECT lines, now_lines, problem FROM watched_pages WHERE url = %s"
    assert conn.execute(state, (FEE,)).fetchone() == (["大人 800円"], None, None)
    once("大人 900円")
    # The new price went into checked.json with a later date.
    pages.watch(conn, data=_data("2099-01-01"), read=lambda urls: {FEE: ["大人 900円"]})
    assert conn.execute(state, (FEE,)).fetchone() == (["大人 900円"], None, None)
    # One that cannot be read keeps what is known of it.
    pages.watch(conn, data=_data("2099-01-01"), read=lambda urls: {FEE: ValueError("HTTP 500")}, everything=True)
    assert conn.execute(state, (FEE,)).fetchone() == (["大人 900円"], None, "HTTP 500")


def test_the_pages_of_coming_events_are_watched_and_dropped_afterwards(client, conn, pages):  # noqa: F811
    add = """INSERT INTO events (name, start_at, end_at, status, official_url, source_key, external_id)
             VALUES (%s, CURRENT_DATE + %s, CURRENT_DATE + %s, 'published', %s, 'test_pages', %s)"""
    for n, (name, start, end) in enumerate((("試験の市", 3, 4), ("過ぎた市", -9, -8), ("来年の市", 200, 201))):
        conn.execute(add, (name, start, end, f"https://test.example.jp/event{n}", str(n)))
    conn.commit()
    pages.watch(conn, data=_data(), read=lambda urls: {})
    rows = {p["url"]: p for p in client.get("/api/v1/admin/pages", headers=KEY).json()["pages"]}
    assert rows["https://test.example.jp/event0"]["items"][0]["name"] == "試験の市"
    assert not {"https://test.example.jp/event1", "https://test.example.jp/event2"} & rows.keys()
    conn.execute("UPDATE events SET start_at = CURRENT_DATE - 5, end_at = CURRENT_DATE - 5 WHERE source_key = 'test_pages'")
    conn.commit()
    pages.watch(conn, data=_data(), read=lambda urls: {})
    assert conn.execute("SELECT count(*) FROM watched_pages WHERE url LIKE '%%/event%%' AND url LIKE 'https://test.%%'").fetchone()[0] == 0


def test_updating_everything_is_asked_for_once_and_done_by_the_collector(client, conn, pages, monkeypatch):  # noqa: F811
    import main as collector

    assert client.post("/api/v1/admin/collect").status_code == 401
    assert client.post("/api/v1/admin/collect", headers=KEY).json() == {"requested": True}
    assert client.post("/api/v1/admin/collect", headers=KEY).json() == {"requested": False}
    assert collector.wait_for_request(60) is True
    asked = []
    monkeypatch.setattr(collector, "run_once", lambda **how: asked.append(how))
    collector.run_requested()
    assert asked == [{"everything": True}] and collector.wait_for_request(0) is False
    request = client.get("/api/v1/admin/pages", headers=KEY).json()["request"]
    assert request["started_at"] and request["finished_at"]
    assert client.post("/api/v1/admin/collect", headers=KEY).json() == {"requested": True}


def test_eatery_pages_are_read_some_at_a_time(client, conn, pages, monkeypatch):  # noqa: F811
    monkeypatch.setattr(pages, "MAX_EATERIES", 2)
    eateries = [{"name": f"店{i}", "page": f"https://test.example.jp/eat/{i}", "as_of": "2026-12-31"} for i in range(5)]
    turns = []

    def read(urls):
        turns.append(sorted(u for u in urls if "/eat/" in u))
        return {u: ["昼 1,000円"] for u in urls}

    for _ in range(4):
        pages.watch(conn, data=_data(), eateries=eateries, read=read)
    assert [len(t) for t in turns] == [2, 2, 1] and len({u for t in turns for u in t}) == 5
    conn.execute("UPDATE watched_pages SET read_at = now() - interval '8 days'")
    conn.commit()
    pages.watch(conn, data=_data(), eateries=eateries, read=read)
    assert turns[-1] == []      # only the other pages are due after a week

    conn.execute("INSERT INTO restaurants (name, source_url, price_text, source_key, external_id) VALUES ('店0', %s, '昼1,000円', 'checked:t', '0')",
                 (eateries[0]["page"],))
    conn.commit()
    try:
        shown = {p["url"]: p for p in client.get("/api/v1/admin/pages", headers=KEY).json()["pages"]}[eateries[0]["page"]]
        assert shown["kind"] == "eatery" and [i["price_text"] for i in shown["items"]] == ["昼1,000円"]
    finally:
        conn.execute("DELETE FROM restaurants WHERE source_key = 'checked:t'")
        conn.commit()
