"""Pydantic schemas for cloud bodyweight logs, body measurements, and custom measurement definitions."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class BodyweightCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    weight_kg: float = Field(..., gt=0, le=600)
    note: Optional[str] = Field(None, max_length=500)


class BodyweightUpdate(BaseModel):
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    weight_kg: Optional[float] = Field(None, gt=0, le=600)
    note: Optional[str] = Field(None, max_length=500)


class BodyweightSyncItem(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=64)
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    weight_kg: float = Field(..., gt=0, le=600)
    note: Optional[str] = Field(None, max_length=500)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class BodyweightSyncRequest(BaseModel):
    items: list[BodyweightSyncItem] = Field(default_factory=list, max_length=500)


class BodyweightResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    logged_at: datetime
    date: str
    weight_kg: float
    note: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class BodyMeasurementCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    metric_key: str = Field(..., min_length=1, max_length=64)
    value: float = Field(..., ge=0, le=2000)
    left_value: Optional[float] = Field(None, ge=0, le=2000)
    right_value: Optional[float] = Field(None, ge=0, le=2000)
    low_value: Optional[float] = Field(None, ge=0, le=500)
    pulse: Optional[int] = Field(None, ge=20, le=300)
    unit: Optional[str] = Field(None, max_length=20)
    note: Optional[str] = Field(None, max_length=500)


class BodyMeasurementUpdate(BaseModel):
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    metric_key: Optional[str] = Field(None, min_length=1, max_length=64)
    value: Optional[float] = Field(None, ge=0, le=2000)
    left_value: Optional[float] = Field(None, ge=0, le=2000)
    right_value: Optional[float] = Field(None, ge=0, le=2000)
    low_value: Optional[float] = Field(None, ge=0, le=500)
    pulse: Optional[int] = Field(None, ge=20, le=300)
    unit: Optional[str] = Field(None, max_length=20)
    note: Optional[str] = Field(None, max_length=500)


class BodyMeasurementSyncItem(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=64)
    logged_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    metric_key: str = Field(..., min_length=1, max_length=64)
    value: float = Field(..., ge=0, le=2000)
    left_value: Optional[float] = Field(None, ge=0, le=2000)
    right_value: Optional[float] = Field(None, ge=0, le=2000)
    low_value: Optional[float] = Field(None, ge=0, le=500)
    pulse: Optional[int] = Field(None, ge=20, le=300)
    unit: Optional[str] = Field(None, max_length=20)
    note: Optional[str] = Field(None, max_length=500)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class BodyMeasurementSyncRequest(BaseModel):
    items: list[BodyMeasurementSyncItem] = Field(default_factory=list, max_length=500)


class BodyMeasurementResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    logged_at: datetime
    date: str
    metric_key: str
    value: float
    left_value: Optional[float] = None
    right_value: Optional[float] = None
    low_value: Optional[float] = None
    pulse: Optional[int] = None
    unit: Optional[str] = None
    note: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class CustomMeasurementDefCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=100)
    unit: str = Field(..., min_length=1, max_length=20)
    is_length: bool = True


class CustomMeasurementDefSyncItem(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=100)
    unit: str = Field(..., min_length=1, max_length=20)
    is_length: bool = True
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class CustomMeasurementDefSyncRequest(BaseModel):
    items: list[CustomMeasurementDefSyncItem] = Field(default_factory=list, max_length=200)


class CustomMeasurementDefResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    name: str
    unit: str
    is_length: bool
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class BodyProgressSummary(BaseModel):
    latest_weight_kg: Optional[float] = None
    starting_weight_kg: Optional[float] = None
    weight_change_kg: Optional[float] = None
    latest_weight_at: Optional[datetime] = None
    total_weight_logs: int = 0
    total_measurements: int = 0
    metric_keys: list[str] = Field(default_factory=list)
