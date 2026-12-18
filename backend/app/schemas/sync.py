"""Generic offline-first synchronization request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, Field

TOut = TypeVar("TOut")


class SyncConflict(BaseModel, Generic[TOut]):
    """Describes an optimistic-concurrency / LWW conflict during batch sync."""

    client_id: str
    reason: str = "server_newer"
    client_updated_at: datetime
    server_updated_at: datetime
    server_record: TOut


class SyncBatchResponse(BaseModel, Generic[TOut]):
    """Standard idempotent batch-push response across all synced domains."""

    server_time: datetime
    created_count: int = 0
    updated_count: int = 0
    deleted_count: int = 0
    unchanged_count: int = 0
    applied: list[TOut] = Field(default_factory=list)
    conflicts: list[SyncConflict[TOut]] = Field(default_factory=list)
    rejected_client_ids: list[str] = Field(default_factory=list)


class SyncPullResponse(BaseModel, Generic[TOut]):
    """Standard incremental pull response with tombstone and pagination metadata."""

    server_time: datetime
    next_since: datetime
    items: list[TOut] = Field(default_factory=list)
    total_matching: int = 0
    limit: int = 100
    offset: int = 0
    has_more: bool = False
