"""MVP3: rule-based analyzer unit tests (no DB / no network)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "worker"))

from analyzer import MODEL_ID, analyze  # noqa: E402


def test_castle_is_history_sightseeing():
    r = analyze("大阪城", "大阪のシンボル。天守閣と公園。", "sightseeing")
    assert "歴史" in r.tags
    assert "sightseeing" in r.categories
    assert r.confidence > 0.5
    assert r.model == MODEL_ID


def test_onsen_winter_and_food_signal():
    r = analyze("有馬温泉", "日本三古湯のひとつ。", "onsen")
    assert "温泉" in r.tags
    assert "winter" in r.best_season
    assert "onsen" in r.categories


def test_aquarium_is_family():
    r = analyze("海遊館", "世界最大級の水族館。", "sightseeing")
    assert "family" in r.travel_types
    assert "家族向け" in r.tags


def test_no_signal_is_low_confidence_not_fabricated():
    r = analyze("XYZ", None, None)
    assert r.confidence <= 0.3
    assert r.tags == []
    assert "weak guess" in r.evidence


def test_structured_output_shape():
    r = analyze("嵐山 竹林の小径", "紅葉の名所。", "nature").to_dict()
    for key in ["summary", "categories", "tags", "best_season",
                "travel_types", "food_tags", "confidence"]:
        assert key in r


def test_travel_types_come_from_the_kind_of_place_too():
    # Collected spots often have only a name and a kind.
    assert {"couple"} <= set(analyze("清滝山", None, "sightseeing", "viewpoint").travel_types)
    assert {"family", "couple"} <= set(analyze("X", None, None, "aquarium").travel_types)
    assert "solo" in analyze("平等院", None, "sightseeing", "temple").travel_types
    assert analyze("X", None, None, "attraction").travel_types == []


def test_prefecture_names_are_not_read_as_landscape():
    assert "山" not in analyze("和歌山県立近代美術館", None, "culture").tags
    assert "山" in analyze("六甲山", None, "nature").tags


def test_themes_are_found_in_long_descriptions():
    text = "聖徳太子が創建したと伝わる古刹で、東海道を行く人々の信仰を集めた。" * 3
    r = analyze("某寺", text + "境内は紅葉の名所で、夜はライトアップされる。五月にはつつじが咲く。", "sightseeing", "temple")
    assert {"紅葉", "夜景", "写真映え", "花", "歴史"} <= set(r.tags)
    assert "海" not in r.tags and "桜" not in r.tags  # 東海道 is no sea
    assert r.best_season == ["autumn"]


def test_lookalikes_are_no_theme():
    assert analyze("桜井駅跡", "桜島線の駅。", None).tags == []
    assert "花" not in analyze("料理旅館", "冬はぼたん鍋、紅葉の季節は会席。", None).tags


def test_kind_gives_tags_when_the_text_does_not():
    assert "絶景" in analyze("清滝", None, "nature", "viewpoint").tags
    assert "歴史" in analyze("三十三間堂", None, None, "temple").tags


def test_the_sea_is_the_sea():
    def sea(name, about=None, kind=None):
        return "海" in analyze(name, about, "sightseeing", kind).tags

    assert sea("友ヶ島", "砲台跡が残る無人島。", "island") and sea("白浜", None, "beach") and sea("須磨海岸")
    for name, about in (("大阪府立中之島図書館", None), ("大阪中之島美術館", None), ("海住山寺", None), ("萱島神社", None),
                        ("京都府立伏見港公園", None), ("竹田城跡", "天空の城。雲海の名所。")):
        assert not sea(name, about), name


def test_yamashiro_is_a_region_not_a_castle():
    assert "歴史" in analyze("福知山城（福知山城天守閣）").tags and "歴史" in analyze("丹波亀山城跡").tags
    assert "歴史" not in analyze("山城総合運動公園").tags and "山" not in analyze("大本山妙心寺").tags
    assert "歴史" in analyze("平安神宮").tags and "歴史" in analyze("城南宮").tags
    assert "山" not in analyze("万松山 吉祥寺（義士の寺）").tags and "山" in analyze("高野山 金剛峯寺").tags


def test_a_character_in_a_name_is_no_mountain_and_no_sea():
    def tags(name, about=None, kind=None):
        return set(analyze(name, about, "sightseeing", kind).tags) & {"山", "海", "自然"}

    for name, kind in (("竈山神社", "shrine"), ("長浜曳山博物館", "museum"), ("福知山城", "castle"), ("美山民俗資料館", "museum"),
                       ("海洋堂フィギュアミュージアム", "museum"), ("京都水族館", "aquarium"), ("高山寺", "temple")):
        assert not tags(name, None, kind), name
    assert tags("高山竹林園", None, "garden") == {"自然"}
    for name in ("六甲山", "比叡山延暦寺", "高野山 金剛峯寺", "生駒山上遊園地", "犬鳴山七宝瀧寺"):
        assert tags(name) == {"山", "自然"}, name
    assert "海" in tags("天保山大観覧車", "大阪湾を望む大観覧車。") and "海" in tags("せんなん里海公園") and "海" in tags("海遊館")
    assert "海" not in tags("区民センター", "大阪市港区にある。")


def test_a_science_museum_is_not_about_history():
    for name in ("大阪市立科学館", "伊丹市昆虫館", "明石市立天文科学館", "大阪市立自然史博物館"):
        tags = analyze(name, "", "culture", "museum").tags
        assert "歴史" not in tags and "文化" in tags, name
    assert "歴史" in analyze("神戸市立博物館", "", "culture", "museum").tags
