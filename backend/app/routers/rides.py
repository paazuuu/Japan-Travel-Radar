"""Cycling routes with their map, what lies on the way, and a GPX file for a bike computer."""

from __future__ import annotations

from datetime import date
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import RideListOut, RideOut, RidePlace

router = APIRouter(prefix="/rides", tags=["rides"])

NEAR_M = 600          # a few minutes' detour
MAX_SPOTS, MAX_FOOD = 40, 40

# What lies within reach, in riding order: along the official line by its length, otherwise by the nearest stop.
_ALONG = """
    WITH ride AS (SELECT path, GeometryType(path::geometry) = 'LINESTRING' AS is_line, ST_Length(path) AS metres FROM rides WHERE id = :id),
    stops AS (SELECT (d.path)[1] AS n, d.geom::geography AS at FROM ride, ST_Dump(ride.path::geometry) d WHERE NOT ride.is_line)
    SELECT p.id, p.name, p.category, ST_Y(p.location::geometry) AS lat, ST_X(p.location::geometry) AS lng, {columns},
           ST_Distance(p.location, ride.path) AS off_m,
           CASE WHEN ride.is_line THEN ST_LineLocatePoint(ride.path::geometry, p.location::geometry) * ride.metres / 1000 END AS km,
           (SELECT n FROM stops ORDER BY at <-> p.location LIMIT 1) AS stop
    FROM ride, {source} p WHERE {shown} AND ST_DWithin(p.location, ride.path, :near)
    ORDER BY {best} LIMIT :most
"""
_SPOTS = _ALONG.format(columns="NULL::int AS price_min, NULL::int AS price_max, NULL AS url", shown="p.status = 'published'",
                       source="(SELECT s.*, t.trend_score FROM spots s LEFT JOIN LATERAL (SELECT trend_score FROM trend_scores WHERE spot_id = s.id ORDER BY score_date DESC LIMIT 1) t ON true)",
                       best="p.trend_score DESC NULLS LAST, off_m, p.name")
_FOOD = _ALONG.format(columns="p.price_min, p.price_max, p.official_url AS url", source="restaurants", shown="true",
                      best="(p.opening_hours IS NULL), (p.price_min IS NULL), off_m, p.name")


def _places(db: Session, sql: str, ride_id: str, most: int) -> list[RidePlace]:
    rows = db.execute(text(sql), {"id": ride_id, "near": NEAR_M, "most": most}).mappings()
    return sorted((RidePlace.model_validate(dict(r)) for r in rows), key=lambda p: (p.km or 0, p.stop or 0, p.off_m))


def _entry(db: Session, ride_id: str) -> tuple[dict, date]:
    row = db.execute(text("SELECT data, as_of FROM rides WHERE id = :id AND kind = 'route'"), {"id": ride_id}).first()
    if row is None:
        raise HTTPException(status_code=404, detail="ride not found")
    return row[0], row[1]


@router.get("", response_model=RideListOut)
def list_rides(db: Session = Depends(get_db)) -> RideListOut:
    rows = db.execute(text("SELECT kind, data - 'line' - 'profile' - 'how' - 'care' - 'links' || "
                           "CASE WHEN kind = 'view' THEN jsonb_build_object('care', data->'care') ELSE '{}'::jsonb END, as_of FROM rides ORDER BY sort")).all()
    return RideListOut(rides=[d for kind, d, _ in rows if kind == "route"], views=[d for kind, d, _ in rows if kind == "view"],
                       as_of=max((a for *_, a in rows), default=None))


@router.get("/{ride_id}.gpx")
def gpx(ride_id: str, db: Session = Depends(get_db)) -> Response:
    """The official line with its stops, for a phone or a bike computer."""
    data, _ = _entry(db, ride_id)
    points = db.execute(text("""
        SELECT ST_Y(d.geom), ST_X(d.geom) FROM rides, ST_DumpPoints(rides.path::geometry) d
        WHERE id = :id AND GeometryType(rides.path::geometry) = 'LINESTRING' ORDER BY d.path"""), {"id": ride_id}).all()
    if not points:
        raise HTTPException(status_code=404, detail="this ride has no official line")
    stops = "".join(f'<wpt lat="{s["lat"]}" lon="{s["lng"]}"><name>{escape(s["name"])}</name></wpt>' for s in data["stops"] if "lat" in s)
    track = "".join(f'<trkpt lat="{lat:.5f}" lon="{lng:.5f}"/>' for lat, lng in points)
    body = ('<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="Travel Radar" xmlns="http://www.topografix.com/GPX/1/1">'
            f'<metadata><name>{escape(data["name"])}</name><desc>{escape(data["credit"])}を加工して作成</desc></metadata>{stops}'
            f'<trk><name>{escape(data["name"])}</name><trkseg>{track}</trkseg></trk></gpx>')
    return Response(body, media_type="application/gpx+xml", headers={"Content-Disposition": f'attachment; filename="{ride_id}.gpx"'})


@router.get("/{ride_id}", response_model=RideOut)
def ride(ride_id: str, db: Session = Depends(get_db)) -> RideOut:
    data, as_of = _entry(db, ride_id)
    return RideOut(**data, as_of=as_of, spots=_places(db, _SPOTS, ride_id, MAX_SPOTS), food=_places(db, _FOOD, ride_id, MAX_FOOD))
