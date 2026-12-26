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
