"""Pydantic schemas for cloud water tracking and batch sync."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class WaterLogCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    amount_ml: int = Field(..., gt=0, le=10000)
    note: Optional[str] = Field(None, max_length=255)


class WaterLogUpdate(BaseModel):
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    amount_ml: Optional[int] = Field(None, gt=0, le=10000)
    note: Optional[str] = Field(None, max_length=255)


class WaterLogSyncItem(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=64)
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    amount_ml: int = Field(..., gt=0, le=10000)
    note: Optional[str] = Field(None, max_length=255)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class WaterLogSyncRequest(BaseModel):
    items: list[WaterLogSyncItem] = Field(default_factory=list, max_length=500)


class WaterLogResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    logged_at: datetime
    date: str
    amount_ml: int
    note: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class WaterDailySummary(BaseModel):
    date: str
    total_ml: int
    entry_count: int
    goal_ml: int
    progress_percent: float
    logs: list[WaterLogResponse] = Field(default_factory=list)


class WaterHistoryDay(BaseModel):
    date: str
    total_ml: int
    entry_count: int
