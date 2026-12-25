"""Authenticated user data: favorites and saved plans (server-side)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.routers.auth import current_user
from app.schemas import SpotOut

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/favorites", response_model=list[SpotOut])
def list_favorites(user: dict = Depends(current_user), db: Session = Depends(get_db)) -> list[SpotOut]:
    rows = db.execute(text("""
        SELECT s.*, ST_Y(s.location::geometry) AS lat, ST_X(s.location::geometry) AS lng
        FROM user_favorites f JOIN spots s ON s.id = f.spot_id
        WHERE f.user_id = :uid ORDER BY f.created_at DESC
    """), {"uid": user["id"]}).mappings().all()
    return [SpotOut(**{k: r[k] for k in r.keys() if k in SpotOut.model_fields}) for r in rows]


@router.put("/favorites/{spot_id}")
def add_favorite(spot_id: uuid.UUID, user: dict = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    exists = db.execute(text("SELECT 1 FROM spots WHERE id = :id"), {"id": str(spot_id)}).first()
    if not exists:
        raise HTTPException(status_code=404, detail="spot not found")
    db.execute(text("""
        INSERT INTO user_favorites (user_id, spot_id) VALUES (:uid, :sid)
        ON CONFLICT (user_id, spot_id) DO NOTHING
    """), {"uid": user["id"], "sid": str(spot_id)})
    db.commit()
    return {"favorited": True, "spot_id": str(spot_id)}


@router.delete("/favorites/{spot_id}")
def remove_favorite(spot_id: uuid.UUID, user: dict = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    db.execute(text("DELETE FROM user_favorites WHERE user_id = :uid AND spot_id = :sid"),
               {"uid": user["id"], "sid": str(spot_id)})
    db.commit()
    return {"favorited": False, "spot_id": str(spot_id)}


@router.get("/plans")
def list_plans(user: dict = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(text("""
        SELECT p.id, p.origin, p.summary, p.total_cost, p.within_budget, p.generated_at,
               s.created_at AS saved_at
        FROM user_saved_plans s JOIN travel_plans p ON p.id = s.plan_id
        WHERE s.user_id = :uid ORDER BY s.created_at DESC LIMIT 100
    """), {"uid": user["id"]}).mappings().all()
    return [dict(r) for r in rows]


@router.put("/plans/{plan_id}")
def save_plan(plan_id: uuid.UUID, user: dict = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not db.execute(text("SELECT 1 FROM travel_plans WHERE id = :id"), {"id": str(plan_id)}).first():
        raise HTTPException(status_code=404, detail="plan not found")
    db.execute(text("""
        INSERT INTO user_saved_plans (user_id, plan_id) VALUES (:uid, :pid)
        ON CONFLICT (user_id, plan_id) DO NOTHING
    """), {"uid": user["id"], "pid": str(plan_id)})
    db.commit()
    return {"saved": True, "plan_id": str(plan_id)}


@router.delete("/plans/{plan_id}")
def unsave_plan(plan_id: uuid.UUID, user: dict = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    db.execute(text("DELETE FROM user_saved_plans WHERE user_id = :uid AND plan_id = :pid"),
               {"uid": user["id"], "pid": str(plan_id)})
    db.commit()
    return {"saved": False, "plan_id": str(plan_id)}
