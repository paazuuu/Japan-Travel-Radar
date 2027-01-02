"""Food attribute inference for restaurants (pure; unit-tested).

Maps an OSM/cuisine string + name into the boolean food attributes and food
tags the app uses. Fact-based only (keyword match) — no fabrication.
"""

from __future__ import annotations

import re

# keyword -> attribute
_FISH = ["sushi", "seafood", "fish", "unagi", "寿司", "鮨", "海鮮", "魚料理", "魚介", "刺身", "まぐろ", "kaisen", "うなぎ", "ウナギ", "鰻",
         "鮎", "ふぐ", "かに料理", "にしん", "鯖"]
_MEAT = ["yakiniku", "steak", "barbecue", "bbq", "burger", "meat", "sukiyaki", "shabu", "chicken", "yakitori", "tonkatsu", "kushikatsu",
         "焼肉", "ステーキ", "串カツ", "とんかつ", "唐揚", "すき焼", "しゃぶしゃぶ", "水炊き", "水たき", "牛肉", "和牛", "地鶏", "鳥料理", "鶏料理",
         "親子丼", "ぼたん鍋", "鴨すき"]
# A claim people rely on: vegetable dishes (湯葉, おばんざい) are often made with fish stock.
_VEG = ["vegetarian", "ベジタリアン", "精進料理", "普茶料理"]
_VEGAN = ["vegan", "ヴィーガン", "ビーガン"]
_BUFFET = ["buffet", "食べ放題", "バイキング", "ビュッフェ", "ブッフェ"]
# "japanese" alone says nothing about the region.
_LOCAL = ["regional", "ramen", "udon", "soba", "okonomiyaki", "takoyaki", "kushikatsu", "kushiage", "kaiseki", "kyoto-cuisine", "tofu", "shojin",
          "郷土", "名物", "元祖", "ラーメン", "うどん", "そば", "お好み焼", "たこ焼", "串カツ", "京料理", "ゆば", "湯葉", "湯豆腐", "明石焼", "柿の葉", "ぼたん鍋"]

# cuisine token (OpenStreetMap's, or one of eateries.py) -> our category; the first that fits
_CATEGORY = {
    "shojin": "shojin", "kyoto-cuisine": "kyoto-cuisine", "kaiseki": "kyoto-cuisine", "unagi": "unagi", "eel": "unagi",
    "tofu": "tofu", "sushi": "sushi", "seafood": "seafood", "ramen": "ramen", "udon": "udon", "soba": "soba", "okonomiyaki": "okonomiyaki",
    "takoyaki": "takoyaki", "kushikatsu": "kushikatsu", "kushiage": "kushikatsu", "tonkatsu": "tonkatsu", "tempura": "tempura",
    "sukiyaki": "sukiyaki", "shabu": "sukiyaki", "yakiniku": "yakiniku", "barbecue": "yakiniku", "steak": "steak",
    "yakitori": "chicken", "chicken": "chicken", "noodle": "noodles", "curry": "curry", "burger": "burger", "italian": "western",
    "pizza": "western", "pasta": "western", "french": "western", "spanish": "western", "western": "western", "chinese": "chinese",
    "korean": "asian", "thai": "asian", "indian": "asian", "vietnamese": "asian", "asian": "asian",
    "dessert": "sweets", "cake": "sweets", "ice_cream": "sweets", "sweets": "sweets", "wagashi": "sweets",
    "coffee": "cafe", "cafe": "cafe", "tea": "cafe", "bakery": "cafe", "sandwich": "cafe",
    "izakaya": "izakaya", "japanese": "japanese",
}


def _hit(text: str, kws: list[str]) -> bool:
    return any(k in text for k in kws)


def infer_food(cuisine: str | None, name: str | None = None, about: str | None = None) -> dict:
    """Return {category, fish, meat, vegetarian, vegan, local_specialty, tags}."""
    kinds = [k.strip() for k in re.split(r"[,;]", (cuisine or "").lower()) if k.strip()]
    text = " ".join([*kinds, name or "", about or ""]).lower()

    # The first cuisine named is the main one; "steak_house" and "coffee_shop" count too.
    category = next((cat for kind in kinds for token, cat in _CATEGORY.items() if token in kind), None)
    fish = _hit(text, _FISH) or category in ("sushi", "seafood", "unagi")
    meat = _hit(text, _MEAT)
    vegan = _hit(text, _VEGAN)
    veg = vegan or _hit(text, _VEG)
    local = _hit(text, _LOCAL)

    tags: list[str] = []
    if fish:
        tags.append("魚")
    if "sushi" in text or "寿司" in text or "鮨" in text:
        tags.append("寿司")
    if "seafood" in text or "海鮮" in text:
        tags.append("海鮮")
    if meat:
        tags.append("肉")
    if _hit(text, ["ramen", "udon", "soba", "noodle", "ラーメン", "うどん", "そば", "麺"]):
        tags.append("麺")
    if veg or _hit(text, ["野菜", "湯葉", "おばんざい"]):
        tags.append("野菜")
    if vegan:
        tags.append("ヴィーガン")
    if local:
        tags.append("郷土料理")
    if "cafe" in text or "カフェ" in text:
        tags.append("カフェ")

    return {
        "category": category or "restaurant",
        "fish": fish, "meat": meat, "vegetarian": veg, "vegan": vegan,
        "local_specialty": local, "buffet": _hit(text, _BUFFET), "tags": sorted(set(tags)),
    }
