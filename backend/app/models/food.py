from datetime import date, datetime, timezone
from typing import List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Food(Base):
    __tablename__ = "foods"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    name: Mapped[str] = mapped_column(
        String(200),
        index=True,
        nullable=False,
    )

    regional_name: Mapped[Optional[str]] = mapped_column(
        String(200),
        index=True,
        nullable=True,
    )

    category: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False,
    )

    dietary_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    brand: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )

    barcode: Mapped[Optional[str]] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=True,
    )

    data_source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="ICMR_NIN_IFCT_2017",
    )

    source_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )

    source_attribution: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )

    preparation_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="cooked_recipe",
    )

    data_confidence: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="verified",
    )

    serving_basis: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="100g",
    )

    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    # Standardized nutrients per 100g (or 100ml)
    calories_per_100g: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    protein_per_100g: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    carbs_per_100g: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    fat_per_100g: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    fiber_per_100g: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    sugar_per_100g: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    sodium_mg_per_100g: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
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

    portions: Mapped[List["FoodPortion"]] = relationship(
        "FoodPortion",
        back_populates="food",
        cascade="all, delete-orphan",
    )


class FoodPortion(Base):
    __tablename__ = "food_portions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    food_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("foods.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    unit_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    gram_weight: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    description: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    is_default: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    food: Mapped["Food"] = relationship(
        "Food",
        back_populates="portions",
    )

    __table_args__ = (
        CheckConstraint("gram_weight > 0", name="check_food_portions_gram_weight_positive"),
    )


class MealEntry(Base):
    __tablename__ = "meal_entries"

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

    date: Mapped[date] = mapped_column(
        Date,
        index=True,
        nullable=False,
    )

    meal_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    food_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("foods.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    portion_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("food_portions.id", ondelete="SET NULL"),
        nullable=True,
    )

    food_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    portion_unit: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    portion_quantity: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    gram_weight_consumed: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # Immutable nutrient snapshot at time of logging
    calories: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    protein: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    carbs: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    fat: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    fiber: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    sugar: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    sodium_mg: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    data_confidence: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="verified",
    )

    logged_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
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

    client_id: Mapped[str] = mapped_column(
        String(64),
        default=lambda: str(uuid.uuid4()),
        nullable=False,
    )
    entry_source: Mapped[str] = mapped_column(
        String(32),
        default="catalog",
        nullable=False,
    )
    recipe_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("saved_recipes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    extra_macros_json: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
    )

    user: Mapped["User"] = relationship("User")  # type: ignore[name-defined]
    food: Mapped[Optional["Food"]] = relationship("Food")
    portion: Mapped[Optional["FoodPortion"]] = relationship("FoodPortion")
    recipe: Mapped[Optional["SavedRecipe"]] = relationship("SavedRecipe")  # type: ignore[name-defined]

    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_meal_entries_user_client"),
        Index("ix_meal_entries_user_date", "user_id", "date"),
        Index("ix_meal_entries_user_updated", "user_id", "updated_at"),
        CheckConstraint("portion_quantity > 0", name="check_meal_entries_portion_quantity_positive"),
        CheckConstraint("gram_weight_consumed > 0", name="check_meal_entries_gram_weight_positive"),
        CheckConstraint("calories >= 0", name="check_meal_entries_calories_non_negative"),
    )
