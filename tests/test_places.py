"""Getting there without a car, read from access texts as published."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "worker"))

from places import car_free  # noqa: E402


@pytest.mark.parametrize("text, how", [
    ("Osaka Metro｢なんば駅｣徒歩３分", "station"), ("JR彦根駅 徒歩", "station"), ("地下鉄 なんば駅", "station"),
    ("京阪本線「七条」駅下車、徒歩5分", "station"), ("地下鉄東西線「二条城前」駅下車、3番出口から西へ徒歩1分", "station"),
    ("Osaka Metro中央線「九条駅」すぐ", "station"), ("近鉄長野線「川西駅」より500m", "station"),
    ("JR舞鶴線「東舞鶴」駅から京都交通バスで約5分「市役所前」下車すぐJR舞鶴線「東舞鶴」駅下車、徒歩15分", "station"),
    ("市バス「大徳寺前」下車、徒歩5分", "transit"), ("奈良駅よりバス", "transit"), ("坂本ケーブル", "transit"),
    ("JR関西本線「笠置」駅下車、徒歩45分", "transit"),
    ("「天橋立」駅から丹海バスで55分「伊根」下車すぐ宮津から国道178号を北へ車で40分", "transit"),
    ("京都丹後鉄道宮豊線「網野」駅から車で10分", None), ("「網野」駅下車、車で10分", None),
    ("JR阪和線「和泉砂川駅」下車よりタクシーで10分", None), ("阪和道 美原北ICから国道309号経由 30分", None),
    ("要問合せ", None), ("", None), (None, None),
])
def test_car_free(text, how):
    assert car_free(text) == how
