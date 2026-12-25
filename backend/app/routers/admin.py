"""Admin endpoints (13, 12): sources, collector runs, errors, human override.

Read-only monitoring plus the human-override path required by MVP3 (05: 人間に
よる修正が可能). No auth yet — MVP; auth arrives with public launch (Stage 9).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.db import get_db
from app.models import SpotAnalysis

# Every /admin route requires a valid X-Admin-Key header.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _rows(db: Session, sql: str, params: dict | None = None) -> list[dict]:
    result = db.execute(text(sql), params or {})
    return [dict(r) for r in result.mappings().all()]


def _audit(db: Session, action: str, entity: str, entity_id: str, detail: dict) -> None:
    import json
    db.execute(
        text("""
            INSERT INTO audit_log (action, entity, entity_id, detail, actor)
            VALUES (:action, :entity, :eid, CAST(:detail AS JSONB), 'admin')
        """),
        {"action": action, "entity": entity, "eid": entity_id,
         "detail": json.dumps(detail, ensure_ascii=False)},
    )


@router.get("/audit-log")
def audit_log(limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    return _rows(db, """
        SELECT action, entity, entity_id, detail, actor, created_at
        FROM audit_log ORDER BY created_at DESC LIMIT :limit
    """, {"limit": limit})


@router.get("/sources")
def list_sources(db: Session = Depends(get_db)) -> list[dict]:
    return _rows(db, """
        SELECT id, source_type, source_name, source_url, last_collected_at
        FROM sources ORDER BY source_name
    """)


@router.get("/collector-runs")
def list_collector_runs(limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    return _rows(db, """
        SELECT id, source_key, status, fetched, inserted, updated, skipped, pruned,
               error_count, started_at, finished_at
        FROM collector_runs ORDER BY started_at DESC LIMIT :limit
    """, {"limit": limit})


@router.get("/errors")
def list_errors(limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    return _rows(db, """
        SELECT id, run_id, source_key, error_type, message, created_at
        FROM collection_errors ORDER BY created_at DESC LIMIT :limit
    """, {"limit": limit})


@router.get("/backups")
def backups(limit: int = Query(default=7, ge=1, le=100), db: Session = Depends(get_db)) -> dict:
    """Recent automatic backups. `overdue` means none has succeeded for two days."""
    runs = _rows(db, """
        SELECT finished_at, status, file, size_bytes, message
        FROM backup_runs ORDER BY finished_at DESC LIMIT :limit
    """, {"limit": limit})
    last_ok = db.execute(text("SELECT max(finished_at) FROM backup_runs WHERE status = 'ok'")).scalar()
    overdue = last_ok is None or datetime.now(timezone.utc) - last_ok > timedelta(days=2)
    return {"last_success": last_ok, "overdue": overdue, "runs": runs}


@router.get("/stats")
def stats(db: Session = Depends(get_db)) -> dict:
    counts = _rows(db, """
        SELECT
          (SELECT count(*) FROM spots) AS spots,
          (SELECT count(*) FROM spots WHERE status = 'published') AS published_spots,
          (SELECT count(*) FROM restaurants) AS restaurants,
          (SELECT count(*) FROM sources) AS sources,
          (SELECT count(*) FROM spot_analyses) AS analyses,
          (SELECT count(*) FROM trend_scores) AS trend_scores
    """)
    return counts[0] if counts else {}


@router.get("/spots/{spot_id}/score")
def score_breakdown(spot_id: uuid.UUID, db: Session = Depends(get_db)) -> list[dict]:
    """Trend Score component breakdown for a spot (06: 内訳を管理画面で確認)."""
    return _rows(db, """
        SELECT score_date, trend_score, growth_score, engagement_score, recency_score,
               seasonality_score, source_diversity_score, novelty_score,
               data_confidence_score, sample_size, is_reference
        FROM trend_scores WHERE spot_id = :id ORDER BY score_date DESC LIMIT 30
    """, {"id": str(spot_id)})


@router.patch("/spots/{spot_id}")
def override_spot(spot_id: uuid.UUID, payload: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    """Human override of source/AI fields (12: 管理者が公開状態等を修正)."""
    allowed = {"category", "subcategory", "status", "best_season",
               "description", "name", "official_url"}
    fields = {k: v for k, v in payload.items() if k in allowed}
    if not fields:
        raise HTTPException(status_code=400, detail=f"no updatable fields; allowed={sorted(allowed)}")
    set_clause = ", ".join(f"{k} = :{k}" for k in fields)
    params = {**fields, "id": str(spot_id)}
    # locked = true so the collector's update job won't overwrite the human edit.
    res = db.execute(text(
        f"UPDATE spots SET {set_clause}, locked = true, updated_at = now() WHERE id = :id RETURNING id"
    ), params)
    if res.first() is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="spot not found")
    _audit(db, "spot.override", "spots", str(spot_id), {"fields": sorted(fields)})
    db.commit()
    return {"updated": sorted(fields), "spot_id": str(spot_id)}


class AnalysisOverride(BaseModel):
    """Corrections to an AI analysis; only the fields sent are changed."""

    model_config = ConfigDict(extra="forbid")

    summary: str | None = None
    categories: list[str] | None = None
    tags: list[str] | None = None
    best_season: list[str] | None = None
    travel_types: list[str] | None = None
    food_tags: list[str] | None = None


@router.post("/spots/{spot_id}/review")
def review_analysis(spot_id: uuid.UUID, override: AnalysisOverride | None = Body(default=None),
                    db: Session = Depends(get_db)) -> dict:
    """Mark a spot's analysis as human-reviewed, applying any corrections.

    The worker skips reviewed rows, so corrected values stay. `override` keeps a
    record of what a human changed.
    """
    analysis = db.execute(
        select(SpotAnalysis).where(SpotAnalysis.spot_id == spot_id)
    ).scalar_one_or_none()
    if analysis is None:
        raise HTTPException(status_code=404, detail="analysis not found")
    changes = override.model_dump(exclude_none=True) if override else {}
    for field, value in changes.items():
        setattr(analysis, field, value)
    if changes:
        analysis.override = {**(analysis.override or {}), **changes}
    analysis.reviewed = True
    _audit(db, "analysis.review", "spot_analyses", str(spot_id), {"fields": sorted(changes)})
    db.commit()
    return {"reviewed": True, "spot_id": str(spot_id), "updated": sorted(changes)}
