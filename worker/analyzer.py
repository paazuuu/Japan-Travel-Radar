"""Spot analysis (05_MVP3_AI_ANALYSIS.md).

Produces the fixed structured output:
  { summary, categories, tags, best_season, travel_types, food_tags, confidence }

Primary implementation is a deterministic rule-based classifier so the pipeline
runs offline and is unit-testable. When AI_API_KEY is configured the LLM path
(ai_client) can refine results, but it must return the same schema and never
invent facts (hours, prices, "open now") — see 05 "行わせない".
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

# Bump when the rules change: rows from older rules are then analysed again.
MODEL_ID = "rule-based/v6"

# Words that say what is special about a place. They are clear enough to be looked
# for in a long description, which the rules below are not: there, 海 is found in
# 東海道 and 山 in the name of the founder.
_CHERRY = ["桜の", "桜が", "桜と", "桜や", "桜、", "桜・", "桜並木", "桜園", "夜桜", "花見", "しだれ桜", "ソメイヨシノ"]
_AUTUMN = ["紅葉", "もみじ", "モミジ"]
_NIGHT = ["夜景", "ルミナリエ", "イルミネーション", "ライトアップ", "花灯路"]
_THEME_RULES: dict[str, list[str]] = {
    "絶景": ["絶景", "展望", "眺望", "一望", "眺めが", "眺めは", "眺めを", "見晴らし", "パノラマ", "夜景", "大観覧車", "海峡大橋"],
    "写真映え": ["映え", "インスタ", "フォトジェニック", "撮影スポット", *_CHERRY, *_AUTUMN, *_NIGHT],
    "夜景": _NIGHT,
    "桜": _CHERRY,
    "紅葉": _AUTUMN,
    "花": [*_CHERRY, "梅林", "梅園", "梅の名所", "あじさい", "アジサイ", "紫陽花", "つつじ", "ツツジ", "バラ園", "ばら園",
          "バラが", "バラの", "ひまわり", "コスモス", "花しょうぶ", "花菖蒲", "牡丹の", "牡丹が", "ぼたん園", "藤棚",
          "藤の花", "藤の名所", "萩の", "椿の", "花の寺", "花畑", "植物園", "四季折々の花", "季節の花"],
}

# Keyword -> spot tag (05 スポットタグ)
_TAG_RULES: dict[str, list[str]] = {
    "絶景": ["タワー", "滝"],
    "歴史": ["城", "城跡", "神社", "大社", "寺", "寺院", "神宮", "天満宮", "八幡宮", "城南宮", "遺跡", "史跡", "博物館", "資料館"],
    "文化": ["美術館", "博物館", "ミュージアム", "文化", "図書館", "建築"],
    "自然": ["公園", "湖", "滝", "ビーチ", "海岸", "海辺", "海水浴", "植物園", "高原"],
    "温泉": ["温泉", "湯"],
    "家族向け": ["水族館", "動物", "テーマパーク", "科学館", "公園", "パンダ"],
}

# 山 and 海 are in many names that have nothing to do with them (竈山神社, 曳山博物館,
# 海洋堂), so for these two a single character is not enough. 比叡山延暦寺 and
# 生駒山上遊園地 are on mountains, and that is what the list of names is for.
_TAG_PATTERNS = {
    "山": re.compile(r"山(?=$|[\s（(・])|山頂|山岳|霊山|登山|ハイキング|高原|六甲|(?:高野|比叡|生駒|信貴|金剛|葛城|伊吹|愛宕|鞍馬|摩耶|書写|吉野|若草|大江|笠置|犬鳴|槇尾|青葉|五月)山"),
    "海": re.compile(r"海(?=$|[\s（(・])|海(?:岸|辺|浜|中|上|底|峡|水浴|遊館|公園|[のをがにとへや])|ビーチ|湾|港(?![区町])"),
}

# Keyword -> category (normalized)
_CATEGORY_RULES: list[tuple[str, list[str]]] = [
    ("nature", [*_TAG_RULES["自然"], "自然"]),
    ("onsen", ["温泉", "湯"]),
    ("culture", ["美術館", "博物館", "図書館", "文化", "建築"]),
    ("event", ["祭", "まつり", "イルミ", "ルミナリエ", "花灯路"]),
    ("gourmet", ["市場", "グルメ", "食"]),
    ("sightseeing", ["城", "神社", "大社", "寺", "タワー", "展望", "橋", "観覧車"]),
]

# Keyword -> season
_SEASON_RULES: dict[str, list[str]] = {
    "spring": ["春"],
    "summer": ["海岸", "海水浴", "ビーチ", "祭", "花火", "夏"],
    "autumn": ["秋"],
    "winter": ["温泉", "イルミ", "ルミナリエ", "雪", "冬"],
}

# Keyword -> travel type
_TRAVEL_RULES: dict[str, list[str]] = {
    "family": ["水族館", "動物", "テーマパーク", "科学館", "公園", "パンダ"],
    "couple": ["夜景", "イルミ", "展望", "ルミナリエ"],
    "solo": ["寺", "神社", "美術館", "博物館"],
    "day_trip": ["公園", "城", "神社", "温泉", "市場"],
}

# Food keyword -> food tag (05 食タグ)
_FOOD_RULES: dict[str, list[str]] = {
    "魚": ["魚", "海鮮", "まぐろ", "寿司", "鮨"],
    "寿司": ["寿司", "鮨", "すし"],
    "海鮮": ["海鮮", "まぐろ", "かに", "蟹"],
    "肉": ["牛", "肉", "ステーキ", "焼肉", "串カツ"],
    "麺": ["ラーメン", "そば", "うどん", "そうめん", "ちゃんぽん", "麺"],
    "郷土料理": ["郷土", "名物", "specialty"],
    "野菜": ["野菜", "湯葉", "おばんざい"],
    "スイーツ": ["スイーツ", "甘味", "パフェ"],
    "カフェ": ["カフェ", "coffee"],
}


@dataclass
class AnalysisResult:
    summary: str
    categories: list[str]
    tags: list[str]
    best_season: list[str]
    travel_types: list[str]
    food_tags: list[str]
    confidence: float
    evidence: str
    model: str = MODEL_ID

    def to_dict(self) -> dict:
        return asdict(self)


# Kind of place (our seeds and OSM tags) -> travel type. Collected spots often have
# no description, so for them this is the only signal.
_TRAVEL_BY_KIND: dict[str, set[str]] = {
    "family": {"aquarium", "zoo", "theme_park", "themepark", "park", "beach", "ferriswheel", "garden"},
    "couple": {"viewpoint", "tower", "ferriswheel", "waterfront", "aquarium", "garden", "scenery"},
    "solo": {"temple", "shrine", "buddhist", "shinto", "museum", "art-museum", "gallery", "castle",
             "castle-ruins", "ruins", "architecture"},
    "day_trip": {"castle", "castle-ruins", "shrine", "shinto", "park", "hotspring", "waterfall", "beach",
                 "peak", "mountain", "island", "lake", "scenery", "theme_park", "themepark"},
}

# The same for tags.
_TAGS_BY_KIND: dict[str, set[str]] = {
    "歴史": {"temple", "shrine", "buddhist", "shinto", "castle", "castle-ruins", "ruins", "museum"},
    "文化": {"museum", "art-museum", "gallery", "architecture"},
    "自然": {"park", "garden", "peak", "mountain", "waterfall", "beach", "lake", "island", "cave"},
    "絶景": {"viewpoint", "waterfall", "ferriswheel", "tower"},
    "海": {"beach"}, "山": {"peak", "mountain"}, "温泉": {"onsen", "hotspring", "hot_spring"},
    "家族向け": {"aquarium", "zoo", "theme_park", "themepark"},
}
_LONG = 80   # a description over this tells a story; its single words mean little

# Names that contain rule words: 和歌山 is not a mountain, 桜井 no cherry tree,
# 伏見港 is on a river, and 雲海 (clouds) or 東海道 (a road) are not the sea.
_PLACE_NAMES = re.compile("桜井|桜島|桜橋|桜ノ宮|桜之宮|桜川|菖蒲池|和歌山|岡山|富山|山形|山梨|山口|福島|広島|徳島|鹿児島|島根|愛媛|宮城|茨城|"
                          "山城(?!跡|址|趾|[（( ]|$)|城陽|城崎|城東区|山崎|山科|山門|大本山|総本山|本山|東山区|海住山寺|伏見港|空港|雲海|東海|海外|海老|海鮮|海軍|海抜|"
                          # 万松山 吉祥寺: a temple's own title, though 高野山 is a real one
                          r"(?<!\S)(?!高野)\S{1,5}山[ 　](?=\S+[寺院])")
# 友ヶ島 is one, unlike the banks in the rivers of Osaka (中之島) and Kyoto (中ノ島).
_ISLAND = re.compile(r"(?<!中[之ノの])島($|[（( ])")


def _match(text: str, rules) -> list[str]:
    hits: list[str] = []
    for label, kws in (rules.items() if isinstance(rules, dict) else rules):
        if any(kw.lower() in text for kw in kws):
            hits.append(label)
    return hits


# A museum is about history unless it says that it is about something else.
_SCIENCE = re.compile("科学館|科学博物館|昆虫|天文|自然史|自然博物館|ジオパーク|コーヒー")


def analyze(name: str, description: str | None = None,
            category: str | None = None, subcategory: str | None = None) -> AnalysisResult:
    """Rule-based classification. Deterministic and side-effect free."""
    full = _PLACE_NAMES.sub("", f"{name} {description or ''}").lower()
    about = description if description and len(description) <= _LONG else ""
    text = _PLACE_NAMES.sub("", f"{name} {about} {category or ''}").lower()
    kind = (subcategory or "").lower()

    tags = _match(text, _TAG_RULES) + _match(full, _THEME_RULES)
    tags += [t for t, kinds in _TAGS_BY_KIND.items() if kind in kinds]
    tags += [t for t, pattern in _TAG_PATTERNS.items() if pattern.search(text)]
    if _SCIENCE.search(name):
        tags = [t for t in tags if t != "歴史"]
    if "山" in tags:
        tags.append("自然")
    if _ISLAND.search(_PLACE_NAMES.sub("", name)):
        tags += ["海", "自然"]
    categories = [c for c, kws in _CATEGORY_RULES if any(kw.lower() in text for kw in kws)]
    if category and category not in categories:
        categories.insert(0, category)
    best_season = _match(text, _SEASON_RULES) + _match(full, {"spring": _CHERRY, "autumn": _AUTUMN})
    travel_types = _match(text, _TRAVEL_RULES)
    travel_types += [t for t, kinds in _TRAVEL_BY_KIND.items() if kind in kinds]
    food_tags = _match(text, _FOOD_RULES)

    # Confidence reflects how much signal we found (05: 根拠がなければ低信頼).
    signals = len(set(tags)) + len(categories) + len(set(best_season)) + len(set(travel_types))
    if signals == 0:
        confidence = 0.2
        evidence = "no keyword signal; classification is a weak guess"
    else:
        confidence = round(min(0.55 + 0.08 * signals, 0.95), 2)
        evidence = f"matched {signals} keyword signals in name/description"

    summary = (description or name).strip()
    if len(summary) > 140:
        summary = summary[:137] + "…"

    return AnalysisResult(
        summary=summary,
        categories=categories or ([category] if category else []),
        tags=sorted(set(tags)),
        best_season=sorted(set(best_season)),
        travel_types=sorted(set(travel_types)),
        food_tags=sorted(set(food_tags)),
        confidence=confidence,
        evidence=evidence,
    )
