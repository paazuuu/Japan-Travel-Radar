"""Finding restaurants in municipal lists; every row is one that a list really has."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import eateries as E  # noqa: E402
import presets  # noqa: E402
from sources.bodik_facilities import map_eateries  # noqa: E402


@pytest.mark.parametrize("name, about, price", [
    ("瓢亭", "約450年前、南禅寺境内の門番所を兼ねて腰掛茶屋として店を開いた", "昼　20,000円～（税サ別）朝粥　4,000円"),
    ("鳥岩楼", "鳥料理専門店。", "水炊き　7,500円～親子丼　900円"),
    ("本家尾張屋", "室町時代から続いているというそば屋さん。", "せいろそば　990円天ぷらそば　1,925円"),
    ("お食事処　油屋", "", ""),
    ("鮎茶屋平野屋", "約四百年続く鮎料理の老舗。", "鮎料理　15,000円～"),
])
def test_places_to_eat(name, about, price):
    assert E.is_eatery(name, about, price)


@pytest.mark.parametrize("name, about, price", [
    ("清水寺", "音羽山の中腹にある寺院。", "大人　400円"),
    ("道の駅　瑞穂の里さらびき", "地元の食材を使ったレストランがある", ""),
    ("料理旅館　鶴清", "京料理が味わえる", "1泊2食　25,000円～"),
    ("嵯峨豆腐森嘉", "創業は安政年間", "嵯峨豆腐1パック（2丁分入・1パック）410円"),
    ("カフェ工房風夢", "七宝焼の体験ができる", "七宝焼　1,500円～"),
    ("美好園茶舗", "", "［1］抹茶体験　1人500円"),
    ("神戸医療未来大学　学生食堂", "", ""),
    ("天神橋筋商店街", "食堂や喫茶店が並ぶ", ""),
])
def test_everything_else(name, about, price):
    assert not E.is_eatery(name, about, price)


@pytest.mark.parametrize("menu, price", [
    ("昼　20,000円～（税サ別）夜　25,000円～（税サ別）朝粥　4,000円", (20000, 25000)),       # lunch, not breakfast
    ("水炊き　7,500円～親子丼　900円", (900, 7500)),
    ("14,000円（通常平均）　3,000円（ランチ平均）", (3000, 14000)),
    ("鴨すき鍋　2,500円ちんざん御膳　1,500円椿餅・草餅と抹茶セット　400円", (1500, 2500)),   # the sweets do not count
    ("白玉あんみつ　1,100円抹茶ババロアパフェ　1,500円", (1100, 1500)),                     # unless there is nothing else
    ("寿司1皿2貫　130円～620円（税込）", None),                                          # by the plate
    ("鯖姿寿司　1本2人前　4,860円", None), ("着物レンタル", None), ("", None), (None, None),
])
def test_meal_price(menu, price):
    assert E.meal_price(menu) == price


@pytest.mark.parametrize("days, note, hours", [
    ("休日：水曜日", "11時～20時（ラストオーダー）", "Mo,Tu,Th,Fr,Sa,Su 11:00-20:00"),
    ("休日：月曜日（祝日の場合は翌日）", "昼　12時～14時夜　17時～21時", 'Tu,We,Th,Fr,Sa,Su 12:00-14:00,17:00-21:00; Mo off "祝日なら翌日"; PH 12:00-14:00,17:00-21:00'),
    ("休日：木曜日、水曜日不定休", "11時～17時", "Mo,Tu,We,Fr,Sa,Su 11:00-17:00"),
    ("休日：無休", "販売　9時～18時喫茶　10時～17時", "10:00-17:00"),
    ("休日：本店　水曜日別館　木曜日", "11時～19時", None),       # which one is it
    ("休日：偶数月は火曜日", "11時～19時", None),
    ("休日：不定休", "水炊き　17時～20時親子丼　12時～14時", None),
])
def test_visiting_hours(days, note, hours):
    got, shown = E.visiting_hours(days, note)
    assert got == hours and "休み: " in shown


def test_temporary_hours_are_left_out():
    assert E.visiting_hours("休日：無休", "11時～20時※緊急事態宣言下、11時～15時") == ("11:00-20:00", "11時~20時 休み: 無休")


def test_a_row_becomes_a_restaurant():
    row = {"名称": "株式会社　うなぎ川", "緯度": "35.0 ", "経度": "135.7 ", "料金（詳細）": "うな重　3,000円", "説明": "うなぎ専門店。",
           "URL": "http://example.jp", "利用可能日時特記事項": "11時～20時", "利用可能曜日": "休日：水曜日", "情報更新日": "2021-02-05"}
    (r,) = map_eateries([row, {**row, "緯度": ""}, {**row, "名称": "清水寺", "料金（詳細）": "", "説明": ""}], key="facilities:x", credit="c",
                        page="https://data.bodik.jp/x", as_of="2022-04-18", prefecture="26")
    assert (r.name, r.category, r.source_key, r.official_url) == ("うなぎ川", "unagi", "facilities:x", "http://example.jp")
    assert r.extra["price"] == (3000, 3000) and r.extra["as_of"] == "2021-02-05"
    assert r.extra["opening_hours"] == "Mo,Tu,Th,Fr,Sa,Su 11:00-20:00"


def test_bundled_restaurants_are_complete_and_credited():
    rows = presets.read()
    assert len(rows) > 100 and len({(r.source_key, r.external_id) for r in rows}) == len(rows)
    for r in rows:
        assert "サンプル" not in r.name and "観光施設一覧" in r.license_note and r.url.startswith("https://data.bodik.jp/")
        assert 33 < r.lat < 36 and 134 < r.lng < 137 and r.prefecture_code in {"26", "27", "28"}
        assert E.is_eatery(r.name, r.description, r.extra.get("price_text"))
    with open(presets.FILE, encoding="utf-8") as fh:
        assert isinstance(json.load(fh), list)
