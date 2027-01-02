"""Places by what there is to see and do: foreign cultures, history, experiences, outdoors, sports."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Guide, Prefecture, Spot
from app.schemas import Facet, GuideListItem

router = APIRouter(prefix="/guides", tags=["guides"])


@router.get("", response_model=list[GuideListItem])
def list_guides(
    theme: str = Query(pattern=r"^[a-z]{1,20}$", description="the part of a topic before the colon"),
    db: Session = Depends(get_db),
) -> list[GuideListItem]:
    rows = db.execute(
        select(Guide, Spot, Prefecture.code, Prefecture.name)
        .join(Spot, Spot.id == Guide.spot_id).outerjoin(Prefecture, Prefecture.id == Spot.prefecture_id)
        .where(Spot.status == "published", func.array_to_string(Guide.topics, " ").op("~")(rf"\m{theme}(:| |$)"))
        .order_by(Prefecture.code, Spot.name)
    ).all()
    return [
        GuideListItem(
            id=s.id, name=s.name, prefecture_code=code, prefecture=name, category=s.category, subcategory=s.subcategory,
            estimated_budget_min=s.estimated_budget_min, estimated_budget_max=s.estimated_budget_max,
            topics=[t for t in g.topics if t.split(":")[0] == theme], lead=g.lead,
            activities=[a["name"] for a in g.activities],
        ) for g, s, code, name in rows
    ]


@router.get("/themes", response_model=list[Facet])
def themes(db: Session = Depends(get_db)) -> list[Facet]:
    """How many places each theme has."""
    each = (
        select(Guide.spot_id, func.split_part(func.unnest(Guide.topics), ":", 1).label("theme"))
        .join(Spot, Spot.id == Guide.spot_id).where(Spot.status == "published").distinct().subquery()
    )
    rows = db.execute(select(each.c.theme, func.count()).group_by(each.c.theme).order_by(each.c.theme)).all()
    return [Facet(value=t, label=t, count=n) for t, n in rows]
