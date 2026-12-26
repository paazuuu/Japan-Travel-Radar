"""Admission and opening times from municipal 観光施設一覧 lists on BODIK (tier 1).

Many towns publish their sights in the national standard columns, which include
the price and the opening times. The lists also hold shops, hotels and events
without saying which is which, so no spots are created from them: they only tell
more about the spots we already have.

Photos in these lists are not used: they come without a licence.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from event_rules import clean
from facts import MUNICIPAL, OLD_MUNICIPAL, Fact, hours_from_columns, hours_from_note, parse_price
from records import RawRecord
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
            })
    return out


def map_facts(rows: list[dict], credit: str, page: str, as_of: str, today: date | None = None) -> list[Fact]:
    out: list[Fact] = []
    old = as_of < ((today or date.today()) - _OLD).isoformat()
    for row in rows:
        name = " ".join((_pick(row, COLUMNS["name"]) or "").split())
        lat = _coordinate(row, "lat", 20, 46)
        lng = _coordinate(row, "lng", 122, 154)
        if not name or lat is None or lng is None:
            continue
        text = {k: _pick(row, c) for k, c in COLUMNS.items()}
        price, price_text = parse_price(text["price"], text["price_detail"])
        url = clean(text["url"])
        fact = Fact(
            names=[name], lat=lat, lng=lng, source=credit, url=page, as_of=as_of,
            priority=OLD_MUNICIPAL if old else MUNICIPAL,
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


class BodikFacilitiesSource(BodikSource):
    key = "bodik_facilities"
    name = "自治体の観光施設一覧（BODIK オープンデータカタログ）"

    def __init__(self) -> None:
        super().__init__()
        self.facts: list[Fact] = []

    def fetch(self) -> list[RawRecord]:
        lists = [] if self.disabled else pick_lists(self._search("観光"))[:_MAX_FILES]
        results = self._download([(ds["url"], None) for ds in lists])
        for ds in lists:
            resp = results[ds["url"]]
            try:
                if isinstance(resp, Exception):
                    raise resp
                self.facts += map_facts(parse_csv(resp.content, "utf-8-sig"), ds["credit"], ds["page"], ds["as_of"])
            except Exception as exc:  # noqa: BLE001
                self._fail(ds["label"], exc)
        return []
