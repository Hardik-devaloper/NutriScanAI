"""Cloud pantry, grocery list, and kitchen settings models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PantryItem(Base):
    """Per-user pantry item mirroring Flutter PantryItem."""

    __tablename__ = "pantry_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    client_id: Mapped[str] = mapped_column(
        String(64),
        default=lambda: str(uuid.uuid4()),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="Pantry", nullable=False)
    expiry_date: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    low_stock_threshold: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship("User")  # type: ignore[name-defined]

    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_pantry_items_user_client"),
        Index("ix_pantry_items_user_updated", "user_id", "updated_at"),
        CheckConstraint("quantity >= 0", name="check_pantry_items_qty_non_negative"),
        CheckConstraint("low_stock_threshold >= 0", name="check_pantry_items_threshold_non_negative"),
    )


class GroceryItem(Base):
    """Per-user grocery list item mirroring Flutter GroceryItem."""

    __tablename__ = "grocery_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    client_id: Mapped[str] = mapped_column(
        String(64),
        default=lambda: str(uuid.uuid4()),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    estimated_cost_inr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    purchased: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_label: Mapped[str] = mapped_column(String(120), default="Manual", nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship("User")  # type: ignore[name-defined]

    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_grocery_items_user_client"),
        Index("ix_grocery_items_user_updated", "user_id", "updated_at"),
        CheckConstraint("quantity >= 0", name="check_grocery_items_qty_non_negative"),
        CheckConstraint("estimated_cost_inr >= 0", name="check_grocery_items_cost_non_negative"),
    )


class UserKitchenSettings(Base):
    """Per-user kitchen preferences including INR grocery budget."""

    __tablename__ = "user_kitchen_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    grocery_budget_inr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User")  # type: ignore[name-defined]

    __table_args__ = (
        CheckConstraint(
            "grocery_budget_inr IS NULL OR grocery_budget_inr >= 0",
            name="check_kitchen_settings_budget_non_negative",
        ),
    )
