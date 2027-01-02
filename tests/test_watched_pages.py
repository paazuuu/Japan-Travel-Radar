"""The official pages behind prices and hours: what is read from them and when a change counts."""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "collector"))

import pages  # noqa: E402
from sources import checked  # noqa: E402

PAGE = """<html><head><meta charset="utf-8"><style>.a{width:12:00}</style></head><body>
<!-- 大人 300円 --><script>var price = "900円";</script>
<p>本日の営業時間 8:00〜19:00</p><p>9:00 現在の駐車状況</p><h2>拝観のご案内</h2>
<table><tr><th>大人</th><td><b>1,000</b>円</td><td>団体 900円</td></tr><tr><th>小学生</th><td>２００円</td></tr></table>
<p>拝観時間は<br>9:00
から17:00まで</p><p>庭のようす</p><div>月曜休館</div><div>月曜休館</div></body></html>"""


def collector_main():
    """collector/main.py; the worker has a main.py, too."""
    spec = importlib.util.spec_from_file_location("collector_main", os.path.join(os.path.dirname(pages.__file__), "main.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_only_visible_lines_about_prices_times_and_closures_count():
    assert pages.telling_lines(PAGE) == ["大人 1,000円 団体 900円", "小学生 200円", "9:00 から17:00まで", "月曜休館"]


def test_moving_a_line_is_no_change():
    assert pages.difference(["大人 1,000円", "月曜休館"], ["月曜休館", "大人 1,000円"]) == ([], [])
    assert pages.difference(["大人 1,000円", "月曜休館"], ["大人 1,200円", "月曜休館"]) == (["大人 1,000円"], ["大人 1,200円"])


def test_old_encodings_are_read():
    page = '<meta charset="Shift_JIS"><p>大人 500円</p>'.encode("cp932")
    assert pages.telling_lines(pages.decode(page, None)) == ["大人 500円"]
    assert pages.telling_lines(pages.decode("<p>大人 500円</p>".encode(), "no-such-charset")) == ["大人 500円"]


def test_robots_txt_is_obeyed_and_one_bad_page_does_not_stop_the_rest(monkeypatch):
    import httpx

    monkeypatch.setattr(pages, "_PAUSE", 0)
    asked = []

    def answer(request):
        asked.append(request.url.path)
        if request.url.host == "down.example.jp":
            raise httpx.ConnectTimeout("x")
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/")
        if request.url.path == "/gone":
            return httpx.Response(404)
        return httpx.Response(200, html="<p>大人 500円</p>" if request.url.path == "/fee" else "<p>ようこそ</p>")

    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        site = "https://temple.example.jp"
        found = pages.read_site([f"{site}{path}" for path in ("/private/fee", "/gone", "/", "/fee")], client)
        down = pages.read_site(["https://down.example.jp/fee"], client)
    assert found[f"{site}/fee"] == ["大人 500円"] and "/private/fee" not in asked
    assert "断っている" in pages._problem(found[f"{site}/private/fee"]) and "404" in pages._problem(found[f"{site}/gone"])
    assert "文字がない" in pages._problem(found[f"{site}/"]) and "時間内" in pages._problem(down["https://down.example.jp/fee"])


def test_the_record_for_people_is_up_to_date():
    path = os.path.join(os.path.dirname(__file__), "..", "docs", "CHECKED_PLACES.md")
    with open(path, encoding="utf-8") as fh:
        assert fh.read() == checked.table(checked.read()), "cd collector && python -m sources.checked > ../docs/CHECKED_PLACES.md"


def test_places_no_program_can_read_are_written_down():
    data = checked.read()
    assert all(r["page"].startswith("https://") and r["why"] and r["as_of"] for r in data["unread"])
    assert not {r["page"] for r in data["unread"]} & {r["page"] for r in data["facts"]}


def test_a_page_that_refuses_programs_is_left_to_people():
    """Its price came from elsewhere, so the page must not be asked for every week."""
    class Connection:
        def execute(self, *_): return self
        def fetchall(self): return []

    found = pages.wanted(Connection(), checked.read())
    refused = [r["page"] for r in checked.read()["facts"] if "why" in r]
    assert refused and all(found[url]["kind"] == "manual" and found[url]["note"] for url in refused)


def test_a_request_ends_the_wait_for_the_next_daily_run(monkeypatch):
    collector = collector_main()
    waiting, slept = [None, None, (1,)], []

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def execute(self, _): return self
        def fetchone(self): return waiting.pop(0)

    monkeypatch.setattr(collector.dbmod, "connect", Connection)
    monkeypatch.setattr(collector.time, "sleep", slept.append)
    assert collector.wait_for_request(1000) is True and slept == [30, 30]
    assert collector.wait_for_request(0) is False
