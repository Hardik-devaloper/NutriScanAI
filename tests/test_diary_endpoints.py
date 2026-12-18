import unittest
from datetime import date, datetime, timezone
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.diary import (
    create_diary_entry,
    delete_diary_entry,
    get_daily_summary,
    get_diary_entries,
    update_diary_entry,
)
from app.core.security import hash_password
from app.db.base import Base
from app.models.food import Food, FoodPortion, MealEntry
from app.models.profile import UserProfile
from app.models.user import User
from app.schemas.diary import MealEntryCreate, MealEntryUpdate, MealType
from app.schemas.profile import ActivityLevel, DietaryPreference, FitnessGoal, Gender


class TestDiaryEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        cls.TestingSessionLocal = sessionmaker(
            bind=cls.engine, autoflush=False, autocommit=False
        )
        Base.metadata.create_all(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db: Session = self.TestingSessionLocal()

        # Seed two distinct test users for isolation verification
        self.user_a = User(
            email="usera@nutriscan.ai",
            password_hash=hash_password("PassA123#"),
            full_name="User Alpha",
            is_active=True,
        )
        self.user_b = User(
            email="userb@nutriscan.ai",
            password_hash=hash_password("PassB123#"),
            full_name="User Beta",
            is_active=True,
        )
        self.db.add_all([self.user_a, self.user_b])
        self.db.flush()

        # Seed profile for user_a to test daily target calorie integration
        self.profile_a = UserProfile(
            user_id=self.user_a.id,
            age=30,
            height_cm=175.0,
            weight_kg=70.0,
            gender=Gender.MALE.value,
            dietary_preference=DietaryPreference.VEGETARIAN.value,
            activity_level=ActivityLevel.MODERATELY_ACTIVE.value,
            fitness_goal=FitnessGoal.MAINTENANCE.value,
            onboarding_completed=True,
        )
        self.db.add(self.profile_a)

        # Seed catalog foods: one complete, one with nullable micronutrients
        self.food_oats = Food(
            name="Rolled Oats",
            category="Grains",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=379.0,
            protein_per_100g=13.15,
            carbs_per_100g=67.7,
            fat_per_100g=6.52,
            fiber_per_100g=10.1,
            sugar_per_100g=0.99,
            sodium_mg_per_100g=6.0,
        )
        self.db.add(self.food_oats)
        self.db.flush()

        self.portion_oats_cup = FoodPortion(
            food_id=self.food_oats.id,
            unit_name="cup",
            gram_weight=80.0,
            description="1 cup rolled oats (80g)",
            is_default=True,
        )
        self.portion_oats_tbsp = FoodPortion(
            food_id=self.food_oats.id,
            unit_name="tbsp",
            gram_weight=10.0,
            description="1 tbsp rolled oats (10g)",
            is_default=False,
        )
        self.portion_oats_g = FoodPortion(
            food_id=self.food_oats.id,
            unit_name="g",
            gram_weight=1.0,
            description="1 gram",
            is_default=False,
        )
        self.db.add_all([self.portion_oats_cup, self.portion_oats_tbsp, self.portion_oats_g])

        self.food_oil = Food(
            name="Olive Oil",
            category="Oils",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=884.0,
            protein_per_100g=0.0,
            carbs_per_100g=0.0,
            fat_per_100g=100.0,
            fiber_per_100g=None,  # Nullable micronutrient
            sugar_per_100g=None,
            sodium_mg_per_100g=None,
        )
        self.db.add(self.food_oil)
        self.db.flush()

        self.portion_oil_tbsp = FoodPortion(
            food_id=self.food_oil.id,
            unit_name="tbsp",
            gram_weight=14.0,
            description="1 tbsp oil (14g)",
            is_default=True,
        )
        self.db.add(self.portion_oil_tbsp)
        self.db.commit()

        self.test_date = date(2026, 10, 19)

    def tearDown(self):
        self.db.rollback()
        self.db.query(MealEntry).delete()
        self.db.query(UserProfile).delete()
        self.db.query(FoodPortion).delete()
        self.db.query(Food).delete()
        self.db.query(User).delete()
        self.db.commit()
        self.db.close()

    def test_create_diary_entry_success(self):
        payload = MealEntryCreate(
            food_id=self.food_oats.id,
            meal_type=MealType.BREAKFAST,
            portion_unit="cup",
            portion_quantity=1.5,
            date=self.test_date,
        )
        entry = create_diary_entry(entry_in=payload, current_user=self.user_a, db=self.db)

        self.assertIsNotNone(entry.id)
        self.assertEqual(entry.user_id, self.user_a.id)
        self.assertEqual(entry.meal_type, "breakfast")
        self.assertEqual(entry.date, self.test_date)
        # 1.5 cups * 80g = 120.0g
        self.assertEqual(entry.gram_weight_consumed, 120.0)
        # 379 * 1.2 = 454.8
        self.assertEqual(entry.calories, 454.8)
        self.assertEqual(entry.protein, 15.78)
        self.assertEqual(entry.carbs, 81.24)
        self.assertEqual(entry.fat, 7.82)
        self.assertEqual(entry.fiber, 12.12)
        self.assertEqual(entry.portion_id, self.portion_oats_cup.id)
        self.assertEqual(entry.data_confidence, "verified")

    def test_create_diary_entry_preserves_nullable_micronutrients(self):
        payload = MealEntryCreate(
            food_id=self.food_oil.id,
            meal_type=MealType.LUNCH,
            portion_unit="tbsp",
            portion_quantity=1.0,
            date=self.test_date,
        )
        entry = create_diary_entry(entry_in=payload, current_user=self.user_a, db=self.db)
        self.assertIsNone(entry.fiber)
        self.assertIsNone(entry.sugar)
        self.assertIsNone(entry.sodium_mg)

    def test_create_diary_entry_nonexistent_food_fails(self):
        payload = MealEntryCreate(
            food_id=999999,
            meal_type=MealType.DINNER,
            portion_unit="g",
            portion_quantity=50.0,
        )
        with self.assertRaises(HTTPException) as cm:
            create_diary_entry(entry_in=payload, current_user=self.user_a, db=self.db)
        self.assertEqual(cm.exception.status_code, 404)

    def test_create_diary_entry_unsupported_unit_fails(self):
        payload = MealEntryCreate(
            food_id=self.food_oats.id,
            meal_type=MealType.SNACK,
            portion_unit="uncalibrated_bucket",
            portion_quantity=1.0,
        )
        with self.assertRaises(HTTPException) as cm:
            create_diary_entry(entry_in=payload, current_user=self.user_a, db=self.db)
        self.assertEqual(cm.exception.status_code, 422)

    def test_create_diary_entry_non_positive_quantity_fails(self):
        with self.assertRaises(ValidationError):
            MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.BREAKFAST,
                portion_unit="cup",
                portion_quantity=0.0,
            )

        with self.assertRaises(ValidationError):
            MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.BREAKFAST,
                portion_unit="cup",
                portion_quantity=-2.5,
            )

    def test_get_diary_entries_filtered_by_date_and_user(self):
        # Entry for user_a on test_date
        entry_a1 = create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.BREAKFAST,
                portion_unit="tbsp",
                portion_quantity=2.0,
                date=self.test_date,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        # Entry for user_a on different date
        other_date = date(2026, 10, 18)
        create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.DINNER,
                portion_unit="tbsp",
                portion_quantity=1.0,
                date=other_date,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        # Entry for user_b on test_date
        create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.LUNCH,
                portion_unit="cup",
                portion_quantity=1.0,
                date=self.test_date,
            ),
            current_user=self.user_b,
            db=self.db,
        )

        # Retrieve for user_a on test_date
        entries = get_diary_entries(date=self.test_date, current_user=self.user_a, db=self.db)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].id, entry_a1.id)

        # Retrieve for user_b on test_date
        entries_b = get_diary_entries(date=self.test_date, current_user=self.user_b, db=self.db)
        self.assertEqual(len(entries_b), 1)
        self.assertNotEqual(entries_b[0].id, entry_a1.id)

    def test_update_diary_entry_recalculates_nutrition(self):
        entry = create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.BREAKFAST,
                portion_unit="cup",
                portion_quantity=1.0,
                date=self.test_date,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(entry.gram_weight_consumed, 80.0)
        self.assertEqual(entry.calories, 303.2)

        # Update quantity to 2.0 cups (160.0g)
        updated = update_diary_entry(
            entry_id=entry.id,
            update_in=MealEntryUpdate(portion_quantity=2.0),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(updated.portion_quantity, 2.0)
        self.assertEqual(updated.gram_weight_consumed, 160.0)
        self.assertEqual(updated.calories, 606.4)
        self.assertEqual(updated.protein, 21.04)

        # Update meal_type to lunch
        updated_meal = update_diary_entry(
            entry_id=entry.id,
            update_in=MealEntryUpdate(meal_type=MealType.LUNCH),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(updated_meal.meal_type, "lunch")

    def test_cross_user_isolation_returns_404(self):
        # user_a creates an entry
        entry = create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.BREAKFAST,
                portion_unit="cup",
                portion_quantity=1.0,
                date=self.test_date,
            ),
            current_user=self.user_a,
            db=self.db,
        )

        # user_b attempts to update user_a's entry -> 404
        with self.assertRaises(HTTPException) as cm:
            update_diary_entry(
                entry_id=entry.id,
                update_in=MealEntryUpdate(portion_quantity=3.0),
                current_user=self.user_b,
                db=self.db,
            )
        self.assertEqual(cm.exception.status_code, 404)

        # user_b attempts to delete user_a's entry -> 404
        with self.assertRaises(HTTPException) as cm_del:
            delete_diary_entry(
                entry_id=entry.id,
                current_user=self.user_b,
                db=self.db,
            )
        self.assertEqual(cm_del.exception.status_code, 404)

    def test_delete_diary_entry_success(self):
        entry = create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.DINNER,
                portion_unit="tbsp",
                portion_quantity=2.0,
                date=self.test_date,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        res = delete_diary_entry(entry_id=entry.id, current_user=self.user_a, db=self.db)
        self.assertTrue(res["success"])

        # Confirm gone
        entries = get_diary_entries(date=self.test_date, current_user=self.user_a, db=self.db)
        self.assertEqual(len(entries), 0)

    def test_daily_summary_aggregation_and_profile_targets(self):
        # Breakfast: 1 cup oats (80g)
        create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oats.id,
                meal_type=MealType.BREAKFAST,
                portion_unit="cup",
                portion_quantity=1.0,
                date=self.test_date,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        # Lunch: 1 tbsp olive oil (14g, fiber=None)
        create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=self.food_oil.id,
                meal_type=MealType.LUNCH,
                portion_unit="tbsp",
                portion_quantity=1.0,
                date=self.test_date,
            ),
            current_user=self.user_a,
            db=self.db,
        )

        summary = get_daily_summary(date=self.test_date, current_user=self.user_a, db=self.db)
        self.assertEqual(summary.total_entries, 2)
        # 303.2 (oats) + 123.76 (oil) = 426.96
        self.assertEqual(summary.calories.consumed, 426.96)
        self.assertIsNotNone(summary.target_calories)
        self.assertGreater(summary.target_calories, 1500)
        self.assertEqual(summary.calories.target, summary.target_calories)
        self.assertAlmostEqual(summary.calories.remaining, summary.target_calories - 426.96, delta=0.1)

        # Micronutrient completeness tracking: fiber missing in oil
        fiber_summary = summary.micronutrients["fiber"]
        self.assertEqual(fiber_summary.known_subtotal, 8.08)  # 10.1 * 0.8
        self.assertFalse(fiber_summary.is_complete)
        self.assertEqual(fiber_summary.missing_count, 1)

        # Meal grouping
        self.assertEqual(len(summary.meals["breakfast"].items), 1)
        self.assertEqual(len(summary.meals["lunch"].items), 1)
        self.assertEqual(len(summary.meals["dinner"].items), 0)
        self.assertEqual(len(summary.meals["snack"].items), 0)
        self.assertEqual(summary.meals["dinner"].total_calories, 0.0)

    def test_daily_summary_empty_day_behavior(self):
        empty_date = date(2026, 10, 15)
        summary = get_daily_summary(date=empty_date, current_user=self.user_a, db=self.db)
        self.assertEqual(summary.total_entries, 0)
        self.assertEqual(summary.calories.consumed, 0.0)
        for mtype in ["breakfast", "lunch", "dinner", "snack"]:
            self.assertIn(mtype, summary.meals)
            self.assertEqual(summary.meals[mtype].total_calories, 0.0)
            self.assertEqual(len(summary.meals[mtype].items), 0)
