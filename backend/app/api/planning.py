"""Cloud meal plans and fitness/nutrition progress record endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.planning import MealPlan, UserProgressRecord
from app.models.user import User
from app.schemas.planning import (
    MealPlanCreate,
    MealPlanResponse,
    MealPlanSyncItem,
    MealPlanSyncRequest,
    MealPlanUpdate,
    ProgressRecordCreate,
    ProgressRecordResponse,
    ProgressRecordSyncItem,
    ProgressRecordSyncRequest,
)
from app.schemas.sync import SyncBatchResponse, SyncPullResponse
from app.services.sync_engine import (
    run_batch_sync,
    run_incremental_pull,
    to_aware_utc,
    utc_now_naive,
)

router = APIRouter(
    prefix="/api/v1/plans",
    tags=["plans-and-progress"],
)


def _load_json_list(raw: Optional[str]) -> list[dict[str, Any]]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _load_json_dict(raw: Optional[str]) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def serialize_meal_plan(row: MealPlan) -> MealPlanResponse:
    return MealPlanResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        name=row.name,
        plan_type=row.plan_type,
        color_hex=row.color_hex,
        items=_load_json_list(row.items_json),
        notes=row.notes,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def serialize_progress_record(row: UserProgressRecord) -> ProgressRecordResponse:
    return ProgressRecordResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        record_type=row.record_type,
        date=row.date,
        payload=_load_json_dict(row.payload_json),
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


@router.post("/meals", response_model=MealPlanResponse, status_code=status.HTTP_201_CREATED)
def create_meal_plan(
    payload: MealPlanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(MealPlan).where(
            MealPlan.user_id == current_user.id,
            MealPlan.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_meal_plan(existing)

    now_naive = utc_now_naive()
    row = MealPlan(
        user_id=current_user.id,
        client_id=cid,
        name=payload.name.strip(),
        plan_type=payload.plan_type.strip(),
        color_hex=payload.color_hex,
        items_json=json.dumps(payload.items),
        notes=payload.notes,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_meal_plan(row)


@router.get("/meals", response_model=list[MealPlanResponse])
def list_meal_plans(
    plan_type: Optional[str] = Query(None, min_length=1, max_length=40),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(MealPlan).where(
        MealPlan.user_id == current_user.id,
        MealPlan.deleted_at.is_(None),
    )
    if plan_type:
        stmt = stmt.where(MealPlan.plan_type == plan_type.strip())
    stmt = stmt.order_by(MealPlan.updated_at.desc(), MealPlan.id.desc()).offset(offset).limit(limit)
    return [serialize_meal_plan(r) for r in db.scalars(stmt).all()]


@router.put("/meals/{plan_id}", response_model=MealPlanResponse)
def update_meal_plan(
    plan_id: int,
    payload: MealPlanUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(MealPlan).where(
            MealPlan.id == plan_id,
            MealPlan.user_id == current_user.id,
            MealPlan.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meal plan not found.")
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.plan_type is not None:
        row.plan_type = payload.plan_type.strip()
    if payload.color_hex is not None:
        row.color_hex = payload.color_hex
    if payload.items is not None:
        row.items_json = json.dumps(payload.items)
    if payload.notes is not None:
        row.notes = payload.notes
    row.updated_at = utc_now_naive()
    db.commit()
    db.refresh(row)
    return serialize_meal_plan(row)


@router.delete("/meals/{plan_id}")
def delete_meal_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(MealPlan).where(
            MealPlan.id == plan_id,
            MealPlan.user_id == current_user.id,
            MealPlan.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meal plan not found.")
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Meal plan deleted.", "deleted_id": plan_id, "client_id": row.client_id}


@router.post("/meals/sync", response_model=SyncBatchResponse[MealPlanResponse])
def sync_meal_plans(
    payload: MealPlanSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(item: MealPlanSyncItem, upd: datetime, del_at: Optional[datetime]) -> MealPlan:
        return MealPlan(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            name=item.name.strip(),
            plan_type=item.plan_type.strip(),
            color_hex=item.color_hex,
            items_json=json.dumps(item.items),
            notes=item.notes,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: MealPlan,
        item: MealPlanSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.name = item.name.strip()
        row.plan_type = item.plan_type.strip()
        row.color_hex = item.color_hex
        row.items_json = json.dumps(item.items)
        row.notes = item.notes
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=MealPlan,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_meal_plan,
    )


@router.get("/meals/changes", response_model=SyncPullResponse[MealPlanResponse])
def pull_meal_plan_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=MealPlan,
        user_id=current_user.id,
        serialize_fn=serialize_meal_plan,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.post("/progress", response_model=ProgressRecordResponse, status_code=status.HTTP_201_CREATED)
def upsert_progress_record(
    payload: ProgressRecordCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(UserProgressRecord).where(
            UserProgressRecord.user_id == current_user.id,
            UserProgressRecord.client_id == cid,
        )
    )
    now_naive = utc_now_naive()
    if existing is not None:
        existing.record_type = payload.record_type.strip()
        existing.date = payload.date
        existing.payload_json = json.dumps(payload.payload)
        existing.deleted_at = None
        existing.updated_at = now_naive
        db.commit()
        db.refresh(existing)
        return serialize_progress_record(existing)

    row = UserProgressRecord(
        user_id=current_user.id,
        client_id=cid,
        record_type=payload.record_type.strip(),
        date=payload.date,
        payload_json=json.dumps(payload.payload),
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_progress_record(row)


@router.get("/progress", response_model=list[ProgressRecordResponse])
def list_progress_records(
    record_type: Optional[str] = Query(None, min_length=1, max_length=64),
    date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(UserProgressRecord).where(
        UserProgressRecord.user_id == current_user.id,
        UserProgressRecord.deleted_at.is_(None),
    )
    if record_type:
        stmt = stmt.where(UserProgressRecord.record_type == record_type.strip())
    if date:
        stmt = stmt.where(UserProgressRecord.date == date)
    stmt = stmt.order_by(UserProgressRecord.updated_at.desc()).offset(offset).limit(limit)
    return [serialize_progress_record(r) for r in db.scalars(stmt).all()]


@router.delete("/progress/{record_id}")
def delete_progress_record(
    record_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(UserProgressRecord).where(
            UserProgressRecord.id == record_id,
            UserProgressRecord.user_id == current_user.id,
            UserProgressRecord.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Progress record not found.",
        )
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Progress record deleted.", "deleted_id": record_id}


@router.post("/progress/sync", response_model=SyncBatchResponse[ProgressRecordResponse])
def sync_progress_records(
    payload: ProgressRecordSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(
        item: ProgressRecordSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> UserProgressRecord:
        return UserProgressRecord(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            record_type=item.record_type.strip(),
            date=item.date,
            payload_json=json.dumps(item.payload),
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: UserProgressRecord,
        item: ProgressRecordSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.record_type = item.record_type.strip()
        row.date = item.date
        row.payload_json = json.dumps(item.payload)
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=UserProgressRecord,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_progress_record,
    )


@router.get("/progress/changes", response_model=SyncPullResponse[ProgressRecordResponse])
def pull_progress_record_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=UserProgressRecord,
        user_id=current_user.id,
        serialize_fn=serialize_progress_record,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )
