"""Pydantic schemas for pantry inventory, grocery lists, and kitchen INR budget settings."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class PantryItemCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=200)
    quantity: float = Field(..., ge=0)
    unit: str = Field(..., min_length=1, max_length=40)
    category: str = Field("Pantry", max_length=80)
    expiry_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    low_stock_threshold: float = Field(1.0, ge=0)


class PantryItemUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    quantity: Optional[float] = Field(None, ge=0)
    unit: Optional[str] = Field(None, min_length=1, max_length=40)
    category: Optional[str] = Field(None, max_length=80)
    expiry_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    low_stock_threshold: Optional[float] = Field(None, ge=0)


class PantryItemSyncItem(PantryItemCreate):
    client_id: str = Field(..., min_length=1, max_length=64)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class PantryItemSyncRequest(BaseModel):
    items: list[PantryItemSyncItem] = Field(default_factory=list, max_length=500)


class PantryItemResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    name: str
    quantity: float
    unit: str
    category: str
    expiry_date: Optional[str] = None
    low_stock_threshold: float
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class GroceryItemCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=200)
    quantity: float = Field(..., ge=0)
    unit: str = Field(..., min_length=1, max_length=40)
    estimated_cost_inr: float = Field(0.0, ge=0)
    purchased: bool = False
    source_label: str = Field("Manual", max_length=120)


class GroceryItemUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    quantity: Optional[float] = Field(None, ge=0)
    unit: Optional[str] = Field(None, min_length=1, max_length=40)
    estimated_cost_inr: Optional[float] = Field(None, ge=0)
    purchased: Optional[bool] = None
    source_label: Optional[str] = Field(None, max_length=120)


class GroceryItemSyncItem(GroceryItemCreate):
    client_id: str = Field(..., min_length=1, max_length=64)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class GroceryItemSyncRequest(BaseModel):
    items: list[GroceryItemSyncItem] = Field(default_factory=list, max_length=500)


class GroceryItemResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    name: str
    quantity: float
    unit: str
    estimated_cost_inr: float
    purchased: bool
    source_label: str
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class KitchenSettingsUpdate(BaseModel):
    grocery_budget_inr: Optional[float] = Field(None, ge=0)
    currency: str = Field("INR", min_length=3, max_length=8)


class KitchenSettingsResponse(BaseModel):
    user_id: int
    grocery_budget_inr: Optional[float] = None
    currency: str = "INR"
    total_estimated_cost_inr: float = 0.0
    purchased_cost_inr: float = 0.0
    remaining_budget_inr: Optional[float] = None
    updated_at: Optional[datetime] = None
