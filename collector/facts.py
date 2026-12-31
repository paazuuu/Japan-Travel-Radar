"""Opening hours, admission and photos for the spots we already have.

Sources describe the same places under their own names and ids. Each one hands
over `Fact`s; `apply` finds the spot every fact is about and fills in what is
missing. It never touches spots a person has edited (locked), only fills blanks
and refreshes what it filled in before (`spots.facts` remembers that and where
each value came from). The one exception: official prices replace the guesses of
the bundled sample spots.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from deduplicator import _haversine_m, match_key, place_key
from normalizer import normalize_name

# Lower wins when several sources know the same thing. Some towns have not
# updated their list for years; then OpenStreetMap is the better bet.
MUNICIPAL, OSM, OLD_MUNICIPAL, WIKIDATA = 0, 1, 2, 3
OTHER_NAMES = "別名: "        # how a description ends when a place has several names


@dataclass
class Fact:
    """What one source says about one place."""

    names: list[str]              # the name first, then other names
    lat: float
    lng: float
    source: str                   # credit line
    url: str | None
    priority: int
    wikidata_id: str | None = None
    price: tuple[int, int] | None = None     # adult admission in yen, lowest and highest
    price_text: str | None = None
    description: str | None = None
    opening_hours: str | None = None         # OpenStreetMap syntax
    hours_note: str | None = None
    access_text: str | None = None
    official_url: str | None = None
    photo: str | None = None                 # Wikimedia Commons file name
    fame: int | None = None
    as_of: str | None = None                 # when the source was last updated
    bundled: bool = False                    # came with the site; gives way to anything collected


# --- reading values -----------------------------------------------------------

_FREE_ENTRY = re.compile(r"(?:(?:入場|入館|入園|拝観|観覧|見学|参拝)料?[はが:]?\s*(?:無料|自由|無し|なし)(?!日|デー|入場除外)|大人\s*無料)")
# "With the such-and-such pass: free" says nothing about everybody else.
_ONLY_WITH = re.compile(r"(?:利用|提示|持参|お持ち|加入)[^\d円]{0,12}$|場合[^円]{0,15}$")
_FREE = re.compile(r"(?:無料|自由|無し|なし)(?=$|[\s(、。※])")
_YEN = r"[¥\\]?\s*(\d{1,3}(?:,\d{3})+|\d{1,6})\s*円"
_ADULT = re.compile(r"(?:大人|おとな|一般|高校生以上|中学生以上|個人)[^\d円]{0,30}?" + _YEN)
_ENTRY = re.compile(r"(?:通常料金|入場料|入館料|入園料|入城料|拝観料|観覧料|入山料|見学料|協力金)[^\d円]{0,12}?" + _YEN)
_AMOUNT = re.compile(_YEN)
# Prices of other things than getting in.
_NOT_ENTRY = re.compile(r"泊|チェックイン|テント|キャンプ|バンガロー|コース|会席|定食|セット|体験|レンタ|駐車|名の場合|1回|時間|分毎|付き?[))]")
_MAX_ADMISSION = 20_000


def _plain(value: str | None) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value or "")).strip()


def parse_price(basic: str | None, detail: str | None = None) -> tuple[tuple[int, int] | None, str | None]:
    """Adult admission from free text, and the text itself if it says anything.

    Only wordings that plainly state an adult's admission count; "公演により異なる",
    a shop's menu or a hotel's rates give no amount rather than a wrong one. Of
    several (weekday and weekend, with and without the museum) it is the first,
    which is the ordinary one; the text shows the rest.
    """
    basic, detail = _plain(basic), _plain(detail)
    if re.fullmatch(r"\d+(\.0)?", basic):
        yen = int(float(basic))
        # Some lists put 0 for "see the details".
        basic = f"{yen:,}円" if yen else ("" if _AMOUNT.search(detail) else "無料")
    text = basic if detail in basic else detail if basic in detail else f"{basic} {detail}"
    if not (_AMOUNT.search(text) or re.search(r"無料|自由", text)):
        return None, None
    shown = text if len(text) <= 200 else text[:199] + "…"
    yen = None
    if (free := _FREE_ENTRY.search(text)) and not (
            _AMOUNT.search(before := text[:free.start()]) or _ONLY_WITH.search(before)) or _FREE.match(text):
        yen = 0
    elif not re.search(r"泊|チェックイン", text):
        amounts = _AMOUNT.findall(text)
        if m := _ADULT.search(text) or _ENTRY.search(text):
            yen = int(m[1].replace(",", ""))
        elif len(amounts) == 1 and not _NOT_ENTRY.search(text) and re.match(_YEN + r"(?!\s*[~〜])", text):
            yen = int(amounts[0].replace(",", ""))
    return ((yen, yen) if yen is not None and yen <= _MAX_ADMISSION else None), shown


def parse_charge(fee: str | None, charge: str | None) -> tuple[int, int] | None:
    """OpenStreetMap's fee=no / charge=500 JPY."""
    if (fee or "").strip().lower() == "no":
        return 0, 0
    # "1500 JPY;750 JPY" lists the adult price first.
    m = re.match(r"\s*(?:¥\s*)?(\d{1,3}(?:,\d{3})+|\d+)\s*(?:JPY|YEN|円|¥)", _plain(charge or fee), re.IGNORECASE)
    yen = int(m[1].replace(",", "")) if m else None
    return (yen, yen) if yen is not None and yen <= _MAX_ADMISSION else None


def clean_hours(value: str | None) -> str | None:
    """Opening hours in OpenStreetMap syntax if they can be understood, else None."""
    value = (value or "").strip()
    if not value or len(value) > 300:
        return None
    import opening_hours

    try:
        hours = opening_hours.OpeningHours(value)
        week = hours.intervals(_dt(2027, 1, 4), _dt(2028, 1, 4))
        return value if any(str(state) == "open" for _, _, state, *_ in week) else None
    except Exception:  # noqa: BLE001 - a value people typed in; anything can be wrong with it
        return None


def _dt(y: int, m: int, d: int):
    from datetime import datetime

    return datetime(y, m, d)


_DAYS = dict(zip("月火水木金土日", ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")))
_CLOSED_ON = re.compile(
    r"(?:休館日|定休日|休園日|休業日|閉館日|休み)[】\]::はが\s]*(?:毎週)?([月火水木金土日](?:[・、,]?[月火水木金土日])*)(?:曜|[(、。\s]|$)"
    r"|([月火水木金土日](?:[・、,][月火水木金土日])*)曜日?[はがの]?\s*(?:定?休|休館)")


def _minutes(value: str | None) -> int | None:
    value = _plain(value)
    if m := re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", value):
        minutes = int(m[1]) * 60 + int(m[2])
    elif re.fullmatch(r"0\.\d+", value):   # a spreadsheet's fraction of a day
        minutes = round(float(value) * 24 * 60)
    else:
        return None
    return minutes if minutes <= 24 * 60 else None


# 月曜日(祝日の場合は翌日) ; 月曜日が祝日のときは開館し、その翌平日が閉館. Not 第3火曜日 or 月・火曜日.
_MOVED = re.compile(
    r"(?<!\d)(?<![月火水木金土日][・、,])([月火水木金土日])曜日?\s*[(が][^()。]{0,8}?祝(?:休)?日(?:[や・]振替休日)?(?:の場合|のとき|の時|なら)は?"
    r"[、\s]*(?:開館し|開園し|営業し|開いて)?[、\s]*(?:その)?(翌平日|翌日)")

# 月曜日(祝休日の場合は開館)、祝休日の翌日
_AFTER_HOLIDAYS = re.compile(r"(?<!\d)([月火水木金土日])曜日?\s*\(祝休?日[^()]*開館\)[、,\s]*祝休?日の翌日")


def with_moved_day(hours: str | None, note: str | None) -> str | None:
    """Add what the note says about a closing day that is a holiday (see backend/app/hours.py)."""
    rules = (hours or "").split("; ")
    times = [r for r in rules if not r.endswith("off")]
    m = _MOVED.search(_plain(note)) or _AFTER_HOLIDAYS.search(_plain(note))
    if not m or '"' in (hours or "") or len(times) != 1 or not (span := re.search(r"(?:^| )([\d:,-]+)$", times[0])):
        return hours
    rest = [r for r in rules if r != times[0]]
    rule = f"祝日なら{m[2]}" if m.re is _MOVED else "祝日の翌平日も休み"
    return clean_hours("; ".join([times[0], f'{_DAYS[m[1]]} off "{rule}"', f"PH {span[1]}", *rest])) or hours


_NY_DAY = r"(?<![\d/])(?:12|0?1)\s*[/月]\s*\d{1,2}(?!\d)日?"
_NY_SPAN = re.compile(rf"({_NY_DAY})(?:\s*[~〜?-]\s*(?:翌年?)?({_NY_DAY}))?")
_NY_SAID = re.compile(r"年末年始(?!\s*(?:を除|も?休まず|も?営業|も?開[館園]|は休まず|は営業|は開[館園]))")
# What comes before or after a date that makes it a day off.
_OFF_BEFORE = re.compile(r"(?:休み|休館日?|定休日|休園日?|休業日?|閉館日?|年末年始)[^。※]{0,40}$")
_OFF_AFTER = re.compile(r"^\s*\)?\s*[はがを]?\s*(?:休|閉[館園])")
NEW_YEAR_UNSURE = 'Dec 29-Jan 03 unknown "年末年始"'


def with_new_year(hours: str | None, note: str | None) -> str | None:
    """Add the days off around New Year; without dates, those days are unknown rather than open."""
    if not hours or re.search(r"(?:Dec|Jan) \d+[^;]*(?:off|unknown)", hours):
        return hours
    note = _plain(note)
    dates = [m for m in _NY_SPAN.finditer(note) if _OFF_BEFORE.search(re.sub(r"\([^()]*\)", "", note[:m.start()])) or _OFF_AFTER.search(note[m.end():])]
    days = [tuple(int(n) for n in re.findall(r"\d+", d)) for d in (dates[0].groups() if len(dates) == 1 else ()) if d]
    if days and all(d[0] == 1 and d[1] <= 15 or d[0] == 12 and 20 <= d[1] <= 31 for d in days):
        rule = "-".join(f"{_MONTHS[m - 1]} {d:02d}" for m, d in days) + " off"
    elif dates or _NY_SAID.search(note):
        rule = NEW_YEAR_UNSURE
    else:
        return hours
    return clean_hours(f"{hours}; {rule}") or hours


def with_days_off(hours: str | None, note: str | None) -> str | None:
    return with_new_year(with_moved_day(hours, note), note)


def _closed_on(note: str) -> str:
    m = _CLOSED_ON.search(note)
    return (m[1] or m[2]) if m else ""


_CLOCK = r"(\d{1,2})(?:時(?:(\d{1,2})分|(半))?|:(\d{2}))"
_RANGE = _CLOCK + r"\s*[~〜-]\s*" + _CLOCK
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_DATE = r"(\d{1,2})(?:月(?:(\d{1,2})日)?|/(\d{1,2}))"
# Lunch and dinner, closed in between: 昼 11時30分~14時 夜 17時~21時
_SITTINGS = re.compile(r"(?:昼(?:の部)?|ランチ)?\s*" + _RANGE + r"\s*(?:[、,/]|夜(?:の部)?|ディナー)?\s*" + _RANGE + r"(?=$|\s|※|。)(?!.*\d時)")
# 15時~17時は休み
_BREAK = re.compile(_RANGE + r"\s*(?:の間)?は?\s*(?:お?休み|休憩|準備中|閉店|中休み)")
_SEASON = re.compile(_DATE + r"\s*[~〜-]\s*" + _DATE + r"\s*:?\s*" + _RANGE)


def _span(parts: tuple) -> str | None:
    def clock(hour, minute, half, minute2) -> int:
        return int(hour) * 60 + (30 if half else int(minute or minute2 or 0))

    start, end = clock(*parts[:4]), clock(*parts[4:])
    if start >= end or end > 24 * 60:
        return None
    return f"{start // 60:02d}:{start % 60:02d}-{end // 60:02d}:{end % 60:02d}"


def hours_from_note(note: str | None) -> str | None:
    """Opening hours from a plain sentence: 9時~17時(入館は16時30分まで), or by season."""
    text = re.sub(r"\([^()]*\)", "", _plain(note)).replace("～", "~").strip()
    if re.fullmatch(r"(0時~24時|終日|常時|24時間.*)", text):
        return "24/7"
    if _BREAK.search(text):
        return None
    closed = _closed_on(_plain(note))
    text = re.sub(r"\s*定休日:[月火水木金土日・]+$", "", text)
    days = ",".join(v for d, v in _DAYS.items() if d not in closed) + " " if closed else ""
    parts = []
    if seasons := _SEASON.findall(text):
        for s in seasons:
            span = _span(s[6:])
            if span is None or not (1 <= int(s[0]) <= 12 and 1 <= int(s[3]) <= 12):
                return None
            begin, finish = ((_MONTHS[int(m) - 1], d or d2) for m, d, d2 in (s[:3], s[3:6]))
            dated = begin[1] or finish[1]
            season = (f"{begin[0]} {int(begin[1] or 1)}-{finish[0]} {int(finish[1] or 28)}" if dated
                      else f"{begin[0]}-{finish[0]}")
            parts.append(f"{season} {days}{span}")
        if _SEASON.sub("", text).strip(" 、。・"):
            return None  # there is more to it
        return clean_hours("; ".join(parts))
    if (m := _SITTINGS.match(text)) and not re.search(r"平日|[土日]曜|祝日", text):
        noon, evening = _span(m.groups()[:8]), _span(m.groups()[8:])
        return with_days_off(clean_hours(f"{days}{noon},{evening}"), note) if noon and evening and noon[6:] < evening[:5] else None
    # One range, maybe after a word such as 開館時間 and before a remark.
    m = re.match(r"[^\d]{0,8}" + _RANGE + r"(?=$|[^\d~])", text)
    if not m or re.search(r"チェック|宿泊|平日|夏|冬|月", text[:m.start(1)]):
        return None
    # Closed in between, or different at weekends: one range would be wrong.
    if re.search(_RANGE, rest := text[m.end():]) and re.search(r"^\s*[、,及]|夜|平日|[土日]曜|祝日", rest):
        return None
    span = _span(m.groups())
    other = re.search(_RANGE, rest)
    if span and other and (o := _span(other.groups())) and (o[:5] >= span[6:] or o[6:] <= span[:5]):
        return None  # 水炊き 17時~20時 親子丼 12時~14時
    return with_days_off(clean_hours(days + span), note) if span else None


def hours_from_columns(days: str | None, opens: str | None, closes: str | None, note: str | None) -> str | None:
    """The standard municipal columns (利用可能曜日 月火水木金土日, 9:00, 17:00) as opening hours.

    None unless days and times are all given: guessing the closing day would be worse.
    """
    days, note = _plain(days), _plain(note)
    start, end = _minutes(opens), _minutes(closes)
    if not days or re.search(r"[^月火水木金土日祝曜・、,\s]", days) or start is None or end is None or start == end:
        return None
    listed = [d for d in _DAYS if d in days.replace("曜日", "").replace("曜", "")]
    listed = [d for d in listed if d not in _closed_on(note)]
    if not listed:
        return None
    times = [(start, end)]
    if (m := _BREAK.search(note)) and (rest := _span(m.groups())):
        begin, over = _minutes(rest[:5]), _minutes(rest[6:])
        if not start < begin < over < end:
            return None
        times = [(start, begin), (over, end)]
    span = ",".join(f"{a // 60:02d}:{a % 60:02d}-{b // 60:02d}:{b % 60:02d}" for a, b in times)
    out = f"{','.join(_DAYS[d] for d in listed)} {span}"
    return with_days_off(clean_hours(out), note)


# --- which spot is it about ---------------------------------------------------

_CELL = 0.02          # about 2 km
_SAME_NAME_M = 1500.0  # mountains and parks: every source puts the point elsewhere
_OTHER_NAME_M = 600.0
_PARENS = re.compile(r"\(([^()]*)\)")


def _key(name: str) -> str:
    return match_key(normalize_name(name))


def name_keys(names: list[str]) -> tuple[str, set[str]]:
    """The comparable form of a name, and of the other ways it may be written.

    和宗 総本山 四天王寺 = 四天王寺; 明治の森箕面国定公園(箕面大滝) = 箕面大滝.
    """
    other: set[str] = set()
    for name in names:
        plain = _plain(name)
        parts = [name, _PARENS.sub("", plain), *_PARENS.findall(plain)]
        parts += [p.split(" ")[-1] for p in parts if " " in p]
        other |= {k for p in parts for k in (_key(p), place_key(p)) if len(k) >= 3}
    main = _key(names[0])
    return main, other | {main}


def _cell(lat: float, lng: float) -> tuple[int, int]:
    return math.floor(lat / _CELL), math.floor(lng / _CELL)


class FactIndex:
    def __init__(self, facts: list[Fact]) -> None:
        self._grid: dict[tuple[int, int], list[tuple[Fact, str, set[str]]]] = defaultdict(list)
        self._by_id: dict[str, list[Fact]] = defaultdict(list)
        for f in facts:
            self._grid[_cell(f.lat, f.lng)].append((f, *name_keys(f.names)))
            if f.wikidata_id:
                self._by_id[f.wikidata_id].append(f)

    def about(self, names: list[str], lat: float, lng: float, wikidata_id: str | None) -> list[Fact]:
        """Facts about this place, the most trusted and nearest first."""
        main, keys = name_keys(names)
        found: dict[int, tuple[int, float, Fact]] = {}
        row, col = _cell(lat, lng)
        for r in (row - 1, row, row + 1):
            for c in (col - 1, col, col + 1):
                for fact, fact_main, fact_keys in self._grid.get((r, c), ()):
                    if wikidata_id and fact.wikidata_id and fact.wikidata_id != wikidata_id:
                        continue  # known to be another place
                    limit = _SAME_NAME_M if main == fact_main else _OTHER_NAME_M if keys & fact_keys else 0
                    if limit and (d := _haversine_m(lat, lng, fact.lat, fact.lng)) <= limit:
                        found[id(fact)] = (fact.priority, d, fact)
        for fact in self._by_id.get(wikidata_id or "", ()):
            found[id(fact)] = (fact.priority, 0.0, fact)
        return [f for *_, f in sorted(found.values(), key=lambda x: x[:2])]


# --- writing ------------------------------------------------------------------


@dataclass
class _Spot:
    id: str
    name: str
    lat: float
    lng: float
    sample: bool
    known: dict                   # the columns below as they are now
    facts: dict = field(default_factory=dict)
    from_wikidata: bool = False


_COLUMNS = ("wikidata_id", "estimated_budget_min", "estimated_budget_max", "price_text", "opening_hours",
            "hours_note", "access_text", "official_url", "image_url", "fame", "description")


def plan_changes(spot: _Spot, facts: list[Fact], today: str) -> tuple[dict, dict, str | None]:
    """(columns to set, what they came from, photo file wanted) for one spot (pure)."""
    values: dict = {}
    origin: dict = {}
    # What was collected since is newer than what came with the site.
    collected = {g for g, o in spot.facts.items() if not o.get("bundled")} if any(f.bundled for f in facts) else set()

    def may_fill(group: str, *columns: str) -> bool:
        if group in collected:
            return False
        return group in spot.facts or all(spot.known.get(c) in (None, "") for c in columns)

    def take(group: str, fact: Fact, new: dict) -> None:
        if any(spot.known.get(k) != v for k, v in new.items()):
            values.update(new)
        origin[group] = {"source": fact.source, "url": fact.url, "at": today,
                         **({"as_of": fact.as_of} if fact.as_of else {}), **({"bundled": True} if fact.bundled else {})}

    price = next((f for f in facts if f.price), None)
    official_beats_sample = price and price.priority == MUNICIPAL and spot.sample
    if price and (official_beats_sample and "price" not in collected or may_fill("price", "estimated_budget_min", "estimated_budget_max")):
        take("price", price, {"estimated_budget_min": price.price[0], "estimated_budget_max": price.price[1],
                              "price_text": price.price_text})
    elif (not price and "price" not in collected and (text := next((f for f in facts if f.price_text), None))
          and may_fill("price_text", "price_text")):
        take("price_text", text, {"price_text": text.price_text})

    hours = next((f for f in facts if f.opening_hours), None) or next((f for f in facts if f.hours_note), None)
    if hours and may_fill("hours", "opening_hours", "hours_note"):
        take("hours", hours, {"opening_hours": hours.opening_hours, "hours_note": hours.hours_note})
    for group, column in (("access", "access_text"), ("website", "official_url")):
        fact = next((f for f in facts if getattr(f, column)), None)
        if fact and may_fill(group, column):
            take(group, fact, {column: getattr(fact, column)})

    # Wikidata only says "a temple in Kyoto"; a town describes what there is to see.
    about = next((f for f in facts if f.description), None)
    own = spot.known.get("description") or ""
    if about and (may_fill("about", "description") or spot.from_wikidata and "about" not in collected):
        other_names = own[i:] if (i := own.rfind(OTHER_NAMES)) >= 0 else ""
        text = about.description + (f"\n{other_names}" if other_names else "")
        take("about", about, {"description": text})

    wikidata = next((f for f in facts if f.priority == WIKIDATA), None)
    if wikidata:
        for column, value in (("wikidata_id", wikidata.wikidata_id), ("fame", wikidata.fame)):
            if value is not None and spot.known.get(column) != value:
                values[column] = value

    photo = next((f.photo for f in sorted(facts, key=lambda f: f.priority != WIKIDATA) if f.photo), None)
    if photo and (not may_fill("photo", "image_url") or spot.facts.get("photo", {}).get("file") == photo):
        photo = None
    return values, origin, photo


def apply(conn, facts: list[Fact], find_photos, today: date | None = None) -> dict:
    """Fill in what is missing. `find_photos(files)` returns credited photos by file name."""
    if not facts:
        return {}
    at = (today or date.today()).isoformat()
    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT id, name, ST_Y(location::geometry), ST_X(location::geometry), source_key IS NULL, facts,
                   CASE WHEN source_key = 'wikidata' THEN external_id END, {', '.join(_COLUMNS)}
            FROM spots WHERE status = 'published' AND locked = false AND location IS NOT NULL
        """)
        spots = []
        for id_, name, lat, lng, sample, known_facts, qid, *known in cur.fetchall():
            row = dict(zip(_COLUMNS, known))
            row["_id"] = qid or row["wikidata_id"]
            spots.append(_Spot(str(id_), name, lat, lng, sample, row, known_facts or {}, qid is not None))

    by_wikidata = FactIndex([f for f in facts if f.priority == WIKIDATA])
    others = FactIndex([f for f in facts if f.priority != WIKIDATA])
    changes: list[tuple[_Spot, dict, dict, str | None]] = []
    for spot in spots:
        same = by_wikidata.about([spot.name], spot.lat, spot.lng, spot.known["_id"])[:1]
        # Its other names (鹿苑寺 = 金閣寺) help to find it in the remaining sources.
        names = [spot.name, *(n for f in same for n in f.names)]
        qid = same[0].wikidata_id if same else spot.known["_id"]
        found = others.about(names, spot.lat, spot.lng, qid) + same
        values, origin, photo = plan_changes(spot, found, at)
        if values or photo:
            changes.append((spot, values, origin, photo))

    photos = find_photos(sorted({photo for *_, photo in changes if photo}))
    count: dict[str, int] = defaultdict(int)
    with conn.cursor() as cur:
        for spot, values, origin, file in changes:
            if photo := photos.get(file or ""):
                values |= {"image_url": photo["url"], "image_license": photo["credit"], "image_page_url": photo["page"]}
                origin["photo"] = {"source": "Wikimedia Commons", "url": photo["page"], "file": file, "at": at}
            if not values:
                continue
            sets = ", ".join(f"{c} = %({c})s" for c in values)
            if "description" in values:
                sets += ", updated_at = now()"  # has the worker look at it again
            cur.execute(f"UPDATE spots SET {sets}, facts = facts || %(facts)s::jsonb WHERE id = %(id)s AND locked = false",
                        {**values, "facts": json.dumps(origin, ensure_ascii=False), "id": spot.id})
            count["spots"] += cur.rowcount
            for group in origin:
                count[group] += 1
    conn.commit()
    return dict(count)
