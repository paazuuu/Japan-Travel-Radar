"""Municipal event collection (offline; rows copied from real BODIK files)."""

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

from event_rules import event_kind, is_for_travellers, parse_date  # noqa: E402
from sources import bodik_events as be  # noqa: E402

TODAY = date(2026, 12, 25)


@pytest.mark.parametrize("text,expected", [
    ("2026-12-01", date(2026, 12, 1)),
    ("2026/4/1", date(2026, 4, 1)),
    ("令和7年1月14日", date(2025, 1, 14)),
    ("令和元年５月１日", date(2019, 5, 1)),
    ("9999-12-31", None),   # "no date" in the standard
    ("４月頃", None),
    ("10月第2月曜日", None),
    ("2026-02-30", None),
    ("", None),
    (None, None),
])
def test_parse_date(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize("name,keep", [
    ("寝屋川公園　キラ★キラ　イルミネーション", True),
    ("久宝寺こうえんマルシェ", True),
    ("第七回イコーラム寄席", True),
    ("令和9年 安全・安心まちづくりコンサートin東大阪", True),
    ("マチカネワニのいた豊中 チバニアン期の大阪", True),
    ("子育て応援コンサート", True),
    ("かどま大学 簡単ダンス教室 大人クラス", False),
    ("離乳食講習会(中保健センター)", False),
    ("建築士による無料相談", False),
    ("岸和田市自転車用ヘルメット購入費支援について", False),
    ("赤ちゃんふれあい絵本タイム（第3水曜日）", False),
])
def test_only_things_a_traveller_would_visit(name, keep):
    assert is_for_travellers(name, date(2027, 1, 9), date(2027, 1, 9)) is keep


def test_half_year_service_without_event_words_is_dropped():
    start = date(2026, 4, 1)
    assert not is_for_travellers("窓口開設", start, date(2027, 3, 31))
    assert is_for_travellers("常設展", start, date(2027, 3, 31))
    assert event_kind("クリスマス風景写真展") == "exhibition"


def _map(*rows, **kw):
    kw = {"source_key": "bodik:x", "credit": "credit", "page": "https://data.bodik.jp/dataset/x",
          "today": TODAY, **kw}
    return be.map_events(list(rows), **kw)


ROW = {
    "全国地方公共団体コード": "270008", "ID": "", "イベント名": "すみすみマルシェ",
    "コンテンツURL": "https://example.jp/", "開始日": "2027/1/23", "終了日": "2027/1/23",
    "開始時間": "10:00", "終了時間": "15:30:00", "料金(基本)": "500", "場所名称": "住吉公園",
    "緯度": "34.6137", "経度": "135.4900", "画像": "https://example.jp/a.jpg", "画像_ライセンス": "",
}


def test_maps_a_standard_row():
    (e,), dated = _map(ROW)
    assert dated == 1
    assert (e.name, e.start_at, e.end_at) == ("すみすみマルシェ", "2027-01-23", "2027-01-23")
    assert e.prefecture_code == "27" and (e.lat, e.lng) == (34.6137, 135.49)
    assert e.extra == {"venue": "住吉公園", "time_text": "10:00〜15:30", "price_text": "500円"}
    assert e.subcategory == "market" and e.license_note == "credit"
    assert e.official_url == "https://example.jp/" and e.url == "https://data.bodik.jp/dataset/x"
    assert e.image_url is None  # no image licence stated
    assert _map({**ROW, "画像_ライセンス": "CC BY"})[0][0].image_url == "https://example.jp/a.jpg"


def test_skips_past_cancelled_online_and_keeps_todays():
    assert _map({**ROW, "開始日": "2026-12-24", "終了日": "2026-12-24"})[0] == []
    assert len(_map({**ROW, "開始日": "2026-12-25", "終了日": ""})[0]) == 1
    assert _map({**ROW, "状態": "中止"})[0] == []
    assert _map({**ROW, "場所名称": "オンライン開催"})[0] == []


def test_bad_values_do_not_break_a_row():
    (e,), _ = _map({**ROW, "緯度": "北緯34度55分84秒30", "コンテンツURL": "javascript:alert(1)"})
    assert e.lat is None and e.lng is None and e.official_url is None


def test_identity_ignores_unreliable_ids():
    a, b = _map(ROW)[0][0], _map({**ROW, "ID": "000000000001", "説明": "更新"})[0][0]
    assert a.external_id == b.external_id
    assert _map({**ROW, "開始日": "2027/1/24"})[0][0].external_id != a.external_id


def test_english_headers():
    (e,), _ = _map({"prefectures_code": "282197", "name": "三田の夏祭り", "start_date": "令和9年8月1日",
                    "location_name": "駅前広場"})
    assert e.start_at == "2027-08-01" and e.prefecture_code == "28"


@pytest.mark.parametrize("license_id,ok", [
    ("cc-by-40-intl", True), ("CC-BY-4.0", True), ("cc-by", True), ("PDL1.0", True), ("cc-zero", True),
    ("cc-by-nc", False), ("cc-by-nd-4.0", False), ("cc-by-sa", False), ("other-at", False), (None, False),
])
def test_license_filter(license_id, ok):
    assert be.license_ok(license_id) is ok


def _package(**kw):
    return {"id": "p1", "title": "イベント一覧", "license_id": "cc-by-40-intl",
            "license_title": "クリエイティブ・コモンズ 表示 4.0", "organization": {"title": "大阪府"},
            "resources": [
                {"format": "CSV", "url": "https://d/old.csv", "last_modified": "2021-01-01T00:00:00"},
                {"format": "CSV", "url": "https://d/11.csv", "last_modified": "2026-11-11T00:00:00"},
                {"format": "XLSX", "url": "https://d/12.xlsx", "last_modified": "2026-12-20T00:00:00"},
                {"format": "CSV", "url": "https://d/12.csv", "last_modified": "2026-12-10T00:00:00"},
                {"format": "CSV", "url": "https://d/10.csv", "last_modified": "2026-10-01T00:00:00"},
            ], **kw}


def test_picks_the_newest_csv_files_only():
    (ds,) = be.pick_resources([_package(), _package(license_id="other-at")], TODAY)
    assert ds["urls"] == ["https://d/12.csv", "https://d/11.csv"]
    assert ds["credit"].startswith("大阪府「イベント一覧」（クリエイティブ・コモンズ 表示 4.0）")


class _Response:
    def __init__(self, status=200, content=b"", payload=None):
        self.status_code, self.content, self._payload = status, content, payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _source(monkeypatch, respond):
    import httpx

    waits = []
    monkeypatch.delenv("COLLECTOR_DISABLE_NETWORK", raising=False)
    monkeypatch.setattr(be.time, "sleep", waits.append)
    monkeypatch.setattr(httpx, "get", lambda url, **kw: respond(url))
    return be.BodikEventsSource(), waits


def _csv(*rows):
    head = list(ROW)
    return "\n".join([",".join(head), *(",".join({**ROW, "開始日": "2999-01-01", "終了日": "2999-01-02", **r}[h]
                                                   for h in head) for r in rows)]).encode("cp932")


def _two_files(url):
    return _Response(payload={"result": {"results": [
        _package(id=i, resources=[{"format": "CSV", "url": f"https://d/{i}.csv", "last_modified": "2999-01-01"}])
        for i in ("a", "b")]}})


def test_refused_file_is_retried_after_the_others(monkeypatch):
    calls = []

    def respond(url):
        calls.append(url)
        if url == be.API:
            return _two_files(url)
        return _Response(403) if calls.count(url) == 1 and url.endswith("a.csv") else _Response(content=_csv({}))

    src, waits = _source(monkeypatch, respond)
    assert len(src.fetch()) == 2 and src.errors == []
    assert calls[1:] == ["https://d/a.csv", "https://d/b.csv", "https://d/a.csv"]
    assert waits == [be.PAUSE_SECONDS] * 2 + [be.ROUND_WAIT_SECONDS, be.PAUSE_SECONDS]
    assert set(src.complete) == {"bodik:a", "bodik:b"}


def test_gives_up_on_a_file_that_stays_refused(monkeypatch):
    calls = []

    def respond(url):
        calls.append(url)
        if url == be.API:
            return _two_files(url)
        return _Response(403) if url.endswith("a.csv") else _Response(content=_csv({}))

    src, _ = _source(monkeypatch, respond)
    assert len(src.fetch()) == 1
    assert calls.count("https://d/a.csv") == 3 and calls.count("https://d/b.csv") == 1
    assert set(src.complete) == {"bodik:b"} and len(src.errors) == 1


def test_unread_or_unrecognised_dataset_is_never_treated_as_complete(monkeypatch):
    # Otherwise an outage or a changed header would remove all of a town's events.
    package = [_package(resources=[{"format": "CSV", "url": "https://d/a.csv", "last_modified": "2999-01-01"}])]
    for bad in (_Response(500), _Response(content="タイトル,日時\nx,1月頃".encode())):
        src, _ = _source(monkeypatch, lambda url, bad=bad: _Response(
            payload={"result": {"results": package}}) if url == be.API else bad)
        assert src.fetch() == [] and src.complete == {} and len(src.errors) == 1


def test_offline_mode_makes_no_requests(monkeypatch):
    src, waits = _source(monkeypatch, lambda url: pytest.fail("network used"))
    src.disabled = True
    assert src.fetch() == [] and waits == []
