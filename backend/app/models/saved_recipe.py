from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SavedRecipe(Base):
    __tablename__ = "saved_recipes"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    servings: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
    )

    prep_time_minutes: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    cook_time_minutes: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    cuisine: Mapped[Optional[str]] = mapped_column(
        String(80),
        nullable=True,
    )

    ingredients_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="[]",
    )

    instructions_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="[]",
    )

    nutrition_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="{}",
    )

    safety_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="{}",
    )

    nutrition_explanation: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    estimated_cost_inr: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    client_id: Mapped[str] = mapped_column(
        String(64),
        default=lambda: str(uuid.uuid4()),
        nullable=False,
    )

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

    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_saved_recipes_user_client"),
        Index("ix_saved_recipes_user_updated", "user_id", "updated_at"),
    )
