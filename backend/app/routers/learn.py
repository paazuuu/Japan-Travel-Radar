"""Places to learn from: history, school subjects, world heritage."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Lesson, Prefecture, Spot
from app.schemas import LessonListItem

router = APIRouter(prefix="/learn", tags=["learn"])


@router.get("", response_model=list[LessonListItem])
def list_lessons(db: Session = Depends(get_db)) -> list[LessonListItem]:
    """All of them (about a hundred): the page filters, so that it knows which choices lead somewhere."""
    rows = db.execute(
        select(Lesson.data, Spot.id, Spot.name, Prefecture.code, Prefecture.name)
        .join(Spot, Spot.id == Lesson.spot_id).outerjoin(Prefecture, Prefecture.id == Spot.prefecture_id)
        .where(Spot.status == "published").order_by(Prefecture.code, Spot.name)
    ).all()
    return [LessonListItem(id=id_, name=name, prefecture_code=code, prefecture=prefecture,
                           **{k: data[k] for k in ("heritage", "charm", "units", "who")}) for data, id_, name, code, prefecture in rows]
