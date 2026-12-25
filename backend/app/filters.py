"""Spot filters shared by the rankings and the map (07: 地域・カテゴリ・予算・旅行タイプ)."""

# No `from __future__ import annotations` here: FastAPI reads the field types of a
# dataclass dependency directly and cannot resolve them from strings.
from dataclasses import dataclass
from typing import Literal

from fastapi import Query
from sqlalchemy import Select, select

from app.models import Prefecture, Spot, SpotAnalysis

TravelType = Literal["family", "couple", "solo", "day_trip"]


@dataclass
class SpotFilter:
    """Use as a FastAPI dependency. The query must already join SpotAnalysis."""

    category: str | None = Query(default=None)
    prefecture: str | None = Query(default=None, pattern=r"^\d{2}$", description="JIS prefecture code")
    travel_type: TravelType | None = Query(default=None)
    max_budget: int | None = Query(
        default=None, ge=0,
        description="yen; spots whose cheapest visit costs at most this. Unknown budgets are left out.",
    )

    def apply(self, stmt: Select) -> Select:
        if self.category:
            stmt = stmt.where(Spot.category == self.category)
        if self.prefecture:
            stmt = stmt.where(Spot.prefecture_id == prefecture_id(self.prefecture))
        if self.travel_type:
            stmt = stmt.where(SpotAnalysis.travel_types.contains([self.travel_type]))
        if self.max_budget is not None:
            stmt = stmt.where(Spot.estimated_budget_min <= self.max_budget)
        return stmt


def prefecture_id(code: str):
    return select(Prefecture.id).where(Prefecture.code == code).scalar_subquery()
