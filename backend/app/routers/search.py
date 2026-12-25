"""Typo-tolerant, relevance-ranked search over spots.

Three steps, so work shrinks at each one:
  1. candidates: a UNION of lookups that can each use their own index
     (0014_performance.sql); one big OR across two tables cannot.
  2. rank: score only the candidates and keep the top `limit` ids.
  3. enrich: join coordinates and AI analysis for those ids only.

pg_trgm needs 3+ characters to use its index for a substring match, so
two-character queries (京都, 温泉) still scan the text columns once.
"""

from __future__ import annotations

import unicodedata

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, or_, select, union
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Spot
from app.models import SpotAnalysis as _A
from app.routers.spots import _base_select, _row_to_out
from app.schemas import SpotOut

router = APIRouter(tags=["search"])

# trigram similarity floor for a fuzzy name hit (lower = more tolerant recall)
_SIM_THRESHOLD = 0.2


@router.get("/search", response_model=list[SpotOut])
def search(
    q: str = Query(..., min_length=1, max_length=100),
    category: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[SpotOut]:
    # Full-width letters/digits and half-width kana match their usual forms.
    q = unicodedata.normalize("NFKC", q).strip()
    if not q:
        return []

    # The `%` operator (unlike similarity() > x) can use the GIN index; its
    # threshold is a setting, applied to this transaction only.
    db.execute(select(func.set_config("pg_trgm.similarity_threshold", str(_SIM_THRESHOLD), True)))

    # ILIKE costs about 4x LIKE, and only matters when q has upper/lower case.
    cased = q.lower() != q.upper()

    def contains(col):
        match = col.icontains if cased else col.contains
        return match(q, autoescape=True)  # a literal % or _ is not a wildcard

    candidates = union(
        select(Spot.id).where(Spot.name.bool_op("%")(q)),
        select(Spot.id).where(Spot.name_en.bool_op("%")(q)),
        select(Spot.id).where(
            or_(contains(Spot.name), contains(Spot.name_en), contains(Spot.description))
        ),
        select(_A.spot_id).where(_A.tags.has_key(q)),
    ).subquery()

    relevance = (
        func.greatest(
            func.similarity(Spot.name, q),
            func.similarity(func.coalesce(Spot.name_en, ""), q),
        )
        + case((contains(Spot.name), 0.3), else_=0.0)
        + case((_A.tags.has_key(q), 0.4), else_=0.0)
    ).label("relevance")
    # id is the final tie-break so equal scores keep a stable order.
    order = (relevance.desc(), Spot.updated_at.desc(), Spot.id)

    ranked = (
        select(Spot.id, func.row_number().over(order_by=order).label("pos"))
        .outerjoin(_A, _A.spot_id == Spot.id)
        .where(Spot.id.in_(select(candidates.c[0])))
        .where(Spot.status == "published")
    )
    if category:
        ranked = ranked.where(Spot.category == category)
    top = ranked.order_by("pos").limit(limit).subquery()

    stmt = _base_select().join(top, top.c.id == Spot.id).order_by(top.c.pos)
    return [_row_to_out(r) for r in db.execute(stmt).all()]
