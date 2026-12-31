"""Places that open when their closing day is a holiday, and close the next day instead."""

import os
import sys
from datetime import date

import pytest

for part in ("collector", "backend"):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", part))

import facts as F  # noqa: E402
from app import hours as H  # noqa: E402

NEXT_DAY = 'Tu-Su 09:00-17:00; Mo off "祝日なら翌日"; PH 09:00-17:00'
NEXT_WEEKDAY = NEXT_DAY.replace("翌日", "翌平日")
AFTER = NEXT_DAY.replace("祝日なら翌日", "祝日の翌平日も休み")
OPEN, CLOSED = "9:00〜17:00", "休み"


@pytest.mark.parametrize("text, days", [
    (NEXT_DAY, {(1, 11): OPEN, (1, 12): CLOSED, (1, 13): OPEN, (1, 18): CLOSED, (1, 19): OPEN}),       # 成人の日
    (NEXT_DAY, {(3, 22): OPEN, (3, 23): CLOSED}),                                                      # a 振替休日
    (NEXT_DAY, {(2, 23): OPEN, (2, 24): OPEN}),                                                        # a holiday on another day
    (NEXT_DAY, {(5, 3): OPEN, (5, 4): "不明", (5, 6): "不明", (5, 7): OPEN}),                          # which day is not said
    (NEXT_WEEKDAY, {(5, 3): OPEN, (5, 4): OPEN, (5, 5): OPEN, (5, 6): CLOSED, (5, 7): OPEN}),          # three in a row
    (NEXT_WEEKDAY.replace("Tu-Su", "Sa-Th").replace("Mo off", "Fr off"), {(1, 1): OPEN, (1, 2): OPEN, (1, 4): CLOSED}),
    (AFTER, {(2, 24): CLOSED, (1, 12): CLOSED, (5, 4): OPEN, (5, 6): CLOSED, (1, 2): OPEN}),
    ('Tu-Su 09:00-17:00; Mo off "祝日なら翌日"; PH 09:00-17:00; Jan 10-15 off', {(1, 11): CLOSED, (1, 16): OPEN}),
    ("Tu-Su,PH 09:00-17:00", {(1, 11): OPEN, (1, 12): OPEN, (3, 22): OPEN, (3, 23): OPEN}),            # nothing said about it
    ("Mo-Sa 09:00-17:00; PH off", {(3, 22): CLOSED, (3, 23): OPEN}),
])
def test_the_closing_day_moves(text, days):
    assert F.clean_hours(text) == text
    assert {d: H.times_text(H.on(text, date(2027, *d))) for d in days} == days


def test_a_day_off_that_is_closed_anyway_does_not_move():
    text = NEXT_DAY + "; 2027 Jan 11 off"
    assert H.times_text(H.on(text, date(2027, 1, 12))) == OPEN


def test_the_library_knows_every_holiday():
    days = [date(2026, 5, 3), date(2026, 5, 6), date(2026, 9, 22), date(2027, 3, 22), date(2029, 9, 24)]
    assert all(map(H.is_holiday, days)) and not H.is_holiday(date(2027, 1, 12))


def test_the_coming_week_names_the_days_that_differ():
    assert H.week_text(NEXT_DAY, date(2027, 1, 11)) == ["月 休み", "火〜日 9:00〜17:00", "1月11日（月） 9:00〜17:00", "1月12日（火） 休み"]
    assert H.week_text(NEXT_DAY, date(2027, 1, 13)) == ["月 休み", "火〜日 9:00〜17:00"]
    assert H.week_text("09:00-17:00; PH off", date(2027, 1, 8)) == ["毎日 9:00〜17:00", "1月11日（月） 休み"]
    assert H.usual(NEXT_DAY, date(2027, 1, 11)) == ((540, 1020),)


@pytest.mark.parametrize("note, rule", [
    ("月曜日(祝日の場合は翌日)", 'Mo off "祝日なら翌日"'),
    ("月曜日が祝日のときは開館し、その翌平日が閉館", 'Mo off "祝日なら翌平日"'),
    ("・水曜日が祝日の場合はその翌平日と年末年始が休館日。", 'We off "祝日なら翌平日"'),
    ("休み: 火曜日(25日、祝日の場合は翌日休み)", 'Tu off "祝日なら翌日"'),
    ("休館日 月曜日(祝休日の場合は開館)、祝休日の翌日、年末年始", 'Mo off "祝日の翌平日も休み"'),
])
def test_the_rule_is_read_from_what_a_town_writes(note, rule):
    assert F.with_moved_day("09:00-17:00; Dec 29-Jan 03 off", note) == f"09:00-17:00; {rule}; PH 09:00-17:00; Dec 29-Jan 03 off"


@pytest.mark.parametrize("hours, note", [
    ("09:00-17:00", "月曜日(祝日・振替休日は営業)"), ("09:00-17:00", "第3火曜日(祝日の場合は翌日)"), ("09:00-17:00", "月・火曜日(祝日の場合は翌日)"),
    ("Mar-Oct 09:00-18:00; Nov-Feb 09:00-17:00", "月曜日(祝日の場合は翌日)"), (None, "月曜日(祝日の場合は翌日)"), ("09:00-17:00", None), (NEXT_DAY, "月曜日(祝日の場合は翌平日)"),
])
def test_what_is_not_clear_is_left_as_it_was(hours, note):
    assert F.with_moved_day(hours, note) == hours


def test_collected_notes_carry_the_rule():
    from eateries import visiting_hours

    assert F.hours_from_columns("火水木金土日", "9:00", "17:00", "月曜日が祝日の場合は翌日休館、12/29~1/6は休館") == (
        'Tu,We,Th,Fr,Sa,Su 09:00-17:00; Mo off "祝日なら翌日"; PH 09:00-17:00; Dec 29-Jan 06 off')
    assert visiting_hours("休日:月曜日(祝日の場合は翌日)", "9時~18時")[0] == 'Tu,We,Th,Fr,Sa,Su 09:00-18:00; Mo off "祝日なら翌日"; PH 09:00-18:00'
