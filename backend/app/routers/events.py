"""Event endpoints (first-class events table)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import EventOut

router = APIRouter(prefix="/events", tags=["events"])

_SELECT = """
    SELECT e.id, e.name, e.description, e.category, e.subcategory, e.prefecture_id,
           p.name AS prefecture,
           ST_Y(e.location::geometry) AS lat, ST_X(e.location::geometry) AS lng,
           to_char(e.start_at, 'YYYY-MM-DD') AS start_at,
           to_char(e.end_at, 'YYYY-MM-DD') AS end_at,
           e.venue, e.time_text, e.price_text,
           e.official_url, e.image_url, e.source_url, e.license_note
    FROM events e LEFT JOIN prefectures p ON p.id = e.prefecture_id
    WHERE COALESCE(e.status, 'published') = 'published'
"""

# Dates are calendar days in Japan: an event is on until the end of its last day.
_TODAY = "(now() AT TIME ZONE 'Asia/Tokyo')::date"
_UPCOMING = f" AND (e.start_at IS NULL OR COALESCE(e.end_at, e.start_at)::date >= {_TODAY})"
# Soonest first. Among events already on, the shortest come first, so a festival
# this weekend is not buried under exhibitions that run for months.
_SOONEST = (f" ORDER BY GREATEST(e.start_at::date, {_TODAY}) NULLS LAST,"
            " COALESCE(e.end_at, e.start_at) - e.start_at, e.name, e.id LIMIT :limit")


def _rows(db: Session, sql: str, params: dict) -> list[EventOut]:
    result = db.execute(text(sql), params).mappings().all()
    return [EventOut(**dict(r)) for r in result]


@router.get("", response_model=list[EventOut])
def list_events(
    db: Session = Depends(get_db),
    prefecture_id: uuid.UUID | None = Query(default=None),
    upcoming: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[EventOut]:
    sql = _SELECT
    params: dict = {"limit": limit}
    if prefecture_id:
        sql += " AND e.prefecture_id = :pref"
        params["pref"] = str(prefecture_id)
    if upcoming:
        sql += _UPCOMING + _SOONEST
    else:
        sql += " ORDER BY e.start_at DESC NULLS LAST, e.id LIMIT :limit"
    return _rows(db, sql, params)


@router.get("/upcoming", response_model=list[EventOut])
def upcoming_events(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)) -> list[EventOut]:
    return _rows(db, _SELECT + _UPCOMING + _SOONEST, {"limit": limit})


@router.get("/nearby", response_model=list[EventOut])
def nearby_events(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    radius: int = Query(default=30000, ge=1, le=200000),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[EventOut]:
    sql = _SELECT + (
        " AND e.location IS NOT NULL"
        " AND ST_DWithin(e.location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, :radius)"
        " ORDER BY ST_Distance(e.location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography) LIMIT :limit"
    )
    return _rows(db, sql, {"lat": lat, "lng": lng, "radius": radius, "limit": limit})
