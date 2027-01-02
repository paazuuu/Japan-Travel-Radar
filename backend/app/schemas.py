"""Pydantic response/request schemas for the MVP1 API."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SpotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    name_en: str | None = None
    name_zh: str | None = None
    description: str | None = None
    category: str | None = None
    subcategory: str | None = None
    best_season: str | None = None
    recommended_stay_minutes: int | None = None
    estimated_budget_min: int | None = None
    estimated_budget_max: int | None = None
    access_text: str | None = None
    car_free: str | None = None     # 'station': a short walk from one; 'transit': by train and bus
    official_url: str | None = None
    image_url: str | None = None
    image_license: str | None = None
    source_url: str | None = None
    status: str
    lat: float | None = None
    lng: float | None = None
    distance_m: float | None = None
    # AI analysis (MVP3) — kept clearly separate from source fields.
    ai_summary: str | None = None
    tags: list[str] = []
    travel_types: list[str] = []
    ai_confidence: float | None = None
    trend_score: float | None = None


class NamedText(BaseModel):
    name: str
    text: str


class GuideSource(BaseModel):
    label: str
    url: str
    opened: bool = True  # False: linked for the visitor, the text was not checked against it


class GuideOut(BaseModel):
    """What to see and do at a spot and its story, written from its official pages."""

    model_config = ConfigDict(from_attributes=True)

    topics: list[str]
    lead: str
    highlights: list[NamedText] = []
    activities: list[NamedText] = []
    story: str | None = None
    story_en: str | None = None
    sources: list[GuideSource] = []
    as_of: date


class LessonUnit(BaseModel):
    """A part of the national course of study."""

    id: str
    kind: str       # "era" or "topic"
    label: str
    grade: str      # "小学6年 社会"
    text: str
    url: str


class LessonReader(BaseModel):
    id: str
    label: str


class LessonOut(BaseModel):
    """What a place means in history, at school and in the world, and for whom it is worth a visit."""

    meaning: str
    world: str | None = None    # None: no world heritage and nothing else worth saying
    heritage: bool = False      # on the World Heritage List
    charm: str
    see: str
    units: list[LessonUnit]
    who: list[LessonReader]
    sources: list[GuideSource] = []
    as_of: date


class LessonListItem(BaseModel):
    id: uuid.UUID
    name: str
    prefecture_code: str | None = None
    prefecture: str | None = None
    heritage: bool = False
    charm: str
    units: list[LessonUnit]
    who: list[LessonReader]


class RideStop(BaseModel):
    name: str
    lat: float | None = None
    lng: float | None = None
    text: str | None = None


class RideView(RideStop):
    """A view that is better by bike."""

    pref: str
    kind: str                       # carfree, far, stop
    why: str
    station: str | None = None
    station_km: float | None = None
    care: str | None = None
    page: str
    label: str
    opened: bool = True
    rides: list[str] = []


class RideItem(BaseModel):
    """A cycling route in the list."""

    id: str
    name: str
    prefs: list[str]
    km: float
    climb_m: int | None = None
    hours: float | None = None
    level: int                      # 1 easy, 2 medium, 3 hard
    shape: str                      # loop, oneway, many
    start: str
    about: str
    stops: list[RideStop]


class RidePlace(BaseModel):
    """A spot or a place to eat on the way."""

    id: uuid.UUID
    name: str
    category: str | None = None
    lat: float
    lng: float
    price_min: int | None = None
    price_max: int | None = None
    url: str | None = None
    off_m: float
    km: float | None = None         # from the start, when the line is known
    stop: int | None = None         # otherwise the nearest stop that has a position


class RideLink(BaseModel):
    label: str
    url: str


class RideOut(RideItem):
    how: list[str] = []
    care: list[str] = []
    line: str | None = None         # encoded polyline
    profile: list[tuple[float, float]] = []
    page: str
    credit: str
    links: list[RideLink] = []
    as_of: date
    spots: list[RidePlace] = []
    food: list[RidePlace] = []


class RideListOut(BaseModel):
    rides: list[RideItem]
    views: list[RideView]
    as_of: date | None = None


class GuideListItem(BaseModel):
    """A spot in the list of a theme."""

    id: uuid.UUID
    name: str
    prefecture_code: str | None = None
    prefecture: str | None = None
    category: str | None = None
    subcategory: str | None = None
    estimated_budget_min: int | None = None
    estimated_budget_max: int | None = None
    topics: list[str]
    lead: str
    activities: list[str] = []


class SpotDetailOut(SpotOut):
    """One spot with what is known about visiting it."""

    hours_today: str | None = None      # "9:00〜17:00", "休み"
    hours_week: list[str] = []          # the seven days from today
    hours_note: str | None = None
    price_text: str | None = None
    image_page_url: str | None = None
    # Where collected values came from: {"price": {"source", "url", "as_of"}, ...}
    facts: dict[str, dict] = {}
    guide: GuideOut | None = None
    lesson: LessonOut | None = None


class SpotPin(BaseModel):
    """Minimal spot for map markers."""

    id: uuid.UUID
    name: str
    category: str | None = None
    lat: float
    lng: float
    trend_score: float | None = None


class RestaurantPin(BaseModel):
    """Minimal restaurant for map markers."""

    id: uuid.UUID
    name: str
    category: str | None = None
    lat: float
    lng: float
    price_min: int | None = None
    price_max: int | None = None
    url: str | None = None


class Facet(BaseModel):
    value: str
    label: str
    count: int


class RestaurantFacetsOut(BaseModel):
    """What the restaurants can be filtered by, with how many there are."""

    total: int
    with_price: int
    prefectures: list[Facet]
    kinds: list[Facet]


class FacetsOut(BaseModel):
    """What the spots can actually be filtered by, with how many there are."""

    total: int
    with_budget: int
    prefectures: list[Facet]
    categories: list[Facet]
    travel_types: list[Facet]
    themes: list[Facet]
    foods: list[Facet]
    transports: list[Facet]


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    spot_id: uuid.UUID
    summary: str | None = None
    categories: list[str] = []
    tags: list[str] = []
    best_season: list[str] = []
    travel_types: list[str] = []
    food_tags: list[str] = []
    confidence: float = 0
    evidence: str | None = None
    model: str
    reviewed: bool = False


class RegisterIn(BaseModel):
    email: str = Field(max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=8, max_length=200)
    display_name: str | None = None


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str | None = None


class PlanRequest(BaseModel):
    origin: str = Field(default="大阪", min_length=1, max_length=100)
    origin_lat: float | None = Field(default=None, ge=-90, le=90)
    origin_lng: float | None = Field(default=None, ge=-180, le=180)
    start_date: date | None = None
    days: int = Field(default=1, ge=1, le=5)
    budget: int | None = Field(default=5000, ge=0, le=10_000_000)
    party_size: int = Field(default=1, ge=1, le=20)
    transport: Literal["train", "car", "walk"] = "train"
    purpose: str | None = Field(default=None, max_length=100)     # e.g. "絶景"
    food: str | None = Field(default=None, max_length=100)        # e.g. "魚"
    meal_budget: int = Field(default=1500, ge=300, le=100_000)    # lunch, per person
    travel_type: str | None = Field(default=None, max_length=30)  # e.g. "couple"
    max_spots: int = Field(default=3, ge=1, le=4)  # per day


class PlanItemOut(BaseModel):
    sequence: int
    day: int = 1
    kind: str
    label: str
    start_time: str | None = None
    end_time: str | None = None
    estimated_cost: int | None = None  # None = price not known
    cost_assumed: bool = False         # the lunch budget, because the restaurant's prices are not known
    travel_time: int = 0
    spot_id: uuid.UUID | None = None
    restaurant_id: uuid.UUID | None = None
    source_url: str | None = None
    lat: float | None = None
    lng: float | None = None


class PlanOut(BaseModel):
    id: uuid.UUID
    origin: str
    origin_lat: float | None = None
    origin_lng: float | None = None
    start_date: date | None = None
    days: int
    budget: int | None = None
    party_size: int
    transport: str
    summary: str | None = None
    total_cost: int | None = None
    within_budget: bool | None = None  # None = cannot be told
    items: list[PlanItemOut] = []


class EventOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    category: str | None = None
    subcategory: str | None = None
    prefecture_id: uuid.UUID | None = None
    lat: float | None = None
    lng: float | None = None
    prefecture: str | None = None
    start_at: str | None = None
    end_at: str | None = None
    venue: str | None = None
    time_text: str | None = None
    price_text: str | None = None
    official_url: str | None = None
    image_url: str | None = None
    source_url: str | None = None
    license_note: str | None = None


class RankingItem(BaseModel):
    id: uuid.UUID
    name: str
    category: str | None = None
    subcategory: str | None = None
    tags: list[str] = []
    car_free: str | None = None
    prefecture_id: uuid.UUID | None = None
    prefecture: str | None = None
    estimated_budget_min: int | None = None
    estimated_budget_max: int | None = None
    lat: float | None = None
    lng: float | None = None
    image_url: str | None = None
    ai_summary: str | None = None
    ai_confidence: float | None = None
    trend_score: float
    growth_score: float
    engagement_score: float
    recency_score: float
    seasonality_score: float
    source_diversity_score: float
    novelty_score: float
    data_confidence_score: float
    is_reference: bool
    score_date: str


class CarParkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    kind: str                           # public, mall
    capacity: int | None = None
    fee: str | None = None
    free: str | None = None             # what makes it free, such as shopping there
    hours: str | None = None
    note: str | None = None
    url: str | None = None
    source_url: str
    license_note: str
    as_of: date
    distance_m: float


class RestaurantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str | None = None
    price_min: int | None = None
    price_max: int | None = None
    fish: bool = False
    meat: bool = False
    vegetarian: bool = False
    vegan: bool = False
    local_specialty: bool = False
    buffet: bool = False
    parking: str | None = None          # own, partner (a car park it has an arrangement with), none; null: not known
    parking_text: str | None = None
    car_park: CarParkOut | None = None  # the nearest one within walking distance
    prefecture: str | None = None
    description: str | None = None
    price_text: str | None = None
    access_text: str | None = None
    hours_today: str | None = None      # "11:30〜14:00、17:00〜21:00", "休み"
    hours_note: str | None = None
    as_of: date | None = None           # how old the prices and hours are
    license_note: str | None = None
    reservation_url: str | None = None
    official_url: str | None = None
    image_url: str | None = None
    source_url: str | None = None
    lat: float | None = None
    lng: float | None = None
    distance_m: float | None = None
