"""The official pages behind prices, hours and events, and "update everything now" (05, 12).

The collector (collector/pages.py) reads the pages and writes watched_pages.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import hours
from app.auth import require_admin
from app.db import get_db

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

# A request that has not been finished by then was cut off, e.g. by a restart.
_RUNNING = "finished_at IS NULL AND requested_at > now() - interval '3 hours'"


class PageRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: Annotated[str, StringConstraints(min_length=1, max_length=2000)]


@router.get("/pages")
def pages(db: Session = Depends(get_db)) -> dict:
    """Every page, those that changed first, with what the site shows now next to it."""
    rows = db.execute(text("""
        SELECT url, kind, names, note, checked_on, lines, now_lines, changed_at, read_at, problem
        FROM watched_pages ORDER BY changed_at DESC NULLS LAST, kind = 'event', names[1], url
    """)).mappings().all()
    spots = db.execute(text("""
        SELECT w.url, s.id, s.name, s.price_text, s.estimated_budget_min AS low, s.estimated_budget_max AS high, s.opening_hours, s.hours_note
        FROM watched_pages w JOIN spots s ON s.status = 'published'
         AND (s.name = ANY(w.names) OR s.facts->'price'->>'url' = w.url OR s.facts->'hours'->>'url' = w.url)
        WHERE w.kind IN ('place', 'manual') ORDER BY s.name
    """)).mappings().all()
    eateries = db.execute(text("""
        SELECT w.url, r.id, r.name, r.price_text, r.price_min AS low, r.price_max AS high, r.opening_hours, r.hours_note
        FROM watched_pages w JOIN restaurants r ON r.source_url = w.url WHERE w.kind = 'eatery' ORDER BY r.name
    """)).mappings().all()
    events = db.execute(text("""
        SELECT official_url AS url, id, name, start_at, end_at, time_text, price_text FROM events
        WHERE status = 'published' AND official_url IN (SELECT url FROM watched_pages WHERE kind = 'event') ORDER BY start_at, name
    """)).mappings().all()
    today = datetime.now(hours.JST).date()
    shown: dict[str, list[dict]] = {}
    for item in (*spots, *eateries, *events):
        entry = {k: v for k, v in item.items() if k != "url"}
        if entry.get("opening_hours"):
            entry["today"] = hours.times_text(hours.on(entry["opening_hours"], today))
        shown.setdefault(item["url"], []).append(entry)
    out = []
    for r in rows:
        before, now = r["lines"] or [], r["now_lines"]
        out.append({
            **{k: r[k] for k in ("url", "kind", "names", "note", "checked_on", "changed_at", "read_at", "problem")},
            "changed": now is not None,
            "gone": [line for line in before if line not in set(now)] if now is not None else [],
            "came": [line for line in now if line not in set(before)] if now is not None else [],
            "items": shown.get(r["url"], []),
        })
    last = db.execute(text("""
        SELECT requested_at, started_at, finished_at FROM collect_requests ORDER BY id DESC LIMIT 1
    """)).mappings().first()
    return {"pages": out, "request": dict(last) if last else None}


@router.post("/pages/seen")
def page_seen(body: PageRef, db: Session = Depends(get_db)) -> dict:
    """A person compared the page with the site: from now on, what it says now is what is compared with."""
    done = db.execute(text("""
        UPDATE watched_pages SET lines = COALESCE(now_lines, lines), now_lines = NULL, changed_at = NULL,
            checked_on = (now() AT TIME ZONE 'Asia/Tokyo')::date
        WHERE url = :url RETURNING checked_on
    """), {"url": body.url}).scalar()
    if done is None:
        raise HTTPException(status_code=404, detail="page not found")
    db.execute(text("INSERT INTO audit_log (action, entity, detail, actor) VALUES ('page.seen', 'watched_pages', CAST(:d AS JSONB), 'admin')"),
               {"d": json.dumps({"url": body.url})})
    db.commit()
    return {"checked_on": done}


@router.post("/collect", status_code=202)
def collect_now(db: Session = Depends(get_db)) -> dict:
    """Asks the collector to collect everything now, the official pages included. One at a time."""
    db.execute(text("SELECT pg_advisory_xact_lock(230023)"))
    if db.execute(text(f"SELECT 1 FROM collect_requests WHERE {_RUNNING}")).first():
        db.commit()
        return {"requested": False}
    db.execute(text("INSERT INTO collect_requests DEFAULT VALUES"))
    db.execute(text("INSERT INTO audit_log (action, entity, actor) VALUES ('collect.request', 'collect_requests', 'admin')"))
    db.commit()
    return {"requested": True}
