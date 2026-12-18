"""Pydantic schemas for cloud workouts, routines, custom exercises, and personal records."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

SetKindLiteral = Literal["normal", "warmup", "drop", "failure", "restPause", "cluster"]
PrKindLiteral = Literal["weight", "distance", "time", "reps"]


class WorkoutSetPayload(BaseModel):
    reps: int = Field(0, ge=0, le=10000)
    weight_kg: float = Field(0.0, ge=0, le=5000)
    set_kind: SetKindLiteral = "normal"
    rpe: Optional[float] = Field(None, ge=1.0, le=10.0)
    duration_sec: Optional[int] = Field(None, ge=0, le=86400)
    distance_km: Optional[float] = Field(None, ge=0, le=1000)
    note: Optional[str] = Field(None, max_length=255)
    left_reps: Optional[int] = Field(None, ge=0, le=10000)
    right_reps: Optional[int] = Field(None, ge=0, le=10000)


class WorkoutSetResponse(WorkoutSetPayload):
    id: int
    set_index: int


class WorkoutExercisePayload(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    exercise_key: str = Field(..., min_length=1, max_length=100)
    exercise_name: str = Field(..., min_length=1, max_length=160)
    primary_muscle: str = Field("", max_length=64)
    order_index: Optional[int] = Field(None, ge=0)
    incline: Optional[float] = Field(None, ge=-20, le=60)
    calories: Optional[float] = Field(None, ge=0, le=20000)
    sets: list[WorkoutSetPayload] = Field(default_factory=list)


class WorkoutExerciseResponse(BaseModel):
    id: int
    client_id: str
    exercise_key: str
    exercise_name: str
    primary_muscle: str
    order_index: int
    incline: Optional[float] = None
    calories: Optional[float] = None
    sets: list[WorkoutSetResponse] = Field(default_factory=list)


class WorkoutSessionCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    routine_client_id: Optional[str] = Field(None, max_length=64)
    name: Optional[str] = Field(None, max_length=160)
    started_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    duration_sec: int = Field(0, ge=0, le=86400)
    hr_avg: Optional[int] = Field(None, ge=20, le=260)
    hr_max: Optional[int] = Field(None, ge=20, le=260)
    sleep_hours: Optional[float] = Field(None, ge=0, le=24)
    energy_level: Optional[int] = Field(None, ge=1, le=10)
    rating_stars: Optional[int] = Field(None, ge=1, le=5)
    strain: Optional[float] = Field(None, ge=0, le=100)
    is_deload: bool = False
    route: Optional[list[dict[str, Any]]] = None
    exercises: list[WorkoutExercisePayload] = Field(default_factory=list)
    recalculate_prs: bool = True


class WorkoutSessionSyncItem(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=64)
    routine_client_id: Optional[str] = Field(None, max_length=64)
    name: Optional[str] = Field(None, max_length=160)
    started_at: Optional[datetime] = None
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    duration_sec: int = Field(0, ge=0, le=86400)
    hr_avg: Optional[int] = Field(None, ge=20, le=260)
    hr_max: Optional[int] = Field(None, ge=20, le=260)
    sleep_hours: Optional[float] = Field(None, ge=0, le=24)
    energy_level: Optional[int] = Field(None, ge=1, le=10)
    rating_stars: Optional[int] = Field(None, ge=1, le=5)
    strain: Optional[float] = Field(None, ge=0, le=100)
    is_deload: bool = False
    route: Optional[list[dict[str, Any]]] = None
    exercises: list[WorkoutExercisePayload] = Field(default_factory=list)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class WorkoutSessionSyncRequest(BaseModel):
    items: list[WorkoutSessionSyncItem] = Field(default_factory=list, max_length=200)
    recalculate_prs: bool = True


class WorkoutSessionResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    routine_client_id: Optional[str] = None
    name: Optional[str] = None
    started_at: datetime
    date: str
    duration_sec: int
    hr_avg: Optional[int] = None
    hr_max: Optional[int] = None
    sleep_hours: Optional[float] = None
    energy_level: Optional[int] = None
    rating_stars: Optional[int] = None
    strain: Optional[float] = None
    is_deload: bool
    route: Optional[list[dict[str, Any]]] = None
    total_volume_kg: float
    total_sets: int
    exercises: list[WorkoutExerciseResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class WorkoutRoutineCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=160)
    group_name: Optional[str] = Field(None, max_length=100)
    color_hex: Optional[str] = Field(None, max_length=24)
    archived: bool = False
    config: dict[str, Any] = Field(default_factory=dict)


class WorkoutRoutineSyncItem(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=160)
    group_name: Optional[str] = Field(None, max_length=100)
    color_hex: Optional[str] = Field(None, max_length=24)
    archived: bool = False
    config: dict[str, Any] = Field(default_factory=dict)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class WorkoutRoutineSyncRequest(BaseModel):
    items: list[WorkoutRoutineSyncItem] = Field(default_factory=list, max_length=200)


class WorkoutRoutineResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    name: str
    group_name: Optional[str] = None
    color_hex: Optional[str] = None
    archived: bool
    config: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class CustomExerciseCreate(BaseModel):
    client_id: Optional[str] = Field(None, min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=160)
    primary_muscle: str = Field(..., min_length=1, max_length=64)
    secondary_muscles: list[str] = Field(default_factory=list)
    equipment: str = Field("bodyweight", max_length=64)
    difficulty: str = Field("intermediate", max_length=32)
    mode: str = Field("repsWeight", max_length=32)
    kind: str = Field("strength", max_length=32)
    steps: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    art: Optional[str] = Field(None, max_length=120)


class CustomExerciseSyncItem(CustomExerciseCreate):
    client_id: str = Field(..., min_length=1, max_length=64)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class CustomExerciseSyncRequest(BaseModel):
    items: list[CustomExerciseSyncItem] = Field(default_factory=list, max_length=200)


class CustomExerciseResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    name: str
    primary_muscle: str
    secondary_muscles: list[str] = Field(default_factory=list)
    equipment: str
    difficulty: str
    mode: str
    kind: str
    steps: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    art: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class PersonalRecordSyncItem(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=64)
    exercise_key: str = Field(..., min_length=1, max_length=100)
    exercise_name: str = Field(..., min_length=1, max_length=160)
    pr_kind: PrKindLiteral = "weight"
    best_value: float = Field(..., ge=0)
    one_rm_kg: Optional[float] = Field(None, ge=0)
    achieved_at: Optional[datetime] = None
    source_session_client_id: Optional[str] = Field(None, max_length=64)
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class PersonalRecordSyncRequest(BaseModel):
    items: list[PersonalRecordSyncItem] = Field(default_factory=list, max_length=500)


class PersonalRecordResponse(BaseModel):
    id: int
    user_id: int
    client_id: str
    exercise_key: str
    exercise_name: str
    pr_kind: str
    best_value: float
    one_rm_kg: Optional[float] = None
    achieved_at: datetime
    source_session_client_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class ExerciseHistoryEntry(BaseModel):
    session_client_id: str
    session_name: Optional[str] = None
    date: str
    started_at: datetime
    exercise_key: str
    exercise_name: str
    best_weight_kg: float
    best_reps: int
    best_one_rm_kg: float
    total_volume_kg: float
    sets: list[WorkoutSetResponse] = Field(default_factory=list)
