"""Spot filters shared by the rankings and the map (07: 地域・カテゴリ・予算・旅行タイプ・食・交通手段)."""

# No `from __future__ import annotations` here: FastAPI reads the field types of a
# dataclass dependency directly and cannot resolve them from strings.
from dataclasses import dataclass
from typing import Literal

from fastapi import Query
from sqlalchemy import Select, select

from app.models import Prefecture, Spot, SpotAnalysis

TravelType = Literal["family", "couple", "solo", "day_trip"]
# Tags worth choosing by, in the order they are offered (06: 写真).
Theme = Literal["絶景", "写真映え", "夜景", "花", "桜", "紅葉", "海", "山", "温泉", "歴史"]
# What the worker finds within walking distance (worker/places.py) (06: 食).
Food = Literal["fish", "meat", "local", "vegetarian", "vegan"]
# station: a short walk from a station; transit: any way without a car (06: 車なし).
Transport = Literal["transit", "station"]


@dataclass
class SpotFilter:
    """Use as a FastAPI dependency. The query must already join SpotAnalysis."""

    category: str | None = Query(default=None)
    prefecture: str | None = Query(default=None, pattern=r"^\d{2}$", description="JIS prefecture code")
    travel_type: TravelType | None = Query(default=None)
    theme: Theme | None = Query(default=None)
    food: Food | None = Query(default=None, description="served within about 1 km")
    transport: Transport | None = Query(default=None, description="Spots without access information are left out.")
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
        if self.theme:
            stmt = stmt.where(SpotAnalysis.tags.contains([self.theme]))
        if self.food:
            stmt = stmt.where(Spot.food_near.contains([self.food]))
        if self.transport == "transit":
            stmt = stmt.where(Spot.car_free.isnot(None))
        elif self.transport:
            stmt = stmt.where(Spot.car_free == self.transport)
        if self.max_budget is not None:
            stmt = stmt.where(Spot.estimated_budget_min <= self.max_budget)
        return stmt


def prefecture_id(code: str):
    return select(Prefecture.id).where(Prefecture.code == code).scalar_subquery()
