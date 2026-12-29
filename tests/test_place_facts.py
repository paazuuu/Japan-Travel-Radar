"""Opening hours, admission and photos: reading them and finding the right spot.

The texts are as published in the municipal lists and on OpenStreetMap.
"""

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import facts as F  # noqa: E402
import polite  # noqa: E402
from sources import bodik_facilities as bf  # noqa: E402
from sources import commons  # noqa: E402


@pytest.mark.parametrize("basic, detail, yen", [
    ("300", "", 300), ("0", "", 0), ("800円", "", 800), ("無料", "", 0), ("拝観自由", "", 0),
    ("大人600円/中学生以下、大阪市内在住65歳以上の方は無料", "", 600),
    ("[通常料金]1,000円大阪楽遊パスをご利用の場合、入場無料", "", 1000),
    ("大人200円(160円)小・中学・高校生100円(80円)( )内は団体(20名以上)料金", "", 200),
    ("(一般)100円(学生)50円【団体】(一般)70円(学生)30円", "", 100),
    ("平日 大人 720円 小人 360円 土曜日、日曜日、祝日 大人 850円", "", 720),
    ("入館無料生八つ橋手づくり体験 1,050円(税込)", "", 0),
    ("入場無料（但し、園内各施設利用料設定有）", "", 0),
    ("0", "大人 270円 、小・中学生 130円", 270),
    ("500円(中学生以下無料)", "", 500),
    # says something, but not what an adult pays to get in
    ("宿泊 大人 4,290円~ 中学・高校生 3,080円~", "", None),
    ("昼 湯豆腐コース 5,000円~ 会席 8,000円~", "", None),
    ("ミサンガづくり体験 600円", "", None), ("テント1張 4,000円(駐車場込み)", "", None),
])
def test_admission_is_read_only_when_plain(basic, detail, yen):
    price, text = F.parse_price(basic, detail)
    assert price == (None if yen is None else (yen, yen)) and text


@pytest.mark.parametrize("text", ["", None, "公演により異なる", "要問合せ", "詳しくはHPをご覧ください"])
def test_texts_without_a_price_are_left_out(text):
    assert F.parse_price(text) == (None, None)


@pytest.mark.parametrize("fee, charge, yen", [
    ("no", None, 0), ("yes", "500 JPY", 500), ("yes", "1500 JPY;750 JPY", 1500), ("yes", "500YEN", 500),
    ("500 JPY", None, 500), ("yes", None, None), (None, "donation", None),
])
def test_osm_charge(fee, charge, yen):
    assert F.parse_charge(fee, charge) == (None if yen is None else (yen, yen))


@pytest.mark.parametrize("row, hours", [
    (("月火水木金土日", "9:00", "17:00", ""), "Mo,Tu,We,Th,Fr,Sa,Su 09:00-17:00"),
    (("火水木金土日", "0.395833333", "0.708333333", ""), "Tu,We,Th,Fr,Sa,Su 09:30-17:00"),
    (("月火水木金土日", "9:00", "17:00", "休館日は月（祝日の場合は翌平日）、12/29～1/3"),
     "Tu,We,Th,Fr,Sa,Su 09:00-17:00; Dec 29-Jan 03 off"),
    (("", "9:00", "17:00", ""), None),                      # the closing day would be a guess
    (("不定休", "9:00", "17:00", ""), None), (("休館中", "9:00", "17:00", ""), None),
    (("月火水木金土日", "0:00", "0:00", ""), None),
    (("月火水木金土日", "9:00", "17：00（土・日・祝）\r\n20：00（月・火）", ""), None),
])
def test_hours_from_the_standard_columns(row, hours):
    assert F.hours_from_columns(*row) == hours


@pytest.mark.parametrize("note, hours", [
    ("9時～17時", "09:00-17:00"), ("9時～17時（入館は16時30分まで）", "09:00-17:00"),
    ("入城時間　8時45分～17時（受付終了16時）", "08:45-17:00"),
    ("3月～11月　8時～17時12月～2月　8時30分～16時30分", "Mar-Nov 08:00-17:00; Dec-Feb 08:30-16:30"),
    ("4/1～11/15　8時～17時11/16～3/31　9時～16時（いずれも30分前に受付終了）",
     "Apr 1-Nov 15 08:00-17:00; Nov 16-Mar 31 09:00-16:00"),
    ("15：00～17：00は休み", None),
    ("終日", "24/7"), ("0時～24時（24時間営業）", "24/7"),
    ("12時～14時、17時～21時", "12:00-14:00,17:00-21:00"),
    ("昼　11時30分～14時（ラストオーダー）夜　17時～21時30分（ラストオーダー）", "11:30-14:00,17:00-21:30"),
    ("11時～14時、17時～21時 日曜日 11時～17時", None), ("平日 9時～17時土曜日、日曜日 9時～18時", None),
    ("チェックイン 15時チェックアウト 10時", None), ("拝観自由", None), ("", None), (None, None),
])
def test_hours_from_a_sentence(note, hours):
    assert F.hours_from_note(note) == hours


def test_a_break_in_the_afternoon():
    row = "火水木金土日祝", "09:00", "21:00", "15：00～17：00は休み"
    assert F.hours_from_columns(*row) == "Tu,We,Th,Fr,Sa,Su 09:00-15:00,17:00-21:00"


def test_only_readable_osm_hours_are_kept():
    assert F.clean_hours("Tu-Su 09:00-17:00; PH off") == "Tu-Su 09:00-17:00; PH off"
    for bad in ("9時から", "by appointment", "off", "", None, "Mo-Su " * 100):
        assert F.clean_hours(bad) is None


def _fact(name, lat=34.7, lng=135.5, *, priority=F.OSM, others=(), **kw):
    return F.Fact(names=[name, *others], lat=lat, lng=lng, source="s", url="u", priority=priority, **kw)


def _found(facts, names, lat=34.7, lng=135.5, qid=None):
    return [f.names[0] for f in F.FactIndex(facts).about(names, lat, lng, qid)]


def test_facts_find_the_right_spot():
    assert _found([_fact("和宗　総本山　四天王寺")], ["四天王寺"])
    assert _found([_fact("明治の森箕面国定公園（箕面大滝）")], ["箕面大滝"])
    assert _found([_fact("鹿苑寺", others=["金閣寺"])], ["金閣寺"])
    assert not _found([_fact("四天王寺庚申堂"), _fact("四天王寺前")], ["四天王寺"])     # neighbours
    assert _found([_fact("六甲山", lat=34.71)], ["六甲山"])                              # 1.1 km: a mountain
    assert not _found([_fact("八幡神社", lat=34.72)], ["八幡神社"])                      # 2.2 km: another one
    assert not _found([_fact("公園", wikidata_id="Q1")], ["公園"], qid="Q2")
    assert _found([_fact("Kinkaku", lat=35.0, wikidata_id="Q1")], ["金閣寺"], qid="Q1")


def test_more_trusted_sources_come_first():
    facts = [_fact("城", priority=p) for p in (F.WIKIDATA, F.OLD_MUNICIPAL, F.OSM, F.MUNICIPAL)]
    got = F.FactIndex(facts).about(["城"], 34.7, 135.5, None)
    assert [f.priority for f in got] == [F.MUNICIPAL, F.OSM, F.OLD_MUNICIPAL, F.WIKIDATA]


def _spot(sample=False, facts=None, **known):
    return F._Spot("id", "城", 34.7, 135.5, sample, dict.fromkeys(F._COLUMNS) | known, facts or {})


def test_blanks_are_filled_and_own_values_refreshed():
    price = _fact("城", priority=F.MUNICIPAL, price=(500, 500), price_text="500円", as_of="2026-01-02")
    values, origin, _ = F.plan_changes(_spot(), [price], "2026-12-25")
    assert values == {"estimated_budget_min": 500, "estimated_budget_max": 500, "price_text": "500円"}
    assert origin == {"price": {"source": "s", "url": "u", "at": "2026-12-25", "as_of": "2026-01-02"}}
    # from somewhere else: stays
    taken = {"estimated_budget_min": 400, "estimated_budget_max": 400}
    assert F.plan_changes(_spot(**taken), [price], "d")[0] == {}
    # filled in by us before: refreshed
    assert F.plan_changes(_spot(facts={"price": {}}, **taken), [price], "d")[0]["estimated_budget_min"] == 500
    # a guess in the bundled samples: the official price wins, an old or unofficial one does not
    assert F.plan_changes(_spot(sample=True, **taken), [price], "d")[0]["estimated_budget_min"] == 500
    price.priority = F.OLD_MUNICIPAL
    assert F.plan_changes(_spot(sample=True, **taken), [price], "d")[0] == {}


def test_photo_is_asked_for_once():
    fact = _fact("城", priority=F.WIKIDATA, photo="A.jpg", wikidata_id="Q1", fame=9)
    values, _, photo = F.plan_changes(_spot(), [fact], "d")
    assert photo == "A.jpg" and values == {"wikidata_id": "Q1", "fame": 9}
    assert F.plan_changes(_spot(image_url="x", facts={"photo": {"file": "A.jpg"}}), [fact], "d")[2] is None
    assert F.plan_changes(_spot(image_url="x", facts={"photo": {"file": "old.jpg"}}), [fact], "d")[2] == "A.jpg"
    assert F.plan_changes(_spot(image_url="someone else's"), [fact], "d")[2] is None


def _page(title, licence, artist="", **info):
    meta = {"LicenseShortName": {"value": licence}, "Artist": {"value": artist}}
    return {"title": f"File:{title}", "imageinfo": [{
        "thumburl": f"https://upload/{title}", "descriptionurl": f"https://page/{title}", "extmetadata": meta, **info}]}


def test_photos_need_a_licence_and_an_author():
    got = commons.parse_pages({"query": {
        "normalized": [{"from": "File:a b.jpg", "to": "File:A b.jpg"}],
        "pages": [
            _page("A b.jpg", "CC BY-SA 4.0", '<a href="//x">Taro &amp; Co</a>'),
            _page("noauthor.jpg", "CC BY 2.0"), _page("pd.jpg", "Public domain"),
            _page("odd.jpg", "Fair use", "X"), {"title": "File:gone.jpg", "missing": True},
        ]}})
    assert set(got) == {"A b.jpg", "a b.jpg", "pd.jpg"}
    assert got["A b.jpg"] == {"url": "https://upload/A b.jpg", "page": "https://page/A b.jpg",
                              "credit": "Taro & Co / CC BY-SA 4.0 / Wikimedia Commons"}


@pytest.mark.parametrize("value, name", [
    ("http://commons.wikimedia.org/wiki/Special:FilePath/Kiyomizu%20dera.jpg", "Kiyomizu dera.jpg"),
    ("File:Osaka_Castle.JPG", "Osaka Castle.JPG"), ("Category:Osaka Castle", None), ("File:Map.svg", None),
    ("https://photos.app.goo.gl/abc", None), (None, None),
])
def test_commons_file_name(value, name):
    assert commons.file_name(value) == name


def test_facility_list_rows():
    row = {"名称": "まちなか 博物館", "緯度": "35.27", "経度": "136.25", "利用可能曜日": "火水木金土日",
           "開始時間": "9:00", "終了時間": "17:00", "利用可能日時特記事項": "", "料金（基本）": "270",
           "料金（詳細）": "", "URL": "https://example.jp/", "画像": "https://example.jp/a.jpg"}
    (f,) = bf.map_facts([row, row | {"緯度": ""}, row | {"名称": ""}], "credit", "page", "2026-05-01", date(2026, 12, 25))
    assert (f.price, f.opening_hours, f.priority) == ((270, 270), "Tu,We,Th,Fr,Sa,Su 09:00-17:00", F.MUNICIPAL)
    assert f.official_url == "https://example.jp/" and f.photo is None
    (old,) = bf.map_facts([row], "credit", "page", "2022-04-18", date(2026, 12, 25))
    assert old.priority == F.OLD_MUNICIPAL


def test_facility_lists_are_picked_by_title_and_licence():
    def package(title, licence="cc-by-40-intl", fmt="CSV"):
        return {"id": title, "title": title, "license_id": licence, "organization": {"title": "町"},
                "resources": [{"format": fmt, "url": f"{title}-{y}", "last_modified": f"{y}-01-01"} for y in (2023, 2026)]}

    got = bf.pick_lists([package("観光施設一覧"), package("観光客数"), package("観光施設", "cc-by-nd"),
                         package("観光スポット", fmt="PDF")])
    assert [(d["url"], d["as_of"]) for d in got] == [("観光施設一覧-2026", "2026-01-01")]


class _Answer:
    def __init__(self, status=200, payload=None, headers=None):
        self.status_code, self._payload, self.headers, self.request = status, payload, headers or {}, None

    def raise_for_status(self):
        if self.status_code >= 400:
            raise PermissionError(self.status_code)

    def json(self):
        if self._payload is None:
            raise ValueError("broken")
        return self._payload


def _ask(monkeypatch, answers, urls="a", **kw):
    import httpx

    asked, waits, answers = [], [], iter(answers)
    monkeypatch.setattr(polite.time, "sleep", waits.append)

    def respond(method, url, **_):
        asked.append(url)
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(httpx, "request", respond)
    try:
        return polite.request_json("POST", urls, **kw), asked, waits
    except Exception as exc:  # noqa: BLE001
        return exc, asked, waits


def test_waits_as_long_as_the_service_asks(monkeypatch):
    got, _, waits = _ask(monkeypatch, [_Answer(429, headers={"retry-after": "46"}), _Answer(payload={"ok": 1})])
    assert got == {"ok": 1} and waits == [47.0]


def test_a_server_that_wants_hours_of_rest_gets_them(monkeypatch):
    monkeypatch.setattr(polite, "_closed", {})
    answers = [_Answer(429, headers={"retry-after": "19511"}), _Answer(payload={"x": 1})]
    got, asked, waits = _ask(monkeypatch, answers, urls=["main", "mirror"])
    assert got == {"x": 1} and asked == ["main", "mirror"] and all(w <= 120 for w in waits)
    got, asked, waits = _ask(monkeypatch, [], urls=["main"])          # not even asked again
    assert isinstance(got, ConnectionError) and asked == [] == waits


def test_other_server_is_tried_and_broken_answers_repeated(monkeypatch):
    import httpx

    got, asked, _ = _ask(monkeypatch, [httpx.ConnectError("reset"), _Answer(), _Answer(504), _Answer(payload={"x": 1})],
                         urls=["main", "mirror"])
    assert got == {"x": 1} and asked == ["main", "mirror", "main", "mirror"]


def test_a_refusal_is_not_argued_with(monkeypatch):
    got, asked, waits = _ask(monkeypatch, [_Answer(403)])
    assert isinstance(got, PermissionError) and asked == ["a"] and waits == []


def test_a_town_describes_better_than_wikidata():
    town = _fact("城", priority=F.MUNICIPAL, description="桜の名所。")
    assert F.plan_changes(_spot(), [town], "d")[0] == {"description": "桜の名所。"}
    assert F.plan_changes(_spot(description="見本の説明"), [town], "d")[0] == {}
    spot = _spot(description="京都市の寺院。別名: 金閣寺")
    spot.from_wikidata = True
    values, origin, _ = F.plan_changes(spot, [town], "d")
    assert values["description"] == "桜の名所。\n別名: 金閣寺" and "about" in origin
    spot.known["description"], spot.facts = values["description"], {"about": {}}
    assert F.plan_changes(spot, [town], "d")[0] == {}  # settled: not written again every day
