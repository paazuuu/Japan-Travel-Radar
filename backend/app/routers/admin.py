"""Admin monitoring (13, 12): sources, collector runs, errors, backups, scores.

Read-only; editing is in admin_edit.py. Every route needs the X-Admin-Key header.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import checkup
from app.auth import require_admin
from app.db import get_db

# Every /admin route requires a valid X-Admin-Key header.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _rows(db: Session, sql: str, params: dict | None = None) -> list[dict]:
    result = db.execute(text(sql), params or {})
    return [dict(r) for r in result.mappings().all()]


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


@router.get("/checkup")
def check(db: Session = Depends(get_db)) -> dict:
    """Whether the site can do what it is for, with what to do about the rest."""
    checks = checkup.run(db)
    return {"checks": checks, "report": checkup.report(checks)}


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
