"""Watches the official pages behind the prices, hours and events.

A price typed in from a page stays right only until the page changes. Once a
week (once in four weeks for a place to eat) each page is read again, and only its lines about prices, times and
closures are compared with those of last time. A difference is shown on
/admin/pages next to a link to the page; nothing on the site changes by itself,
because a program cannot tell a new price from a special offer.

robots.txt is obeyed, and a site gets one request at a time.
"""

from __future__ import annotations

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import checked_eateries
import rides
from polite import user_agent
from sources import checked

DAYS = 7              # how often a page is read
EATERY_DAYS = 28      # the same for a place to eat: there are many on few sites
MAX_EATERIES = 60     # at a time
EVENT_DAYS = 60       # events that start later are not watched yet
MAX_EVENTS = 60
MAX_BYTES = 3_000_000
_PAUSE = 2.0          # seconds between two pages of a site
_TELLING = re.compile(r"\d\s*円|[¥￥]\s*\d|無料|\d\s*[:：時]\s*\d{0,2}|休[館園業み止]|定休|無休|閉[館園門山鎖]|中止|延期|改定|値上|通行止|迂回")
_TODAY = re.compile(r"^(?:本日|今日|ただいま|現在)|\d\s*(?:分\s*)?現在")   # another line every day
_SKIP = {"script", "style", "noscript", "template", "svg"}
_INLINE = {"a", "abbr", "b", "big", "em", "font", "i", "img", "label", "mark", "ruby", "small", "span", "strong", "sub", "sup", "u"}
_WIDE = str.maketrans("０１２３４５６７８９：，", "0123456789:,")


class _Lines(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP:
            self.hidden += 1
        elif tag in ("td", "th"):      # a price belongs to the words in front of it
            self.parts.append(" ")
        elif tag not in _INLINE:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in _SKIP:
            self.hidden = max(0, self.hidden - 1)
        elif tag not in _INLINE and tag not in ("td", "th"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            # A line break in the source is only a space on the page.
            self.parts.append(re.sub(r"\s+", " ", data))


def telling_lines(page: str) -> list[str]:
    """The visible lines about prices, times and closures, each once."""
    parser = _Lines()
    parser.feed(page)
    parser.close()
    lines = (re.sub(r"\s+", " ", line).strip().translate(_WIDE)[:200] for line in "".join(parser.parts).split("\n"))
    return list(dict.fromkeys(line for line in lines if _TELLING.search(line) and not _TODAY.search(line)))[:150]


def decode(body: bytes, header: str | None) -> str:
    found = re.search(rb"charset\s*=\s*[\"']?([\w-]+)", body[:4000])
    for name in (header, found and found[1].decode("ascii", "ignore"), "utf-8"):
        try:
            if name:
                return body.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", "replace")


def _read(client, url: str) -> list[str]:
    with client.stream("GET", url) as resp:
        if resp.status_code >= 400:
            raise ValueError(f"サイトが見せてくれなかった（HTTP {resp.status_code}）")
        if "html" not in resp.headers.get("content-type", "html"):
            raise ValueError("PDFや画像のページ")
        body = b""
        for chunk in resp.iter_bytes():
            body += chunk
            if len(body) > MAX_BYTES:
                raise ValueError("大きすぎるページ")
        lines = telling_lines(decode(body, resp.charset_encoding))
    if not lines:
        raise ValueError("料金や時間の文字がないページ")
    return lines


def _rules(client, base: str) -> RobotFileParser:
    rules = RobotFileParser()
    resp = client.get(f"{base}/robots.txt")
    if resp.status_code >= 500:
        raise ValueError(f"サイトが返事をしなかった（HTTP {resp.status_code}）")
    is_text = resp.status_code < 400 and "html" not in resp.headers.get("content-type", "")
    rules.parse(resp.text.splitlines() if is_text else [])
    return rules


def _problem(exc: Exception) -> str:
    if isinstance(exc, ValueError):
        return str(exc)[:200]
    return "時間内に返事がなかった" if "Timeout" in type(exc).__name__ else f"つながらなかった（{type(exc).__name__}）"


def read_site(urls: list[str], client) -> dict[str, list[str] | Exception]:
    """The telling lines of pages that are all on one site, one after the other."""
    parts = urlsplit(urls[0])
    try:
        rules = _rules(client, f"{parts.scheme}://{parts.netloc}")
    except Exception as exc:  # noqa: BLE001 - reported with each page
        return {url: exc for url in urls}
    out: dict[str, list[str] | Exception] = {}
    for url in urls:
        try:
            if not rules.can_fetch(user_agent(), url):
                raise ValueError("自動の読み取りを断っているサイト")
            time.sleep(_PAUSE)
            out[url] = _read(client, url)
        except Exception as exc:  # noqa: BLE001
            out[url] = exc
    return out


def read_pages(urls: list[str]) -> dict[str, list[str] | Exception]:
    import httpx

    sites: dict[str, list[str]] = {}
    for url in urls:
        sites.setdefault(urlsplit(url).netloc, []).append(url)
    out: dict[str, list[str] | Exception] = {}
    with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": user_agent()}) as client, \
            ThreadPoolExecutor(6) as pool:
        for found in pool.map(lambda group: read_site(group, client), sites.values()):
            out |= found
    return out


def difference(before: list[str], now: list[str]) -> tuple[list[str], list[str]]:
    """Lines that went and lines that came; moving one around is no change."""
    old, new = set(before), set(now)
    return [line for line in before if line not in new], [line for line in now if line not in old]


def wanted(conn, data: dict, eateries: list[dict] = (), routes: list[dict] = ()) -> dict[str, dict]:
    pages: dict[str, dict] = {}
    for kind, rows in (("place", data["facts"]), ("manual", data.get("unread", [])), ("eatery", eateries), ("ride", routes)):
        for row in rows:
            name = row["names"][0] if "names" in row else row["name"]
            page = pages.setdefault(row["page"], {"kind": "manual" if "why" in row else kind, "names": [], "note": row.get("why"), "checked_on": row["as_of"]})
            page["names"].append(name)
            page["checked_on"] = max(page["checked_on"], row["as_of"])
    events = conn.execute("""
        SELECT official_url, array_agg(name ORDER BY start_at, name) FROM events
        WHERE status = 'published' AND official_url LIKE 'http%%' AND COALESCE(end_at, start_at) >= CURRENT_DATE
          AND start_at < CURRENT_DATE + %s
        GROUP BY 1 ORDER BY min(start_at), 1 LIMIT %s""", (EVENT_DAYS, MAX_EVENTS)).fetchall()
    for url, names in events:
        pages.setdefault(url, {"kind": "event", "names": names[:20], "note": None, "checked_on": None})
    return pages


def watch(conn, *, everything: bool = False, data: dict | None = None, eateries: list[dict] | None = None, read=read_pages) -> dict:
    """Brings the list of pages up to date and reads those whose turn it is."""
    if eateries is None:
        eateries = checked_eateries.read()["eateries"] if data is None else []
    pages = wanted(conn, checked.read() if data is None else data, eateries, rides.pages() if data is None else [])
    conn.execute("DELETE FROM watched_pages WHERE NOT url = ANY(%s)", (list(pages),))
    for url, page in pages.items():
        # A newer check by hand starts the comparison afresh.
        conn.execute("""
            INSERT INTO watched_pages AS w (url, kind, names, note, checked_on) VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (url) DO UPDATE SET kind = EXCLUDED.kind, names = EXCLUDED.names, note = EXCLUDED.note,
                lines = CASE WHEN EXCLUDED.checked_on > w.checked_on THEN NULL ELSE w.lines END,
                now_lines = CASE WHEN EXCLUDED.checked_on > w.checked_on THEN NULL ELSE w.now_lines END,
                changed_at = CASE WHEN EXCLUDED.checked_on > w.checked_on THEN NULL ELSE w.changed_at END,
                read_at = CASE WHEN EXCLUDED.checked_on > w.checked_on THEN NULL ELSE w.read_at END,
                checked_on = GREATEST(EXCLUDED.checked_on, w.checked_on)
        """, (url, page["kind"], page["names"], page["note"], page["checked_on"]))
    conn.commit()
    if os.environ.get("COLLECTOR_DISABLE_NETWORK") and read is read_pages:
        return {"pages": len(pages), "read": 0, "changed": 0, "failed": 0}

    # One that failed is tried again the next day.
    due = [url for url, in conn.execute("""
        SELECT url FROM (
            SELECT url, kind = 'eatery' AS eatery, row_number() OVER (PARTITION BY kind ORDER BY read_at NULLS FIRST, url) AS turn
            FROM watched_pages WHERE kind <> 'manual' AND (%(all)s OR read_at IS NULL OR read_at < now() + interval '1 hour'
                - make_interval(days => CASE WHEN problem IS NOT NULL THEN 1 WHEN kind = 'eatery' THEN %(eatery)s ELSE %(days)s END))
        ) p WHERE %(all)s OR NOT eatery OR turn <= %(most)s
        ORDER BY url""", {"all": everything, "days": DAYS, "eatery": EATERY_DAYS, "most": MAX_EATERIES}).fetchall()]
    conn.commit()     # nothing stays locked while the sites answer
    found = read(due) if due else {}
    changed = failed = 0
    for url, lines in found.items():
        if isinstance(lines, Exception):
            failed += 1
            conn.execute("UPDATE watched_pages SET read_at = now(), problem = %s WHERE url = %s", (_problem(lines), url))
            continue
        row = conn.execute("SELECT lines, now_lines FROM watched_pages WHERE url = %s", (url,)).fetchone()
        if row is None:
            continue
        before, last = row
        same = before is None or not any(difference(before, lines))
        new = not same and (last is None or any(difference(last, lines)))
        changed += new
        conn.execute("""
            UPDATE watched_pages SET read_at = now(), problem = NULL, lines = COALESCE(lines, %s), now_lines = %s,
                changed_at = CASE WHEN %s THEN NULL WHEN %s THEN now() ELSE changed_at END
            WHERE url = %s""", (lines, None if same else lines, same, new, url))
    conn.commit()
    return {"pages": len(pages), "read": len(found) - failed, "changed": changed, "failed": failed}
