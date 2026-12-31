"""Days off around New Year: with dates they are closed, without they are not known."""

import json
import os
import sys
from datetime import date

import pytest

for part in ("collector", "backend"):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", part))

import facts as F  # noqa: E402
from app import hours as H  # noqa: E402
from sources import checked  # noqa: E402

DATA = os.path.join(os.path.dirname(F.__file__), "sources", "data")
UNSURE = F.NEW_YEAR_UNSURE


@pytest.mark.parametrize("note, rule", [
    ("年末年始は休み", UNSURE), ("(入館は16:30まで) 年末年始は休館", UNSURE), ("休み: 水曜日、年末年始", UNSURE), ("年末年始は利用不可", UNSURE),
    ("休み: 年中無休（年末年始は除く）", UNSURE), ("年末年始(12/29?1/1)が休館日。", "Dec 29-Jan 01 off"),
    ("12月29日～1月3日は休館。", "Dec 29-Jan 03 off"), ("12月27日~翌年1月5日閉館", "Dec 27-Jan 05 off"),
    ("休み: 12/28~12/31", "Dec 28-Dec 31 off"), ("休み: 木曜日、1/1~1/4", "Jan 01-Jan 04 off"),
    ("休み: 水曜日(祝日は営業。12月は無休)、1/1", "Jan 01 off"),
    ("休み: 販売 1/1、1/2 茶房 12/31~1/2", UNSURE), ("休み: お茶漬席 12/1~1/6 販売 1/1~1/5", UNSURE),   # which one is it
])
def test_days_off_are_read_from_the_note(note, rule):
    assert F.with_new_year("09:00-17:00", note) == f"09:00-17:00; {rule}"


@pytest.mark.parametrize("hours, note", [
    ("09:00-17:00", None), ("09:00-17:00", "年末年始は休まず営業"), ("09:00-17:00", "休み: 火曜日(春期、秋期、年末年始を除く)"),
    ("09:00-17:00", "9時~17時(1/1~1/3は10時~16時)"), ("09:00-17:00", "休み: 11/1~11/4"), (None, "年末年始は休み"),
    ("09:00-17:00; Dec 28-Jan 04 off", "年末年始は休み"),
])
def test_what_says_nothing_new_changes_nothing(hours, note):
    assert F.with_new_year(hours, note) == hours


def test_unknown_days_are_shown_as_unknown_and_end():
    text = f"Tu-Su 09:00-17:00; {UNSURE}"
    shown = {d: H.times_text(H.on(text, date(*d))) for d in ((2026, 12, 27), (2026, 12, 29), (2027, 1, 1), (2027, 1, 3), (2027, 1, 5))}
    assert list(shown.values()) == ["9:00〜17:00", "不明", "不明", "不明", "9:00〜17:00"]
    assert H.usual(text, date(2026, 12, 28)) == ((540, 1020),)     # a trip without a date is not one at New Year
    assert H.usual("Tu-Su 09:00-17:00; Dec 28-Jan 04 off", date(2026, 12, 28)) == ((540, 1020),)


def test_the_planetarium_opens_for_new_year():
    text = next(r["opening_hours"] for r in checked.read()["facts"] if "明石市立天文科学館" in r["names"])
    days = [H.times_text(H.on(text, d)) for d in (date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 7), date(2027, 1, 8), date(2027, 12, 30))]
    assert days == ["休み", "11:00〜15:00", "休み", "9:30〜17:00", "不明"]


def test_every_bundled_place_already_has_what_its_note_says():
    sights = json.load(open(os.path.join(DATA, "sights.json"), encoding="utf-8"))["sights"]
    food = [r["extra"] | {"name": r["name"]} for r in json.load(open(os.path.join(DATA, "restaurants.json"), encoding="utf-8"))]
    late = [r["name"] for r in [*sights, *food] if F.with_days_off(r.get("opening_hours"), r.get("hours_note")) != r.get("opening_hours")]
    assert late == []
