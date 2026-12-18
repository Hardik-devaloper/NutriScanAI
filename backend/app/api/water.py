"""Cloud water tracking endpoints with daily summaries, history, and offline batch sync."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.planning import UserProgressRecord
from app.models.user import User
from app.models.water import WaterLog
from app.schemas.sync import SyncBatchResponse, SyncPullResponse
from app.schemas.water import (
    WaterDailySummary,
    WaterHistoryDay,
    WaterLogCreate,
    WaterLogResponse,
    WaterLogSyncItem,
    WaterLogSyncRequest,
    WaterLogUpdate,
)
from app.services.sync_engine import (
    normalize_iso_date,
    run_batch_sync,
    run_incremental_pull,
    to_aware_utc,
    to_naive_utc,
    utc_now_naive,
)

DEFAULT_WATER_GOAL_ML = 2500

router = APIRouter(
    prefix="/api/v1/water",
    tags=["water"],
)


def serialize_water_log(row: WaterLog) -> WaterLogResponse:
    return WaterLogResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        logged_at=to_aware_utc(row.logged_at) or datetime.now(timezone.utc),
        date=row.date,
        amount_ml=row.amount_ml,
        note=row.note,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def _get_user_water_goal_ml(db: Session, user_id: int) -> int:
    import json

    rec = db.scalar(
        select(UserProgressRecord)
        .where(
            UserProgressRecord.user_id == user_id,
            UserProgressRecord.record_type == "nutrition_goals",
            UserProgressRecord.deleted_at.is_(None),
        )
        .order_by(UserProgressRecord.updated_at.desc())
        .limit(1)
    )
    if rec and rec.payload_json:
        try:
            payload = json.loads(rec.payload_json)
            val = payload.get("waterMl") or payload.get("water_ml")
            if isinstance(val, (int, float)) and val > 0:
                return int(val)
        except Exception:
            pass
    return DEFAULT_WATER_GOAL_ML


@router.post("", response_model=WaterLogResponse, status_code=status.HTTP_201_CREATED)
def log_water(
    payload: WaterLogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a water intake log idempotently by optional client_id."""
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(WaterLog).where(
            WaterLog.user_id == current_user.id,
            WaterLog.client_id == cid,
        )
    )
    logged_naive = to_naive_utc(payload.logged_at) or utc_now_naive()
    date_str = normalize_iso_date(payload.logged_at, payload.date)
    now_naive = utc_now_naive()

    if existing is not None:
        return serialize_water_log(existing)

    row = WaterLog(
        user_id=current_user.id,
        client_id=cid,
        logged_at=logged_naive,
        date=date_str,
        amount_ml=payload.amount_ml,
        note=payload.note,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_water_log(row)


@router.get("", response_model=list[WaterLogResponse])
def list_water_logs(
    date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    include_deleted: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List water logs for the authenticated user with optional date filters."""
    stmt = select(WaterLog).where(WaterLog.user_id == current_user.id)
    if not include_deleted:
        stmt = stmt.where(WaterLog.deleted_at.is_(None))
    if date:
        stmt = stmt.where(WaterLog.date == date)
    if start_date:
        stmt = stmt.where(WaterLog.date >= start_date)
    if end_date:
        stmt = stmt.where(WaterLog.date <= end_date)
    stmt = stmt.order_by(WaterLog.logged_at.desc(), WaterLog.id.desc()).offset(offset).limit(limit)
    return [serialize_water_log(r) for r in db.scalars(stmt).all()]


@router.get("/daily", response_model=WaterDailySummary)
def get_water_daily_summary(
    date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return total water intake and logs for a specific YYYY-MM-DD date."""
    target_date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = db.scalars(
        select(WaterLog)
        .where(
            WaterLog.user_id == current_user.id,
            WaterLog.date == target_date,
            WaterLog.deleted_at.is_(None),
        )
        .order_by(WaterLog.logged_at.asc(), WaterLog.id.asc())
    ).all()
    total_ml = sum(r.amount_ml for r in rows)
    goal_ml = _get_user_water_goal_ml(db, current_user.id)
    pct = round(min(999.0, (total_ml / goal_ml) * 100.0), 1) if goal_ml > 0 else 0.0
    return WaterDailySummary(
        date=target_date,
        total_ml=total_ml,
        entry_count=len(rows),
        goal_ml=goal_ml,
        progress_percent=pct,
        logs=[serialize_water_log(r) for r in rows],
    )


@router.get("/history", response_model=list[WaterHistoryDay])
def get_water_history(
    start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return per-day aggregated water intake history for the authenticated user."""
    effective_end = end_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    effective_start = start_date or (
        datetime.now(timezone.utc) - timedelta(days=days - 1)
    ).strftime("%Y-%m-%d")

    stmt = (
        select(
            WaterLog.date,
            func.coalesce(func.sum(WaterLog.amount_ml), 0).label("total_ml"),
            func.count(WaterLog.id).label("entry_count"),
        )
        .where(
            WaterLog.user_id == current_user.id,
            WaterLog.deleted_at.is_(None),
            WaterLog.date >= effective_start,
            WaterLog.date <= effective_end,
        )
        .group_by(WaterLog.date)
        .order_by(WaterLog.date.desc())
    )
    rows = db.execute(stmt).all()
    return [
        WaterHistoryDay(
            date=row.date,
            total_ml=int(row.total_ml),
            entry_count=int(row.entry_count),
        )
        for row in rows
    ]


@router.patch("/{log_id}", response_model=WaterLogResponse)
def update_water_log(
    log_id: int,
    payload: WaterLogUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a user-owned water log."""
    row = db.scalar(
        select(WaterLog).where(
            WaterLog.id == log_id,
            WaterLog.user_id == current_user.id,
            WaterLog.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Water log not found.")

    if payload.logged_at is not None:
        row.logged_at = to_naive_utc(payload.logged_at) or row.logged_at
        if payload.date is None:
            row.date = normalize_iso_date(payload.logged_at)
    if payload.date is not None:
        row.date = payload.date
    if payload.amount_ml is not None:
        row.amount_ml = payload.amount_ml
    if payload.note is not None:
        row.note = payload.note
    row.updated_at = utc_now_naive()
    db.commit()
    db.refresh(row)
    return serialize_water_log(row)


@router.delete("/{log_id}")
def delete_water_log(
    log_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Soft-delete a user-owned water log with a sync tombstone."""
    row = db.scalar(
        select(WaterLog).where(
            WaterLog.id == log_id,
            WaterLog.user_id == current_user.id,
            WaterLog.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Water log not found.")

    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Water log deleted.", "deleted_id": log_id, "client_id": row.client_id}


@router.post("/sync", response_model=SyncBatchResponse[WaterLogResponse])
def sync_water_logs(
    payload: WaterLogSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Idempotently push a batch of water log creations, updates, and tombstones."""

    def _create(item: WaterLogSyncItem, upd: datetime, del_at: Optional[datetime]) -> WaterLog:
        logged_naive = to_naive_utc(item.logged_at) or upd
        return WaterLog(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            logged_at=logged_naive,
            date=normalize_iso_date(item.logged_at or upd, item.date),
            amount_ml=item.amount_ml,
            note=item.note,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(row: WaterLog, item: WaterLogSyncItem, upd: datetime, del_at: Optional[datetime]) -> None:
        if item.logged_at is not None:
            row.logged_at = to_naive_utc(item.logged_at) or row.logged_at
        row.date = normalize_iso_date(item.logged_at or row.logged_at, item.date)
        row.amount_ml = item.amount_ml
        row.note = item.note
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=WaterLog,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_water_log,
    )


@router.get("/changes", response_model=SyncPullResponse[WaterLogResponse])
def pull_water_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Pull paginated incremental water log changes since timestamp."""
    return run_incremental_pull(
        db=db,
        model=WaterLog,
        user_id=current_user.id,
        serialize_fn=serialize_water_log,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )
