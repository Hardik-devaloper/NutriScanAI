"""Cloud bodyweight, body measurements, and custom measurement definition endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.body_metrics import BodyweightLog, BodyMeasurement, CustomMeasurementDef
from app.models.user import User
from app.schemas.body_metrics import (
    BodyMeasurementCreate,
    BodyMeasurementResponse,
    BodyMeasurementSyncItem,
    BodyMeasurementSyncRequest,
    BodyMeasurementUpdate,
    BodyProgressSummary,
    BodyweightCreate,
    BodyweightResponse,
    BodyweightSyncItem,
    BodyweightSyncRequest,
    BodyweightUpdate,
    CustomMeasurementDefCreate,
    CustomMeasurementDefResponse,
    CustomMeasurementDefSyncItem,
    CustomMeasurementDefSyncRequest,
)
from app.schemas.sync import SyncBatchResponse, SyncPullResponse
from app.services.sync_engine import (
    normalize_iso_date,
    run_batch_sync,
    run_incremental_pull,
    to_aware_utc,
    to_naive_utc,
    utc_now_naive,
)

router = APIRouter(
    prefix="/api/v1/body",
    tags=["body-metrics"],
)


def serialize_weight_log(row: BodyweightLog) -> BodyweightResponse:
    return BodyweightResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        logged_at=to_aware_utc(row.logged_at) or datetime.now(timezone.utc),
        date=row.date,
        weight_kg=row.weight_kg,
        note=row.note,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def serialize_measurement(row: BodyMeasurement) -> BodyMeasurementResponse:
    return BodyMeasurementResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        logged_at=to_aware_utc(row.logged_at) or datetime.now(timezone.utc),
        date=row.date,
        metric_key=row.metric_key,
        value=row.value,
        left_value=row.left_value,
        right_value=row.right_value,
        low_value=row.low_value,
        pulse=row.pulse,
        unit=row.unit,
        note=row.note,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def serialize_custom_measure_def(row: CustomMeasurementDef) -> CustomMeasurementDefResponse:
    return CustomMeasurementDefResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        name=row.name,
        unit=row.unit,
        is_length=row.is_length,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


@router.post("/weight", response_model=BodyweightResponse, status_code=status.HTTP_201_CREATED)
def log_bodyweight(
    payload: BodyweightCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(BodyweightLog).where(
            BodyweightLog.user_id == current_user.id,
            BodyweightLog.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_weight_log(existing)

    now_naive = utc_now_naive()
    row = BodyweightLog(
        user_id=current_user.id,
        client_id=cid,
        logged_at=to_naive_utc(payload.logged_at) or now_naive,
        date=normalize_iso_date(payload.logged_at, payload.date),
        weight_kg=payload.weight_kg,
        note=payload.note,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_weight_log(row)


@router.get("/weight", response_model=list[BodyweightResponse])
def list_bodyweight_logs(
    start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(BodyweightLog).where(
        BodyweightLog.user_id == current_user.id,
        BodyweightLog.deleted_at.is_(None),
    )
    if start_date:
        stmt = stmt.where(BodyweightLog.date >= start_date)
    if end_date:
        stmt = stmt.where(BodyweightLog.date <= end_date)
    stmt = stmt.order_by(BodyweightLog.logged_at.desc(), BodyweightLog.id.desc()).offset(offset).limit(limit)
    return [serialize_weight_log(r) for r in db.scalars(stmt).all()]


@router.patch("/weight/{entry_id}", response_model=BodyweightResponse)
def update_bodyweight_log(
    entry_id: int,
    payload: BodyweightUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(BodyweightLog).where(
            BodyweightLog.id == entry_id,
            BodyweightLog.user_id == current_user.id,
            BodyweightLog.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Weight log not found.")

    if payload.logged_at is not None:
        row.logged_at = to_naive_utc(payload.logged_at) or row.logged_at
        if payload.date is None:
            row.date = normalize_iso_date(payload.logged_at)
    if payload.date is not None:
        row.date = payload.date
    if payload.weight_kg is not None:
        row.weight_kg = payload.weight_kg
    if payload.note is not None:
        row.note = payload.note
    row.updated_at = utc_now_naive()
    db.commit()
    db.refresh(row)
    return serialize_weight_log(row)


@router.delete("/weight/{entry_id}")
def delete_bodyweight_log(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(BodyweightLog).where(
            BodyweightLog.id == entry_id,
            BodyweightLog.user_id == current_user.id,
            BodyweightLog.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Weight log not found.")
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Weight log deleted.", "deleted_id": entry_id, "client_id": row.client_id}


@router.post("/weight/sync", response_model=SyncBatchResponse[BodyweightResponse])
def sync_bodyweight_logs(
    payload: BodyweightSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(item: BodyweightSyncItem, upd: datetime, del_at: Optional[datetime]) -> BodyweightLog:
        return BodyweightLog(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            logged_at=to_naive_utc(item.logged_at) or upd,
            date=normalize_iso_date(item.logged_at or upd, item.date),
            weight_kg=item.weight_kg,
            note=item.note,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: BodyweightLog,
        item: BodyweightSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        if item.logged_at is not None:
            row.logged_at = to_naive_utc(item.logged_at) or row.logged_at
        row.date = normalize_iso_date(item.logged_at or row.logged_at, item.date)
        row.weight_kg = item.weight_kg
        row.note = item.note
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=BodyweightLog,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_weight_log,
    )


@router.get("/weight/changes", response_model=SyncPullResponse[BodyweightResponse])
def pull_bodyweight_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=BodyweightLog,
        user_id=current_user.id,
        serialize_fn=serialize_weight_log,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.post("/measurements", response_model=BodyMeasurementResponse, status_code=status.HTTP_201_CREATED)
def log_body_measurement(
    payload: BodyMeasurementCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(BodyMeasurement).where(
            BodyMeasurement.user_id == current_user.id,
            BodyMeasurement.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_measurement(existing)

    now_naive = utc_now_naive()
    row = BodyMeasurement(
        user_id=current_user.id,
        client_id=cid,
        logged_at=to_naive_utc(payload.logged_at) or now_naive,
        date=normalize_iso_date(payload.logged_at, payload.date),
        metric_key=payload.metric_key.strip(),
        value=payload.value,
        left_value=payload.left_value,
        right_value=payload.right_value,
        low_value=payload.low_value,
        pulse=payload.pulse,
        unit=payload.unit,
        note=payload.note,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_measurement(row)


@router.get("/measurements", response_model=list[BodyMeasurementResponse])
def list_body_measurements(
    metric_key: Optional[str] = Query(None, min_length=1, max_length=64),
    start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(BodyMeasurement).where(
        BodyMeasurement.user_id == current_user.id,
        BodyMeasurement.deleted_at.is_(None),
    )
    if metric_key:
        stmt = stmt.where(BodyMeasurement.metric_key == metric_key.strip())
    if start_date:
        stmt = stmt.where(BodyMeasurement.date >= start_date)
    if end_date:
        stmt = stmt.where(BodyMeasurement.date <= end_date)
    stmt = stmt.order_by(BodyMeasurement.logged_at.desc(), BodyMeasurement.id.desc()).offset(offset).limit(limit)
    return [serialize_measurement(r) for r in db.scalars(stmt).all()]


@router.patch("/measurements/{entry_id}", response_model=BodyMeasurementResponse)
def update_body_measurement(
    entry_id: int,
    payload: BodyMeasurementUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(BodyMeasurement).where(
            BodyMeasurement.id == entry_id,
            BodyMeasurement.user_id == current_user.id,
            BodyMeasurement.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Measurement not found.")

    if payload.logged_at is not None:
        row.logged_at = to_naive_utc(payload.logged_at) or row.logged_at
        if payload.date is None:
            row.date = normalize_iso_date(payload.logged_at)
    if payload.date is not None:
        row.date = payload.date
    if payload.metric_key is not None:
        row.metric_key = payload.metric_key.strip()
    if payload.value is not None:
        row.value = payload.value
    if payload.left_value is not None:
        row.left_value = payload.left_value
    if payload.right_value is not None:
        row.right_value = payload.right_value
    if payload.low_value is not None:
        row.low_value = payload.low_value
    if payload.pulse is not None:
        row.pulse = payload.pulse
    if payload.unit is not None:
        row.unit = payload.unit
    if payload.note is not None:
        row.note = payload.note
    row.updated_at = utc_now_naive()
    db.commit()
    db.refresh(row)
    return serialize_measurement(row)


@router.delete("/measurements/{entry_id}")
def delete_body_measurement(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(BodyMeasurement).where(
            BodyMeasurement.id == entry_id,
            BodyMeasurement.user_id == current_user.id,
            BodyMeasurement.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Measurement not found.")
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Measurement deleted.", "deleted_id": entry_id, "client_id": row.client_id}


@router.post("/measurements/sync", response_model=SyncBatchResponse[BodyMeasurementResponse])
def sync_body_measurements(
    payload: BodyMeasurementSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(
        item: BodyMeasurementSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> BodyMeasurement:
        return BodyMeasurement(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            logged_at=to_naive_utc(item.logged_at) or upd,
            date=normalize_iso_date(item.logged_at or upd, item.date),
            metric_key=item.metric_key.strip(),
            value=item.value,
            left_value=item.left_value,
            right_value=item.right_value,
            low_value=item.low_value,
            pulse=item.pulse,
            unit=item.unit,
            note=item.note,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: BodyMeasurement,
        item: BodyMeasurementSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        if item.logged_at is not None:
            row.logged_at = to_naive_utc(item.logged_at) or row.logged_at
        row.date = normalize_iso_date(item.logged_at or row.logged_at, item.date)
        row.metric_key = item.metric_key.strip()
        row.value = item.value
        row.left_value = item.left_value
        row.right_value = item.right_value
        row.low_value = item.low_value
        row.pulse = item.pulse
        row.unit = item.unit
        row.note = item.note
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=BodyMeasurement,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_measurement,
    )


@router.get("/measurements/changes", response_model=SyncPullResponse[BodyMeasurementResponse])
def pull_body_measurement_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=BodyMeasurement,
        user_id=current_user.id,
        serialize_fn=serialize_measurement,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/custom-measures",
    response_model=CustomMeasurementDefResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_custom_measure_def(
    payload: CustomMeasurementDefCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(CustomMeasurementDef).where(
            CustomMeasurementDef.user_id == current_user.id,
            CustomMeasurementDef.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_custom_measure_def(existing)
    now_naive = utc_now_naive()
    row = CustomMeasurementDef(
        user_id=current_user.id,
        client_id=cid,
        name=payload.name.strip(),
        unit=payload.unit.strip(),
        is_length=payload.is_length,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_custom_measure_def(row)


@router.get("/custom-measures", response_model=list[CustomMeasurementDefResponse])
def list_custom_measure_defs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(CustomMeasurementDef)
        .where(
            CustomMeasurementDef.user_id == current_user.id,
            CustomMeasurementDef.deleted_at.is_(None),
        )
        .order_by(CustomMeasurementDef.created_at.asc())
    ).all()
    return [serialize_custom_measure_def(r) for r in rows]


@router.delete("/custom-measures/{def_id}")
def delete_custom_measure_def(
    def_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(CustomMeasurementDef).where(
            CustomMeasurementDef.id == def_id,
            CustomMeasurementDef.user_id == current_user.id,
            CustomMeasurementDef.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Custom measurement definition not found.",
        )
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Custom measurement definition deleted.", "deleted_id": def_id}


@router.post("/custom-measures/sync", response_model=SyncBatchResponse[CustomMeasurementDefResponse])
def sync_custom_measure_defs(
    payload: CustomMeasurementDefSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(
        item: CustomMeasurementDefSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> CustomMeasurementDef:
        return CustomMeasurementDef(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            name=item.name.strip(),
            unit=item.unit.strip(),
            is_length=item.is_length,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: CustomMeasurementDef,
        item: CustomMeasurementDefSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.name = item.name.strip()
        row.unit = item.unit.strip()
        row.is_length = item.is_length
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=CustomMeasurementDef,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_custom_measure_def,
    )


@router.get("/custom-measures/changes", response_model=SyncPullResponse[CustomMeasurementDefResponse])
def pull_custom_measure_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=CustomMeasurementDef,
        user_id=current_user.id,
        serialize_fn=serialize_custom_measure_def,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.get("/progress", response_model=BodyProgressSummary)
def get_body_progress(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return high-level bodyweight trend and available measurement keys for current user."""
    weights = db.scalars(
        select(BodyweightLog)
        .where(
            BodyweightLog.user_id == current_user.id,
            BodyweightLog.deleted_at.is_(None),
        )
        .order_by(BodyweightLog.logged_at.asc(), BodyweightLog.id.asc())
    ).all()
    measurements = db.scalars(
        select(BodyMeasurement)
        .where(
            BodyMeasurement.user_id == current_user.id,
            BodyMeasurement.deleted_at.is_(None),
        )
    ).all()
    metric_keys = sorted({m.metric_key for m in measurements})

    if not weights:
        return BodyProgressSummary(
            total_weight_logs=0,
            total_measurements=len(measurements),
            metric_keys=metric_keys,
        )

    starting = weights[0].weight_kg
    latest = weights[-1]
    return BodyProgressSummary(
        latest_weight_kg=latest.weight_kg,
        starting_weight_kg=starting,
        weight_change_kg=round(latest.weight_kg - starting, 2),
        latest_weight_at=to_aware_utc(latest.logged_at),
        total_weight_logs=len(weights),
        total_measurements=len(measurements),
        metric_keys=metric_keys,
    )
