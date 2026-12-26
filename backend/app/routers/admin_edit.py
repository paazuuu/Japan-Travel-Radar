"""Admin editing: spots, their AI analysis, events and content drafts (05, 12).

An edit locks the row: the collector and the analysis worker then leave it alone,
until "unlock" hands it back to them.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import hours
from app.auth import require_admin
from app.db import get_db

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

Status = Literal["published", "draft", "hidden"]
Season = Literal["spring", "summer", "autumn", "winter"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Url = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000, pattern=r"^https?://\S+$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Labels = Annotated[list[Label], Field(max_length=20)]
Yen = Annotated[int, Field(ge=0, le=10_000_000)]


class _Edit(BaseModel):
    """Only the fields sent are changed; null clears one that may be empty."""

    model_config = ConfigDict(extra="forbid")
    _required: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _check(self):
        if not self.model_fields_set:
            raise ValueError("nothing to change")
        for field in self._required:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} は空にできません")
        return self


class AnalysisEdit(_Edit):
    _required = ("categories", "tags", "best_season", "travel_types", "food_tags")

    summary: Long | None = None
    categories: Labels | None = None
    tags: Labels | None = None
    best_season: list[Season] | None = None
    travel_types: list[Literal["family", "couple", "solo", "day_trip"]] | None = None
    food_tags: Labels | None = None


class SpotEdit(_Edit):
    _required = ("name", "status", "analysis")

    name: Name | None = None
    status: Status | None = None
    description: Long | None = None
    category: Short | None = None
    subcategory: Short | None = None
    best_season: Season | Literal["all"] | None = None
    recommended_stay_minutes: Annotated[int, Field(ge=0, le=10_000)] | None = None
    estimated_budget_min: Yen | None = None
    estimated_budget_max: Yen | None = None
    access_text: Long | None = None
    official_url: Url | None = None
    opening_hours: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)] | None = None
    hours_note: Short | None = None
    price_text: Short | None = None
    analysis: AnalysisEdit | None = None


    @field_validator("opening_hours")
    @classmethod
    def _readable_hours(cls, value: str | None) -> str | None:
        if value and not hours.is_valid(value):
            raise ValueError("営業時間を読み取れません。例: Tu-Su 09:00-17:00")
        return value


class EventEdit(_Edit):
    _required = ("name", "status")

    name: Name | None = None
    status: Status | None = None
    description: Long | None = None
    subcategory: Short | None = None
    start_at: date | None = None
    end_at: date | None = None
    venue: Short | None = None
    time_text: Short | None = None
    price_text: Short | None = None
    official_url: Url | None = None


def _audit(db: Session, action: str, entity: str, entity_id: uuid.UUID, fields: list[str]) -> None:
    db.execute(text("""
        INSERT INTO audit_log (action, entity, entity_id, detail, actor)
        VALUES (:action, :entity, :id, CAST(:detail AS JSONB), 'admin')
    """), {"action": action, "entity": entity, "id": str(entity_id),
           "detail": json.dumps({"fields": sorted(fields)})})


def _list(db: Session, columns: str, tables: str, order: str, where: list[str], params: dict,
          limit: int, offset: int) -> dict:
    condition = " AND ".join(where) or "true"
    total = db.execute(text(f"SELECT count(*) FROM {tables} WHERE {condition}"), params).scalar_one()
    rows = db.execute(
        text(f"SELECT {columns} FROM {tables} WHERE {condition} ORDER BY {order} LIMIT :limit OFFSET :offset"),
        {**params, "limit": limit, "offset": offset},
    ).mappings().all()
    return {"total": total, "items": [dict(r) for r in rows]}


def _filters(alias: str, q: str | None, status: str | None, locked: bool | None) -> tuple[list[str], dict]:
    where, params = [], {}
    if q and q.strip():
        # position() rather than LIKE: % and _ are ordinary characters here.
        where.append(f"position(lower(:q) in lower({alias}.name)) > 0")
        params["q"] = q.strip()
    if status:
        where.append(f"{alias}.status = :status")
        params["status"] = status
    if locked is not None:
        where.append(f"{alias}.locked = :locked")
        params["locked"] = locked
    return where, params


# What the collector fills in (collector/facts.py) -> the columns it consists of.
_FACT_COLUMNS = {
    "about": {"description"},
    "price": {"estimated_budget_min", "estimated_budget_max", "price_text"},
    "hours": {"opening_hours", "hours_note"},
    "access": {"access_text"},
    "website": {"official_url"},
}


def _update(db: Session, table: str, row_id: uuid.UUID, values: dict) -> None:
    # Column names come from the edit models above, never from the request.
    assignments = "".join(f"{column} = :{column}, " for column in values)
    db.execute(text(f"UPDATE {table} SET {assignments}locked = true, updated_at = now() WHERE id = :id"),
               {**values, "id": row_id})


# ---- spots ----

@router.get("/spots")
def list_spots(
    q: str | None = Query(default=None, max_length=100),
    status: Status | None = None,
    locked: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    where, params = _filters("s", q, status, locked)
    return _list(
        db, "s.id, s.name, s.status, s.category, p.name AS prefecture, s.source_key, s.locked, s.updated_at",
        "spots s LEFT JOIN prefectures p ON p.id = s.prefecture_id",
        "s.updated_at DESC, s.id", where, params, limit, offset,
    )


@router.get("/spots/{spot_id}")
def get_spot(spot_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    row = db.execute(text("""
        SELECT s.id, s.name, s.status, s.description, s.category, s.subcategory, s.best_season,
               s.recommended_stay_minutes, s.estimated_budget_min, s.estimated_budget_max,
               s.access_text, s.official_url, s.opening_hours, s.hours_note, s.price_text, s.source_url, s.source_key, s.locked, s.updated_at,
               p.name AS prefecture
        FROM spots s LEFT JOIN prefectures p ON p.id = s.prefecture_id WHERE s.id = :id
    """), {"id": spot_id}).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="spot not found")
    analysis = db.execute(text("""
        SELECT summary, categories, tags, best_season, travel_types, food_tags,
               confidence::float AS confidence, model, reviewed
        FROM spot_analyses WHERE spot_id = :id
    """), {"id": spot_id}).mappings().first()
    return {**row, "analysis": dict(analysis) if analysis else None}


@router.patch("/spots/{spot_id}")
def edit_spot(spot_id: uuid.UUID, edit: SpotEdit, db: Session = Depends(get_db)) -> dict:
    current = db.execute(text(
        "SELECT estimated_budget_min AS low, estimated_budget_max AS high FROM spots WHERE id = :id FOR UPDATE"
    ), {"id": spot_id}).mappings().first()
    if current is None:
        raise HTTPException(status_code=404, detail="spot not found")
    values = edit.model_dump(exclude_unset=True, exclude={"analysis"})
    low = values.get("estimated_budget_min", current["low"])
    high = values.get("estimated_budget_max", current["high"])
    if low is not None and high is not None and low > high:
        raise HTTPException(status_code=422, detail="予算の下限が上限より大きくなっています")
    fields = list(values)
    if values:
        _update(db, "spots", spot_id, values)
        # These no longer come from where they were collected. Being listed still
        # lets the collector fill them in again once the spot is unlocked.
        by_hand = {group: {"source": "手入力"} for group, columns in _FACT_COLUMNS.items() if columns & values.keys()}
        db.execute(text("UPDATE spots SET facts = facts || CAST(:facts AS JSONB) WHERE id = :id"),
                   {"facts": json.dumps(by_hand, ensure_ascii=False), "id": spot_id})
    if edit.analysis:
        changes = edit.analysis.model_dump(exclude_unset=True)
        _edit_analysis(db, spot_id, changes)
        fields += [f"analysis.{f}" for f in changes]
    _audit(db, "spot.edit", "spots", spot_id, fields)
    db.commit()
    return {"updated": sorted(fields), "spot_id": str(spot_id)}


def _edit_analysis(db: Session, spot_id: uuid.UUID, changes: dict) -> None:
    """Apply corrections and mark as reviewed, which the worker never overwrites.

    `override` keeps a record of what a human changed.
    """
    db.execute(text("""
        INSERT INTO spot_analyses (spot_id, model) VALUES (:id, 'human') ON CONFLICT (spot_id) DO NOTHING
    """), {"id": spot_id})
    columns = "".join(
        f"{c} = :{c}, " if c == "summary" else f"{c} = CAST(:{c} AS JSONB), " for c in changes
    )
    params = {c: v if c == "summary" else json.dumps(v, ensure_ascii=False) for c, v in changes.items()}
    db.execute(text(f"""
        UPDATE spot_analyses
           SET {columns}reviewed = true,
               override = COALESCE(override, '{{}}'::jsonb) || CAST(:changes AS JSONB)
         WHERE spot_id = :id
    """), {**params, "id": spot_id, "changes": json.dumps(changes, ensure_ascii=False)})


@router.post("/spots/{spot_id}/review")
def review_analysis(spot_id: uuid.UUID, override: AnalysisEdit | None = None,
                    db: Session = Depends(get_db)) -> dict:
    """Mark the analysis as checked by a human, with corrections if any."""
    exists = db.execute(text("SELECT 1 FROM spot_analyses WHERE spot_id = :id"), {"id": spot_id}).first()
    if exists is None:
        raise HTTPException(status_code=404, detail="analysis not found")
    changes = override.model_dump(exclude_unset=True) if override else {}
    _edit_analysis(db, spot_id, changes)
    _audit(db, "analysis.review", "spot_analyses", spot_id, list(changes))
    db.commit()
    return {"reviewed": True, "spot_id": str(spot_id), "updated": sorted(changes)}


@router.post("/spots/{spot_id}/unlock")
def unlock_spot(spot_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    """Hand the spot back to the collector and the AI. Its status stays as it is."""
    row = db.execute(text("""
        UPDATE spots SET locked = false, content_hash = NULL, updated_at = now()
        WHERE id = :id RETURNING source_key, external_id
    """), {"id": spot_id}).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="spot not found")
    # The collector skips an item whose content it has seen before. Forget it, or
    # the edits would stay until the source itself changes.
    db.execute(text("DELETE FROM raw_items WHERE source_key = :source_key AND external_id = :external_id"), dict(row))
    # updated_at is now newer than the analysis, so the worker analyses it again.
    db.execute(text("UPDATE spot_analyses SET reviewed = false, override = NULL WHERE spot_id = :id"), {"id": spot_id})
    _audit(db, "spot.unlock", "spots", spot_id, [])
    db.commit()
    return {"unlocked": True, "spot_id": str(spot_id)}


# ---- events ----

@router.get("/events")
def list_events(
    q: str | None = Query(default=None, max_length=100),
    status: Status | Literal["removed"] | None = None,
    locked: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    where, params = _filters("e", q, status, locked)
    return _list(
        db, "e.id, e.name, e.status, e.subcategory, p.name AS prefecture, e.source_key, e.locked, "
            "to_char(e.start_at, 'YYYY-MM-DD') AS start_at, to_char(e.end_at, 'YYYY-MM-DD') AS end_at",
        "events e LEFT JOIN prefectures p ON p.id = e.prefecture_id",
        "e.start_at DESC NULLS LAST, e.id", where, params, limit, offset,
    )


@router.get("/events/{event_id}")
def get_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    row = db.execute(text("""
        SELECT e.id, e.name, e.status, e.description, e.subcategory, e.venue, e.time_text, e.price_text,
               to_char(e.start_at, 'YYYY-MM-DD') AS start_at, to_char(e.end_at, 'YYYY-MM-DD') AS end_at,
               e.official_url, e.source_url, e.source_key, e.license_note, e.locked, e.updated_at,
               p.name AS prefecture
        FROM events e LEFT JOIN prefectures p ON p.id = e.prefecture_id WHERE e.id = :id
    """), {"id": event_id}).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="event not found")
    return dict(row)


@router.patch("/events/{event_id}")
def edit_event(event_id: uuid.UUID, edit: EventEdit, db: Session = Depends(get_db)) -> dict:
    current = db.execute(text(
        "SELECT start_at::date AS first, end_at::date AS last FROM events WHERE id = :id FOR UPDATE"
    ), {"id": event_id}).mappings().first()
    if current is None:
        raise HTTPException(status_code=404, detail="event not found")
    values = edit.model_dump(exclude_unset=True)
    first, last = values.get("start_at", current["first"]), values.get("end_at", current["last"])
    if first and last and first > last:
        raise HTTPException(status_code=422, detail="開始日が終了日より後になっています")
    _update(db, "events", event_id, values)
    _audit(db, "event.edit", "events", event_id, list(values))
    db.commit()
    return {"updated": sorted(values), "event_id": str(event_id)}


@router.post("/events/{event_id}/unlock")
def unlock_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    """Hand the event back to the collector, which refreshes it on its next run."""
    if db.execute(text("UPDATE events SET locked = false WHERE id = :id RETURNING id"), {"id": event_id}).first() is None:
        raise HTTPException(status_code=404, detail="event not found")
    _audit(db, "event.unlock", "events", event_id, [])
    db.commit()
    return {"unlocked": True, "event_id": str(event_id)}


# ---- content drafts (approve / reject: POST /content/drafts/{spot}/{platform}/review) ----

@router.get("/drafts")
def list_drafts(
    status: Literal["draft", "approved", "rejected"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    where = ["d.status = :status"] if status else []
    return _list(
        db, "d.spot_id, s.name AS spot_name, d.platform, d.title, d.body, d.status, d.generated_at",
        "content_drafts d JOIN spots s ON s.id = d.spot_id",
        "d.generated_at DESC, d.id", where, {"status": status} if status else {}, limit, offset,
    )
