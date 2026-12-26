"""Photo credits from Wikimedia Commons.

Every file on Commons may be reused, but most ask for the author and the licence
to be named. A photo whose author or licence is not stated is left out.
"""

from __future__ import annotations

import html
import re
from urllib.parse import unquote

from polite import error_type, request_json

API = "https://commons.wikimedia.org/w/api.php"
_BATCH = 50           # the API's limit per request
_WIDTH = 640
_FREE_LICENSE = re.compile(r"^(CC0|CC BY|Public domain|PD|GFDL|FAL|Attribution|No restrictions|KOGL)", re.IGNORECASE)
_NO_AUTHOR_NEEDED = re.compile(r"^(CC0|Public domain|PD|No restrictions)", re.IGNORECASE)


def file_name(value: str | None) -> str | None:
    """"File:A b.jpg", a Special:FilePath or a file page URL -> "A b.jpg"."""
    m = re.search(r"(?:^|/)(?:File:|Special:FilePath/)([^?#]+)", value or "")
    name = unquote(m[1]).replace("_", " ").strip() if m else ""
    # Drawings, maps and sound are filed as pictures of a place too.
    return name if re.search(r"\.(jpe?g|png|webp)$", name, re.IGNORECASE) else None


def _text(value: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def parse_pages(payload: dict) -> dict[str, dict]:
    """API answer -> {file name: {url, credit, page}} (pure)."""
    query = payload.get("query", {})
    out: dict[str, dict] = {}
    for page in query.get("pages", []):
        info = (page.get("imageinfo") or [{}])[0]
        meta = {k: _text(str(v.get("value", ""))) for k, v in (info.get("extmetadata") or {}).items()}
        licence = meta.get("LicenseShortName", "")
        author = meta.get("Attribution") or meta.get("Artist", "")
        if (not info.get("thumburl") or not _FREE_LICENSE.match(licence)
                or not (author or _NO_AUTHOR_NEEDED.match(licence))):
            continue
        author = author if len(author) <= 100 else author[:99] + "…"
        out[page["title"].removeprefix("File:")] = {
            "url": info["thumburl"],
            "page": info["descriptionurl"],
            "credit": " / ".join(x for x in (author, licence, "Wikimedia Commons") if x),
        }
    for change in query.get("normalized", []) + query.get("redirects", []):
        asked, got = (change[k].removeprefix("File:") for k in ("from", "to"))
        if got in out:
            out.setdefault(asked, out[got])
    return out


def find_photos(files: list[str], errors: list[tuple[str, str]]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for i in range(0, len(files), _BATCH):
        try:
            payload = request_json("POST", API, wait=60.0, timeout=60.0, data={
                "action": "query", "format": "json", "formatversion": "2", "redirects": "1",
                "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": str(_WIDTH),
                "iiextmetadatafilter": "LicenseShortName|Artist|Attribution",
                "titles": "|".join(f"File:{f}" for f in files[i:i + _BATCH]),
            })
            out |= parse_pages(payload)
        except Exception as exc:  # noqa: BLE001
            # What is missing is asked for again on the next run.
            errors.append((error_type(exc), f"commons photos: {exc}"))
            break
    return out
