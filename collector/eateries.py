"""Finding the places to eat in municipal sightseeing lists (pure; unit-tested).

The lists mix temples, hotels, shops and restaurants without saying which is
which. A row counts as a place to eat only when its name, its menu prices or its
description plainly say so: a missed restaurant is better than sending someone
to lunch at a car park.
"""

from __future__ import annotations

import re
import unicodedata

# Lunch is a meal; tea with a sweet is not.
LIGHT = {"cafe", "sweets"}

# Name, menu or description -> kind of cooking; the first that fits wins.
_KINDS: list[tuple[str, str]] = [
    ("shojin", r"精進|普茶|鉄鉢料理"),
    ("kyoto-cuisine", r"筍|たけのこ"),
    ("unagi", r"うなぎ|ウナギ|鰻|うな重"),
    ("tofu", r"湯豆腐|ゆどうふ|湯どうふ|豆腐料理|豆腐懐石|ゆば|湯葉"),
    ("sushi", r"寿司|鮨|すし"),
    ("sukiyaki", r"すき焼|すきやき|しゃぶしゃぶ"),
    ("yakiniku", r"焼肉"),
    ("steak", r"ステーキ|鉄板焼"),
    ("okonomiyaki", r"お好み焼|洋食焼|ぼてぢゅう|壱銭洋食"),
    ("kushikatsu", r"串カツ|串かつ"),
    ("tempura", r"天ぷらと|天ぷら(?:専門|の店|料理)"),
    ("chicken", r"水炊き|水たき|水だき|鶏料理|鳥料理|親子丼|やきとり|焼き鳥|地鶏"),
    ("soba", r"そば|蕎麦"),
    ("udon", r"うどん"),
    ("ramen", r"ラーメン"),
    ("chinese", r"中国料理|中華(?!食材)|北京料理|広東|四川"),
    ("western", r"欧風料理|フレンチ|フランス料理|イタリア|ロシア料理|洋食|ハンバーグ|ビーフカレー|スパゲ|ステーキハウス"),
    ("asian", r"タイ料理|インド料理|韓国料理"),
    ("kyoto-cuisine", r"京料理|懐石|会席|料亭|川床"),
    ("seafood", r"海鮮|活魚|魚料理|かに料理|ふぐ|鮎"),
    ("sweets", r"団子|だんご|ぜんざい|しるこ|甘味|パフェ|わらび餅|桜もち|和菓子|生菓子|葛切|くずきり|[^\s、。]餅"),
]
_BROAD: list[tuple[str, str]] = [
    ("cafe", r"カフェ|喫茶|珈琲|コーヒー|(?i:cafe)"),
    ("japanese", r"和食|日本料理|食堂|食事処|料理|弁当|御膳|膳"),
]

_NAMED = re.compile(
    r"料理|食堂|レストラン|寿司|鮨|すし|うどん|そば|蕎麦|ラーメン|カフェ|珈琲|お好み焼|たこ焼|焼肉|居酒屋|割烹|洋食|ステーキ"
    r"|すき焼|うなぎ|鰻|食事処|お昼|茶寮|菓寮|ゆどうふ|湯豆腐|喫茶|茶屋|茶家|料亭|酒房|(?i:cafe|dining|bistro|restaurant)")
# Something else, whatever it may also serve.
_OTHER = re.compile(
    r"ホテル|旅館|[^\s]宿|の宿|民宿|温泉|ロッジ|ユースホステル|キャンプ|公園|[寺院]$|神社|美術館|博物館|ミュージアム|記念館|会館|資料"
    r"|図書館|商店街|(?:横丁|通り|小路|町|新地|跡|邸|村|市|荘|駅|座|ダム|工房|の里)$|町\(|界隈|道の駅|里の駅|体験|教室|牧場|農園|農場"
    r"|農業|栗園|センター|休憩所|市場|朝市|案内|交流|劇場|ホール|タワー|プラザ|百貨店|シティ|モール|ショップ|ワイン|酒造|フェスタ|祭"
    r"|屋形船|クルーズ|直売|海水浴|ハーバー|ガーデン|パーク|茶屋町|サンプル|フクロウ|メイド|住宅|納豆|工場|能楽堂|繁昌亭|駐車場|茶室|茶舗|もみじの天ぷら|風夢|体験|大学"
    r"|インフォメーション|(?i:museum|making|cooking|ceremony|stadium|cruise|hotel|gallery|resort|city|plaza|station)")
_LODGING = re.compile(r"客室|宿泊|1泊|一泊|泊まれ|浴場|露天風呂|入浴|湯宿|お宿|宿です")
_SWEET_SHOP = re.compile(r"菓子(?!処)|菓匠")
_TEA_ROOM = re.compile(r"喫茶|茶寮|茶房|甘味処|イートイン")
_CRAFT = re.compile(r"\d?体験|陶芸|七宝|絵付|手づくり教室")
_NOT_FOOD = re.compile(r"カルチャー|ポーセラーツ|カラオケ|学生|メイド|アニメ|土産物|売り?場|テナント|専門店街|商業施設|複合施設|境内にある寺|本尊|レンタサイクル|直売")
_OTHER_FEE = re.compile(r"体験コース|着物|レンタ|入場|入館|入園|駐車|自動車|ガイド|教室|絵付|宿泊|乗船|釣|狩り|拾い|前売|観覧|練習|見学 \d|見学コース")
_YEN = r"(\d{1,3}(?:,\d{3})+|\d{2,6})\s*円"
_DISH = re.compile(
    r"(?:ランチ|ディナー|定食|懐石|会席|弁当|辨當|膳|うどん|そば|丼|うな重|料理|鍋|カレー|寿司|すし|ケーキ|コーヒー|珈琲|点心|ゆば|湯葉|どうふ|豆腐"
    r"|抹茶|ぜんざい|水炊き|水だき|やきとり|パフェ|フカヒレ|めし|豚玉|(?:^|[ 。)])(?:お?昼|夜))[^円]{0,40}?" + _YEN)
_FOOD = (r"(?:料理|うなぎ|鰻|すっぽん|うどん|そば|蕎麦|ラーメン|寿司|すし|天ぷら|串カツ|とんかつ|お好み焼き?|たこ焼き?|ステーキ|すき焼き?"
         r"|しゃぶしゃぶ|焼肉|湯豆腐|ゆば|湯葉|おばんざい|スパゲティー?|ふぐ|鍋|カレー|洋食|フレンチ|イタリアン|甘味|みたらし団子|懐石|会席"
         r"|和食|ハンバーグ|筍)")
_HOUSE = r"(?:専門店|料理店|の店|のお店|屋さん|料亭|の老舗|レストラン|食事処|食堂|そば屋|蕎麦屋|うどん屋|居酒屋|喫茶店|割烹)"
_TOLD = re.compile(
    rf"{_FOOD}[^。]{{0,16}}{_HOUSE}|{_HOUSE}[^。]{{0,16}}{_FOOD}"
    rf"|{_FOOD}[^。]{{0,20}}(?:が|を)[^。]{{0,8}}(?:味わえる|いただける|食べられる)")


def plain(value: str | None) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value or "")).strip()


def is_eatery(name: str, about: str | None, price: str | None) -> bool:
    name, about, price = plain(name), plain(about), plain(price)
    if _OTHER.search(name) or _NOT_FOOD.search(about[:120]) or _LODGING.search(about + price):
        return False
    if _SWEET_SHOP.search(name) and not _TEA_ROOM.search(name):
        return False
    if _CRAFT.match(price) or re.match(r"\D*\d*パック|[^円]{0,20}\d*パック", price) or re.match(r"[^円]{0,24}体験", price):
        return False  # what it mostly sells is not a meal
    if _NAMED.search(name):
        return True
    if _OTHER_FEE.search(price):
        return False
    return bool(_DISH.search(price) or _TOLD.search(about[:120]))


_MEAL = re.compile(r"御膳(?!しるこ)|鍋|定食|弁当|懐石|会席|丼|ごはん|おそば")     # served besides the sweets


def cuisine(name: str, about: str | None, price: str | None) -> str:
    """Kind of cooking: by the name, else by what the description starts with, else by the menu."""
    texts = plain(name), plain(about)[:90], plain(price)[:120], plain(about)
    for kinds in (_KINDS, _BROAD):
        for text in texts:
            for kind, words in kinds:
                if re.search(words, text) and not (kind == "sweets" and text != texts[0] and _MEAL.search(texts[2])):
                    return kind
    return "restaurant"


_WEEKLY = re.compile(r"^(?:毎週)?((?:[月火水木金土日]曜日?(?!日?不定休)(?:定休)?[・、,]?)+)(?!の?み)")


def visiting_hours(days: str | None, note: str | None) -> tuple[str | None, str | None]:
    """Opening hours from lists that write 休日：水曜日 into the column for opening days.

    Returns (OpenStreetMap syntax or None, the words to show). None as well when the
    closing day is there but cannot be told: 本店 水曜日 別館 木曜日.
    """
    from facts import hours_from_note, with_moved_day

    note = re.split(r"※?(?:現在、)?新型コロナ|※[^※]*(?:時短|短縮|緊急事態)", plain(note))[0].strip()  # long over
    m = re.match(r"休日\s*:\s*(.*)", plain(days))
    closed = re.split(r"※?新型コロナ", m[1])[0].strip() if m else ""
    closed = "" if closed.isdigit() else closed
    shown = " ".join(t for t in (note, f"休み: {closed}" if closed else "") if t) or None
    weekly = _WEEKLY.match(closed)
    if re.search(r"[月火水木金土日]曜", closed) and not weekly:
        return None, shown
    closing = "・".join(re.findall(r"([月火水木金土日])曜", weekly[1])) if weekly else ""
    eating = re.sub(r"^\S*販売\s*[\d時分~]+", "", note)   # not when the shop in front is open
    return with_moved_day(hours_from_note(f"{eating} 定休日:{closing}" if closing else eating), shown), shown


# Amounts for something other than a meal for one.
_PIECE = re.compile(r"(?:\d\s*(?:個|本|袋|枚|貫|皿|棹|箱|パック|人前|g|kg|切)|入り?\)?|持ち?帰り[^円]{0,14}|ドリンク|飲み物|原酒|串焼き|宴会[^円]{0,6}|パーティ[^円]{0,8}|体験[^円]{0,24}|作り[^円]{0,24}|サービス料|別途)\D{0,8}$")
_PER_PIECE = re.compile(r"^\s*(?:\((?:宴会|[2-9]人前)|/\s*(?:個|本|皿))")
_SWEET = re.compile(r"抹茶|菓子|餅|ぜんざい|しるこ|くずきり|ケーキ|コーヒー")
_LUNCH = re.compile(r"(?:昼(?![、・/]?\s*夜)|ランチ)[^円夜]{0,24}$")
_SMALLEST, _LARGEST = 400, 60_000


def meal_price(text: str | None) -> tuple[int, int] | None:
    """What one person pays for a meal, cheapest (lunch if it says so) and dearest, from the menu text."""
    text = plain(text)
    lunch, other, sweet, skipped = [], [], [], False
    for m in re.finditer(_YEN, text):
        yen = int(m[1].replace(",", ""))
        before = re.sub(r"^\s*\([^()]*\)", "", text[:m.start()].split("円")[-1])
        until = re.fullmatch(r"\s*[~-]\s*", before)   # the end of a range is what its start was
        skipped = skipped if until else bool(_PIECE.search(before) or _PER_PIECE.match(text[m.end():]))
        if skipped or not _SMALLEST <= yen <= _LARGEST:
            continue
        at_lunch = _LUNCH.search(before) or re.match(r"\s*\(?ランチ", text[m.end():])
        (lunch if at_lunch else sweet if _SWEET.search(before) else other).append(yen)
    if not other or not _MEAL.search(text):
        other += sweet
    if not lunch and not other:
        return None
    return min(lunch or other), max(lunch + other)
