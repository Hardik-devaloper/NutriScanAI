"""
Comprehensive tests for Work Unit 3: Complete Cloud Data Models & Offline-First Sync Endpoints.
Covers CRUD, idempotency, LWW conflict detection, soft deletion tombstones,
incremental pull & pagination, PR calculation, exercise history, cross-user isolation,
account deletion cleanup, and OpenAPI router registration.
"""

from datetime import date, datetime, timedelta, timezone
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import delete_account
from app.api.body_metrics import (
    create_custom_measure_def,
    delete_body_measurement,
    delete_bodyweight_log,
    get_body_progress,
    list_body_measurements,
    list_bodyweight_logs,
    list_custom_measure_defs,
    log_body_measurement,
    log_bodyweight,
    sync_body_measurements,
    sync_bodyweight_logs,
    sync_custom_measure_defs,
    update_body_measurement,
    update_bodyweight_log,
)
from app.api.diary import (
    create_diary_entry,
    delete_diary_entry,
    get_daily_summary,
    get_diary_entries,
    get_diary_history,
    pull_diary_changes,
    sync_diary_entries,
    update_diary_entry,
)
from app.api.kitchen import (
    create_grocery_item,
    create_pantry_item,
    delete_grocery_item,
    delete_pantry_item,
    get_kitchen_settings,
    list_grocery_items,
    list_pantry_items,
    sync_grocery_items,
    sync_pantry_items,
    update_grocery_item,
    update_kitchen_settings,
    update_pantry_item,
)
from app.api.planning import (
    create_meal_plan,
    delete_meal_plan,
    delete_progress_record,
    list_meal_plans,
    list_progress_records,
    sync_meal_plans,
    sync_progress_records,
    update_meal_plan,
    upsert_progress_record,
)
from app.api.recipes import (
    delete_saved_recipe,
    list_saved_recipes,
    pull_saved_recipe_changes,
    save_recipe,
    sync_saved_recipes,
)
from app.api.sync import pull_all_user_changes
from app.api.water import (
    delete_water_log,
    get_water_daily_summary,
    get_water_history,
    list_water_logs,
    log_water,
    pull_water_changes,
    sync_water_logs,
    update_water_log,
)
from app.api.workouts import (
    create_custom_exercise,
    create_workout_routine,
    create_workout_session,
    delete_custom_exercise,
    delete_workout_routine,
    delete_workout_session,
    get_exercise_history,
    get_workout_session,
    list_custom_exercises,
    list_personal_records,
    list_workout_routines,
    list_workout_sessions,
    sync_workout_routines,
    sync_workout_sessions,
    update_workout_routine,
    update_workout_session,
)
from app.core.security import hash_password
from app.db.base import Base
from app.main import app
from app.models.body_metrics import BodyweightLog, BodyMeasurement, CustomMeasurementDef
from app.models.food import Food, FoodPortion, MealEntry
from app.models.kitchen import GroceryItem, PantryItem, UserKitchenSettings
from app.models.planning import MealPlan, UserProgressRecord
from app.models.saved_recipe import SavedRecipe
from app.models.user import User
from app.models.water import WaterLog
from app.models.workout import (
    CustomExercise,
    PersonalRecord,
    WorkoutExercise,
    WorkoutRoutine,
    WorkoutSession,
    WorkoutSet,
)
from app.schemas.auth import DeleteAccountRequest
from app.schemas.body_metrics import (
    BodyMeasurementCreate,
    BodyMeasurementSyncItem,
    BodyMeasurementSyncRequest,
    BodyMeasurementUpdate,
    BodyweightCreate,
    BodyweightSyncItem,
    BodyweightSyncRequest,
    BodyweightUpdate,
    CustomMeasurementDefCreate,
    CustomMeasurementDefSyncItem,
    CustomMeasurementDefSyncRequest,
)
from app.schemas.diary import (
    MealEntryCreate,
    MealEntrySyncItem,
    MealEntrySyncRequest,
    MealEntryUpdate,
    MealType,
)
from app.schemas.kitchen import (
    GroceryItemCreate,
    GroceryItemSyncItem,
    GroceryItemSyncRequest,
    GroceryItemUpdate,
    KitchenSettingsUpdate,
    PantryItemCreate,
    PantryItemSyncItem,
    PantryItemSyncRequest,
    PantryItemUpdate,
)
from app.schemas.planning import (
    MealPlanCreate,
    MealPlanSyncItem,
    MealPlanSyncRequest,
    MealPlanUpdate,
    ProgressRecordCreate,
    ProgressRecordSyncItem,
    ProgressRecordSyncRequest,
)
from app.schemas.saved_recipe import SavedRecipeCreate, SavedRecipeSyncItem, SavedRecipeSyncRequest
from app.schemas.water import (
    WaterLogCreate,
    WaterLogSyncItem,
    WaterLogSyncRequest,
    WaterLogUpdate,
)
from app.schemas.workouts import (
    CustomExerciseCreate,
    WorkoutExercisePayload,
    WorkoutRoutineCreate,
    WorkoutRoutineSyncItem,
    WorkoutRoutineSyncRequest,
    WorkoutSessionCreate,
    WorkoutSessionSyncItem,
    WorkoutSessionSyncRequest,
    WorkoutSetPayload,
)


class TestCloudSyncModelsAndEndpoints(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = SessionLocal()

        self.user_a = User(
            email="athlete_a@nutriscan.app",
            full_name="Athlete A",
            password_hash=hash_password("StrongPass123!"),
            is_active=True,
        )
        self.user_b = User(
            email="athlete_b@nutriscan.app",
            full_name="Athlete B",
            password_hash=hash_password("StrongPass123!"),
            is_active=True,
        )
        self.db.add_all([self.user_a, self.user_b])
        self.db.flush()

        self.food_paneer = Food(
            name="Paneer Bhurji",
            category="Indian",
            dietary_type="veg",
            calories_per_100g=220.0,
            protein_per_100g=14.0,
            carbs_per_100g=4.0,
            fat_per_100g=16.0,
            data_confidence="verified",
        )
        self.db.add(self.food_paneer)
        self.db.flush()
        self.db.add(
            FoodPortion(
                food_id=self.food_paneer.id,
                unit_name="katori",
                gram_weight=120.0,
                is_default=True,
            )
        )
        self.db.commit()
        self.db.refresh(self.user_a)
        self.db.refresh(self.user_b)
        self.db.refresh(self.food_paneer)

    def tearDown(self) -> None:
        self.db.close()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    # ------------------------------------------------------------------
    # 1. Food Diary Extensions, Snacks Normalization & Batch Sync
    # ------------------------------------------------------------------

    def test_diary_sources_snacks_alias_idempotency_and_tombstones(self) -> None:
        today = date(2026, 12, 18)

        # Save recipe for user A
        recipe = save_recipe(
            SavedRecipeCreate(
                client_id="rec-paneer-1",
                title="High Protein Paneer Bowl",
                servings=2,
                nutrition={"calories": 480, "protein_g": 34, "carbs_g": 28, "fat_g": 22},
            ),
            current_user=self.user_a,
            db=self.db,
        )

        # Custom entry using Flutter "snacks" plural alias
        custom = create_diary_entry(
            MealEntryCreate(
                client_id="meal-custom-1",
                entry_source="custom",
                meal_type="snacks",
                food_name="Homemade Trail Mix",
                portion_unit="handful",
                portion_quantity=1.0,
                gram_weight_consumed=45.0,
                calories=240.0,
                protein=7.0,
                carbs=14.0,
                fat=18.0,
                extra_macros={"fe": 1.8, "ka": 210.0},
                date=today,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(custom.meal_type, "snack")
        self.assertEqual(custom.entry_source, "custom")
        self.assertEqual(custom.extra_macros, {"fe": 1.8, "ka": 210.0})

        # Idempotent retry with same client_id returns original without creating duplicate
        retry = create_diary_entry(
            MealEntryCreate(
                client_id="meal-custom-1",
                entry_source="custom",
                meal_type="snack",
                food_name="Homemade Trail Mix",
                calories=240.0,
                date=today,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(retry.id, custom.id)

        # Scanned food entry + Recipe-based meal entry
        scanned = create_diary_entry(
            MealEntryCreate(
                client_id="meal-scan-1",
                entry_source="scanned",
                meal_type="lunch",
                food_name="Grilled Chicken Salad",
                portion_unit="bowl",
                portion_quantity=1.0,
                gram_weight_consumed=300.0,
                calories=360.0,
                protein=38.0,
                carbs=15.0,
                fat=14.0,
                date=today,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(scanned.entry_source, "scanned")

        from_recipe = create_diary_entry(
            MealEntryCreate(
                client_id="meal-recipe-1",
                recipe_id=recipe.id,
                meal_type="dinner",
                portion_unit="serving",
                portion_quantity=1.0,
                date=today,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(from_recipe.entry_source, "recipe")
        self.assertEqual(from_recipe.calories, 480.0)
        self.assertEqual(from_recipe.protein, 34.0)

        # Cross-user isolation: User B cannot log User A's recipe
        with self.assertRaises(HTTPException) as ctx:
            create_diary_entry(
                MealEntryCreate(
                    recipe_id=recipe.id,
                    meal_type="dinner",
                    date=today,
                ),
                current_user=self.user_b,
                db=self.db,
            )
        self.assertEqual(ctx.exception.status_code, 404)

        # Direct update of custom entry
        updated = update_diary_entry(
            custom.id,
            MealEntryUpdate(calories=260.0, extra_macros={"fe": 2.1}),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(updated.calories, 260.0)
        self.assertEqual(updated.extra_macros, {"fe": 2.1})

        # Soft delete hides from active queries & summary, retains tombstone in changes pull
        delete_diary_entry(scanned.id, current_user=self.user_a, db=self.db)
        active = get_diary_entries(date=today, meal_type=None, current_user=self.user_a, db=self.db)
        self.assertEqual({e.client_id for e in active}, {"meal-custom-1", "meal-recipe-1"})
        summary = get_daily_summary(date=today, current_user=self.user_a, db=self.db)
        self.assertEqual(summary.calories.consumed, 740.0)  # 260 + 480

        changes = pull_diary_changes(
            since=None,
            include_deleted=True,
            limit=50,
            offset=0,
            current_user=self.user_a,
            db=self.db,
        )
        deleted_items = [x for x in changes.items if x.client_id == "meal-scan-1"]
        self.assertEqual(len(deleted_items), 1)
        self.assertIsNotNone(deleted_items[0].deleted_at)

        # Batch sync: newer write applies, stale timestamp triggers conflict
        future_ts = datetime.now(timezone.utc) + timedelta(minutes=5)
        stale_ts = datetime.now(timezone.utc) - timedelta(hours=2)
        sync_res = sync_diary_entries(
            MealEntrySyncRequest(
                items=[
                    MealEntrySyncItem(
                        client_id="meal-custom-1",
                        entry_source="custom",
                        meal_type="snack",
                        food_name="Updated Mix",
                        calories=300.0,
                        date=today,
                        updated_at=stale_ts,
                    ),
                    MealEntrySyncItem(
                        client_id="meal-batch-2",
                        entry_source="catalog",
                        food_id=self.food_paneer.id,
                        meal_type="breakfast",
                        portion_unit="katori",
                        portion_quantity=1.0,
                        date=today,
                        updated_at=future_ts,
                    ),
                ]
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(len(sync_res.conflicts), 1)
        self.assertEqual(sync_res.conflicts[0].client_id, "meal-custom-1")
        self.assertEqual(sync_res.created_count, 1)

        history = get_diary_history(
            start_date=today,
            end_date=today,
            meal_type=None,
            limit=10,
            offset=0,
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(len(history), 3)

    # ------------------------------------------------------------------
    # 2. Water Tracking
    # ------------------------------------------------------------------

    def test_water_crud_daily_summary_history_and_isolation(self) -> None:
        upsert_progress_record(
            ProgressRecordCreate(
                client_id="goals-1",
                record_type="nutrition_goals",
                payload={"waterMl": 3000, "kcal": 2400},
            ),
            current_user=self.user_a,
            db=self.db,
        )

        w1 = log_water(
            WaterLogCreate(
                client_id="w-1",
                logged_at=datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc),
                amount_ml=500,
                note="Morning glass",
            ),
            current_user=self.user_a,
            db=self.db,
        )
        log_water(
            WaterLogCreate(
                client_id="w-2",
                logged_at=datetime(2026, 12, 17, 14, 0, tzinfo=timezone.utc),
                amount_ml=750,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        log_water(
            WaterLogCreate(
                client_id="w-b-1",
                logged_at=datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc),
                amount_ml=900,
            ),
            current_user=self.user_b,
            db=self.db,
        )

        daily = get_water_daily_summary(date="2026-12-18", current_user=self.user_a, db=self.db)
        self.assertEqual(daily.total_ml, 500)
        self.assertEqual(daily.goal_ml, 3000)
        self.assertEqual(daily.entry_count, 1)

        updated = update_water_log(w1.id, WaterLogUpdate(amount_ml=600), current_user=self.user_a, db=self.db)
        self.assertEqual(updated.amount_ml, 600)

        history = get_water_history(
            start_date="2026-12-17",
            end_date="2026-12-18",
            days=30,
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0].date, "2026-12-18")
        self.assertEqual(history[0].total_ml, 600)

        # User B cannot update or delete User A's water log
        with self.assertRaises(HTTPException) as ctx:
            update_water_log(w1.id, WaterLogUpdate(amount_ml=100), current_user=self.user_b, db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)

        # Batch sync idempotency + tombstone
        ts = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
        sync1 = sync_water_logs(
            WaterLogSyncRequest(
                items=[
                    WaterLogSyncItem(client_id="w-sync-1", date="2026-12-18", amount_ml=350, updated_at=ts),
                ]
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(sync1.created_count, 1)
        sync2 = sync_water_logs(
            WaterLogSyncRequest(
                items=[
                    WaterLogSyncItem(client_id="w-sync-1", date="2026-12-18", amount_ml=350, updated_at=ts),
                ]
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(sync2.unchanged_count, 1)
        delete_water_log(w1.id, current_user=self.user_a, db=self.db)
        active = list_water_logs(
            date="2026-12-18",
            start_date=None,
            end_date=None,
            include_deleted=False,
            limit=50,
            offset=0,
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual([x.client_id for x in active], ["w-sync-1"])

    # ------------------------------------------------------------------
    # 3. Body Weight & Measurements
    # ------------------------------------------------------------------

    def test_bodyweight_measurements_and_custom_defs(self) -> None:
        bw1 = log_bodyweight(
            BodyweightCreate(
                client_id="bw-1",
                logged_at=datetime(2026, 12, 1, 7, 0, tzinfo=timezone.utc),
                weight_kg=80.0,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        log_bodyweight(
            BodyweightCreate(
                client_id="bw-2",
                logged_at=datetime(2026, 12, 18, 7, 0, tzinfo=timezone.utc),
                weight_kg=77.5,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        update_bodyweight_log(bw1.id, BodyweightUpdate(note="Start"), current_user=self.user_a, db=self.db)

        m1 = log_body_measurement(
            BodyMeasurementCreate(
                client_id="bm-arm-1",
                logged_at=datetime(2026, 12, 18, 7, 15, tzinfo=timezone.utc),
                metric_key="biceps",
                value=38.5,
                left_value=38.2,
                right_value=38.5,
                unit="cm",
            ),
            current_user=self.user_a,
            db=self.db,
        )
        update_body_measurement(m1.id, BodyMeasurementUpdate(pulse=64), current_user=self.user_a, db=self.db)
        create_custom_measure_def(
            CustomMeasurementDefCreate(client_id="cm-1", name="Forearm", unit="cm", is_length=True),
            current_user=self.user_a,
            db=self.db,
        )

        progress = get_body_progress(current_user=self.user_a, db=self.db)
        self.assertEqual(progress.starting_weight_kg, 80.0)
        self.assertEqual(progress.latest_weight_kg, 77.5)
        self.assertEqual(progress.weight_change_kg, -2.5)
        self.assertEqual(progress.metric_keys, ["biceps"])

        # User B isolation
        self.assertEqual(
            list_bodyweight_logs(
                start_date=None,
                end_date=None,
                limit=50,
                offset=0,
                current_user=self.user_b,
                db=self.db,
            ),
            [],
        )
        with self.assertRaises(HTTPException) as ctx:
            delete_body_measurement(m1.id, current_user=self.user_b, db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)

    # ------------------------------------------------------------------
    # 4. Workouts, Routines, Custom Exercises, PRs & History
    # ------------------------------------------------------------------

    def test_workouts_routines_prs_history_and_isolation(self) -> None:
        routine = create_workout_routine(
            WorkoutRoutineCreate(
                client_id="routine-push-1",
                name="Push Day A",
                group_name="PPL",
                config={
                    "exerciseIds": ["bench_press", "ohp"],
                    "sets": {"bench_press": [{"reps": 8, "weight": 80.0}]},
                    "rest": {"bench_press": 120},
                },
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(routine.config["exerciseIds"], ["bench_press", "ohp"])

        ce = create_custom_exercise(
            CustomExerciseCreate(
                client_id="custom-ex-1",
                name="Cable Chest Fly",
                primary_muscle="chest",
                secondary_muscles=["front_delts"],
                equipment="cable",
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(ce.secondary_muscles, ["front_delts"])

        sess = create_workout_session(
            WorkoutSessionCreate(
                client_id="sess-1",
                routine_client_id="routine-push-1",
                name="Push Morning",
                started_at=datetime(2026, 12, 18, 6, 30, tzinfo=timezone.utc),
                duration_sec=3200,
                hr_avg=132,
                hr_max=168,
                rating_stars=5,
                exercises=[
                    WorkoutExercisePayload(
                        client_id="ex-row-1",
                        exercise_key="bench_press",
                        exercise_name="Barbell Bench Press",
                        primary_muscle="chest",
                        sets=[
                            WorkoutSetPayload(reps=10, weight_kg=40.0, set_kind="warmup"),
                            WorkoutSetPayload(reps=8, weight_kg=80.0, set_kind="normal", rpe=8.0),
                            WorkoutSetPayload(reps=5, weight_kg=90.0, set_kind="normal", rpe=9.5),
                        ],
                    )
                ],
            ),
            current_user=self.user_a,
            db=self.db,
        )
        # Excludes warmup set (40*10) -> total_sets = 2, volume = 80*8 + 90*5 = 640 + 450 = 1090
        self.assertEqual(sess.total_sets, 2)
        self.assertEqual(sess.total_volume_kg, 1090.0)

        prs = list_personal_records(exercise_key="bench_press", current_user=self.user_a, db=self.db)
        self.assertEqual(len(prs), 1)
        self.assertEqual(prs[0].best_value, 90.0)
        self.assertEqual(prs[0].one_rm_kg, 105.0)  # 90 * (1 + 5/30)

        # Updating session lowers weight -> PR recomputes downward automatically
        updated_sess = update_workout_session(
            sess.id,
            WorkoutSessionCreate(
                client_id="sess-1",
                name="Push Corrected",
                started_at=datetime(2026, 12, 18, 6, 30, tzinfo=timezone.utc),
                duration_sec=3000,
                exercises=[
                    WorkoutExercisePayload(
                        client_id="ex-row-1",
                        exercise_key="bench_press",
                        exercise_name="Barbell Bench Press",
                        primary_muscle="chest",
                        sets=[WorkoutSetPayload(reps=6, weight_kg=85.0, set_kind="normal")],
                    )
                ],
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(updated_sess.total_volume_kg, 510.0)
        prs_after = list_personal_records(exercise_key="bench_press", current_user=self.user_a, db=self.db)
        self.assertEqual(prs_after[0].best_value, 85.0)

        # Exercise history for user A vs empty for user B
        hist_a = get_exercise_history("bench_press", limit=10, offset=0, current_user=self.user_a, db=self.db)
        self.assertEqual(len(hist_a), 1)
        self.assertEqual(hist_a[0].best_weight_kg, 85.0)
        self.assertEqual(
            get_exercise_history("bench_press", limit=10, offset=0, current_user=self.user_b, db=self.db),
            [],
        )

        # Delete session soft-deletes session and auto-PR tombstone
        delete_workout_session(sess.id, current_user=self.user_a, db=self.db)
        self.assertEqual(list_personal_records(exercise_key="bench_press", current_user=self.user_a, db=self.db), [])

        with self.assertRaises(HTTPException) as ctx:
            get_workout_session(sess.id, current_user=self.user_b, db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)

    # ------------------------------------------------------------------
    # 5. Pantry, Grocery & INR Budget Settings
    # ------------------------------------------------------------------

    def test_kitchen_pantry_grocery_budget_and_isolation(self) -> None:
        p1 = create_pantry_item(
            PantryItemCreate(
                client_id="pan-1",
                name="Rolled Oats",
                quantity=1.0,
                unit="kg",
                category="Grains",
                low_stock_threshold=1.5,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        update_pantry_item(p1.id, PantryItemUpdate(quantity=0.5), current_user=self.user_a, db=self.db)
        low_stock = list_pantry_items(
            category=None,
            low_stock_only=True,
            limit=50,
            offset=0,
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual([x.client_id for x in low_stock], ["pan-1"])

        g1 = create_grocery_item(
            GroceryItemCreate(
                client_id="gro-1",
                name="Greek Yogurt",
                quantity=2.0,
                unit="tub",
                estimated_cost_inr=320.0,
                purchased=False,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        g2 = create_grocery_item(
            GroceryItemCreate(
                client_id="gro-2",
                name="Paneer 200g",
                quantity=2.0,
                unit="pack",
                estimated_cost_inr=180.0,
                purchased=True,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        settings_res = update_kitchen_settings(
            KitchenSettingsUpdate(grocery_budget_inr=2000.0, currency="INR"),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(settings_res.total_estimated_cost_inr, 500.0)
        self.assertEqual(settings_res.purchased_cost_inr, 180.0)
        self.assertEqual(settings_res.remaining_budget_inr, 1500.0)

        with self.assertRaises(HTTPException) as ctx:
            update_grocery_item(g1.id, GroceryItemUpdate(purchased=True), current_user=self.user_b, db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)
        delete_grocery_item(g2.id, current_user=self.user_a, db=self.db)
        after_del = get_kitchen_settings(current_user=self.user_a, db=self.db)
        self.assertEqual(after_del.total_estimated_cost_inr, 320.0)

    # ------------------------------------------------------------------
    # 6. Meal Plans, Progress Records, Unified Pull Pagination & Cascade Delete
    # ------------------------------------------------------------------

    def test_meal_plans_unified_pull_pagination_and_account_deletion(self) -> None:
        mp = create_meal_plan(
            MealPlanCreate(
                client_id="mp-1",
                name="Cutting Breakfast",
                plan_type="saved_meal",
                items=[{"name": "Egg Whites", "kcal": 140}],
            ),
            current_user=self.user_a,
            db=self.db,
        )
        update_meal_plan(mp.id, MealPlanUpdate(notes="High protein"), current_user=self.user_a, db=self.db)

        # Seed multiple water logs for pagination check
        t0 = datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc)
        sync_water_logs(
            WaterLogSyncRequest(
                items=[
                    WaterLogSyncItem(
                        client_id=f"pg-w-{i}",
                        logged_at=t0 + timedelta(minutes=i),
                        date="2026-12-18",
                        amount_ml=250,
                        updated_at=t0 + timedelta(minutes=i),
                    )
                    for i in range(5)
                ]
            ),
            current_user=self.user_a,
            db=self.db,
        )

        page1 = pull_water_changes(
            since=None,
            include_deleted=True,
            limit=3,
            offset=0,
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(len(page1.items), 3)
        self.assertEqual(page1.total_matching, 5)
        self.assertTrue(page1.has_more)

        page2 = pull_water_changes(
            since=None,
            include_deleted=True,
            limit=3,
            offset=3,
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(len(page2.items), 2)
        self.assertFalse(page2.has_more)

        # Incremental pull with next_since returns 0 changes when nothing changed
        delta = pull_water_changes(
            since=page2.next_since,
            include_deleted=True,
            limit=50,
            offset=0,
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(len(delta.items), 0)

        # Unified pull returns User A's data across domains
        bundle_a = pull_all_user_changes(since=None, include_deleted=True, limit=50, current_user=self.user_a, db=self.db)
        self.assertEqual(len(bundle_a.water.items), 5)
        self.assertEqual(len(bundle_a.meal_plans.items), 1)

        # Put User B data too so we verify User A's delete_account doesn't touch User B
        log_water(WaterLogCreate(client_id="b-water", amount_ml=400), current_user=self.user_b, db=self.db)
        delete_account(
            DeleteAccountRequest(password="StrongPass123!", confirmation="DELETE"),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(self.db.scalars(select(WaterLog).where(WaterLog.user_id == self.user_a.id)).all(), [])
        self.assertEqual(self.db.scalars(select(MealPlan).where(MealPlan.user_id == self.user_a.id)).all(), [])
        self.assertEqual(len(self.db.scalars(select(WaterLog).where(WaterLog.user_id == self.user_b.id)).all()), 1)

    def test_work_unit_3_routes_registered_on_fastapi_app(self) -> None:
        paths = set(app.openapi()["paths"].keys())
        expected = {
            "/api/v1/diary/sync",
            "/api/v1/diary/changes",
            "/api/v1/diary/history",
            "/api/v1/recipes/saved/sync",
            "/api/v1/recipes/saved/changes",
            "/api/v1/water",
            "/api/v1/water/daily",
            "/api/v1/water/history",
            "/api/v1/water/sync",
            "/api/v1/water/changes",
            "/api/v1/body/weight",
            "/api/v1/body/weight/sync",
            "/api/v1/body/measurements",
            "/api/v1/body/measurements/sync",
            "/api/v1/body/custom-measures",
            "/api/v1/body/progress",
            "/api/v1/workouts/sessions",
            "/api/v1/workouts/sessions/sync",
            "/api/v1/workouts/routines",
            "/api/v1/workouts/routines/sync",
            "/api/v1/workouts/exercises/custom",
            "/api/v1/workouts/exercises/{exercise_key}/history",
            "/api/v1/workouts/prs",
            "/api/v1/kitchen/pantry",
            "/api/v1/kitchen/pantry/sync",
            "/api/v1/kitchen/grocery",
            "/api/v1/kitchen/grocery/sync",
            "/api/v1/kitchen/settings",
            "/api/v1/plans/meals",
            "/api/v1/plans/meals/sync",
            "/api/v1/plans/progress",
            "/api/v1/plans/progress/sync",
            "/api/v1/sync/pull",
        }
        missing = expected - paths
        self.assertEqual(missing, set(), f"Missing routes: {missing}")


if __name__ == "__main__":
    unittest.main()
