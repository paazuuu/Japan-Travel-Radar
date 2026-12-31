"""Opening hours: stored in OpenStreetMap syntax, shown and checked here.

The syntax ("Tu-Su 09:00-17:00; Dec 29-Jan 03 off") covers seasons, holidays and
breaks; the `opening-hours-py` library evaluates it. A value that cannot be read
counts as unknown, never as closed.

Many museums close on Mondays, but open when that is a holiday and close on the
next day instead. The syntax has no word for this, so the closing day carries it
as a comment: Tu-Su 09:00-17:00; Mo off "祝日なら翌日"; PH 09:00-17:00
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache

import holidays as public_holidays
import opening_hours

JST = timezone(timedelta(hours=9))
DAY = 24 * 60
Times = tuple[tuple[int, int], ...]   # (opens, closes) in minutes; closes may be past midnight

NEXT_DAY, NEXT_WEEKDAY, AFTER_HOLIDAYS = "祝日なら翌日", "祝日なら翌平日", "祝日の翌平日も休み"
_RULE = re.compile(f'off "({NEXT_DAY}|{NEXT_WEEKDAY}|{AFTER_HOLIDAYS})"')
_PH = re.compile(r"\bPH\b")
_ONE_DAY = timedelta(days=1)
_JAPAN = public_holidays.country_holidays("JP")


@lru_cache(maxsize=4096)
def _parse(text: str, holidays: bool) -> opening_hours.OpeningHours | None:
    try:
        return opening_hours.OpeningHours(text, country="JP") if holidays else opening_hours.OpeningHours(text)
    except Exception:  # noqa: BLE001 - whatever people typed in
        return None


def is_valid(text: str) -> bool:
    return _parse(text, True) is not None


@lru_cache(maxsize=4096)
def is_holiday(day: date) -> bool:
    return day in _JAPAN


@lru_cache(maxsize=16384)
def on(text: str | None, day: date, holidays: bool = True) -> Times | None:
    """Opening times on this day; () when closed, None when not known."""
    times = _times(text, day, holidays) if text else None
    if times and holidays and (rule := _RULE.search(text)):
        return _unless_moved(text, day, rule[1], times)
    return times


def _unless_moved(text: str, day: date, rule: str, times: Times) -> Times | None:
    """The times, unless the place is closed today in return for having opened on a holiday."""
    before = day - _ONE_DAY
    if rule == AFTER_HOLIDAYS:
        return () if is_holiday(before) and not is_holiday(day) and day.weekday() < 5 else times

    def skipped(d: date) -> bool:
        return is_holiday(d) or rule == NEXT_WEEKDAY and d.weekday() >= 5

    if rule == NEXT_WEEKDAY and skipped(day):
        return times
    while skipped(before):
        if is_holiday(before) and _closes(text, before, rule) and _times(text, before, True):
            # "The next day" does not say what happens when that is a holiday as well.
            sure = rule == NEXT_WEEKDAY or before == day - _ONE_DAY and not is_holiday(day)
            return () if sure else None
        before -= _ONE_DAY
    return times


def _closes(text: str, day: date, rule: str) -> bool:
    """Whether this would be the weekly closing day if it were not a holiday."""
    hours = _parse(text, False)
    state, comment = hours.state(datetime.combine(day, time(12)))
    return str(state) == "closed" and comment == rule


def _times(text: str, day: date, holidays: bool) -> Times | None:
    if holidays and "PH" in text and is_holiday(day):
        # The library misses some holidays (振替休日), so name the weekday instead.
        as_weekday = _PH.sub(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")[day.weekday()], text)
        text = as_weekday if _parse(as_weekday, True) else text
    hours = _parse(text, holidays)
    if hours is None:
        return None
    midnight = datetime.combine(day, time())
    out, unknown = [], False
    for start, end, state, *_ in hours.intervals(midnight - timedelta(days=1), midnight + timedelta(days=2)):
        opens, closes = (int((t - midnight).total_seconds() // 60) for t in (start, end))
        if closes <= 0 or opens >= DAY:
            continue
        unknown |= str(state) == "unknown"
        # Up to noon it is last night's closing time; later than that, the place stayed open overnight.
        if str(state) == "open" and (opens >= 0 or closes > DAY // 2):
            out.append((max(opens, 0), DAY if opens > 0 and closes > DAY + DAY // 2 else min(closes, 2 * DAY)))
    return None if unknown and not out else tuple(out)


def usual(text: str | None, around: date) -> Times | None:
    """The times that apply on most days of the week, for when no date is known."""
    days = [on(text, around + timedelta(days=i), holidays=False) for i in range(14)]  # two weeks: New Year fills one
    known = [d for d in days if d]
    return Counter(known).most_common(1)[0][0] if known else days[0]


def _clock(minutes: int) -> str:
    text = f"{minutes // 60 % 24}:{minutes % 60:02d}"
    return f"翌{text}" if minutes > DAY else "24:00" if minutes == DAY else text


def times_text(times: Times | None) -> str:
    if times is None:
        return "不明"
    if not times:
        return "休み"
    if times[0][0] == 0 and times[0][1] >= DAY:
        return "24時間"
    return "、".join(f"{_clock(a)}〜{_clock(b)}" for a, b in times)


def week_text(text: str | None, today: date) -> list[str]:
    """["火〜日 9:00〜17:00", "月 休み"] for the week from today, then the days that differ: "1月12日（火） 休み"."""
    if not text or _parse(text, False) is None:
        return []
    names = "月火水木金土日"
    by_day = {d.weekday(): times_text(on(text, d, holidays=False)) for d in (today + timedelta(days=i) for i in range(7))}
    differ = [f"{d.month}月{d.day}日（{names[d.weekday()]}） {shown}" for d in (today + timedelta(days=i) for i in range(7))
              if (shown := times_text(on(text, d))) != by_day[d.weekday()]]
    if len(set(by_day.values())) == 1:
        return [f"毎日 {by_day[0]}", *differ] if differ else [by_day[0]]
    lines: dict[str, list[int]] = {}
    for weekday in range(7):
        lines.setdefault(by_day[weekday], []).append(weekday)
    return [*(f"{_days(names, days)} {shown}" for shown, days in lines.items()), *differ]


def _days(names: str, days: list[int]) -> str:
    runs: list[list[int]] = []
    for d in days:
        if runs and runs[-1][-1] == d - 1:
            runs[-1].append(d)
        else:
            runs.append([d])
    return "・".join(f"{names[r[0]]}〜{names[r[-1]]}" if len(r) > 2 else "・".join(names[d] for d in r) for r in runs)
