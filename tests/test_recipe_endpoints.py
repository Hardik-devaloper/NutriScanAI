import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, status
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.recipes import generate_recipe
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import hash_password
from app.db.base import Base
from app.models.food import Food, FoodPortion
from app.models.profile import UserProfile
from app.models.user import User
from app.schemas.recipe_generator import (
    GeneratedIngredientRaw,
    GeneratedRecipeRaw,
    RecipeGenerationRequest,
)
from app.services.ai_recipe_generator import (
    AIProviderUnavailableError,
    AITimeoutError,
)


class TestRecipeEndpoints(unittest.TestCase):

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
        limiter.reset()

        # Seed test user and profile
        self.test_user = User(
            id=1,
            email="chef@nutriscan.ai",
            password_hash=hash_password("ChefSecret123#"),
            full_name="Chef User",
            is_active=True,
        )
        self.db.add(self.test_user)
        self.db.commit()

        self.test_profile = UserProfile(
            user_id=self.test_user.id,
            age=28,
            height_cm=170.0,
            weight_kg=65.0,
            dietary_preference="vegetarian",
            fitness_goal="maintenance",
            activity_level="moderately_active",
            allergies=["dairy"],
            health_conditions=[],
            health_data_consent=True,
            onboarding_completed=True,
        )
        self.db.add(self.test_profile)

        # Seed catalog ingredient
        self.food_spinach = Food(
            name="Spinach",
            category="vegetables",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=23.0,
            protein_per_100g=2.86,
            carbs_per_100g=3.63,
            fat_per_100g=0.39,
            fiber_per_100g=2.2,
            sugar_per_100g=0.42,
            sodium_mg_per_100g=79.0,
        )
        self.db.add(self.food_spinach)
        self.db.commit()

        # Wire user profile relationship
        self.test_user.profile = self.test_profile

    def tearDown(self):
        self.db.query(UserProfile).delete()
        self.db.query(FoodPortion).delete()
        self.db.query(Food).delete()
        self.db.query(User).delete()
        self.db.commit()
        self.db.close()
        limiter.reset()

    @patch("app.api.recipes.get_ai_provider")
    def test_generate_recipe_success(self, mock_get_provider):
        mock_provider = AsyncMock()
        mock_recipe = GeneratedRecipeRaw(
            title="Fresh Garlic Spinach",
            description="Tender sauteed spinach with aromatic garlic.",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=8,
            ingredients=[
                GeneratedIngredientRaw(
                    name="Spinach",
                    quantity=200.0,
                    unit="g",
                    preparation_state="raw",
                )
            ],
            instructions=["Wash spinach", "Saute lightly with garlic and salt"],
        )
        mock_provider.generate_structured_recipe.return_value = (
            mock_recipe,
            {"provider": "gemini", "model": "gemini-2.5-flash", "latency_ms": 1100},
        )
        mock_get_provider.return_value = mock_provider

        req = RecipeGenerationRequest(
            available_ingredients=["spinach", "garlic"],
            target_servings=2,
            max_cooking_time_minutes=20,
        )

        response = asyncio.run(
            generate_recipe(
                recipe_request=req,
                current_user=self.test_user,
                db=self.db,
            )
        )

        self.assertEqual(response.title, "Fresh Garlic Spinach")
        self.assertEqual(response.servings, 2)
        self.assertEqual(len(response.ingredients), 1)
        self.assertTrue(response.ingredients[0].in_catalog)
        self.assertAlmostEqual(response.nutrition.calories, 46.0, places=1)  # 200g * 23 kcal
        self.assertTrue(response.safety.is_safe)
        self.assertEqual(response.ai_metadata["model"], "gemini-2.5-flash")

    @patch("app.api.recipes.get_ai_provider")
    def test_generate_recipe_rate_limiting(self, mock_get_provider):
        mock_provider = AsyncMock()
        mock_provider.generate_structured_recipe.return_value = (
            GeneratedRecipeRaw(
                title="Quick Salad",
                description="Salad",
                servings=1,
                prep_time_minutes=2,
                cook_time_minutes=0,
                ingredients=[GeneratedIngredientRaw(name="Spinach", quantity=50.0, unit="g")],
                instructions=["Toss and eat"],
            ),
            {"model": "gemini-2.5-flash"},
        )
        mock_get_provider.return_value = mock_provider

        req = RecipeGenerationRequest(available_ingredients=["spinach"])

        # Limit is 5 per minute
        for _ in range(5):
            res = asyncio.run(
                generate_recipe(
                    recipe_request=req,
                    current_user=self.test_user,
                    db=self.db,
                )
            )
            self.assertIsNotNone(res)

        # 6th request must raise 429 HTTPException
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(
                generate_recipe(
                    recipe_request=req,
                    current_user=self.test_user,
                    db=self.db,
                )
            )
        self.assertEqual(ctx.exception.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("rate limit exceeded", ctx.exception.detail.lower())

    @patch("app.api.recipes.get_ai_provider")
    def test_generate_recipe_provider_timeout_maps_to_504(self, mock_get_provider):
        mock_provider = AsyncMock()
        mock_provider.generate_structured_recipe.side_effect = AITimeoutError("Gemini timed out after 15 seconds")
        mock_get_provider.return_value = mock_provider

        req = RecipeGenerationRequest(available_ingredients=["spinach"])

        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(
                generate_recipe(
                    recipe_request=req,
                    current_user=self.test_user,
                    db=self.db,
                )
            )
        self.assertEqual(ctx.exception.status_code, status.HTTP_504_GATEWAY_TIMEOUT)
        self.assertIn("timed out", ctx.exception.detail.lower())

    @patch("app.api.recipes.get_ai_provider")
    def test_generate_recipe_provider_unavailable_maps_to_503(self, mock_get_provider):
        mock_provider = AsyncMock()
        mock_provider.generate_structured_recipe.side_effect = AIProviderUnavailableError("Gemini unavailable")
        mock_get_provider.return_value = mock_provider

        req = RecipeGenerationRequest(available_ingredients=["spinach"])

        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(
                generate_recipe(
                    recipe_request=req,
                    current_user=self.test_user,
                    db=self.db,
                )
            )
        self.assertEqual(ctx.exception.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)


if __name__ == "__main__":
    unittest.main()
