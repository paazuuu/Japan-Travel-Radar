"""Restaurant endpoints: list, filter choices, map pins, nearby, detail."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from geoalchemy2 import Geography, Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.orm import Session

from app import hours
from app.db import get_db
from app.filters import prefecture_id
from app.models import Prefecture, Restaurant
from app.schemas import Facet, RestaurantFacetsOut, RestaurantOut, RestaurantPin

router = APIRouter(prefix="/restaurants", tags=["restaurants"])

_LAT = func.ST_Y(cast(Restaurant.location, Geometry))
_LNG = func.ST_X(cast(Restaurant.location, Geometry))


def _geog_point(lat: float, lng: float):
    return cast(func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326), Geography)


def _rows(*extra):
    return select(Restaurant, _LAT, _LNG, Prefecture.name, *extra).outerjoin(Prefecture, Prefecture.id == Restaurant.prefecture_id)


def _row_to_out(row) -> RestaurantOut:
    r: Restaurant = row[0]
    out = RestaurantOut.model_validate(r)
    out.lat, out.lng, out.prefecture = row[1:4]
    if r.opening_hours:
        out.hours_today = hours.times_text(hours.on(r.opening_hours, datetime.now(hours.JST).date()))
    if len(row) > 4:
        out.distance_m = row[4]
    return out


# What a kind of food can also be besides a category.
_FLAGS = {"fish": Restaurant.fish, "meat": Restaurant.meat, "vegetarian": Restaurant.vegetarian}


@router.get("", response_model=list[RestaurantOut])
def list_restaurants(
    db: Session = Depends(get_db),
    prefecture: str | None = Query(default=None, pattern=r"^\d{2}$"),
    category: str | None = Query(default=None, max_length=40),
    flag: Literal["fish", "meat", "vegetarian"] | None = Query(default=None),
    fish: bool | None = Query(default=None),
    max_price: int | None = Query(default=None, ge=0, description="cheapest meal, per person; leaves out unknown prices"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[RestaurantOut]:
    """Those we can say most about first, the prefectures taking turns."""
    told = (Restaurant.description.isnot(None)).desc(), Restaurant.price_min.is_(None), Restaurant.opening_hours.is_(None)
    turn = func.row_number().over(partition_by=Restaurant.prefecture_id, order_by=(*told, Restaurant.id))
    stmt = _rows()
    if prefecture:
        stmt = stmt.where(Restaurant.prefecture_id == prefecture_id(prefecture))
    if category:
        stmt = stmt.where(Restaurant.category == category)
    if flag:
        stmt = stmt.where(_FLAGS[flag].is_(True))
    if fish is not None:
        stmt = stmt.where(Restaurant.fish.is_(fish))
    if max_price is not None:
        stmt = stmt.where(Restaurant.price_min <= max_price)
    stmt = stmt.order_by(told[0], turn, Restaurant.id).limit(limit).offset(offset)
    return [_row_to_out(r) for r in db.execute(stmt).all()]


@router.get("/facets", response_model=RestaurantFacetsOut)
def restaurant_facets(db: Session = Depends(get_db)) -> RestaurantFacetsOut:
    """Filter choices that lead somewhere."""
    n = func.count()
    total, with_price, *flags = db.execute(
        select(n, func.count(Restaurant.price_min), *(n.filter(f.is_(True)) for f in _FLAGS.values()))).one()
    prefectures = db.execute(select(Prefecture.code, Prefecture.name, n).join(Restaurant, Restaurant.prefecture_id == Prefecture.id)
                             .group_by(Prefecture.code, Prefecture.name).order_by(Prefecture.code)).all()
    kinds = db.execute(select(Restaurant.category, n).where(Restaurant.category.isnot(None))
                       .group_by(Restaurant.category).order_by(n.desc(), Restaurant.category)).all()
    return RestaurantFacetsOut(
        total=total, with_price=with_price,
        prefectures=[Facet(value=c, label=name, count=k) for c, name, k in prefectures],
        kinds=[Facet(value=v, label=v, count=k) for v, k in [*zip(_FLAGS, flags), *kinds] if k],
    )


@router.get("/pins", response_model=list[RestaurantPin])
def restaurant_pins(
    db: Session = Depends(get_db),
    prefecture: str | None = Query(default=None, pattern=r"^\d{2}$"),
    limit: int = Query(default=5000, ge=1, le=10000),
) -> list[RestaurantPin]:
    """Every restaurant with a location, reduced to what a map marker needs."""
    stmt = (
        select(Restaurant.id, Restaurant.name, Restaurant.category, _LAT, _LNG, Restaurant.price_min,
               Restaurant.price_max, func.coalesce(Restaurant.official_url, Restaurant.source_url))
        .where(Restaurant.location.isnot(None))
    )
    if prefecture:
        stmt = stmt.where(Restaurant.prefecture_id == prefecture_id(prefecture))
    stmt = stmt.order_by(Restaurant.updated_at.desc(), Restaurant.id).limit(limit)
    return [
        RestaurantPin(id=r[0], name=r[1], category=r[2], lat=r[3], lng=r[4],
                      price_min=r[5], price_max=r[6], url=r[7])
        for r in db.execute(stmt).all()
    ]


@router.get("/nearby", response_model=list[RestaurantOut])
def nearby_restaurants(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    radius: int = Query(default=3000, ge=1, le=100000, description="meters"),
    fish: bool | None = Query(default=None),
    local_specialty: bool | None = Query(default=None),
    max_price: int | None = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[RestaurantOut]:
    point = _geog_point(lat, lng)
    distance = func.ST_Distance(Restaurant.location, point)
    stmt = (
        _rows(distance.label("distance_m"))
        .where(Restaurant.location.isnot(None))
        .where(func.ST_DWithin(Restaurant.location, point, radius))
    )
    if fish is not None:
        stmt = stmt.where(Restaurant.fish.is_(fish))
    if local_specialty is not None:
        stmt = stmt.where(Restaurant.local_specialty.is_(local_specialty))
    if max_price is not None:
        stmt = stmt.where(Restaurant.price_min <= max_price)
    stmt = stmt.order_by(distance.asc()).limit(limit)
    return [_row_to_out(r) for r in db.execute(stmt).all()]


@router.get("/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(restaurant_id: uuid.UUID, db: Session = Depends(get_db)) -> RestaurantOut:
    stmt = _rows().where(Restaurant.id == restaurant_id)
    row = db.execute(stmt).first()
    if row is None:
        raise HTTPException(status_code=404, detail="restaurant not found")
    return _row_to_out(row)
