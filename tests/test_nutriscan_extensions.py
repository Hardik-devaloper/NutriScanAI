import asyncio
import base64
import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.diary import create_diary_entry
from app.api.foods import create_custom_food, list_custom_foods, search_foods
from app.api.profile import create_my_profile
from app.api.recipes import delete_saved_recipe, list_saved_recipes, save_recipe
from app.api.coach import chat_with_coach
from app.api.scanner import analyze_food_photo
from app.core.config import settings
from app.db.base import Base
from app.db.seeds.seed_indian_foods import seed_indian_foods
from app.db.seeds.seed_ingredients import seed_ingredients
from app.models.food import Food
from app.models.user import User
from app.schemas.coach import CoachChatRequest
from app.schemas.diary import MealEntryCreate, MealType
from app.schemas.food import CustomFoodCreate
from app.schemas.profile import ActivityLevel, DietaryPreference, FitnessGoal, Gender, ProfileCreateRequest
from app.schemas.saved_recipe import SavedRecipeCreate
from app.schemas.scanner import ScannerAnalyzeRequest


class NutriScanExtensionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = self.SessionLocal()

        seed_ingredients(self.db)
        seed_indian_foods(self.db)

        self.user_a = User(
            email="user_a@nutriscan.ai",
            password_hash="hashed_password_placeholder",
            full_name="Aarav Test",
        )
        self.user_b = User(
            email="user_b@nutriscan.ai",
            password_hash="hashed_password_placeholder",
            full_name="Diya Test",
        )
        self.db.add_all([self.user_a, self.user_b])
        self.db.commit()
        self.db.refresh(self.user_a)
        self.db.refresh(self.user_b)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_seed_indian_foods_idempotent_and_preserves_unknown_nulls(self) -> None:
        second = seed_indian_foods(self.db)
        self.assertEqual(second.foods_inserted, 0)
        self.assertGreaterEqual(second.foods_skipped_identical, 25)

        items = search_foods(q="Idli", limit=10, db=self.db)
        self.assertGreaterEqual(len(items), 1)
        idli = items[0]
        self.assertEqual(idli.data_source, "ICMR_NIN_CURATED")
        self.assertIsNone(idli.sugar_per_100g)
        self.assertGreaterEqual(len(idli.portions), 1)

        vegan_indian = search_foods(q="Dosa", dietary_type="vegan", limit=10, db=self.db)
        self.assertTrue(any("Dosa" in item.name for item in vegan_indian))

    def test_custom_food_create_list_and_null_nutrients(self) -> None:
        created = create_custom_food(
            payload=CustomFoodCreate(
                name="Homemade Ragi Dosa",
                category="South Indian Breakfast",
                dietary_type="vegan",
                calories_per_100g=175.0,
                protein_per_100g=5.2,
                carbs_per_100g=31.0,
                fat_per_100g=3.1,
                serving_unit_name="dosa",
                serving_gram_weight=90.0,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(created.data_source, "USER_CUSTOM")
        self.assertIsNone(created.fiber_per_100g)
        self.assertEqual(created.created_by_user_id, self.user_a.id)

        listed_a = list_custom_foods(current_user=self.user_a, db=self.db)
        listed_b = list_custom_foods(current_user=self.user_b, db=self.db)
        self.assertEqual(len(listed_a), 1)
        self.assertEqual(len(listed_b), 0)

    def test_saved_recipes_crud_user_scoped(self) -> None:
        created = save_recipe(
            payload=SavedRecipeCreate(
                title="High-Protein Moong Paneer Bowl",
                servings=2,
                cuisine="Indian",
                ingredients=[{"name": "Paneer", "quantity": 100, "unit": "g"}],
                instructions=["Saute paneer lightly", "Toss with moong sprouts"],
                nutrition={"per_serving_macros": {"calories": 320, "protein": 22}},
                safety={"allergen_free": True},
                nutrition_explanation="Balanced vegetarian protein.",
                estimated_cost_inr="INR 95",
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.assertEqual(created.user_id, self.user_a.id)

        self.assertEqual(len(list_saved_recipes(current_user=self.user_a, db=self.db)), 1)
        self.assertEqual(len(list_saved_recipes(current_user=self.user_b, db=self.db)), 0)

        with self.assertRaises(HTTPException) as ctx:
            delete_saved_recipe(recipe_id=created.id, current_user=self.user_b, db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)

        delete_saved_recipe(recipe_id=created.id, current_user=self.user_a, db=self.db)
        self.assertEqual(len(list_saved_recipes(current_user=self.user_a, db=self.db)), 0)

    def test_coach_chat_uses_profile_and_diary_context(self) -> None:
        create_my_profile(
            request=ProfileCreateRequest(
                age=26,
                height_cm=175.0,
                weight_kg=72.0,
                gender=Gender.MALE,
                activity_level=ActivityLevel.MODERATELY_ACTIVE,
                dietary_preference=DietaryPreference.VEGETARIAN,
                allergies=["peanut"],
                health_data_consent=True,
                fitness_goal=FitnessGoal.MUSCLE_GAIN,
            ),
            current_user=self.user_a,
            db=self.db,
        )
        self.db.refresh(self.user_a)

        idli = self.db.scalar(select(Food).where(Food.source_code == "IND-SI-001"))
        self.assertIsNotNone(idli)
        create_diary_entry(
            entry_in=MealEntryCreate(
                food_id=idli.id,
                meal_type=MealType.BREAKFAST,
                portion_quantity=2,
                portion_unit="piece",
            ),
            current_user=self.user_a,
            db=self.db,
        )

        mock_gemini_body = json.dumps(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "reply": "You have calories remaining. Try Moong Dal Chilla or Palak Paneer without peanuts.",
                                            "suggested_followups": [
                                                "Give a 25g protein dinner",
                                                "Suggest South Indian snacks",
                                            ],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
        ).encode("utf-8")

        with patch.object(settings, "gemini_api_key", "test-key"), patch(
            "app.services.ai_coach._send_gemini_request", return_value=(200, mock_gemini_body)
        ) as mock_send:
            res = asyncio.run(
                chat_with_coach(
                    request=CoachChatRequest(
                        message="What should I eat for lunch?",
                        water_ml_today=1200,
                    ),
                    current_user=self.user_a,
                    db=self.db,
                )
            )
        self.assertTrue(res.used_profile_context)
        self.assertTrue(res.used_diary_context)
        self.assertIn("Moong Dal Chilla", res.reply)
        sent_payload = mock_send.call_args[0][1].decode("utf-8")
        self.assertIn("vegetarian", sent_payload)
        self.assertIn("peanut", sent_payload)
        self.assertNotIn("user_a@nutriscan.ai", sent_payload)

    def test_scanner_analyze_resolves_catalog_and_flags_estimates(self) -> None:
        tiny_png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32).decode("ascii")
        mock_gemini_body = json.dumps(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "dish_summary": "Plate with paneer and chutney",
                                            "items": [
                                                {
                                                    "food_name": "Paneer (Indian Cottage Cheese, Raw)",
                                                    "estimated_serving_label": "100g cubes",
                                                    "estimated_grams": 100.0,
                                                    "estimated_calories": 250.0,
                                                    "estimated_protein_g": 18.0,
                                                    "estimated_carbs_g": 3.0,
                                                    "estimated_fat_g": 20.0,
                                                },
                                                {
                                                    "food_name": "Mystery Tamarind Dip",
                                                    "estimated_serving_label": "2 tbsp",
                                                    "estimated_grams": 30.0,
                                                    "estimated_calories": 45.0,
                                                    "estimated_protein_g": 0.5,
                                                    "estimated_carbs_g": 10.0,
                                                    "estimated_fat_g": 0.2,
                                                },
                                            ],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
        ).encode("utf-8")

        with patch.object(settings, "gemini_api_key", "test-key"), patch(
            "app.api.scanner._send_gemini_request", return_value=(200, mock_gemini_body)
        ):
            res = asyncio.run(
                analyze_food_photo(
                    request=ScannerAnalyzeRequest(
                        image_base64=tiny_png,
                        mime_type="image/png",
                    ),
                    current_user=self.user_a,
                    db=self.db,
                )
            )
        self.assertEqual(len(res.items), 2)
        self.assertTrue(res.items[0].in_catalog)
        self.assertEqual(res.items[0].data_confidence, "verified")
        self.assertFalse(res.items[1].in_catalog)
        self.assertEqual(res.items[1].data_confidence, "estimated")
