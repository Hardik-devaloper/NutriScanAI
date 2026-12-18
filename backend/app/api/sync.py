"""Unified multi-domain delta pull endpoint for initial sign-in hydration and background sync."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.body_metrics import (
    serialize_custom_measure_def,
    serialize_measurement,
    serialize_weight_log,
)
from app.api.dependencies import get_current_user
from app.api.diary import serialize_meal_entry
from app.api.kitchen import (
    build_kitchen_settings_response,
    serialize_grocery_item,
    serialize_pantry_item,
)
from app.api.planning import serialize_meal_plan, serialize_progress_record
from app.api.recipes import _to_saved_recipe_item
from app.api.water import serialize_water_log
from app.api.workouts import (
    _session_options,
    serialize_custom_exercise,
    serialize_pr,
    serialize_routine,
    serialize_workout_session,
)
from app.db.session import get_db
from app.models.body_metrics import BodyweightLog, BodyMeasurement, CustomMeasurementDef
from app.models.food import MealEntry
from app.models.kitchen import GroceryItem, PantryItem
from app.models.planning import MealPlan, UserProgressRecord
from app.models.saved_recipe import SavedRecipe
from app.models.user import User
from app.models.water import WaterLog
from app.models.workout import (
    CustomExercise,
    PersonalRecord,
    WorkoutRoutine,
    WorkoutSession,
)
from app.schemas.body_metrics import (
    BodyMeasurementResponse,
    BodyweightResponse,
    CustomMeasurementDefResponse,
)
from app.schemas.diary import MealEntryResponse
from app.schemas.kitchen import GroceryItemResponse, KitchenSettingsResponse, PantryItemResponse
from app.schemas.planning import MealPlanResponse, ProgressRecordResponse
from app.schemas.saved_recipe import SavedRecipeItem
from app.schemas.sync import SyncPullResponse
from app.schemas.water import WaterLogResponse
from app.schemas.workouts import (
    CustomExerciseResponse,
    PersonalRecordResponse,
    WorkoutRoutineResponse,
    WorkoutSessionResponse,
)
from app.services.sync_engine import run_incremental_pull

router = APIRouter(
    prefix="/api/v1/sync",
    tags=["sync"],
)


class UnifiedSyncPullResponse(BaseModel):
    server_time: datetime
    diary: SyncPullResponse[MealEntryResponse]
    water: SyncPullResponse[WaterLogResponse]
    bodyweight: SyncPullResponse[BodyweightResponse]
    measurements: SyncPullResponse[BodyMeasurementResponse]
    custom_measures: SyncPullResponse[CustomMeasurementDefResponse]
    workout_sessions: SyncPullResponse[WorkoutSessionResponse]
    workout_routines: SyncPullResponse[WorkoutRoutineResponse]
    custom_exercises: SyncPullResponse[CustomExerciseResponse]
    personal_records: SyncPullResponse[PersonalRecordResponse]
    pantry_items: SyncPullResponse[PantryItemResponse]
    grocery_items: SyncPullResponse[GroceryItemResponse]
    kitchen_settings: KitchenSettingsResponse
    saved_recipes: SyncPullResponse[SavedRecipeItem]
    meal_plans: SyncPullResponse[MealPlanResponse]
    progress_records: SyncPullResponse[ProgressRecordResponse]


@router.get("/pull", response_model=UnifiedSyncPullResponse)
def pull_all_user_changes(
    since: Optional[datetime] = Query(None, description="Fetch records updated at or after this UTC timestamp"),
    include_deleted: bool = True,
    limit: int = Query(200, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch paginated delta changes across every synced nutrition & fitness domain for current_user."""
    uid = current_user.id
    return UnifiedSyncPullResponse(
        server_time=datetime.now(timezone.utc),
        diary=run_incremental_pull(
            db=db,
            model=MealEntry,
            user_id=uid,
            serialize_fn=serialize_meal_entry,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        water=run_incremental_pull(
            db=db,
            model=WaterLog,
            user_id=uid,
            serialize_fn=serialize_water_log,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        bodyweight=run_incremental_pull(
            db=db,
            model=BodyweightLog,
            user_id=uid,
            serialize_fn=serialize_weight_log,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        measurements=run_incremental_pull(
            db=db,
            model=BodyMeasurement,
            user_id=uid,
            serialize_fn=serialize_measurement,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        custom_measures=run_incremental_pull(
            db=db,
            model=CustomMeasurementDef,
            user_id=uid,
            serialize_fn=serialize_custom_measure_def,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        workout_sessions=run_incremental_pull(
            db=db,
            model=WorkoutSession,
            user_id=uid,
            serialize_fn=serialize_workout_session,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
            query_options=_session_options(),
        ),
        workout_routines=run_incremental_pull(
            db=db,
            model=WorkoutRoutine,
            user_id=uid,
            serialize_fn=serialize_routine,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        custom_exercises=run_incremental_pull(
            db=db,
            model=CustomExercise,
            user_id=uid,
            serialize_fn=serialize_custom_exercise,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        personal_records=run_incremental_pull(
            db=db,
            model=PersonalRecord,
            user_id=uid,
            serialize_fn=serialize_pr,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        pantry_items=run_incremental_pull(
            db=db,
            model=PantryItem,
            user_id=uid,
            serialize_fn=serialize_pantry_item,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        grocery_items=run_incremental_pull(
            db=db,
            model=GroceryItem,
            user_id=uid,
            serialize_fn=serialize_grocery_item,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        kitchen_settings=build_kitchen_settings_response(db, uid),
        saved_recipes=run_incremental_pull(
            db=db,
            model=SavedRecipe,
            user_id=uid,
            serialize_fn=_to_saved_recipe_item,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        meal_plans=run_incremental_pull(
            db=db,
            model=MealPlan,
            user_id=uid,
            serialize_fn=serialize_meal_plan,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
        progress_records=run_incremental_pull(
            db=db,
            model=UserProgressRecord,
            user_id=uid,
            serialize_fn=serialize_progress_record,
            since=since,
            include_deleted=include_deleted,
            limit=limit,
        ),
    )
