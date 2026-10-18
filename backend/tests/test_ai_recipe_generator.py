import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.config import settings
from app.models.food import Food, FoodPortion
from app.models.profile import UserProfile
from app.schemas.nutrition import SafetyStatus
from app.schemas.recipe_generator import (
    GeneratedIngredientRaw,
    GeneratedRecipeRaw,
    RecipeGenerationRequest,
)
from app.services.ai_recipe_generator import (
    AIConfigurationError,
    AIProviderUnavailableError,
    AIQuotaExceededError,
    AIResponseParseError,
    AITimeoutError,
    GeminiProvider,
    build_anonymized_prompt,
    validate_and_enrich_recipe,
)


class TestAIRecipeGenerator(unittest.TestCase):

    def setUp(self):
        self.profile = UserProfile(
            id=1,
            user_id=1,
            age=30,
            height_cm=175.0,
            weight_kg=70.0,
            gender="male",
            dietary_preference="vegetarian",
            fitness_goal="weight_loss",
            allergies=["dairy"],
            health_conditions=["Hypertension"],
            onboarding_completed=True,
        )

        self.portion_oats = FoodPortion(id=1, food_id=1, unit_name="1 cup (120g)", gram_weight=120.0)
        self.food_oats = Food(
            id=1,
            name="Rolled oats",
            category="cereal_grains",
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
            portions=[self.portion_oats],
        )

        self.food_ghee = Food(
            id=2,
            name="Ghee",
            category="fats_oils",
            dietary_type="vegetarian",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=900.0,
            protein_per_100g=0.0,
            carbs_per_100g=0.0,
            fat_per_100g=100.0,
            fiber_per_100g=None,
            sugar_per_100g=0.0,
            sodium_mg_per_100g=None,
            portions=[],
        )

        self.portion_tomato = FoodPortion(id=3, food_id=3, unit_name="medium tomato", gram_weight=123.0, is_default=True)
        self.food_tomato = Food(
            id=3,
            name="Tomato",
            category="Vegetables & Produce",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=18.0,
            protein_per_100g=0.88,
            carbs_per_100g=3.89,
            fat_per_100g=0.2,
            fiber_per_100g=1.2,
            sugar_per_100g=2.63,
            sodium_mg_per_100g=5.0,
            portions=[self.portion_tomato],
        )

    # 1. Privacy & Anonymization Tests
    def test_build_anonymized_prompt_data_minimization(self):
        req = RecipeGenerationRequest(
            available_ingredients=["spinach", "chickpeas", "tomatoes"],
            target_servings=2,
            max_cooking_time_minutes=30,
        )
        prompt, system_inst = build_anonymized_prompt(req, self.profile)

        # Confirm expected culinary parameters are present
        self.assertIn("spinach, chickpeas, tomatoes", prompt)
        self.assertIn("Target Servings: 2", prompt)
        self.assertIn("30 minutes", prompt)
        self.assertIn("vegetarian", system_inst)
        self.assertIn("['dairy']", system_inst)

        # Strict PII exclusion verification:
        # Zero names, emails, user IDs, ages, heights, weights, or medical records
        combined = prompt + " " + system_inst
        self.assertNotIn("user_id", combined)
        self.assertNotIn("175", combined, "Height in cm must never be sent to LLM")
        self.assertNotIn("70", combined, "Weight in kg must never be sent to LLM")
        self.assertNotIn("Hypertension", combined, "Medical diagnosis must never be sent to LLM")
        self.assertNotIn("30", prompt.split("Max Total Time")[0], "Age must never be sent to LLM")

    # 2. GeminiProvider Unit Tests
    def test_gemini_provider_missing_key_raises_configuration_error(self):
        with patch.object(settings, "gemini_api_key", None):
            provider = GeminiProvider(api_key=None)
            with self.assertRaises(AIConfigurationError) as ctx:
                import asyncio
                asyncio.run(provider.generate_structured_recipe("prompt", "system"))
            self.assertIn("Gemini API key is not configured", str(ctx.exception))

        # Explicitly empty key must also raise AIConfigurationError
        empty_provider = GeminiProvider(api_key="")
        with self.assertRaises(AIConfigurationError) as ctx:
            import asyncio
            asyncio.run(empty_provider.generate_structured_recipe("prompt", "system"))
        self.assertIn("Gemini API key is not configured", str(ctx.exception))

    @patch("app.services.ai_recipe_generator._send_gemini_request")
    def test_gemini_provider_success(self, mock_send):
        payload = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": json.dumps({
                                    "title": "Healthy Oats Bowl",
                                    "description": "A quick and energizing oats breakfast.",
                                    "servings": 2,
                                    "prep_time_minutes": 5,
                                    "cook_time_minutes": 10,
                                    "ingredients": [
                                        {
                                            "name": "Rolled oats",
                                            "quantity": 100.0,
                                            "unit": "g",
                                            "preparation_state": "raw",
                                            "is_available": True,
                                            "is_pantry_staple": False,
                                            "is_missing": False,
                                        }
                                    ],
                                    "instructions": ["Boil water", "Add oats", "Simmer and serve"],
                                    "pantry_staples_used": [],
                                    "missing_ingredients": [],
                                })
                            }
                        ]
                    }
                }
            ]
        }
        mock_send.return_value = (200, json.dumps(payload).encode("utf-8"))

        provider = GeminiProvider(api_key="test_key", model_name="gemini-2.5-flash")
        import asyncio
        recipe, metadata = asyncio.run(
            provider.generate_structured_recipe("prompt", "system")
        )

        self.assertEqual(recipe.title, "Healthy Oats Bowl")
        self.assertEqual(len(recipe.ingredients), 1)
        self.assertEqual(metadata["model"], "gemini-2.5-flash")

    @patch("app.services.ai_recipe_generator._send_gemini_request")
    def test_gemini_provider_malformed_json_raises_parse_error(self, mock_send):
        payload = {
            "candidates": [
                {"content": {"parts": [{"text": "not valid json { missing"}]}}
            ]
        }
        mock_send.return_value = (200, json.dumps(payload).encode("utf-8"))

        provider = GeminiProvider(api_key="test_key")
        import asyncio
        with self.assertRaises(AIResponseParseError):
            asyncio.run(provider.generate_structured_recipe("prompt", "system"))

    @patch("app.services.ai_recipe_generator._send_gemini_request")
    def test_gemini_provider_quota_exceeded_raises_quota_error(self, mock_send):
        mock_send.return_value = (429, b"quota exceeded")

        provider = GeminiProvider(api_key="test_key")
        import asyncio
        with self.assertRaises(AIQuotaExceededError):
            asyncio.run(provider.generate_structured_recipe("prompt", "system"))

    @patch("app.services.ai_recipe_generator._send_gemini_request")
    def test_gemini_provider_server_error_raises_unavailable(self, mock_send):
        mock_send.return_value = (503, b"service unavailable")

        provider = GeminiProvider(api_key="test_key")
        import asyncio
        with self.assertRaises(AIProviderUnavailableError):
            asyncio.run(provider.generate_structured_recipe("prompt", "system"))

    @patch("app.services.ai_recipe_generator._send_gemini_request")
    def test_gemini_provider_timeout_raises_timeout_error(self, mock_send):
        mock_send.side_effect = AITimeoutError("Gemini timed out after 15 seconds")

        provider = GeminiProvider(api_key="test_key")
        import asyncio
        with self.assertRaises(AITimeoutError):
            asyncio.run(provider.generate_structured_recipe("prompt", "system"))

    # 3. Dual-Phase Backend Validation Tests (Checkpoint C Integration)
    def test_validate_and_enrich_recipe_verified_catalog(self):
        mock_db = MagicMock()
        # Mock finding oats in db
        mock_db.scalar.return_value = self.food_oats

        raw_recipe = GeneratedRecipeRaw(
            title="Warm Oatmeal",
            description="Classic oats",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=10,
            ingredients=[
                GeneratedIngredientRaw(
                    name="Rolled oats",
                    quantity=100.0,
                    unit="g",
                    preparation_state="raw",
                )
            ],
            instructions=["Boil water and stir"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-2.5-flash"},
        )

        self.assertEqual(resp.title, "Warm Oatmeal")
        self.assertEqual(len(resp.ingredients), 1)
        self.assertTrue(resp.ingredients[0].in_catalog)
        self.assertEqual(resp.ingredients[0].food_id, 1)
        self.assertEqual(resp.ingredients[0].gram_weight, 100.0)
        self.assertEqual(resp.nutrition.calories, 379.0)
        self.assertEqual(resp.safety.safety_status, SafetyStatus.SAFE)
        self.assertTrue(resp.safety.is_safe)

    def test_validate_and_enrich_recipe_detects_ai_allergen_hallucination(self):
        # Scenario: User is allergic to Dairy.
        # AI hallucinated and included 'Ghee' in the recipe!
        mock_db = MagicMock()
        mock_db.scalar.return_value = self.food_ghee

        raw_recipe = GeneratedRecipeRaw(
            title="Ghee Roasted Vegetables",
            description="Veggies cooked with ghee",
            servings=1,
            prep_time_minutes=5,
            cook_time_minutes=10,
            ingredients=[
                GeneratedIngredientRaw(
                    name="Ghee",
                    quantity=15.0,
                    unit="g",
                    preparation_state="raw",
                )
            ],
            instructions=["Melt ghee and saute"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,  # user has allergy: ['dairy']
            db=mock_db,
            ai_metadata={"model": "gemini-2.5-flash"},
        )

        # Backend Checkpoint C must catch this violation and mark recipe UNSAFE!
        self.assertEqual(resp.safety.safety_status, SafetyStatus.UNSAFE)
        self.assertFalse(resp.safety.is_safe, "Recipe containing declared allergen MUST fail closed!")
        self.assertEqual(len(resp.safety.allergen_violations), 1)
        self.assertEqual(resp.safety.allergen_violations[0].detected_allergen, "dairy")
        # Check revalidated safe substitutions proposed
        self.assertTrue(len(resp.safety.safe_substitutions) > 0)

    def test_validate_and_enrich_recipe_uncataloged_ingredient_fails_closed(self):
        # Scenario: AI generated an uncataloged exotic ingredient
        mock_db = MagicMock()
        mock_db.scalar.return_value = None  # Not in catalog

        raw_recipe = GeneratedRecipeRaw(
            title="Exotic Salad",
            description="Salad with wild herbs",
            servings=1,
            prep_time_minutes=5,
            cook_time_minutes=0,
            ingredients=[
                GeneratedIngredientRaw(
                    name="Exotic Forest Berry",
                    quantity=50.0,
                    unit="g",
                )
            ],
            instructions=["Mix together"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-2.5-flash"},
        )

        self.assertFalse(resp.ingredients[0].in_catalog)
        self.assertIsNone(resp.ingredients[0].food_id)
        self.assertTrue(len(resp.unresolved_ingredients) > 0)
        # Fails closed on unresolved safety data!
        self.assertEqual(resp.safety.safety_status, SafetyStatus.UNRESOLVED)
        self.assertFalse(resp.safety.is_safe)

    def test_validate_and_enrich_recipe_tomato_piece_normalization(self):
        """Verify that a whole tomato with unit 'pieces' normalizes to 246g (2x123g) as verified."""
        mock_db = MagicMock()
        mock_db.scalar.return_value = self.food_tomato

        raw_recipe = GeneratedRecipeRaw(
            title="Fresh Tomato Salad",
            description="Simple salad",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=0,
            ingredients=[
                GeneratedIngredientRaw(
                    name="Tomato",
                    quantity=2.0,
                    unit="pieces",
                    preparation_state="raw",
                )
            ],
            instructions=["Slice and serve"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-flash-lite-latest"},
        )

        self.assertEqual(len(resp.ingredients), 1)
        ing = resp.ingredients[0]
        self.assertEqual(ing.name, "Tomato")
        self.assertEqual(ing.gram_weight, 246.0, "2 pieces of medium tomato must equal 246g (not 10g!)")
        self.assertEqual(ing.data_confidence, "verified")
        self.assertTrue(ing.in_catalog)
        self.assertEqual(len(resp.unresolved_ingredients), 0)
        self.assertEqual(resp.safety.safety_status, SafetyStatus.SAFE)
        self.assertTrue(resp.safety.is_safe)

    def test_validate_and_enrich_recipe_uncalibrated_portion_unit_fails_closed(self):
        """When an ingredient has an uncalibrated unit (e.g. 'bucket'), it must be marked unresolved, estimated, and fail closed."""
        mock_db = MagicMock()
        mock_db.scalar.return_value = self.food_tomato

        raw_recipe = GeneratedRecipeRaw(
            title="Bucket of Tomatoes",
            description="Bulk tomato dish",
            servings=4,
            prep_time_minutes=5,
            cook_time_minutes=10,
            ingredients=[
                GeneratedIngredientRaw(
                    name="Tomato",
                    quantity=1.0,
                    unit="bucket",
                    preparation_state="raw",
                )
            ],
            instructions=["Cook tomatoes"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-flash-lite-latest"},
        )

        self.assertEqual(len(resp.ingredients), 1)
        ing = resp.ingredients[0]
        self.assertIsNone(ing.gram_weight, "Gram weight must be None when portion unit cannot be calibrated")
        self.assertEqual(ing.data_confidence, "estimated", "Uncalibrated portion unit must be estimated, never verified")
        self.assertTrue(len(resp.unresolved_ingredients) > 0, "Must record uncalibrated portion in unresolved_ingredients")
        self.assertIn("could not be calibrated", resp.unresolved_ingredients[0])
        # Safety must fail closed!
        self.assertEqual(resp.safety.safety_status, SafetyStatus.UNRESOLVED)
        self.assertFalse(resp.safety.is_safe, "Recipe with unresolved portion unit must fail closed")

    def test_uncalibrated_spices_do_not_get_30g_or_fake_calories(self):
        """Regression test: Salt (1 tsp), Garam masala (1 tsp), and Turmeric (0.5 tsp)
        must NOT get arbitrary 30g fallbacks or fake calories/macros.
        Their gram_weight must be None, macros must be 0.0, and safety must fail closed."""
        mock_db = MagicMock()
        mock_db.scalar.return_value = None  # None of these spices are in USDA DB

        raw_recipe = GeneratedRecipeRaw(
            title="Spiced Dish",
            description="Dish with culinary spices",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=15,
            ingredients=[
                GeneratedIngredientRaw(name="Salt", quantity=1.0, unit="teaspoon", preparation_state="raw"),
                GeneratedIngredientRaw(name="Garam masala", quantity=1.0, unit="teaspoon", preparation_state="raw"),
                GeneratedIngredientRaw(name="Turmeric powder", quantity=0.5, unit="teaspoon", preparation_state="raw"),
            ],
            instructions=["Mix spices and cook"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-flash-lite-latest"},
        )

        self.assertEqual(len(resp.ingredients), 3)
        for ing in resp.ingredients:
            self.assertIsNone(
                ing.gram_weight,
                f"Ingredient '{ing.name}' must NOT have arbitrary 30g fallback; gram_weight must be None"
            )
            self.assertFalse(ing.in_catalog)
            self.assertEqual(ing.data_confidence, "estimated")

        # Calories and macros must NOT be inflated with fake values, nor falsely claimed as 0.0!
        # Because nutrients are unknown, total calories and macros must be None (preserving null).
        self.assertIsNone(resp.nutrition.calories, "Calories must be None when all ingredient nutrients are unknown")
        self.assertIsNone(resp.nutrition.protein)
        self.assertIsNone(resp.nutrition.carbs)
        self.assertIsNone(resp.nutrition.fat)
        self.assertFalse(resp.nutrition.calories_completeness.is_complete)
        self.assertEqual(resp.nutrition.calories_completeness.missing_count, 3)
        self.assertEqual(resp.nutrition.total_weight_g, 0.0, "Total weight must not include uncalibrated spices")
        self.assertEqual(resp.nutrition.data_confidence, "estimated")

        # Unresolved ingredients must report all 3 spices
        self.assertEqual(len(resp.unresolved_ingredients), 3)
        for unres in resp.unresolved_ingredients:
            self.assertIn("has no verified calibration", unres)

        # Safety must fail closed!
        self.assertEqual(resp.safety.safety_status, SafetyStatus.UNRESOLVED)
        self.assertFalse(resp.safety.is_safe, "Recipe with uncataloged uncalibrated spices must fail closed")

    def test_water_volume_density_conversion_and_zero_macros(self):
        """Regression test: Water (150 ml) converts via documented density (1.00 g/ml) to 150g,
        but must have 0 kcal, 0g protein, 0g carbs, and 0g fat (never 120 kcal or 18g carbs)."""
        mock_db = MagicMock()
        mock_db.scalar.return_value = None  # Water is uncataloged

        raw_recipe = GeneratedRecipeRaw(
            title="Hydration Step",
            description="Water addition",
            servings=1,
            prep_time_minutes=1,
            cook_time_minutes=0,
            ingredients=[
                GeneratedIngredientRaw(name="Water", quantity=150.0, unit="ml", preparation_state="raw"),
            ],
            instructions=["Add water"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-flash-lite-latest"},
        )

        self.assertEqual(len(resp.ingredients), 1)
        ing = resp.ingredients[0]
        self.assertEqual(ing.gram_weight, 150.0, "150 ml water with 1.00 g/ml density must convert to 150.0g")
        self.assertEqual(resp.nutrition.total_weight_g, 150.0)

        # Pure water has verified 0.0 nutrients
        self.assertEqual(resp.nutrition.calories, 0.0, "Water must have 0.0 calories, never 120.0 kcal")
        self.assertEqual(resp.nutrition.protein, 0.0, "Water must have 0.0g protein, never 4.5g")
        self.assertEqual(resp.nutrition.carbs, 0.0, "Water must have 0.0g carbs, never 18.0g")
        self.assertEqual(resp.nutrition.fat, 0.0, "Water must have 0.0g fat, never 3.0g")
        self.assertTrue(resp.nutrition.calories_completeness.is_complete)

    def test_catalog_ingredient_unknown_teaspoon_unit_fails_closed(self):
        """Regression test: When a catalog ingredient (e.g. Onion) is requested in an uncalibrated unit
        such as 'teaspoon' (which is not in Onion's catalog portions), it must NOT fall back to 30g.
        gram_weight must be None, it must be logged in unresolved_ingredients, and fail closed."""
        portion_onion = FoodPortion(id=10, food_id=4, unit_name="medium onion", gram_weight=110.0, is_default=True)
        food_onion = Food(
            id=4,
            name="Onion",
            category="Vegetables & Produce",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=40.0,
            protein_per_100g=1.1,
            carbs_per_100g=9.34,
            fat_per_100g=0.1,
            portions=[portion_onion],
        )

        mock_db = MagicMock()
        mock_db.scalar.return_value = food_onion

        raw_recipe = GeneratedRecipeRaw(
            title="Teaspoon of Onion Dish",
            description="Dish with onion in teaspoons",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=10,
            ingredients=[
                GeneratedIngredientRaw(name="Onion", quantity=1.0, unit="teaspoon", preparation_state="raw"),
            ],
            instructions=["Cook onion"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-flash-lite-latest"},
        )

        self.assertEqual(len(resp.ingredients), 1)
        ing = resp.ingredients[0]
        self.assertIsNone(ing.gram_weight, "Uncalibrated teaspoon unit for Onion must NOT be assigned 30g; gram_weight must be None")
        self.assertTrue(ing.in_catalog)
        self.assertEqual(ing.data_confidence, "estimated")

        # Unknown macros must be None, not 0.0
        self.assertIsNone(resp.nutrition.calories, "Calories must be None when portion cannot be calibrated")
        self.assertIsNone(resp.nutrition.protein)
        self.assertIsNone(resp.nutrition.carbs)
        self.assertIsNone(resp.nutrition.fat)
        self.assertFalse(resp.nutrition.calories_completeness.is_complete)

        self.assertTrue(len(resp.unresolved_ingredients) > 0)
        self.assertIn("could not be calibrated", resp.unresolved_ingredients[0])

        self.assertEqual(resp.safety.safety_status, SafetyStatus.UNRESOLVED)
        self.assertFalse(resp.safety.is_safe, "Recipe with uncalibrated portion unit on catalog food must fail closed")

    def test_partial_nutrition_preserves_known_subtotals_and_fails_verified_confidence(self):
        """When a recipe contains both verified catalog ingredients and uncataloged/uncalibrated items:
        1. Known nutrient subtotals from catalog foods are strictly preserved in completeness metadata.
        2. Incomplete totals evaluate to None (null) rather than falsely certified numbers or zeros.
        3. Data confidence remains 'estimated', never 'calculated' or 'verified'.
        4. Safety fails closed (UNRESOLVED, is_safe = False)."""
        mock_db = MagicMock()
        mock_db.scalar.return_value = self.food_oats

        raw_recipe = GeneratedRecipeRaw(
            title="Oatmeal with Pinch of Salt",
            description="Oats seasoned with salt",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=5,
            ingredients=[
                GeneratedIngredientRaw(name="Rolled oats", quantity=100.0, unit="g", preparation_state="raw"),
                GeneratedIngredientRaw(name="Salt", quantity=1.0, unit="pinch", preparation_state="raw"),
            ],
            instructions=["Cook oats, add pinch of salt"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.profile,
            db=mock_db,
            ai_metadata={"model": "gemini-flash-lite-latest"},
        )

        # Oats is catalog verified; Salt is uncataloged
        self.assertTrue(resp.ingredients[0].in_catalog)
        self.assertEqual(resp.ingredients[0].gram_weight, 100.0)

        # Incomplete macro totals evaluate to None (never 0.0 or falsely certified complete)
        self.assertIsNone(resp.nutrition.calories, "Total calories must be None when any ingredient is unknown")
        self.assertIsNone(resp.nutrition.per_serving_calories)
        self.assertFalse(resp.nutrition.calories_completeness.is_complete)

        # Verified oats nutrition is preserved in known_subtotal!
        self.assertEqual(resp.nutrition.calories_completeness.known_subtotal, 379.0)
        self.assertEqual(resp.nutrition.protein_completeness.known_subtotal, 13.15)
        self.assertEqual(resp.nutrition.carbs_completeness.known_subtotal, 67.7)
        self.assertEqual(resp.nutrition.fat_completeness.known_subtotal, 6.52)

        # Data confidence must be estimated, never verified or calculated
        self.assertEqual(resp.nutrition.data_confidence, "estimated")
        self.assertEqual(resp.safety.safety_status, SafetyStatus.UNRESOLVED)
        self.assertFalse(resp.safety.is_safe)


if __name__ == "__main__":
    unittest.main()
