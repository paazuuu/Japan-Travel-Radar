"""Admission and opening times from municipal 観光施設一覧 lists on BODIK (tier 1).

Many towns publish their sights in the national standard columns, which include
the price and the opening times. The lists also hold shops, hotels and events
without saying which is which, so no spots are created from them: they tell more
about the spots we already have. Places to eat are recognised by `eateries` and
go to the restaurants table.

Photos in these lists are not used: they come without a licence.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from statistics import median

from eateries import cuisine, is_eatery, meal_price, visiting_hours
from event_rules import clean
from facts import MUNICIPAL, OLD_MUNICIPAL, Fact, hours_from_columns, hours_from_note, parse_price
from records import RawRecord
from sources.bodik_events import COLUMNS as EVENT_COLUMNS
from sources.bodik_events import BodikSource, _coordinate, _modified, _short, license_ok
from sources.datasets import _pick, parse_csv

# デジタル庁「自治体標準オープンデータセット（観光施設一覧）」 and the older 推奨データセット.
COLUMNS: dict[str, list[str]] = {
    "name": ["名称", "施設名", "name"],
    "days": ["利用可能曜日"],
    "opens": ["開始時間"],
    "closes": ["終了時間"],
    "note": ["利用可能日時特記事項"],
    "price": ["料金(基本)", "料金（基本）"],
    "price_detail": ["料金(詳細)", "料金（詳細）"],
    "access": ["アクセス方法"],
    "about": ["説明"],
    "url": ["URL", "url"],
}
_MAX_FILES = 40
_OLD = timedelta(days=3 * 365)


def pick_lists(packages: list[dict]) -> list[dict]:
    """The newest CSV of each openly licensed facility list (pure)."""
    out = []
    for p in packages:
        if not re.search(r"観光(施設|スポット)", p["title"]) or not license_ok(p.get("license_id")):
            continue
        files = [r for r in p.get("resources", []) if (r.get("format") or "").upper().strip(".") == "CSV"]
        if files:
            org = (p.get("organization") or {}).get("title") or "自治体"
            newest = max(files, key=_modified)
            title = f"{org}「{clean(p['title'])}」"
            out.append({
                "label": title, "url": newest["url"], "as_of": _modified(newest)[:10],
                "credit": f"{title}（{p.get('license_title') or p.get('license_id')}）を加工して作成",
                "page": f"https://data.bodik.jp/dataset/{p['id']}",
                "key": f"facilities:{p['id']}",
                "prefecture": ((p.get("organization") or {}).get("name") or "")[:2],
            })
    return out


_DMS = re.compile(r"(\d{2,3})\.([0-5]\d)([0-5]\d)(\d*)")
# Notices that have had their day: the pandemic, and in an old list anything "for now".
_PAST_NOTICE = re.compile(r"※[^※。]*(?:コロナ|長期休館中)[^。]*。(?:(?:リニューアルオープンは|詳しくは)[^。]*。)?\s*")
# How to apply for Zen meditation or sutra copying: a page of its own at the temple's site.
_CLASSES = re.compile(r"〈[^〉]*(?:[坐座]禅|写経)[^〉]*〉.*$", re.S)
_FOR_NOW = re.compile(r"※当面の間.*$", re.S)


def _from_dms(value: str) -> float | None:
    """34.3351515, meant as 34°33'51.515\", in degrees."""
    m = _DMS.fullmatch(value)
    return int(m[1]) + int(m[2]) / 60 + float(f"{m[3]}.{m[4] or 0}") / 3600 if m else None


def positions(rows: list[dict]) -> list[tuple[float | None, float | None]]:
    """Latitude and longitude of every row.

    One town writes degrees, minutes and seconds as if they were decimals, which
    puts its sights 25 km away. In a list of decimals only one row in eight could
    be read that way; if nearly all can, that is what they are. The few rows that
    were written as decimals are the ones that then fall outside the town.
    """
    plain = [(_coordinate(r, "lat", 20, 46), _coordinate(r, "lng", 122, 154)) for r in rows]
    dms = [tuple(_from_dms(clean(_pick(r, EVENT_COLUMNS[c]))) for c in ("lat", "lng")) for r in rows]
    placed = [i for i, p in enumerate(plain) if None not in p]
    fitting = [i for i in placed if None not in dms[i]]
    if len(placed) < 8 or len(fitting) < 0.9 * len(placed):
        return plain
    middle = [median(dms[i][axis] for i in fitting) for axis in (0, 1)]

    def off(p: tuple) -> float:
        return abs(p[0] - middle[0]) + abs(p[1] - middle[1])

    return [min(p, dms[i], key=off) if None not in dms[i] and None not in p else p for i, p in enumerate(plain)]


def _current(text: str | None, old: bool) -> str:
    text = _PAST_NOTICE.sub("", text or "")
    return _FOR_NOW.sub("", text) if old else text


def priority(as_of: str, today: date | None = None) -> int:
    return OLD_MUNICIPAL if as_of < ((today or date.today()) - _OLD).isoformat() else MUNICIPAL


def map_facts(rows: list[dict], credit: str, page: str, as_of: str, today: date | None = None) -> list[Fact]:
    out: list[Fact] = []
    rank = priority(as_of, today)
    for row, (lat, lng) in zip(rows, positions(rows)):
        name = " ".join((_pick(row, COLUMNS["name"]) or "").split())
        if not name or lat is None or lng is None:
            continue
        text = {k: _pick(row, c) for k, c in COLUMNS.items()}
        text |= {k: _current(text[k], rank == OLD_MUNICIPAL) for k in ("note", "about")}
        text["about"] = _CLASSES.sub("", text["about"])
        price, price_text = parse_price(text["price"], text["price_detail"])
        url = clean(text["url"])
        fact = Fact(
            names=[name], lat=lat, lng=lng, source=credit, url=page, as_of=as_of,
            priority=rank,
            price=price, price_text=price_text,
            opening_hours=(hours_from_columns(text["days"], text["opens"], text["closes"], text["note"])
                           or hours_from_note(text["note"])),
            hours_note=_short(text["note"], 200), access_text=_short(text["access"], 200),
            description=_short(text["about"], 600),
            official_url=url if re.fullmatch(r"https?://\S+", url) else None,
        )
        if fact.description or fact.price_text or fact.opening_hours or fact.hours_note or fact.access_text or fact.official_url:
            out.append(fact)
    return out


def map_eateries(rows: list[dict], *, key: str, credit: str, page: str, as_of: str, prefecture: str) -> list[RawRecord]:
    """The rows that are places to eat, with their menu prices and hours (pure)."""
    out: dict[str, RawRecord] = {}
    for row, (lat, lng) in zip(rows, positions(rows)):
        name = re.sub(r"^(?:株式|有限)会社\s*", "", clean(_pick(row, COLUMNS["name"])))
        text = {k: clean(_pick(row, c)) for k, c in COLUMNS.items()}
        hours, hours_note = visiting_hours(text["days"], text["note"])
        checked = _pick(row, ("情報更新日",)) or ""
        dates = [d for d in (as_of, checked if re.fullmatch(r"\d{4}-\d\d-\d\d", checked) else "") if d]
        menu = " ".join(v for v in (text["price"], text["price_detail"]) if v)
        if not name or lat is None or lng is None or not is_eatery(name, text["about"], menu):
            continue
        out[name] = RawRecord(
            source_key=key, external_id=name, name=name, url=page, lat=lat, lng=lng,
            description=_short(text["about"], 300), category=cuisine(name, text["about"], menu),
            prefecture_code=prefecture, license_note=credit,
            official_url=text["url"] if re.fullmatch(r"https?://\S+", text["url"]) else None,
            extra={
                "price": meal_price(menu), "price_text": _short(menu, 300), "access_text": _short(text["access"], 200),
                "opening_hours": (hours_from_columns(text["days"], text["opens"], text["closes"], text["note"]) or hours),
                "hours_note": _short(hours_note, 200), "as_of": min(dates, default=None),
            },
        )
    return list(out.values())


class BodikFacilitiesSource(BodikSource):
    key = "bodik_facilities"
    name = "自治体の観光施設一覧（BODIK オープンデータカタログ）"
    writes_restaurants = True

    def __init__(self) -> None:
        super().__init__()
        self.facts: list[Fact] = []
        #: list -> the places to eat in it now; others that came from it are gone.
        self.complete: dict[str, set[str]] = {}
        #: every list that was read, with what it says (municipal_sights uses it)
        self.read_lists: list[tuple[dict, list[Fact]]] = []

    def fetch(self) -> list[RawRecord]:
        lists = [] if self.disabled else pick_lists(self._search("観光"))[:_MAX_FILES]
        results = self._download([(ds["url"], None) for ds in lists])
        eateries: list[RawRecord] = []
        for ds in lists:
            resp = results[ds["url"]]
            try:
                if isinstance(resp, Exception):
                    raise resp
                rows = parse_csv(resp.content, "utf-8-sig")
                facts = map_facts(rows, ds["credit"], ds["page"], ds["as_of"])
                self.facts += facts
                self.read_lists.append((ds, facts))
                found = map_eateries(rows, **{k: ds[k] for k in ("key", "credit", "page", "as_of", "prefecture")})
                if found:  # none at all looks more like a changed file than like closed restaurants
                    self.complete[ds["key"]] = {r.external_id for r in found}
                    eateries += found
            except Exception as exc:  # noqa: BLE001
                self._fail(ds["label"], exc)
        return eateries
