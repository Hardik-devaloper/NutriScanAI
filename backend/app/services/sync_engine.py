"""Reusable offline-first synchronization engine (idempotent LWW push + incremental delta pull)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional, Sequence, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import ensure_utc
from app.schemas.sync import SyncBatchResponse, SyncConflict, SyncPullResponse

ModelT = TypeVar("ModelT")
ItemT = TypeVar("ItemT")
OutT = TypeVar("OutT")


def utc_now_naive() -> datetime:
    """Return current UTC timestamp without tzinfo to match naive DateTime columns cleanly."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_naive_utc(value: Optional[datetime]) -> Optional[datetime]:
    """Convert aware/naive datetime into naive UTC for consistent DB storage."""
    if value is None:
        return None
    return ensure_utc(value).replace(tzinfo=None)


def to_aware_utc(value: Optional[datetime]) -> Optional[datetime]:
    """Convert DB naive/aware datetime into timezone-aware UTC for API responses."""
    if value is None:
        return None
    return ensure_utc(value)


def normalize_iso_date(logged_at: Optional[datetime], explicit_date: Optional[str] = None) -> str:
    """Resolve YYYY-MM-DD date string from explicit input or logged_at timestamp."""
    if explicit_date:
        return explicit_date.strip()[:10]
    dt = ensure_utc(logged_at) if logged_at is not None else datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%d")


def _resolve_item_timestamps(item: Any, fallback_now: datetime) -> tuple[datetime, Optional[datetime]]:
    client_updated = to_aware_utc(getattr(item, "updated_at", None))
    client_deleted = to_aware_utc(getattr(item, "deleted_at", None))
    if client_updated is None:
        client_updated = client_deleted or fallback_now
    return client_updated, client_deleted


def _dedupe_incoming_items(items: Sequence[ItemT]) -> list[ItemT]:
    """Keep the newest occurrence per client_id within a single batch."""
    by_client_id: dict[str, tuple[int, datetime, ItemT]] = {}
    fallback = datetime.now(timezone.utc)
    for idx, item in enumerate(items):
        cid = str(getattr(item, "client_id")).strip()
        ts, _ = _resolve_item_timestamps(item, fallback)
        existing = by_client_id.get(cid)
        if existing is None or ts >= existing[1]:
            by_client_id[cid] = (idx, ts, item)
    ordered = sorted(by_client_id.values(), key=lambda entry: entry[0])
    return [entry[2] for entry in ordered]


def run_batch_sync(
    *,
    db: Session,
    model: type[ModelT],
    user_id: int,
    items: Sequence[ItemT],
    create_fn: Callable[[ItemT, datetime, Optional[datetime]], ModelT],
    update_fn: Callable[[ModelT, ItemT, datetime, Optional[datetime]], None],
    serialize_fn: Callable[[ModelT], OutT],
    query_options: Sequence[Any] = (),
) -> SyncBatchResponse[OutT]:
    """Execute idempotent LWW batch synchronization scoped strictly to user_id."""
    server_now = datetime.now(timezone.utc)
    deduped = _dedupe_incoming_items(items)
    if not deduped:
        return SyncBatchResponse(server_time=server_now)

    client_ids = [str(getattr(item, "client_id")).strip() for item in deduped]
    stmt = select(model).where(
        model.user_id == user_id,
        model.client_id.in_(client_ids),
    )
    for opt in query_options:
        stmt = stmt.options(opt)
    existing_rows = {row.client_id: row for row in db.scalars(stmt).all()}

    applied_rows: list[ModelT] = []
    conflicts: list[SyncConflict[OutT]] = []
    created_count = 0
    updated_count = 0
    deleted_count = 0
    unchanged_count = 0

    for item in deduped:
        cid = str(getattr(item, "client_id")).strip()
        client_updated_aware, client_deleted_aware = _resolve_item_timestamps(item, server_now)
        client_updated_naive = client_updated_aware.replace(tzinfo=None)
        client_deleted_naive = (
            client_deleted_aware.replace(tzinfo=None) if client_deleted_aware else None
        )

        existing = existing_rows.get(cid)
        if existing is None:
            row = create_fn(item, client_updated_naive, client_deleted_naive)
            db.add(row)
            existing_rows[cid] = row
            applied_rows.append(row)
            if client_deleted_naive is not None:
                deleted_count += 1
            else:
                created_count += 1
            continue

        server_updated_aware = to_aware_utc(existing.updated_at) or server_now
        if client_updated_aware < server_updated_aware:
            conflicts.append(
                SyncConflict(
                    client_id=cid,
                    reason="server_newer",
                    client_updated_at=client_updated_aware,
                    server_updated_at=server_updated_aware,
                    server_record=serialize_fn(existing),
                )
            )
            continue

        if client_updated_aware == server_updated_aware:
            unchanged_count += 1
            applied_rows.append(existing)
            continue

        was_deleted = existing.deleted_at is not None
        update_fn(existing, item, client_updated_naive, client_deleted_naive)
        applied_rows.append(existing)
        if not was_deleted and client_deleted_naive is not None:
            deleted_count += 1
        else:
            updated_count += 1

    db.commit()
    for row in applied_rows:
        db.refresh(row)

    return SyncBatchResponse(
        server_time=datetime.now(timezone.utc),
        created_count=created_count,
        updated_count=updated_count,
        deleted_count=deleted_count,
        unchanged_count=unchanged_count,
        applied=[serialize_fn(row) for row in applied_rows],
        conflicts=conflicts,
    )


def run_incremental_pull(
    *,
    db: Session,
    model: type[ModelT],
    user_id: int,
    serialize_fn: Callable[[ModelT], OutT],
    since: Optional[datetime] = None,
    include_deleted: bool = True,
    limit: int = 100,
    offset: int = 0,
    query_options: Sequence[Any] = (),
) -> SyncPullResponse[OutT]:
    """Pull paginated delta changes scoped strictly to user_id."""
    server_now = datetime.now(timezone.utc)
    filters: list[Any] = [model.user_id == user_id]
    if since is not None:
        since_naive = to_naive_utc(since)
        filters.append(model.updated_at >= since_naive)
    if not include_deleted:
        filters.append(model.deleted_at.is_(None))

    total_matching = db.scalar(select(func.count(model.id)).where(*filters)) or 0
    stmt = (
        select(model)
        .where(*filters)
        .order_by(model.updated_at.asc(), model.id.asc())
        .offset(offset)
        .limit(limit)
    )
    for opt in query_options:
        stmt = stmt.options(opt)
    rows = db.scalars(stmt).all()

    items = [serialize_fn(row) for row in rows]
    has_more = (offset + len(rows)) < total_matching
    if rows and not has_more:
        max_updated = max(to_aware_utc(row.updated_at) or server_now for row in rows)
        next_since = max_updated + timedelta(microseconds=1)
    elif since is not None:
        next_since = to_aware_utc(since) or server_now
    else:
        next_since = server_now

    return SyncPullResponse(
        server_time=server_now,
        next_since=next_since,
        items=items,
        total_matching=total_matching,
        limit=limit,
        offset=offset,
        has_more=has_more,
    )
