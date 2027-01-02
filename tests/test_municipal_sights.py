"""The sights that come with the site, and reading the lists they come from."""

import os
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import facts as F  # noqa: E402
from deduplicator import _haversine_m, match_key  # noqa: E402
from normalizer import normalize  # noqa: E402
from sources import bodik_facilities as bf  # noqa: E402
from sources import municipal_sights as ms  # noqa: E402
from validator import validate  # noqa: E402

TODAY = date(2026, 12, 30)
# south, west, north, east
BOUNDS = {"25": (34.79, 135.76, 35.71, 136.46), "26": (34.70, 134.85, 35.78, 136.06), "27": (34.27, 135.09, 35.06, 135.75),
          "28": (34.15, 134.25, 35.68, 135.47), "29": (33.85, 135.53, 34.79, 136.23), "30": (33.43, 134.99, 34.39, 136.02)}


def test_bundled_sights_are_complete_credited_and_in_their_prefecture():
    records = ms.to_records(ms.read())
    per_prefecture = Counter(r.prefecture_code for r in records)
    assert len(records) >= 150 and set(per_prefecture) == set(BOUNDS)
    for r in records:
        south, west, north, east = BOUNDS[r.prefecture_code]
        assert south < r.lat < north and west < r.lng < east, r.name
        assert any(name in r.license_note for name in ("Creative Commons Attribution", "CC-BY-4.0", "Public Data License", "国土交通省", "公共データ利用規約", "の地図で確認")), r.name
        assert r.url.startswith(("https://data.bodik.jp/dataset/", "https://nlftp.mlit.go.jp/isj/", "https://maps.gsi.go.jp/",
                                 "https://www.e-shigaraki.org/", "https://www.wakayama-kanko.or.jp/", "https://www.ine-kankou.jp/",
                                 "https://www.awajishima-kanko.jp/", "https://nachikan.jp/", "https://osaka-info.jp/",
                                 "https://www.hyogo-tourism.jp/", "https://www.biwako-visitors.jp/")), r.name
        assert validate(normalize(r, 1))[1] == "published"
    assert len({match_key(r.name) for r in records}) == len({r.external_id for r in records}) == len(records)


def test_bundled_facts_are_readable_and_hold_no_past_notices():
    facts = ms.to_facts(ms.read(), TODAY)
    hours = [f.opening_hours for f in facts if f.opening_hours]
    assert len(hours) >= 80 and all(F.clean_hours(h) == h for h in hours)
    assert all(f.bundled and f.as_of and f.source for f in facts)
    assert not [f.names[0] for f in facts for t in (f.description, f.hours_note) if t and ("休館中" in t or "当面の間" in t or t.startswith("※新型"))]


def test_everyday_names_and_the_official_ones():
    by_name = {r.name: r for r in ms.to_records(ms.read())}
    assert {"慈照寺", "慈照寺（銀閣寺）"} <= set(by_name["銀閣寺"].extra["other_names"])
    assert "清水寺" not in by_name    # the site has it from elsewhere; only its hours come from here
    assert any(f.names[0] == "清水寺" and f.opening_hours for f in ms.to_facts(ms.read()))


def test_lists_that_are_not_read_again_have_no_duplicate_of_the_map():
    from sources import map_sights

    ours, map_names = ms.to_records(ms.read()), {(r.prefecture_code, match_key(r.name)) for r in ms.to_records(ms.read(map_sights.FILE))}
    assert not [r.name for r in ours if (r.prefecture_code, match_key(r.name)) in map_names]
    by_name = {r.name: r for r in ours}
    assert "園城寺" in by_name["三井寺"].extra["other_names"] and by_name["橋杭岩"].license_note.startswith("和歌山県")


def test_positions_worked_out_from_an_address_say_so():
    ours = [r for r in ms.to_records(ms.read()) if r.external_id.startswith("address:")]
    assert {"元興寺", "多賀大社", "熊野速玉大社"} <= {r.name for r in ours}
    assert all("国土交通省" in r.license_note and "住所から" in r.license_note for r in ours)
    from_the_map = {r.name for r in ms.to_records(ms.read()) if r.external_id.startswith("map:") and "国土地理院" in r.license_note}
    assert {"興福寺", "熊野本宮大社", "MIHO MUSEUM"} <= from_the_map


def test_refreshing_keeps_the_choice_and_names_what_is_gone():
    old = {"lists": {}, "sights": [
        {"list": "l", "name": "城", "shown": "お城", "kind": "castle", "prefecture": "27", "price": [1, 1], "lat": 1, "lng": 1},
        {"list": "l", "name": "寺", "kind": "temple", "prefecture": "27", "at": [34.5, 135.5]}, {"list": "l", "name": "池", "kind": "lake", "prefecture": "27"}]}
    ds = {"key": "l", "credit": "町", "page": "p", "as_of": "2026-01-01", "url": "u"}
    facts = [F.Fact([n], 34.1234567, 135.2, "町", "p", 0, price=(500, 500)) for n in ("城", "寺", "土産店")]
    new, missing = ms.rebuild(old, [(ds, facts)])
    assert missing == ["池"] and new["lists"] == {"l": {"credit": "町", "page": "p", "as_of": "2026-01-01"}}
    castle, temple = new["sights"]
    assert castle == {"list": "l", "name": "城", "shown": "お城", "kind": "castle", "prefecture": "27", "lat": 34.123457, "lng": 135.2, "price": (500, 500)}
    assert (temple["lat"], temple["lng"]) == (34.5, 135.5)


def _rows(points):
    return [{"名称": f"施設{i}", "緯度": str(a), "経度": str(o), "説明": "x"} for i, (a, o) in enumerate(points)]


def test_a_list_in_degrees_minutes_and_seconds_is_understood():
    # 仁徳天皇陵古墳 is at 34°33'51.5" 135°29'14.9"
    dms = [(34.33515131 + i * 0.0001, 135.2914901) for i in range(9)]
    placed = bf.positions(_rows([*dms, (34.57607612, 135.4700621), (34.58267, 135.48537)]))
    assert _haversine_m(*placed[0], 34.5643, 135.4875) < 20
    assert placed[-2:] == [(34.57607612, 135.4700621), (34.58267, 135.48537)]    # two were written as decimals


def test_ordinary_lists_stay_as_they_are():
    decimals = [(34.3351 + i * 0.0083, 135.2914 + i * 0.0077) for i in range(20)]
    assert bf.positions(_rows(decimals)) == decimals
    assert bf.positions(_rows([(34.3351, 135.2914)] * 3)) == [(34.3351, 135.2914)] * 3    # too few to tell
    assert bf.positions([{"名称": "x", "緯度": "", "経度": ""}]) == [(None, None)]


def test_notices_that_had_their_day_are_dropped():
    corona = "※新型コロナウイルス感染症拡大防止のため、営業日時が変更になる可能性があります。詳しくは公式ホームページでご確認ください。 大観覧車。"
    assert bf._current(corona, False) == "大観覧車。"
    assert bf._current("※当館は工事のため長期休館中です。リニューアルオープンは2024年春頃を予定しています。  美術館。", False) == "美術館。"
    assert bf._current("9時~21時※当面の間、11時~19時", True) == "9時~21時"
    assert bf._current("9時~21時※当面の間、11時~19時", False) == "9時~21時※当面の間、11時~19時"


def test_a_description_ends_before_the_application_form():
    row = _rows([(35.0, 135.7)])[0] | {"説明": "銀閣（国宝）のある寺。〈銀閣寺坐禅会〉申込みは往復ハガキにて。"}
    assert bf.map_facts([row], "町", "p", "2026-01-01", TODAY)[0].description == "銀閣(国宝)のある寺。"


def test_free_with_a_pass_is_not_free():
    price = lambda text: F.parse_price(text)[0]  # noqa: E731
    assert price("大阪楽遊パスをご利用の場合、15:00まで入場無料【大人】2,000円【小人】500円") == (2000, 2000)
    assert price("手帳の提示で入館無料 大人 700円") == (700, 700)
    assert price("拝観無料") == (0, 0) and price("天満宮への参拝は無料宝物殿 一般 800円") == (0, 0)


def _plan(known, origins, fact, **kw):
    spot = F._Spot("1", "寺", 0, 0, False, dict.fromkeys(F._COLUMNS) | known, origins, **kw)
    return F.plan_changes(spot, [fact], "2026-12-30")[:2]


def test_bundled_facts_give_way_to_collected_ones():
    fact = F.Fact(["寺"], 0, 0, "町", "p", F.MUNICIPAL, opening_hours="09:00-16:00", description="古い説明", price=(400, 400), bundled=True)
    values, origin = _plan({}, {}, fact)
    assert values["opening_hours"] == "09:00-16:00" and origin["hours"]["bundled"] is True
    newer = {g: {"source": "OSM"} for g in ("hours", "about", "price")}
    assert _plan({"opening_hours": "09:00-17:00"}, newer, fact, from_wikidata=True) == ({}, {})
    # and a refreshed file may correct what an earlier one said
    assert _plan({"opening_hours": "09:00-17:00"}, {"hours": {"bundled": True}}, fact)[0]["opening_hours"] == "09:00-16:00"
    fact.bundled = False
    values, origin = _plan({"opening_hours": "10:00-16:00"}, {"hours": {"bundled": True}}, fact)
    assert values["opening_hours"] == "09:00-16:00" and "bundled" not in origin["hours"]
