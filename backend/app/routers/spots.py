"""Spot endpoints: list, detail, nearby, search — enriched with AI analysis."""

from __future__ import annotations

import math
import uuid
from datetime import datetime
from typing import Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, Query
from geoalchemy2 import Geography, Geometry
from sqlalchemy import cast, func, literal, select, text
from sqlalchemy.orm import Session

from app import hours
from app.db import get_db
from app.filters import Food, SpotFilter, Theme, Transport, TravelType
from app.models import Guide, Lesson, Prefecture, Spot, SpotAnalysis, TrendScore
from app.schemas import AnalysisOut, Facet, FacetsOut, GuideOut, LessonOut, SpotDetailOut, SpotOut, SpotPin

router = APIRouter(prefix="/spots", tags=["spots"])

_LAT = func.ST_Y(cast(Spot.location, Geometry))
_LNG = func.ST_X(cast(Spot.location, Geometry))

# columns selected alongside the Spot entity (keep index mapping in one place)
_A = SpotAnalysis


def _geog_point(lat: float, lng: float):
    return cast(func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326), Geography)


def _base_select(*extra):
    return (
        select(Spot, _LAT, _LNG, _A.summary, _A.tags, _A.travel_types, _A.confidence, *extra)
        .outerjoin(_A, _A.spot_id == Spot.id)
    )


# Fields computed from joined columns, NOT read from the Spot ORM object.
# (Notably `tags` is the AI-analysis tag list here, which must not be pulled from
#  the Spot.tags relationship — that holds SpotTag ORM objects and would fail
#  SpotOut validation.)
_COMPUTED = {"lat", "lng", "distance_m", "ai_summary", "tags", "travel_types",
             "ai_confidence", "trend_score"}
_SCALAR_FIELDS = [f for f in SpotOut.model_fields if f not in _COMPUTED]


def _row_to_out(row, with_distance: bool = False) -> SpotOut:
    spot: Spot = row[0]
    out = SpotOut(**{f: getattr(spot, f) for f in _SCALAR_FIELDS})
    out.lat, out.lng = row[1], row[2]
    out.ai_summary = row[3]
    out.tags = list(row[4]) if row[4] else []
    out.travel_types = list(row[5]) if row[5] else []
    out.ai_confidence = float(row[6]) if row[6] is not None else None
    if with_distance:
        out.distance_m = row[7]
    return out


@router.get("", response_model=list[SpotOut])
def list_spots(
    db: Session = Depends(get_db),
    category: str | None = Query(default=None),
    prefecture_id: uuid.UUID | None = Query(default=None),
    tag: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[SpotOut]:
    stmt = _base_select().where(Spot.status == "published")
    if category:
        stmt = stmt.where(Spot.category == category)
    if prefecture_id:
        stmt = stmt.where(Spot.prefecture_id == prefecture_id)
    if tag:
        stmt = stmt.where(_A.tags.contains([tag]))
    stmt = stmt.order_by(Spot.updated_at.desc()).limit(limit).offset(offset)
    return [_row_to_out(r) for r in db.execute(stmt).all()]


@router.get("/nearby", response_model=list[SpotOut])
def nearby_spots(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    radius: int = Query(default=5000, ge=1, le=100000, description="meters"),
    limit: int = Query(default=50, ge=1, le=200),
    sort: Literal["distance", "popular"] = Query(default="distance"),
    db: Session = Depends(get_db),
) -> list[SpotOut]:
    point = _geog_point(lat, lng)
    popularity = literal(0)
    if sort == "popular":  # like the planner: trend score plus how widely known it is
        latest = select(func.max(TrendScore.score_date)).scalar_subquery()
        trend = select(TrendScore.trend_score).where(
            TrendScore.spot_id == Spot.id, TrendScore.score_date == latest).scalar_subquery()
        popularity = func.coalesce(trend, 0) + func.least(func.coalesce(Spot.fame, 0), 60)
    # Limited before anything is joined: how many are in the radius gets badly
    # underestimated, and joining on that basis took seconds with many spots.
    near = (
        select(Spot.id, func.ST_Distance(Spot.location, point).label("distance_m"), popularity.label("popularity"))
        .where(Spot.status == "published")
        .where(func.ST_DWithin(Spot.location, point, radius))
        .order_by(text("popularity DESC"), text("distance_m"), Spot.id)
        .limit(limit)
        .subquery()
    )
    stmt = (
        _base_select(near.c.distance_m)
        .join(near, near.c.id == Spot.id)
        .order_by(near.c.popularity.desc(), near.c.distance_m, Spot.id)
    )
    return [_row_to_out(r, with_distance=True) for r in db.execute(stmt).all()]


@router.get("/pins", response_model=list[SpotPin])
def spot_pins(
    db: Session = Depends(get_db),
    where: SpotFilter = Depends(),
    limit: int = Query(default=5000, ge=1, le=10000),
) -> list[SpotPin]:
    """Every published spot with a location, reduced to what a map marker needs."""
    latest = select(func.max(TrendScore.score_date)).scalar_subquery()
    stmt = (
        select(Spot.id, Spot.name, Spot.category, _LAT, _LNG, TrendScore.trend_score)
        .outerjoin(
            TrendScore, (TrendScore.spot_id == Spot.id) & (TrendScore.score_date == latest)
        )
        .outerjoin(_A, _A.spot_id == Spot.id)
        .where(Spot.status == "published")
        .where(Spot.location.isnot(None))
    )
    stmt = where.apply(stmt).order_by(TrendScore.trend_score.desc().nulls_last(), Spot.id).limit(limit)
    return [
        SpotPin(id=r[0], name=r[1], category=r[2], lat=r[3], lng=r[4],
                trend_score=float(r[5]) if r[5] is not None else None)
        for r in db.execute(stmt).all()
    ]


@router.get("/facets", response_model=FacetsOut)
def spot_facets(db: Session = Depends(get_db)) -> FacetsOut:
    """Filter choices that lead somewhere: only values some published spot has."""
    published = Spot.status == "published"
    total, with_budget = db.execute(
        select(func.count(), func.count(Spot.estimated_budget_min)).where(published)
    ).one()
    prefectures = db.execute(
        select(Prefecture.code, Prefecture.name, func.count())
        .join(Spot, Spot.prefecture_id == Prefecture.id).where(published)
        .group_by(Prefecture.code, Prefecture.name).order_by(Prefecture.code)
    ).all()
    categories = db.execute(
        select(Spot.category, func.count()).where(published, Spot.category.isnot(None))
        .group_by(Spot.category).order_by(func.count().desc(), Spot.category)
    ).all()

    def counted(items, choices) -> list[Facet]:
        """How many spots have each choice; `items` yields every value of every spot."""
        rows = select(items.label("v")).select_from(Spot).outerjoin(_A, _A.spot_id == Spot.id).where(published).subquery()
        counts = dict(db.execute(select(rows.c.v, func.count()).group_by(rows.c.v)).all())
        return [Facet(value=c, label=c, count=counts[c]) for c in get_args(choices) if c in counts]

    transports = counted(Spot.car_free, Transport)
    if transports:  # whoever can walk from the station needs no car either
        transports = [Facet(value="transit", label="transit", count=sum(f.count for f in transports)),
                      *(f for f in transports if f.value != "transit")]
    return FacetsOut(
        total=total, with_budget=with_budget,
        prefectures=[Facet(value=c, label=n, count=k) for c, n, k in prefectures],
        categories=[Facet(value=c, label=c, count=k) for c, k in categories],
        travel_types=counted(func.jsonb_array_elements_text(_A.travel_types), TravelType),
        themes=counted(func.jsonb_array_elements_text(_A.tags), Theme),
        foods=counted(func.unnest(Spot.food_near), Food),
        transports=transports,
    )


def _haversine_km(a_lat, a_lng, b_lat, b_lng) -> float | None:
    if None in (a_lat, a_lng, b_lat, b_lng):
        return None
    r = 6371.0
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dphi = math.radians(b_lat - a_lat)
    dlmb = math.radians(b_lng - a_lng)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


@router.get("/{spot_id}/similar", response_model=list[SpotOut])
def similar_spots(
    spot_id: uuid.UUID,
    limit: int = Query(default=6, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[SpotOut]:
    """Content-based recommendations: shared AI tags + travel types + category,
    with a mild proximity bonus. Pure ranking over existing data (no ML)."""
    src = db.execute(_base_select().where(Spot.id == spot_id, Spot.status == "published")).first()
    if src is None:
        raise HTTPException(status_code=404, detail="spot not found")
    src_spot: Spot = src[0]
    src_lat, src_lng = src[1], src[2]
    src_tags = set(src[4] or [])
    src_types = set(src[5] or [])

    # candidate pool: same category when known (keeps it relevant + bounded),
    # otherwise the most recently updated published spots.
    stmt = _base_select().where(Spot.status == "published").where(Spot.id != spot_id)
    if src_spot.category:
        stmt = stmt.where(Spot.category == src_spot.category)
    stmt = stmt.order_by(Spot.updated_at.desc()).limit(400)

    scored: list[tuple[float, object]] = []
    for row in db.execute(stmt).all():
        tags = set(row[4] or [])
        types = set(row[5] or [])
        score = 3.0 * len(src_tags & tags) + 1.0 * len(src_types & types)
        if src_spot.category and row[0].category == src_spot.category:
            score += 2.0
        dist = _haversine_km(src_lat, src_lng, row[1], row[2])
        if dist is not None:  # up to +1.0 for spots within ~100km
            score += max(0.0, 1.0 - min(dist, 100.0) / 100.0)
        scored.append((score, row))

    scored.sort(key=lambda t: t[0], reverse=True)
    return [_row_to_out(r) for _, r in scored[:limit]]


@router.get("/{spot_id}", response_model=SpotDetailOut)
def get_spot(spot_id: uuid.UUID, db: Session = Depends(get_db)) -> SpotDetailOut:
    row = db.execute(_base_select().where(Spot.id == spot_id, Spot.status == "published")).first()
    if row is None:
        raise HTTPException(status_code=404, detail="spot not found")
    spot, today = row[0], datetime.now(hours.JST).date()
    guide, lesson = db.get(Guide, spot_id), db.get(Lesson, spot_id)
    return SpotDetailOut(
        **_row_to_out(row).model_dump(),
        hours_today=hours.times_text(hours.on(spot.opening_hours, today)) if spot.opening_hours else None,
        hours_week=hours.week_text(spot.opening_hours, today),
        hours_note=spot.hours_note, price_text=spot.price_text, image_page_url=spot.image_page_url,
        facts=spot.facts, guide=GuideOut.model_validate(guide) if guide else None,
        lesson=LessonOut(**lesson.data, as_of=lesson.as_of) if lesson else None,
    )


@router.get("/{spot_id}/analysis", response_model=AnalysisOut)
def get_spot_analysis(spot_id: uuid.UUID, db: Session = Depends(get_db)) -> AnalysisOut:
    analysis = db.execute(select(_A).join(Spot, Spot.id == _A.spot_id)
        .where(_A.spot_id == spot_id, Spot.status == "published")).scalar_one_or_none()
    if analysis is None:
        raise HTTPException(status_code=404, detail="analysis not found")
    return AnalysisOut.model_validate(analysis)
