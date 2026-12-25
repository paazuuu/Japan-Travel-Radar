"""Municipal event lists from BODIK, found automatically (real data, tier 1).

BODIK (https://data.bodik.jp) is the open-data catalogue shared by many Japanese
municipalities. Instead of a hand-kept list of URLs, this source asks its CKAN
API for datasets titled イベント… in the chosen prefectures and reads their CSVs,
so new months and newly publishing towns are picked up by themselves.

  EVENT_PREFECTURES     JIS codes, comma separated (default: Kansai, 25-30)
  OPENDATA_EVENT_URLS   extra CSV URLs in the same standard columns, for towns
                        that publish elsewhere

Only openly licensed data is used (CC BY, CC0, PDL). CC BY asks for credit, so
every record carries it in `license_note`, which the site shows. Images are used
only when the row states an image licence: the dataset's licence is no evidence
for photos.
"""

from __future__ import annotations

import hashlib
import os
import re
import time
from datetime import date, datetime, timedelta, timezone

from event_rules import clean, event_kind, is_for_travellers, parse_date
from records import RawRecord
from sources.base import SourceAdapter
from sources.datasets import PREF_NAME_TO_CODE, _pick, parse_csv

API = "https://data.bodik.jp/api/3/action/package_search"
JST = timezone(timedelta(hours=9))

# The site refuses some downloads (403) for a minute or two at a time, even when
# they are slow and one by one. So: go slowly, set refused files aside, and come
# back to them later. What is still refused after the last round is left for the
# next day's run; its events already in the database stay as they are.
PAUSE_SECONDS = 12.0
ROUND_WAIT_SECONDS = 90.0
_ROUNDS = 3
_REFUSED = (403, 429, 503)
_MAX_FILES = 40
_MAX_BYTES = 10_000_000
_MAX_AGE_DAYS = 400       # older files only hold past events
_FILES_PER_DATASET = 2    # some towns add one file a month

# デジタル庁「自治体標準オープンデータセット（イベント一覧）」, its predecessor
# 推奨データセット, and the English headers some CKAN exports use.
COLUMNS: dict[str, list[str]] = {
    "code": ["全国地方公共団体コード", "都道府県コード又は市区町村コード", "prefectures_code"],
    "prefecture": ["所在地_都道府県", "都道府県名", "prefecture_name"],
    "name": ["イベント名", "name"],
    "start": ["開始日", "start_date"],
    "end": ["終了日", "end_date"],
    "start_time": ["開始時間", "start_time"],
    "end_time": ["終了時間", "end_time"],
    "description": ["説明", "概要", "description"],
    "kind": ["イベント種類", "event_fields"],
    "state": ["状態"],
    "venue": ["場所名称", "location_name"],
    "lat": ["緯度", "latitude"],
    "lng": ["経度", "longitude"],
    "url": ["コンテンツURL", "URL", "url"],
    "price": ["料金(基本)", "料金(詳細)", "料金種別", "fee_standard"],
    "image": ["画像"],
    "image_license": ["画像_ライセンス"],
}
_CANCELLED = re.compile(r"中止|延期|終了|準備中")


def license_ok(license_id: str | None) -> bool:
    """CC BY, CC0 or PDL; not the non-commercial / no-derivatives / share-alike kinds."""
    lid = (license_id or "").lower()
    if re.search(r"(^|-)(nc|nd|sa)(-|$)", lid):
        return False
    return lid.startswith(("cc-by", "cc-zero", "cc0", "pdl"))


def _modified(resource: dict) -> str:
    return resource.get("last_modified") or resource.get("created") or ""


def pick_resources(packages: list[dict], today: date) -> list[dict]:
    """Choose the CSV files worth reading, newest dataset first (pure)."""
    oldest = (today - timedelta(days=_MAX_AGE_DAYS)).isoformat()
    datasets = []
    for p in packages:
        if not license_ok(p.get("license_id")):
            continue
        files = [r for r in p.get("resources", [])
                 if (r.get("format") or "").upper() == "CSV" and _modified(r)[:10] >= oldest]
        files.sort(key=_modified, reverse=True)
        if not files:
            continue
        org = (p.get("organization") or {}).get("title") or "自治体"
        datasets.append({
            "key": f"bodik:{p['id']}",
            "label": f"{org}「{clean(p['title'])}」",
            "credit": f"{org}「{clean(p['title'])}」（{p.get('license_title') or p.get('license_id')}）を加工して作成",
            "page": f"https://data.bodik.jp/dataset/{p['id']}",
            "urls": [r["url"] for r in files[:_FILES_PER_DATASET]],
            "modified": _modified(files[0]),
        })
    datasets.sort(key=lambda d: d["modified"], reverse=True)
    return datasets


def _coordinate(row: dict, column: str, low: float, high: float) -> float | None:
    try:
        value = float(clean(_pick(row, COLUMNS[column])))
    except ValueError:
        return None
    return value if low <= value <= high else None


def _hhmm(value: str | None) -> str | None:
    m = re.match(r"(\d{1,2}):(\d{2})", clean(value))
    return f"{int(m[1])}:{m[2]}" if m else None


def _short(text: str | None, limit: int) -> str | None:
    text = clean(text)
    return (text if len(text) <= limit else text[: limit - 1] + "…") or None


def map_events(rows: list[dict], *, source_key: str, credit: str, page: str | None,
               today: date) -> tuple[list[RawRecord], int]:
    """Rows -> upcoming, visitable events (pure). Also returns how many had a date."""
    out: dict[str, RawRecord] = {}
    dated = 0
    for row in rows:
        name = " ".join((_pick(row, COLUMNS["name"]) or "").split())  # shown as published
        plain = clean(name)
        start = parse_date(_pick(row, COLUMNS["start"]))
        if not name or start is None:
            continue
        dated += 1
        end = parse_date(_pick(row, COLUMNS["end"])) or start
        if end < start:
            end = start
        kind_text = clean(_pick(row, COLUMNS["kind"]))
        if (end < today or _CANCELLED.search(clean(_pick(row, COLUMNS["state"])))
                or not is_for_travellers(f"{plain} {kind_text}", start, end)):
            continue

        venue = _short(_pick(row, COLUMNS["venue"]), 100)
        if venue and re.match(r"(web|オンライン|zoom)", venue, re.IGNORECASE):
            continue
        lat, lng = _coordinate(row, "lat", 20, 46), _coordinate(row, "lng", 122, 154)
        if lat is None or lng is None:
            lat = lng = None

        code = clean(_pick(row, COLUMNS["code"]))
        pref = (PREF_NAME_TO_CODE.get(clean(_pick(row, COLUMNS["prefecture"])))
                or (code.zfill(6)[:2] if re.fullmatch(r"\d{5,6}", code) else None))
        url = next((u for c in COLUMNS["url"]
                    if (u := clean(row.get(c))).startswith(("http://", "https://"))), None)
        opens, closes = _hhmm(_pick(row, COLUMNS["start_time"])), _hhmm(_pick(row, COLUMNS["end_time"]))
        price = clean(_pick(row, COLUMNS["price"]))
        price = {"0": "無料", "0円": "無料", "なし": "無料"}.get(price, f"{int(price):,}円" if price.isdigit() else price)
        image_license = _short(_pick(row, COLUMNS["image_license"]), 200)

        # The ID column is often blank and numbering restarts, so identity comes
        # from the event itself. A changed date is then a new record, and the old
        # one is removed as no longer listed.
        identity = hashlib.sha256(f"{plain}|{start}|{venue}".encode()).hexdigest()[:24]
        out[identity] = RawRecord(
            source_key=source_key, external_id=identity, name=name,
            url=page or url, official_url=url,
            description=_short(_pick(row, COLUMNS["description"]), 300),
            lat=lat, lng=lng, category="event",
            subcategory=event_kind(f"{plain} {kind_text}") or "other",
            prefecture_code=pref,
            image_url=clean(_pick(row, COLUMNS["image"])) or None if image_license else None,
            image_license=image_license, license_note=credit,
            start_at=start.isoformat(), end_at=end.isoformat(),
            extra={
                "venue": venue,
                "time_text": f"{opens}〜{closes or ''}" if opens else None,
                "price_text": _short(price, 60),
            },
        )
    return list(out.values()), dated


class Refused(Exception):
    """The site declined the request for now; worth another try later."""


class BodikSource(SourceAdapter):
    """Finding and downloading lists in the BODIK catalogue."""

    source_type = "opendata"
    tier = 1
    source_url = "https://data.bodik.jp/"
    license_note = "CC BY / CC0 / PDL（データセットごとに記録）"

    def __init__(self) -> None:
        self.disabled = os.environ.get("COLLECTOR_DISABLE_NETWORK") == "1"
        codes = os.environ.get("EVENT_PREFECTURES") or "25,26,27,28,29,30"
        self.prefectures = [c for c in (c.strip() for c in codes.split(",")) if re.fullmatch(r"\d{2}", c)]
        self.errors: list[tuple[str, str]] = []
        self._requests = 0

    def _get(self, url: str, params: dict | None = None):
        import httpx

        if self._requests:
            time.sleep(PAUSE_SECONDS)
        self._requests += 1
        resp = httpx.get(url, params=params, timeout=30.0, follow_redirects=True,
                         headers={"User-Agent": "JapanTravelRadar/0.1 (collector)"})
        if resp.status_code in _REFUSED:
            raise Refused(f"HTTP {resp.status_code}")
        resp.raise_for_status()
        if len(resp.content) > _MAX_BYTES:
            raise ValueError("file too large")
        return resp

    def _download(self, requests: list[tuple[str, dict | None]]) -> dict[str, object]:
        """url -> response, or the exception it ended with; refusals get later rounds."""
        results: dict[str, object] = {}
        waiting = requests
        for round_no in range(_ROUNDS):
            if round_no:
                time.sleep(ROUND_WAIT_SECONDS)
            refused = []
            for url, params in waiting:
                try:
                    results[url] = self._get(url, params)
                except Refused as exc:
                    results[url] = exc
                    refused.append((url, params))
                except Exception as exc:  # noqa: BLE001
                    results[url] = exc
            waiting = refused
            if not waiting:
                break
        return results

    def _fail(self, label: str, exc: Exception) -> None:
        etype = "timeout" if "Timeout" in type(exc).__name__ else "http"
        self.errors.append((etype, f"{label}: {exc}"))

    def _search(self, title: str) -> list[dict]:
        """Datasets of the chosen prefectures with this word in the title."""
        if self.prefectures:
            query = {
                "q": f"title:{title}",
                "fq": "organization:(" + " OR ".join(f"{c}*" for c in self.prefectures) + ")",
                "rows": 500,
            }
            try:
                resp = self._download([(API, query)])[API]
                if isinstance(resp, Exception):
                    raise resp
                return resp.json()["result"]["results"]
            except Exception as exc:  # noqa: BLE001
                self._fail("BODIK catalogue", exc)
        return []


class BodikEventsSource(BodikSource):
    key = "bodik_events"
    name = "自治体イベント一覧（BODIK オープンデータカタログ）"
    writes_events = True

    def __init__(self) -> None:
        super().__init__()
        self.extra_urls = [u.strip() for u in os.environ.get("OPENDATA_EVENT_URLS", "").split(",") if u.strip()]
        #: dataset key -> ids now listed, for datasets read completely. Upcoming
        #: events of these datasets that are not listed any more get removed.
        self.complete: dict[str, set[str]] = {}

    def _datasets(self, today: date) -> list[dict]:
        return pick_resources(self._search("イベント"), today) + [{
            "key": f"event_url:{hashlib.sha256(u.encode()).hexdigest()[:12]}", "label": u,
            "credit": "配布元の利用規約に従う（OPENDATA_EVENT_URLS）", "page": None, "urls": [u],
        } for u in self.extra_urls]

    def fetch(self) -> list[RawRecord]:
        if self.disabled:
            return []
        today = datetime.now(JST).date()
        datasets = self._datasets(today)
        chosen: list[dict] = []
        for ds in datasets:
            if sum(len(d["urls"]) for d in chosen) + len(ds["urls"]) > _MAX_FILES:
                self.errors.append(("limit", f"over {_MAX_FILES} files; not read: {ds['label']} and later"))
                break
            chosen.append(ds)
        results = self._download([(url, None) for ds in chosen for url in ds["urls"]])

        records: list[RawRecord] = []
        for ds in chosen:
            found: dict[str, RawRecord] = {}
            dated = 0
            ok = True
            for url in ds["urls"]:
                resp = results[url]
                try:
                    if isinstance(resp, Exception):
                        raise resp
                    rows = parse_csv(resp.content, "utf-8-sig")
                except Exception as exc:  # noqa: BLE001
                    self._fail(ds["label"], exc)
                    ok = False
                    continue
                events, n = map_events(rows, source_key=ds["key"], credit=ds["credit"],
                                       page=ds["page"], today=today)
                dated += n
                for e in events:  # newest file first: it wins
                    found.setdefault(e.external_id, e)
            if ok and not dated:
                self.errors.append(("parse", f"{ds['label']}: no rows with a name and a date"))
            elif ok:
                self.complete[ds["key"]] = set(found)
            records.extend(found.values())
        return records
