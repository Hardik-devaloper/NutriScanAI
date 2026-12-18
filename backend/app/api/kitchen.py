"""Cloud pantry inventory, grocery list, and kitchen INR budget endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.kitchen import GroceryItem, PantryItem, UserKitchenSettings
from app.models.user import User
from app.schemas.kitchen import (
    GroceryItemCreate,
    GroceryItemResponse,
    GroceryItemSyncItem,
    GroceryItemSyncRequest,
    GroceryItemUpdate,
    KitchenSettingsResponse,
    KitchenSettingsUpdate,
    PantryItemCreate,
    PantryItemResponse,
    PantryItemSyncItem,
    PantryItemSyncRequest,
    PantryItemUpdate,
)
from app.schemas.sync import SyncBatchResponse, SyncPullResponse
from app.services.sync_engine import (
    run_batch_sync,
    run_incremental_pull,
    to_aware_utc,
    utc_now_naive,
)

router = APIRouter(
    prefix="/api/v1/kitchen",
    tags=["kitchen"],
)


def serialize_pantry_item(row: PantryItem) -> PantryItemResponse:
    return PantryItemResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        name=row.name,
        quantity=row.quantity,
        unit=row.unit,
        category=row.category,
        expiry_date=row.expiry_date,
        low_stock_threshold=row.low_stock_threshold,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def serialize_grocery_item(row: GroceryItem) -> GroceryItemResponse:
    return GroceryItemResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        name=row.name,
        quantity=row.quantity,
        unit=row.unit,
        estimated_cost_inr=row.estimated_cost_inr,
        purchased=row.purchased,
        source_label=row.source_label,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def build_kitchen_settings_response(db: Session, user_id: int) -> KitchenSettingsResponse:
    settings_row = db.scalar(
        select(UserKitchenSettings).where(UserKitchenSettings.user_id == user_id)
    )
    active_groceries = db.scalars(
        select(GroceryItem).where(
            GroceryItem.user_id == user_id,
            GroceryItem.deleted_at.is_(None),
        )
    ).all()
    total_cost = round(sum(item.estimated_cost_inr for item in active_groceries), 2)
    purchased_cost = round(
        sum(item.estimated_cost_inr for item in active_groceries if item.purchased),
        2,
    )
    budget = settings_row.grocery_budget_inr if settings_row else None
    remaining = round(budget - total_cost, 2) if budget is not None else None
    return KitchenSettingsResponse(
        user_id=user_id,
        grocery_budget_inr=budget,
        currency=settings_row.currency if settings_row else "INR",
        total_estimated_cost_inr=total_cost,
        purchased_cost_inr=purchased_cost,
        remaining_budget_inr=remaining,
        updated_at=to_aware_utc(settings_row.updated_at) if settings_row else None,
    )


@router.post("/pantry", response_model=PantryItemResponse, status_code=status.HTTP_201_CREATED)
def create_pantry_item(
    payload: PantryItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(PantryItem).where(
            PantryItem.user_id == current_user.id,
            PantryItem.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_pantry_item(existing)

    now_naive = utc_now_naive()
    row = PantryItem(
        user_id=current_user.id,
        client_id=cid,
        name=payload.name.strip(),
        quantity=payload.quantity,
        unit=payload.unit.strip(),
        category=payload.category.strip(),
        expiry_date=payload.expiry_date,
        low_stock_threshold=payload.low_stock_threshold,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_pantry_item(row)


@router.get("/pantry", response_model=list[PantryItemResponse])
def list_pantry_items(
    category: Optional[str] = Query(None, min_length=1, max_length=80),
    low_stock_only: bool = False,
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(PantryItem).where(
        PantryItem.user_id == current_user.id,
        PantryItem.deleted_at.is_(None),
    )
    if category:
        stmt = stmt.where(PantryItem.category == category.strip())
    if low_stock_only:
        stmt = stmt.where(PantryItem.quantity <= PantryItem.low_stock_threshold)
    stmt = stmt.order_by(PantryItem.name.asc(), PantryItem.id.asc()).offset(offset).limit(limit)
    return [serialize_pantry_item(r) for r in db.scalars(stmt).all()]


@router.patch("/pantry/{item_id}", response_model=PantryItemResponse)
def update_pantry_item(
    item_id: int,
    payload: PantryItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(PantryItem).where(
            PantryItem.id == item_id,
            PantryItem.user_id == current_user.id,
            PantryItem.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pantry item not found.")
    for field in ("name", "unit", "category"):
        val = getattr(payload, field)
        if val is not None:
            setattr(row, field, val.strip())
    if payload.quantity is not None:
        row.quantity = payload.quantity
    if payload.expiry_date is not None:
        row.expiry_date = payload.expiry_date
    if payload.low_stock_threshold is not None:
        row.low_stock_threshold = payload.low_stock_threshold
    row.updated_at = utc_now_naive()
    db.commit()
    db.refresh(row)
    return serialize_pantry_item(row)


@router.delete("/pantry/{item_id}")
def delete_pantry_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(PantryItem).where(
            PantryItem.id == item_id,
            PantryItem.user_id == current_user.id,
            PantryItem.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pantry item not found.")
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Pantry item deleted.", "deleted_id": item_id, "client_id": row.client_id}


@router.post("/pantry/sync", response_model=SyncBatchResponse[PantryItemResponse])
def sync_pantry_items(
    payload: PantryItemSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(item: PantryItemSyncItem, upd: datetime, del_at: Optional[datetime]) -> PantryItem:
        return PantryItem(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            name=item.name.strip(),
            quantity=item.quantity,
            unit=item.unit.strip(),
            category=item.category.strip(),
            expiry_date=item.expiry_date,
            low_stock_threshold=item.low_stock_threshold,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: PantryItem,
        item: PantryItemSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.name = item.name.strip()
        row.quantity = item.quantity
        row.unit = item.unit.strip()
        row.category = item.category.strip()
        row.expiry_date = item.expiry_date
        row.low_stock_threshold = item.low_stock_threshold
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=PantryItem,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_pantry_item,
    )


@router.get("/pantry/changes", response_model=SyncPullResponse[PantryItemResponse])
def pull_pantry_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=PantryItem,
        user_id=current_user.id,
        serialize_fn=serialize_pantry_item,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.post("/grocery", response_model=GroceryItemResponse, status_code=status.HTTP_201_CREATED)
def create_grocery_item(
    payload: GroceryItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(GroceryItem).where(
            GroceryItem.user_id == current_user.id,
            GroceryItem.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_grocery_item(existing)

    now_naive = utc_now_naive()
    row = GroceryItem(
        user_id=current_user.id,
        client_id=cid,
        name=payload.name.strip(),
        quantity=payload.quantity,
        unit=payload.unit.strip(),
        estimated_cost_inr=payload.estimated_cost_inr,
        purchased=payload.purchased,
        source_label=payload.source_label.strip(),
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_grocery_item(row)


@router.get("/grocery", response_model=list[GroceryItemResponse])
def list_grocery_items(
    purchased: Optional[bool] = None,
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(GroceryItem).where(
        GroceryItem.user_id == current_user.id,
        GroceryItem.deleted_at.is_(None),
    )
    if purchased is not None:
        stmt = stmt.where(GroceryItem.purchased.is_(purchased))
    stmt = stmt.order_by(GroceryItem.purchased.asc(), GroceryItem.created_at.desc()).offset(offset).limit(limit)
    return [serialize_grocery_item(r) for r in db.scalars(stmt).all()]


@router.patch("/grocery/{item_id}", response_model=GroceryItemResponse)
def update_grocery_item(
    item_id: int,
    payload: GroceryItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(GroceryItem).where(
            GroceryItem.id == item_id,
            GroceryItem.user_id == current_user.id,
            GroceryItem.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grocery item not found.")
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.quantity is not None:
        row.quantity = payload.quantity
    if payload.unit is not None:
        row.unit = payload.unit.strip()
    if payload.estimated_cost_inr is not None:
        row.estimated_cost_inr = payload.estimated_cost_inr
    if payload.purchased is not None:
        row.purchased = payload.purchased
    if payload.source_label is not None:
        row.source_label = payload.source_label.strip()
    row.updated_at = utc_now_naive()
    db.commit()
    db.refresh(row)
    return serialize_grocery_item(row)


@router.delete("/grocery/{item_id}")
def delete_grocery_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(GroceryItem).where(
            GroceryItem.id == item_id,
            GroceryItem.user_id == current_user.id,
            GroceryItem.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grocery item not found.")
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Grocery item deleted.", "deleted_id": item_id, "client_id": row.client_id}


@router.post("/grocery/sync", response_model=SyncBatchResponse[GroceryItemResponse])
def sync_grocery_items(
    payload: GroceryItemSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(item: GroceryItemSyncItem, upd: datetime, del_at: Optional[datetime]) -> GroceryItem:
        return GroceryItem(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            name=item.name.strip(),
            quantity=item.quantity,
            unit=item.unit.strip(),
            estimated_cost_inr=item.estimated_cost_inr,
            purchased=item.purchased,
            source_label=item.source_label.strip(),
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: GroceryItem,
        item: GroceryItemSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.name = item.name.strip()
        row.quantity = item.quantity
        row.unit = item.unit.strip()
        row.estimated_cost_inr = item.estimated_cost_inr
        row.purchased = item.purchased
        row.source_label = item.source_label.strip()
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=GroceryItem,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_grocery_item,
    )


@router.get("/grocery/changes", response_model=SyncPullResponse[GroceryItemResponse])
def pull_grocery_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=GroceryItem,
        user_id=current_user.id,
        serialize_fn=serialize_grocery_item,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.get("/settings", response_model=KitchenSettingsResponse)
def get_kitchen_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return user's grocery budget (INR) and live cost summary."""
    return build_kitchen_settings_response(db, current_user.id)


@router.put("/settings", response_model=KitchenSettingsResponse)
def update_kitchen_settings(
    payload: KitchenSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upsert user's grocery budget in INR."""
    row = db.scalar(
        select(UserKitchenSettings).where(UserKitchenSettings.user_id == current_user.id)
    )
    now_naive = utc_now_naive()
    if row is None:
        row = UserKitchenSettings(
            user_id=current_user.id,
            grocery_budget_inr=payload.grocery_budget_inr,
            currency=payload.currency.upper().strip(),
            updated_at=now_naive,
        )
        db.add(row)
    else:
        row.grocery_budget_inr = payload.grocery_budget_inr
        row.currency = payload.currency.upper().strip()
        row.updated_at = now_naive
    db.commit()
    return build_kitchen_settings_response(db, current_user.id)
