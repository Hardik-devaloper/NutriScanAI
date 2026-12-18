"""Cloud workout, routine, custom exercise, and personal record models preserving GymMane structures."""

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
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class WorkoutSession(Base):
    """Logged workout session mirroring GymMane LoggedSession."""

    __tablename__ = "workout_sessions"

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
    routine_client_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    date: Mapped[str] = mapped_column(String(10), nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hr_avg: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hr_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sleep_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    energy_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rating_stars: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    strain: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_deload: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    route_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_volume_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_sets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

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
    exercises: Mapped[list["WorkoutExercise"]] = relationship(
        "WorkoutExercise",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="WorkoutExercise.order_index",
    )

    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_workout_sessions_user_client"),
        Index("ix_workout_sessions_user_date", "user_id", "date"),
        Index("ix_workout_sessions_user_updated", "user_id", "updated_at"),
        CheckConstraint("duration_sec >= 0", name="check_workout_sessions_duration_non_negative"),
    )


class WorkoutExercise(Base):
    """Exercise performed within a logged workout session mirroring GymMane LoggedExercise."""

    __tablename__ = "workout_exercises"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("workout_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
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
    exercise_key: Mapped[str] = mapped_column(String(100), nullable=False)
    exercise_name: Mapped[str] = mapped_column(String(160), nullable=False)
    primary_muscle: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incline: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    calories: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    session: Mapped["WorkoutSession"] = relationship("WorkoutSession", back_populates="exercises")
    sets: Mapped[list["WorkoutSet"]] = relationship(
        "WorkoutSet",
        back_populates="workout_exercise",
        cascade="all, delete-orphan",
        order_by="WorkoutSet.set_index",
    )

    __table_args__ = (
        UniqueConstraint("session_id", "client_id", name="uq_workout_exercises_session_client"),
        Index("ix_workout_exercises_user_key", "user_id", "exercise_key"),
    )


class WorkoutSet(Base):
    """Individual set inside a workout exercise mirroring GymMane LoggedSet."""

    __tablename__ = "workout_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workout_exercise_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("workout_exercises.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    set_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    set_kind: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)
    rpe: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_sec: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    distance_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    left_reps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    right_reps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    workout_exercise: Mapped["WorkoutExercise"] = relationship("WorkoutExercise", back_populates="sets")

    __table_args__ = (
        CheckConstraint("reps >= 0", name="check_workout_sets_reps_non_negative"),
        CheckConstraint("weight_kg >= 0", name="check_workout_sets_weight_non_negative"),
    )


class WorkoutRoutine(Base):
    """User workout routine mirroring GymMane Routine."""

    __tablename__ = "workout_routines"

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
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    group_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    color_hex: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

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
        UniqueConstraint("user_id", "client_id", name="uq_workout_routines_user_client"),
        Index("ix_workout_routines_user_updated", "user_id", "updated_at"),
    )


class CustomExercise(Base):
    """User-defined custom exercise mirroring GymMane Exercise."""

    __tablename__ = "custom_exercises"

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
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    primary_muscle: Mapped[str] = mapped_column(String(64), nullable=False)
    secondary_muscles_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    equipment: Mapped[str] = mapped_column(String(64), default="bodyweight", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="intermediate", nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="repsWeight", nullable=False)
    kind: Mapped[str] = mapped_column(String(32), default="strength", nullable=False)
    steps_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    aliases_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    art: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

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
        UniqueConstraint("user_id", "client_id", name="uq_custom_exercises_user_client"),
        Index("ix_custom_exercises_user_updated", "user_id", "updated_at"),
    )


class PersonalRecord(Base):
    """Per-user exercise personal record mirroring GymMane PersonalRecord."""

    __tablename__ = "personal_records"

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
    exercise_key: Mapped[str] = mapped_column(String(100), nullable=False)
    exercise_name: Mapped[str] = mapped_column(String(160), nullable=False)
    pr_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    best_value: Mapped[float] = mapped_column(Float, nullable=False)
    one_rm_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    achieved_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    source_session_client_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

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
        UniqueConstraint("user_id", "client_id", name="uq_personal_records_user_client"),
        Index("ix_personal_records_user_ex", "user_id", "exercise_key", "pr_kind"),
        Index("ix_personal_records_user_updated", "user_id", "updated_at"),
    )
