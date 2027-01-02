"""SQLAlchemy models for the MVP1 core schema.

Mirrors database/migrations/0002_core_schema.sql. Spatial columns use
GeoAlchemy2 Geography(Point, 4326).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Region(Base):
    __tablename__ = "regions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    code: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_en: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    prefectures: Mapped[list[Prefecture]] = relationship(back_populates="region")


class Prefecture(Base):
    __tablename__ = "prefectures"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("regions.id"), nullable=False)
    code: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_en: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    region: Mapped[Region] = relationship(back_populates="prefectures")


class City(Base):
    __tablename__ = "cities"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    prefecture_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("prefectures.id"), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_en: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    license_note: Mapped[str | None] = mapped_column(Text)
    collection_method: Mapped[str | None] = mapped_column(Text)
    last_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Spot(Base):
    __tablename__ = "spots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_en: Mapped[str | None] = mapped_column(Text)
    name_zh: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    prefecture_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("prefectures.id"))
    city_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cities.id"))
    location: Mapped[object | None] = mapped_column(Geography(geometry_type="POINT", srid=4326))
    category: Mapped[str | None] = mapped_column(Text)
    subcategory: Mapped[str | None] = mapped_column(Text)
    best_season: Mapped[str | None] = mapped_column(Text)
    recommended_stay_minutes: Mapped[int | None] = mapped_column(Integer)
    estimated_budget_min: Mapped[int | None] = mapped_column(Integer)
    estimated_budget_max: Mapped[int | None] = mapped_column(Integer)
    access_text: Mapped[str | None] = mapped_column(Text)
    official_url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    image_license: Mapped[str | None] = mapped_column(Text)
    image_page_url: Mapped[str | None] = mapped_column(Text)
    opening_hours: Mapped[str | None] = mapped_column(Text)
    hours_note: Mapped[str | None] = mapped_column(Text)
    price_text: Mapped[str | None] = mapped_column(Text)
    facts: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    fame: Mapped[int | None] = mapped_column(Integer)
    food_near: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    car_free: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id"))
    source_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default="published")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tags: Mapped[list[SpotTag]] = relationship(back_populates="spot", cascade="all, delete-orphan")


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(Text, nullable=False)
    prefecture_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("prefectures.id"))
    city_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cities.id"))
    location: Mapped[object | None] = mapped_column(Geography(geometry_type="POINT", srid=4326))
    category: Mapped[str | None] = mapped_column(Text)
    price_min: Mapped[int | None] = mapped_column(Integer)
    price_max: Mapped[int | None] = mapped_column(Integer)
    fish: Mapped[bool] = mapped_column(Boolean, server_default="false")
    meat: Mapped[bool] = mapped_column(Boolean, server_default="false")
    vegetarian: Mapped[bool] = mapped_column(Boolean, server_default="false")
    vegan: Mapped[bool] = mapped_column(Boolean, server_default="false")
    local_specialty: Mapped[bool] = mapped_column(Boolean, server_default="false")
    buffet: Mapped[bool] = mapped_column(Boolean, server_default="false")
    reservation_url: Mapped[str | None] = mapped_column(Text)
    official_url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    image_license: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    price_text: Mapped[str | None] = mapped_column(Text)
    access_text: Mapped[str | None] = mapped_column(Text)
    opening_hours: Mapped[str | None] = mapped_column(Text)
    hours_note: Mapped[str | None] = mapped_column(Text)
    parking: Mapped[str | None] = mapped_column(Text)
    parking_text: Mapped[str | None] = mapped_column(Text)
    as_of: Mapped[date | None] = mapped_column(Date)
    license_note: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id"))
    source_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    food_tags: Mapped[list[FoodTag]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")


class CarPark(Base):
    __tablename__ = "car_parks"

    name: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    location: Mapped[object] = mapped_column(Geography(geometry_type="POINT", srid=4326))
    capacity: Mapped[int | None] = mapped_column(Integer)
    fee: Mapped[str | None] = mapped_column(Text)
    free: Mapped[str | None] = mapped_column(Text)
    hours: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)
    license_note: Mapped[str] = mapped_column(Text)
    as_of: Mapped[date] = mapped_column(Date)


class Guide(Base):
    __tablename__ = "guides"

    spot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("spots.id"), primary_key=True)
    topics: Mapped[list] = mapped_column(ARRAY(Text))
    lead: Mapped[str] = mapped_column(Text)
    highlights: Mapped[list] = mapped_column(JSONB)
    activities: Mapped[list] = mapped_column(JSONB)
    story: Mapped[str | None] = mapped_column(Text)
    story_en: Mapped[str | None] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSONB)
    as_of: Mapped[date] = mapped_column(Date)


class Lesson(Base):
    __tablename__ = "lessons"

    spot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("spots.id"), primary_key=True)
    data: Mapped[dict] = mapped_column(JSONB)
    as_of: Mapped[date] = mapped_column(Date)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(Text, nullable=False)
    prefecture_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("prefectures.id"))
    location: Mapped[object | None] = mapped_column(Geography(geometry_type="POINT", srid=4326))
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    category: Mapped[str | None] = mapped_column(Text)
    official_url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    image_license: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id"))
    source_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SpotTag(Base):
    __tablename__ = "spot_tags"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    spot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("spots.id", ondelete="CASCADE"), nullable=False)
    tag: Mapped[str] = mapped_column(Text, nullable=False)
    origin: Mapped[str] = mapped_column(Text, server_default="manual")  # manual / ai
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))

    spot: Mapped[Spot] = relationship(back_populates="tags")


class TrendScore(Base):
    __tablename__ = "trend_scores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    spot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("spots.id", ondelete="CASCADE"), nullable=False)
    score_date: Mapped[object] = mapped_column(Date, nullable=False)
    trend_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    growth_score: Mapped[float] = mapped_column(Numeric(6, 2), server_default="0")
    engagement_score: Mapped[float] = mapped_column(Numeric(6, 2), server_default="0")
    recency_score: Mapped[float] = mapped_column(Numeric(6, 2), server_default="0")
    seasonality_score: Mapped[float] = mapped_column(Numeric(6, 2), server_default="0")
    source_diversity_score: Mapped[float] = mapped_column(Numeric(6, 2), server_default="0")
    novelty_score: Mapped[float] = mapped_column(Numeric(6, 2), server_default="0")
    data_confidence_score: Mapped[float] = mapped_column(Numeric(6, 2), server_default="0")
    sample_size: Mapped[int] = mapped_column(Integer, server_default="0")
    is_reference: Mapped[bool] = mapped_column(Boolean, server_default="false")


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    entity_type: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    metric: Mapped[str] = mapped_column(Text, nullable=False)
    value: Mapped[float] = mapped_column(Numeric, nullable=False)
    observed_at: Mapped[object] = mapped_column(Date, nullable=False)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id"))


class SpotAnalysis(Base):
    __tablename__ = "spot_analyses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    spot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("spots.id", ondelete="CASCADE"), nullable=False, unique=True)
    summary: Mapped[str | None] = mapped_column(Text)
    categories: Mapped[list] = mapped_column(JSONB, server_default="[]")
    tags: Mapped[list] = mapped_column(JSONB, server_default="[]")
    best_season: Mapped[list] = mapped_column(JSONB, server_default="[]")
    travel_types: Mapped[list] = mapped_column(JSONB, server_default="[]")
    food_tags: Mapped[list] = mapped_column(JSONB, server_default="[]")
    confidence: Mapped[float] = mapped_column(Numeric(4, 3), server_default="0")
    evidence: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed: Mapped[bool] = mapped_column(Boolean, server_default="false")
    override: Mapped[dict | None] = mapped_column(JSONB)


class FoodTag(Base):
    __tablename__ = "food_tags"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False)
    tag: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    source_url: Mapped[str | None] = mapped_column(Text)

    restaurant: Mapped[Restaurant] = relationship(back_populates="food_tags")
