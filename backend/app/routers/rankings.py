"""Ranking endpoints (13, 06). Ranks published spots by the latest trend scores.

Kinds:
  trending  -> overall trend_score
  rising    -> growth_score (急上昇)
  new       -> novelty_score (新着)
  seasonal  -> seasonality_score (季節おすすめ)
  popular   -> engagement_score (総合人気の代理)
  food      -> spots whose AI food_tags are non-empty, by trend_score
Each item includes the component breakdown and an `is_reference` flag (06).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.filters import SpotFilter
from app.models import Prefecture, Spot, SpotAnalysis, TrendScore
from app.schemas import RankingItem

router = APIRouter(prefix="/rankings", tags=["rankings"])

_LAT = func.ST_Y(cast(Spot.location, Geometry))
_LNG = func.ST_X(cast(Spot.location, Geometry))
_TS = TrendScore
_A = SpotAnalysis

_ORDER = {
    "trending": "trend_score",
    "rising": "growth_score",
    "new": "novelty_score",
    "seasonal": "seasonality_score",
    "popular": "engagement_score",
}


Period = Literal["day", "week", "month"]
_DAYS = {"week": 7, "month": 30}
_COMPONENTS = ("trend_score", "growth_score", "engagement_score", "recency_score", "seasonality_score",
               "source_diversity_score", "novelty_score", "data_confidence_score")


def _scores(period: Period):
    """The scores to rank by: the latest ones, or their average over the period."""
    latest = select(func.max(_TS.score_date)).scalar_subquery()
    if period == "day":
        return select(_TS.spot_id, *(getattr(_TS, c) for c in _COMPONENTS), _TS.is_reference, _TS.score_date).where(
            _TS.score_date == latest).subquery()
    return (
        select(_TS.spot_id, *(func.avg(getattr(_TS, c)).label(c) for c in _COMPONENTS),
               func.bool_and(_TS.is_reference).label("is_reference"), func.max(_TS.score_date).label("score_date"))
        .where(_TS.score_date > latest - _DAYS[period])
        .group_by(_TS.spot_id).subquery()
    )


def _query(kind: str, period: Period, db: Session, where: SpotFilter, limit: int):
    ts = _scores(period)
    stmt = (
        select(Spot, _LAT, _LNG, _A.summary, _A.confidence, Prefecture.name, _A.tags, ts)
        .join(ts, ts.c.spot_id == Spot.id)
        .outerjoin(_A, _A.spot_id == Spot.id)
        .outerjoin(Prefecture, Prefecture.id == Spot.prefecture_id)
        .where(Spot.status == "published")
    )
    stmt = where.apply(stmt)
    if kind == "food":
        stmt = stmt.where(func.jsonb_array_length(_A.food_tags) > 0)
    stmt = stmt.order_by(ts.c[_ORDER.get(kind, "trend_score")].desc(), ts.c.trend_score.desc(), Spot.id).limit(limit)
    return db.execute(stmt).all()


def _to_item(row) -> RankingItem:
    spot: Spot = row[0]
    return RankingItem(
        id=spot.id,
        name=spot.name,
        category=spot.category,
        subcategory=spot.subcategory,
        tags=row[6] or [],
        car_free=spot.car_free,
        prefecture_id=spot.prefecture_id,
        prefecture=row[5],
        estimated_budget_min=spot.estimated_budget_min,
        estimated_budget_max=spot.estimated_budget_max,
        lat=row[1],
        lng=row[2],
        image_url=spot.image_url,
        ai_summary=row[3],
        ai_confidence=float(row[4]) if row[4] is not None else None,
        **{c: round(float(getattr(row, c)), 2) for c in _COMPONENTS},
        is_reference=row.is_reference,
        score_date=str(row.score_date),
    )


@router.get("/{kind}", response_model=list[RankingItem])
def ranking(
    kind: str,
    db: Session = Depends(get_db),
    where: SpotFilter = Depends(),
    period: Period = Query(default="day", description="the latest scores, or their average over a week or month"),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[RankingItem]:
    return [_to_item(r) for r in _query(kind, period, db, where, limit)]
