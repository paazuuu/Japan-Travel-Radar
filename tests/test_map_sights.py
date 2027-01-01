"""The sights chosen from the map, and what was checked by hand."""

import os
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import facts as F  # noqa: E402
from app import hours  # noqa: E402
from deduplicator import _haversine_m, match_key, place_key  # noqa: E402
from normalizer import normalize  # noqa: E402
from records import RawRecord  # noqa: E402
from sources import checked  # noqa: E402
from sources import map_sights as mp  # noqa: E402
from sources import municipal_sights as ms  # noqa: E402
from validator import validate  # noqa: E402


# South, north, west and east end of each prefecture.
BOUNDS = {"28": (34.15, 35.68, 134.25, 135.47), "29": (33.85, 34.79, 135.53, 136.24)}


def test_the_file_is_complete_credited_and_within_its_prefectures():
    records = ms.to_records(ms.read(mp.FILE), mp.MapSightsSource.key)
    assert Counter(r.prefecture_code for r in records).keys() == BOUNDS.keys() and len(records) >= 220
    for r in records:
        south, north, west, east = BOUNDS[r.prefecture_code]
        assert south < r.lat < north and west < r.lng < east, r.name
        assert "ODbL" in r.license_note and r.url == f"https://www.openstreetmap.org/{r.external_id}"
        assert r.source_key == "map_sights" and validate(normalize(r, 2))[1] == "published"
    # 白毫寺 is a temple in Tamba and another one in Nara.
    assert len({(match_key(r.name), r.prefecture_code) for r in records}) == len({r.external_id for r in records}) == len(records)
    hours = [f.opening_hours for f in ms.to_facts(ms.read(mp.FILE)) if f.opening_hours]
    assert len(hours) >= 30 and all(F.clean_hours(h) == h for h in hours)


def test_no_place_is_in_both_files():
    towns = ms.to_records(ms.read())
    both = [(a.name, b.name) for a in ms.to_records(ms.read(mp.FILE)) for b in towns
            if place_key(a.name) == place_key(b.name) and _haversine_m(a.lat, a.lng, b.lat, b.lng) < 1500]
    assert both == []


def test_refreshing_keeps_the_choice_and_leaves_out_what_the_map_has_wrong():
    old = {"lists": {}, "sights": [
        {"list": "osm", "osm": "way/1", "name": "城", "shown": "お城", "kind": "castle", "prefecture": "28", "ignore": ["price"], "price": [1, 1]},
        {"list": "osm", "osm": "node/2", "name": "閉まった館", "kind": "museum", "prefecture": "28"}]}
    elements = [{"type": "way", "id": 1, "center": {"lat": 34.8, "lon": 134.6}, "tags": {
        "name": "城", "charge": "1000 JPY", "fee": "yes", "opening_hours": "Mo-Su 09:00-16:00", "wikidata": "Q1"}}]
    new, missing = mp.rebuild(old, elements, date(2026, 12, 31))
    assert missing == ["閉まった館"] and new["lists"]["osm"]["as_of"] == "2026-12-31"
    assert new["sights"] == [{"list": "osm", "osm": "way/1", "name": "城", "shown": "お城", "kind": "castle", "prefecture": "28",
                              "ignore": ["price"], "lat": 34.8, "lng": 134.6, "wikidata": "Q1", "opening_hours": "Mo-Su 09:00-16:00"}]


def test_refreshing_asks_only_for_the_chosen_places():
    rows = [{"osm": "way/1"}, {"osm": "node/2"}, {"osm": "way/3"}]
    assert mp.query(rows) == "[out:json][timeout:60];(way(id:1,3);node(id:2););out center;"


def test_refreshing_the_town_lists_keeps_the_rows_of_other_lists():
    old = {"lists": {"p": {"credit": "町", "page": "p", "as_of": "2023-10-27", "fixed": True}},
           "sights": [{"list": "p", "name": "洞", "kind": "scenery", "prefecture": "28", "lat": 35.5, "lng": 134.8}]}
    assert ms.rebuild(old, []) == (old, [])


def test_closed_places_are_recognised_by_id_or_name():
    closed = [{"name": "遊園地", "wikidata": "Q7"}]

    def record(name, external_id, **extra):
        return RawRecord(source_key="x", external_id=external_id, name=name, url="u", extra=extra)

    assert checked.is_closed(record("遊園地", "way/1"), closed) and checked.is_closed(record("Park", "Q7"), closed)
    assert checked.is_closed(record("Park", "way/1", wikidata="Q7"), closed)
    assert not checked.is_closed(record("遊園地前公園", "way/2", wikidata=None), closed)
    names = {c["name"] for c in checked.read()["closed"]}
    assert not names & {r.name for r in ms.to_records(ms.read(mp.FILE))}
    assert all(c["wikidata"] and c["page"].startswith("https://") for c in checked.read()["closed"])


def test_what_was_checked_is_complete_and_from_the_places_own_pages():
    rows = checked.read()["facts"]
    assert len(rows) >= 20 and len({r["names"][0] for r in rows}) == len(rows)
    for r in rows:
        name = r["names"][0]
        assert r["page"].startswith("https://") and "公式" in r["credit"] and date.fromisoformat(r["as_of"]), name
        assert {"price_text", "opening_hours", "hours_note"} & r.keys() and ("price" not in r or 0 <= r["price"][0] <= r["price"][1]), name
        assert r.get("official_url", "https://").startswith("https://"), name
        assert "opening_hours" not in r or hours.is_valid(r["opening_hours"]), name
        assert all(date.fromisoformat(n["until"]) and n.get("on", "hours_note") in ("hours_note", "access_text") for n in r.get("notices", ())), name


def test_a_notice_is_shown_until_its_last_day():
    row = {"names": ["寺"], "lat": 34.8, "lng": 134.6, "price_text": "500円", "credit": "公式サイト", "page": "https://x", "as_of": "2026-12-31",
           "hours_note": "入館は16:30まで", "access_text": "ロープウェイで4分",
           "notices": [{"text": "2月は工事で休み", "until": "2027-02-28"}, {"text": "運休中", "until": "2027-10-28", "on": "access_text"}]}
    last, after = (checked.facts({"facts": [row]}, day)[0] for day in (date(2027, 2, 28), date(2027, 3, 1)))
    assert (last.hours_note, last.access_text) == ("入館は16:30まで。2月は工事で休み", "ロープウェイで4分。運休中")
    assert (after.hours_note, after.price) == ("入館は16:30まで", None) and "運休中" in after.access_text


def test_an_announced_price_applies_from_its_first_day():
    def price(name, *day):
        return next(f.price for f in checked.facts(checked.read(), date(*day)) if name in f.names)

    assert (price("二条城", 2027, 5, 31), price("二条城", 2027, 6, 1)) == ((1300, 1300), (2000, 2000))
    assert (price("薬師寺", 2027, 4, 15), price("薬師寺", 2027, 4, 16)) == ((1000, 1000), (1500, 1500))
    for r in checked.read()["facts"]:
        days = [date.fromisoformat(c["from"]) for c in r.get("later", ())]
        assert days == sorted(days) and all(c["price"][0] <= c["price"][1] and c["price_text"] for c in r.get("later", ())), r["names"][0]


def test_checked_hours_in_kyoto_and_osaka():
    def on(name, *day):
        text = next(r["opening_hours"] for r in checked.read()["facts"] if name in r["names"])
        return hours.times_text(hours.on(text, date(*day)))

    assert (on("清水寺", 2027, 1, 1), on("清水寺", 2027, 8, 1)) == ("6:00〜18:00", "6:00〜18:30")
    assert (on("南禅寺", 2026, 12, 31), on("南禅寺", 2027, 1, 1), on("南禅寺", 2027, 3, 1)) == ("休み", "8:40〜16:30", "8:40〜17:00")
    assert (on("東福寺", 2027, 3, 31), on("東福寺", 2027, 4, 1), on("東福寺", 2027, 11, 20)) == ("9:00〜16:00", "9:00〜16:30", "8:30〜16:30")
    # Coming-of-Age Day is a Monday; the museums that open on it close on the Tuesday.
    for name in ("京都国立博物館", "天王寺動物園", "大阪市立科学館", "国立国際美術館"):
        assert on(name, 2027, 1, 11) != "休み" and on(name, 2027, 1, 12) == on(name, 2027, 1, 18) == "休み", name
    assert (on("京都国立博物館", 2027, 1, 1), on("京都国立博物館", 2027, 1, 2), on("京都国立博物館", 2027, 1, 8)) == ("休み", "9:30〜17:00", "9:30〜20:00")
    assert (on("大阪歴史博物館", 2027, 1, 5), on("大阪歴史博物館", 2027, 2, 23), on("大阪歴史博物館", 2027, 2, 24)) == ("休み", "9:30〜17:00", "休み")
    assert (on("国立民族学博物館", 2027, 5, 5), on("国立民族学博物館", 2027, 5, 6)) == ("10:00〜17:00", "休み")  # named on its page


def test_checked_hours_in_shiga_and_wakayama():
    def on(name, *day):
        text = next(r["opening_hours"] for r in checked.read()["facts"] if name in r["names"])
        return hours.times_text(hours.on(text, date(*day)))

    # Closed on the weekday after every holiday, as on the calendar of 草津宿本陣.
    assert [on("草津宿本陣", 2027, *d) for d in ((1, 4), (1, 11), (1, 12), (2, 11), (2, 12), (3, 22), (3, 23))] == [
        "休み", "9:00〜17:00", "休み", "9:00〜17:00", "休み", "9:00〜17:00", "休み"]
    assert [on("水生植物公園みずの森", 2027, *d) for d in ((2, 23), (3, 2), (3, 14), (7, 18), (7, 20))] == [
        "9:30〜16:00", "9:00〜17:00", "休み", "7:00〜17:00", "休み"]
    assert [on("ブルーメの丘", 2027, *d) for d in ((1, 1), (1, 5), (1, 6), (1, 9), (3, 3), (11, 3), (11, 4))] == [
        "休み", "10:00〜16:00", "休み", "10:00〜16:00", "休み", "10:00〜17:00", "休み"]
    assert [on("醒井養鱒場", 2027, *d) for d in ((1, 5), (1, 6), (1, 9), (8, 4))] == ["9:30〜16:00", "休み", "8:30〜16:00", "不明"]
    assert [on("びわ湖バレイ", 2027, *d) for d in ((3, 22), (3, 23), (6, 1))] == ["8:30〜17:00", "休み", "不明"]
    assert [on("潮岬灯台", 2027, *d) for d in ((2, 7), (3, 7))] == ["9:00〜12:00、13:00〜16:30", "8:30〜12:00、13:00〜17:00"]
    assert (on("万博記念公園", 2027, 1, 1), on("万博記念公園", 2027, 1, 2), on("万博記念公園", 2027, 1, 6)) == ("休み", "9:30〜17:00", "休み")
    assert (on("大阪くらしの今昔館", 2027, 1, 5), on("大阪くらしの今昔館", 2027, 1, 6), on("大阪くらしの今昔館", 2027, 2, 24)) == ("休み", "10:00〜17:00", "10:00〜17:00")
    assert (on("大阪市立東洋陶磁美術館", 2027, 4, 16), on("大阪市立東洋陶磁美術館", 2027, 4, 17)) == ("休み", "9:30〜17:00")
    assert (on("大阪中之島美術館", 2027, 1, 4), on("大阪中之島美術館", 2027, 1, 5)) == ("休み", "10:00〜17:00")
    assert hours.on(next(r["opening_hours"] for r in checked.read()["facts"] if "大阪中之島美術館" in r["names"]), date(2027, 1, 11)) is None
    assert (on("通天閣", 2027, 1, 1), on("通天閣", 2027, 1, 2)) == ("10:00〜20:00", "9:00〜21:45")


def test_checked_hours_in_nara_shiga_and_wakayama():
    def on(name, *day):
        text = next(r["opening_hours"] for r in checked.read()["facts"] if name in r["names"])
        return hours.times_text(hours.on(text, date(*day)))

    assert (on("東大寺", 2027, 3, 31), on("東大寺", 2027, 4, 1)) == ("8:00〜17:00", "7:30〜17:30")
    # The shrine stays open through New Year's Eve.
    assert (on("橿原神宮", 2026, 12, 31), on("橿原神宮", 2027, 1, 1), on("橿原神宮", 2027, 1, 2)) == ("6:30〜24:00", "0:00〜22:00", "6:30〜20:00")
    assert (on("農業公園信貴山のどか村", 2027, 2, 24), on("農業公園信貴山のどか村", 2027, 2, 11), on("農業公園信貴山のどか村", 2027, 3, 3)) == ("休み", "9:30〜16:00", "9:30〜17:00")
    assert (on("今井まちなみ交流センター「華甍」", 2027, 1, 16), on("生駒山上遊園地", 2027, 1, 16), on("生駒山上遊園地", 2027, 4, 3)) == ("休み", "休み", "不明")
    for name in ("長浜曳山博物館", "長浜城歴史博物館", "国友鉄砲ミュージアム", "歴史に憩う橿原市博物館", "和歌山県立近代美術館"):
        assert on(name, 2027, 1, 11) != "休み" and on(name, 2027, 1, 12) == on(name, 2027, 1, 18) == "休み", name
    assert (on("滋賀県立琵琶湖博物館", 2027, 1, 3), on("滋賀県立琵琶湖博物館", 2027, 1, 11), on("滋賀県立琵琶湖博物館", 2027, 1, 12)) == ("休み", "9:30〜17:00", "9:30〜17:00")
    assert (on("彦根城博物館", 2026, 12, 31), on("彦根城博物館", 2027, 1, 1), on("彦根城博物館", 2027, 1, 18)) == ("休み", "9:00〜16:30", "休み")
    assert (on("慶雲館", 2027, 1, 9), on("慶雲館", 2027, 1, 10), on("慶雲館", 2027, 3, 11), on("慶雲館", 2027, 3, 20)) == ("休み", "9:00〜17:00", "休み", "9:30〜17:00")
    assert (on("大通寺", 2027, 1, 11), on("大通寺", 2027, 1, 12), on("大通寺", 2027, 1, 16), on("大通寺", 2027, 2, 1)) == ("10:00〜16:30", "休み", "10:00〜16:30", "10:00〜16:30")
    assert (on("和歌山城", 2026, 12, 31), on("和歌山城", 2027, 1, 1), on("和歌山城", 2027, 1, 2)) == ("休み", "6:00〜17:00", "9:00〜17:30")
    assert (on("アドベンチャーワールド", 2027, 1, 28), on("アドベンチャーワールド", 2027, 1, 29), on("アドベンチャーワールド", 2027, 6, 1)) == ("休み", "10:00〜17:00", "不明")


def test_checked_hours_know_holidays_and_closing_days():
    def on(name, *day):
        text = next(r["opening_hours"] for r in checked.read()["facts"] if name in r["names"])
        return hours.times_text(hours.on(text, date(*day)))

    assert (on("神戸海洋博物館", 2027, 1, 11), on("神戸海洋博物館", 2027, 1, 18)) == ("10:00〜18:00", "休み")  # 成人の日 / a usual Monday
    assert (on("王子動物園", 2027, 1, 20), on("王子動物園", 2027, 4, 1)) == ("休み", "9:00〜17:00")
    assert (on("風見鶏の館", 2027, 1, 19), on("明石市立天文科学館", 2027, 1, 12)) == ("休み", "休み")  # third, second Tuesday
    assert (on("神戸布引ハーブ園", 2027, 1, 25), on("神戸布引ハーブ園", 2027, 4, 3)) == ("休み", "10:00〜20:30")
    assert (on("竹田城", 2027, 1, 3), on("竹田城", 2027, 2, 1), on("竹田城", 2027, 10, 10)) == ("10:00〜15:00", "休み", "5:00〜17:00")


def test_checked_hours_of_the_famous_places_of_nara():
    def on(name, *day):
        text = next(r["opening_hours"] for r in checked.read()["facts"] if name in r["names"])
        return hours.times_text(hours.on(text, date(*day)))

    assert (on("法隆寺", 2027, 2, 21), on("法隆寺", 2027, 2, 22), on("法隆寺", 2027, 11, 4)) == ("8:00〜16:30", "8:00〜17:00", "8:00〜16:30")
    assert (on("室生寺", 2027, 3, 31), on("室生寺", 2027, 4, 1), on("岡寺", 2027, 2, 28), on("岡寺", 2027, 3, 1)) == ("9:00〜16:00", "8:30〜17:00", "8:30〜16:30", "8:30〜17:00")
    assert (on("海龍王寺", 2026, 12, 31), on("海龍王寺", 2027, 1, 1), on("海龍王寺", 2027, 8, 12)) == ("休み", "9:00〜16:30", "休み")
    # The days its calendar names, then Tuesdays, or the next working day after a holiday.
    assert [on("依水園", 2027, *d) for d in ((1, 23), (1, 24), (1, 26), (2, 1), (3, 17), (3, 23), (4, 2), (4, 3), (5, 4), (5, 6))] == [
        "休み", "9:30〜16:30", "休み", "休み", "9:30〜16:30", "休み", "休み", "9:30〜16:30", "9:30〜16:30", "休み"]
    assert (on("飛鳥資料館", 2027, 1, 3), on("飛鳥資料館", 2027, 1, 4), on("飛鳥資料館", 2027, 1, 5)) == ("休み", "休み", "9:00〜16:30")
    assert (on("平城宮跡資料館", 2027, 1, 11), on("平城宮跡資料館", 2027, 1, 12), on("平城宮跡資料館", 2027, 2, 20)) == ("9:00〜16:30", "休み", "休み")
