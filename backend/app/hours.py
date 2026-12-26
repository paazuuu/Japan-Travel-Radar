"""Opening hours: stored in OpenStreetMap syntax, shown and checked here.

The syntax ("Tu-Su 09:00-17:00; Dec 29-Jan 03 off") covers seasons, holidays and
breaks; the `opening-hours-py` library evaluates it. A value that cannot be read
counts as unknown, never as closed.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache

import opening_hours

JST = timezone(timedelta(hours=9))
DAY = 24 * 60
Times = tuple[tuple[int, int], ...]   # (opens, closes) in minutes; closes may be past midnight


@lru_cache(maxsize=4096)
def _parse(text: str, holidays: bool) -> opening_hours.OpeningHours | None:
    try:
        return opening_hours.OpeningHours(text, country="JP") if holidays else opening_hours.OpeningHours(text)
    except Exception:  # noqa: BLE001 - whatever people typed in
        return None


def is_valid(text: str) -> bool:
    return _parse(text, True) is not None


@lru_cache(maxsize=16384)
def on(text: str | None, day: date, holidays: bool = True) -> Times | None:
    """Opening times on this day; () when closed, None when not known."""
    hours = _parse(text, holidays) if text else None
    if hours is None:
        return None
    midnight = datetime.combine(day, time())
    out, unknown = [], False
    for start, end, state, *_ in hours.intervals(midnight - timedelta(days=1), midnight + timedelta(days=2)):
        opens, closes = (int((t - midnight).total_seconds() // 60) for t in (start, end))
        if closes <= 0 or opens >= DAY:
            continue
        unknown |= str(state) == "unknown"
        if str(state) == "open" and (opens >= 0 or closes >= DAY):  # not last night's closing time
            out.append((max(opens, 0), min(closes, 2 * DAY)))
    return None if unknown and not out else tuple(out)


def usual(text: str | None, around: date) -> Times | None:
    """The times that apply on most days of the week, for when no date is known."""
    days = [on(text, around + timedelta(days=i), holidays=False) for i in range(7)]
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
    """["火〜日 9:00〜17:00", "月 休み"] for the week from today, holidays aside."""
    if not text or _parse(text, False) is None:
        return []
    names = "月火水木金土日"
    by_day = {d.weekday(): times_text(on(text, d, holidays=False)) for d in (today + timedelta(days=i) for i in range(7))}
    if len(set(by_day.values())) == 1:
        return [by_day[0]]
    lines: dict[str, list[int]] = {}
    for weekday in range(7):
        lines.setdefault(by_day[weekday], []).append(weekday)
    return [f"{_days(names, days)} {shown}" for shown, days in lines.items()]


def _days(names: str, days: list[int]) -> str:
    runs: list[list[int]] = []
    for d in days:
        if runs and runs[-1][-1] == d - 1:
            runs[-1].append(d)
        else:
            runs.append([d])
    return "・".join(f"{names[r[0]]}〜{names[r[-1]]}" if len(r) > 2 else "・".join(names[d] for d in r) for r in runs)
