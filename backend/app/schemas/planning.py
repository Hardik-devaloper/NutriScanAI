"""Pydantic schemas for cloud meal plans and fitness/nutrition progress records."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class MealPlanCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=200)
    plan_type: str = Field("saved_meal", min_length=1, max_length=40)
    color_hex: Optional[str] = Field(None, max_length=24)
    items: list[dict[str, Any]] = Field(default_factory=list)
    notes: Optional[str] = None


class MealPlanUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    plan_type: Optional[str] = Field(None, min_length=1, max_length=40)
    color_hex: Optional[str] = Field(None, max_length=24)
    items: Optional[list[dict[str, Any]]] = None
    notes: Optional[str] = None


class MealPlanSyncItem(MealPlanCreate):
    client_id: str = Field(..., min_length=1, max_length=64)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class MealPlanSyncRequest(BaseModel):
    items: list[MealPlanSyncItem] = Field(default_factory=list, max_length=200)


class MealPlanResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    name: str
    plan_type: str
    color_hex: Optional[str] = None
    items: list[dict[str, Any]] = Field(default_factory=list)
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class ProgressRecordCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    record_type: str = Field(..., min_length=1, max_length=64)
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    payload: dict[str, Any] = Field(default_factory=dict)


class ProgressRecordSyncItem(ProgressRecordCreate):
    client_id: str = Field(..., min_length=1, max_length=64)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class ProgressRecordSyncRequest(BaseModel):
    items: list[ProgressRecordSyncItem] = Field(default_factory=list, max_length=500)


class ProgressRecordResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    record_type: str
    date: Optional[str] = None
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None
