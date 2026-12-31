"""Collected opening hours, admission and photos, from the database to the site."""

import os
import sys
from datetime import date

import pytest

from test_db_api import admin, client, pytestmark  # noqa: F401

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
TODAY = date(2026, 12, 25)
PHOTO = {"url": "https://upload.wikimedia.org/a.jpg", "page": "https://commons.wikimedia.org/a", "credit": "Taro / CC BY 4.0"}


@pytest.fixture
def collect(client, admin):  # noqa: F811
    """Apply facts like the collector does; everything is put back afterwards."""
    import psycopg

    sys.path.insert(0, os.path.join(ROOT, "collector"))
    import facts as F

    conn = psycopg.connect(os.environ["DATABASE_URL"].replace("+psycopg", ""))
    columns = [*F._COLUMNS, "image_license", "image_page_url", "locked", "facts::text"]
    before = conn.execute(f"SELECT id, {', '.join(columns)} FROM spots").fetchall()
    conn.execute("UPDATE spots SET locked = false")  # whatever other tests edited
    conn.commit()
    yield lambda *facts, photos=None: F.apply(conn, list(facts), lambda files: photos or {}, TODAY)
    sets = ", ".join(f"{c.removesuffix('::text')} = %s{'::jsonb' if '::' in c else ''}" for c in columns)
    for id_, *values in before:
        conn.execute(f"UPDATE spots SET {sets} WHERE id = %s", (*values, id_))
    conn.commit()
    conn.close()


def _spot(client, name):  # noqa: F811
    spot = next(s for s in client.get("/api/v1/spots/pins").json() if s["name"] == name)
    return client.get(f"/api/v1/spots/{spot['id']}").json()


def _fact(spot, **kw):
    import facts as F

    return F.Fact(**{"names": [spot["name"]], "lat": spot["lat"], "lng": spot["lng"], "source": "町「一覧」",
                     "url": "https://example.jp/", "priority": F.MUNICIPAL, **kw})


def test_facts_reach_the_spot_page(client, collect):  # noqa: F811
    spot = _spot(client, "明石海峡大橋")
    assert spot["estimated_budget_min"] is None and spot["facts"] == {} and spot["hours_today"] is None
    counts = collect(_fact(spot, price=(900, 900), price_text="大人900円", opening_hours="24/7", hours_note="荒天時休止",
                           photo="A.jpg", as_of="2026-01-02"), photos={"A.jpg": PHOTO})
    assert counts == {"spots": 1, "price": 1, "hours": 1, "photo": 1}
    got = _spot(client, "明石海峡大橋")
    assert (got["estimated_budget_min"], got["price_text"]) == (900, "大人900円")
    assert (got["hours_today"], got["hours_week"], got["hours_note"]) == ("24時間", ["24時間"], "荒天時休止")
    assert (got["image_url"], got["image_license"], got["image_page_url"]) == (PHOTO["url"], PHOTO["credit"], PHOTO["page"])
    assert got["facts"]["price"] == {"source": "町「一覧」", "url": "https://example.jp/", "at": "2026-12-25", "as_of": "2026-01-02"}
    assert collect(_fact(spot, price=(900, 900), price_text="大人900円")) == {}  # nothing new, nothing written


def test_edited_spots_are_left_alone_until_unlocked(client, admin, collect):  # noqa: F811
    spot = _spot(client, "明石海峡大橋")
    url = f"/api/v1/admin/spots/{spot['id']}"
    collect(_fact(spot, opening_hours="Mo-Su 09:00-17:00"))
    bad = admin("PATCH", url, json={"opening_hours": "9時から"})
    assert bad.status_code == 422 and "読み取れません" in bad.text
    assert admin("PATCH", url, json={"opening_hours": "Mo-Su 10:00-20:00"}).status_code == 200
    got = _spot(client, spot["name"])
    assert got["hours_today"] == "10:00〜20:00" and "url" not in got["facts"]["hours"]  # not the town's any more
    assert collect(_fact(spot, opening_hours="Mo-Su 09:00-17:00")) == {}
    admin("POST", f"{url}/unlock")
    collect(_fact(spot, opening_hours="Mo-Su 09:00-17:00"))
    assert _spot(client, spot["name"])["hours_today"] == "9:00〜17:00"


def test_plan_goes_only_where_it_is_open(client, collect):  # noqa: F811
    def visits(**kw):
        plan = client.post("/api/v1/planner/generate", json={
            "origin": "大阪", "purpose": "絶景", "budget": None, "max_spots": 4, **kw}).json()
        return {i["label"].split(": ")[1]: i for i in plan["items"] if i["kind"] == "spot"}, plan["summary"]

    (planned, summary) = visits(start_date="2027-04-05")  # a Monday
    name = next(iter(planned))
    assert "営業時間が分からない場所が" in summary
    collect(_fact(_spot(client, name), opening_hours="Tu-Su 11:00-23:00"))
    assert name not in visits(start_date="2027-04-05")[0]
    tuesday = visits(start_date="2027-04-06")[0]
    assert name not in tuesday or tuesday[name]["start_time"] >= "11:00"
    assert "定休日は、出発日を入れると確認します" in visits()[1] or name not in visits()[0]


def test_a_plan_knows_the_day_off_that_moved_behind_a_holiday(client, collect):  # noqa: F811
    def visits(day):
        plan = client.post("/api/v1/planner/generate", json={
            "origin": "大阪", "purpose": "絶景", "budget": None, "max_spots": 4, "start_date": day}).json()
        return [i["label"].split(": ")[1] for i in plan["items"] if i["kind"] == "spot"]

    name = visits("2027-03-22")[0]          # a Monday, and 振替休日
    collect(_fact(_spot(client, name), opening_hours='Tu-Su 06:00-23:00; Mo off "祝日なら翌日"; PH 06:00-23:00'))
    assert name in visits("2027-03-22") and name not in visits("2027-03-23") and name in visits("2027-03-24")
    assert name not in visits("2027-03-29")


def test_a_plan_at_new_year_says_that_the_hours_are_not_certain(client, collect):  # noqa: F811
    def plan(day):
        got = client.post("/api/v1/planner/generate", json={
            "origin": "大阪", "purpose": "絶景", "budget": None, "max_spots": 1, "start_date": day}).json()
        return [i["label"].split(": ")[1] for i in got["items"] if i["kind"] == "spot"], got["summary"]

    (name,), _ = plan("2027-12-30")
    collect(_fact(_spot(client, name), opening_hours='06:00-23:00; Dec 29-Jan 03 unknown "年末年始"', hours_note="年末年始は休み"))
    (at_new_year, summary), (later, sure) = plan("2027-12-30"), plan("2028-01-05")
    assert at_new_year == later == [name]
    assert "営業時間が分からない場所が1件" in summary and "営業時間が分からない場所が" not in sure
