import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.seeds.seed_indian_foods import seed_indian_foods
from app.db.seeds.seed_ingredients import seed_ingredients
from app.models.profile import UserProfile
from app.schemas.nutrition import SafetyStatus
from app.schemas.recipe_generator import GeneratedIngredientRaw, GeneratedRecipeRaw
from app.services.ai_recipe_generator import (
    resolve_ingredient_in_catalog,
    validate_and_enrich_recipe,
)


class RecipeNutritionRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = SessionLocal()
        seed_ingredients(self.db)
        seed_indian_foods(self.db)

        self.veg_profile = UserProfile(
            id=1,
            user_id=1,
            age=28,
            height_cm=172.0,
            weight_kg=68.0,
            gender="male",
            dietary_preference="vegetarian",
            fitness_goal="muscle_gain",
            allergies=["peanut"],
            health_conditions=[],
            health_data_consent=True,
            onboarding_completed=True,
        )

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_1_palak_paneer_bhurji_partial_estimate_regression(self) -> None:
        """
        Regression test for the reported Palak Paneer Bhurji bug:
        Even with uncataloged Indian spices (Turmeric, Salt, Garam Masala), known catalog
        ingredients (Paneer, Palak/Spinach, Onion, Tomato, Ghee) MUST resolve accurately,
        never false-match Garam Masala -> Masala Dosa, and return real calculated partial macros!
        """
        # Ensure Garam Masala does NOT falsely match Masala Dosa!
        self.assertIsNone(resolve_ingredient_in_catalog("Garam Masala", self.db))
        self.assertIsNone(resolve_ingredient_in_catalog("Turmeric Powder", self.db))
        self.assertIsNone(resolve_ingredient_in_catalog("Salt", self.db))

        raw_recipe = GeneratedRecipeRaw(
            title="Healthy Palak Paneer Bhurji",
            description="Scrambled cottage cheese sautéed with fresh spinach and aromatics.",
            servings=2,
            prep_time_minutes=10,
            cook_time_minutes=15,
            ingredients=[
                GeneratedIngredientRaw(name="Crumbled Paneer", quantity=200.0, unit="g", preparation_state="cooked"),
                GeneratedIngredientRaw(name="Fresh Palak", quantity=2.0, unit="cups", preparation_state="raw"),
                GeneratedIngredientRaw(name="Red Onions, finely chopped", quantity=1.0, unit="piece", preparation_state="raw"),
                GeneratedIngredientRaw(name="Ripe Tomatoes", quantity=1.0, unit="piece", preparation_state="raw"),
                GeneratedIngredientRaw(name="Garlic", quantity=2.0, unit="cloves", preparation_state="raw"),
                GeneratedIngredientRaw(name="Ginger", quantity=1.0, unit="tsp", preparation_state="raw"),
                GeneratedIngredientRaw(name="Ghee", quantity=1.0, unit="tbsp", preparation_state="raw"),
                GeneratedIngredientRaw(name="Turmeric Powder", quantity=0.5, unit="tsp", preparation_state="raw"),
                GeneratedIngredientRaw(name="Garam Masala", quantity=0.5, unit="tsp", preparation_state="raw"),
                GeneratedIngredientRaw(name="Salt", quantity=0.5, unit="tsp", preparation_state="raw"),
            ],
            instructions=["Saute aromatics in ghee", "Add palak", "Fold in crumbled paneer and spices"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.veg_profile,
            db=self.db,
            ai_metadata={"model": "gemini-3.1-flash-lite"},
        )

        # 7 catalog ingredients + 3 unresolved spices
        self.assertEqual(resp.nutrition.verified_ingredient_count, 7)
        self.assertEqual(resp.nutrition.unresolved_ingredient_count, 3)
        self.assertEqual(len(resp.unresolved_ingredients), 3)
        self.assertTrue(resp.nutrition.is_partial)

        # Verify expected gram weights for Indian units and plurals:
        # 200g Paneer + 60g Spinach + 110g Onion + 123g Tomato + 6g Garlic + 2g Ginger + 13.5g Ghee = 514.5g
        self.assertAlmostEqual(resp.nutrition.total_weight_g, 514.5, places=1)

        # Strict completeness stays None while partial calculated subtotals + per-serving partial macros MUST be populated!
        self.assertIsNone(resp.nutrition.calories)
        self.assertIsNotNone(resp.nutrition.partial_per_serving_calories)
        self.assertGreater(resp.nutrition.partial_per_serving_calories, 300.0)
        self.assertGreater(resp.nutrition.partial_per_serving_protein, 18.0)
        self.assertGreater(resp.nutrition.partial_per_serving_carbs, 7.0)
        self.assertGreater(resp.nutrition.partial_per_serving_fat, 25.0)

        # Full-recipe partial must equal 2x per-serving
        self.assertAlmostEqual(
            resp.nutrition.partial_calories,
            resp.nutrition.partial_per_serving_calories * 2,
            places=1,
        )

    def test_2_idli_with_sambar_fully_verified_catalog_calculation(self) -> None:
        raw_recipe = GeneratedRecipeRaw(
            title="South Indian Idli with Sambar",
            description="Steamed idlis served with hot vegetable sambar.",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=15,
            ingredients=[
                GeneratedIngredientRaw(name="Idli", quantity=4.0, unit="pieces", preparation_state="cooked"),
                GeneratedIngredientRaw(name="Sambar", quantity=2.0, unit="katoris", preparation_state="cooked"),
            ],
            instructions=["Steam idlis", "Warm sambar and serve"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.veg_profile,
            db=self.db,
            ai_metadata={"model": "gemini-3.1-flash-lite"},
        )

        # 4 pieces Idli (180g) + 2 katoris Sambar (300g) = 480g
        self.assertEqual(resp.nutrition.verified_ingredient_count, 2)
        self.assertEqual(resp.nutrition.unresolved_ingredient_count, 0)
        self.assertFalse(resp.nutrition.is_partial)
        self.assertAlmostEqual(resp.nutrition.total_weight_g, 480.0, places=1)
        # Idli: 1.8 * 146 = 262.8; Sambar: 3.0 * 64 = 192.0 -> 454.8 total, 227.4 per serving
        self.assertAlmostEqual(resp.nutrition.calories, 454.8, places=1)
        self.assertAlmostEqual(resp.nutrition.per_serving_calories, 227.4, places=1)
        self.assertGreater(resp.nutrition.per_serving_protein, 8.5)
        self.assertEqual(resp.safety.safety_status, SafetyStatus.SAFE)
        self.assertTrue(resp.safety.is_safe)

    def test_3_masala_dosa_and_chutney(self) -> None:
        raw_recipe = GeneratedRecipeRaw(
            title="Crispy Masala Dosa Combo",
            description="Classic Masala Dosa with Coconut Chutney.",
            servings=1,
            prep_time_minutes=5,
            cook_time_minutes=10,
            ingredients=[
                GeneratedIngredientRaw(name="Masala Dosa", quantity=1.0, unit="piece", preparation_state="cooked"),
                GeneratedIngredientRaw(name="Coconut Chutney", quantity=1.0, unit="tbsp", preparation_state="cooked"),
            ],
            instructions=["Prepare dosa on hot tawa", "Serve with coconut chutney"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.veg_profile,
            db=self.db,
            ai_metadata={"model": "gemini-3.1-flash-lite"},
        )

        # 180g Masala Dosa + 18g Coconut Chutney = 198g
        self.assertEqual(resp.nutrition.verified_ingredient_count, 2)
        self.assertAlmostEqual(resp.nutrition.total_weight_g, 198.0, places=1)
        self.assertIsNotNone(resp.nutrition.per_serving_calories)
        # 1.8*192 + 0.18*195 = 345.6 + 35.1 = 380.7
        self.assertAlmostEqual(resp.nutrition.per_serving_calories, 380.7, places=1)

    def test_4_rice_with_dal_kg_and_cup_conversions(self) -> None:
        raw_recipe = GeneratedRecipeRaw(
            title="Homestyle Dal Chawal",
            description="Steamed white rice cooked with lentils.",
            servings=3,
            prep_time_minutes=10,
            cook_time_minutes=25,
            ingredients=[
                GeneratedIngredientRaw(name="White Rice", quantity=0.25, unit="kg", preparation_state="raw"),
                GeneratedIngredientRaw(name="Dal Tadka", quantity=2.0, unit="cups", preparation_state="cooked"),
                GeneratedIngredientRaw(name="Water", quantity=2.0, unit="cups", preparation_state="raw"),
            ],
            instructions=["Cook rice", "Simmer dal", "Serve hot"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.veg_profile,
            db=self.db,
            ai_metadata={"model": "gemini-3.1-flash-lite"},
        )

        # 250g rice + 480g dal + 480g water = 1210g, 0 unresolved ingredients
        self.assertEqual(len(resp.unresolved_ingredients), 0)
        self.assertAlmostEqual(resp.nutrition.total_weight_g, 1210.0, places=1)
        self.assertIsNotNone(resp.nutrition.calories)
        self.assertIsNotNone(resp.nutrition.per_serving_calories)
        self.assertIsNotNone(resp.nutrition.per_serving_protein)

    def test_5_recipe_with_unknown_ingredient_and_allergen_check(self) -> None:
        # Scenario A: Unknown exotic ingredient + cataloged Paneer -> Partial estimate + Peanut allergen still blocked!
        raw_recipe = GeneratedRecipeRaw(
            title="Fusion Peanut Paneer Bowl",
            description="Test allergen safety and unknown ingredient transparency.",
            servings=2,
            prep_time_minutes=5,
            cook_time_minutes=10,
            ingredients=[
                GeneratedIngredientRaw(name="Paneer", quantity=100.0, unit="g", preparation_state="raw"),
                GeneratedIngredientRaw(name="Peanuts", quantity=2.0, unit="tbsp", preparation_state="raw"),
                GeneratedIngredientRaw(name="Mystic Martian Spice", quantity=1.0, unit="tsp", preparation_state="raw"),
            ],
            instructions=["Mix and cook"],
        )

        resp = validate_and_enrich_recipe(
            raw_recipe=raw_recipe,
            user_profile=self.veg_profile,
            db=self.db,
            ai_metadata={"model": "gemini-3.1-flash-lite"},
        )

        self.assertEqual(resp.safety.safety_status, SafetyStatus.UNSAFE)
        self.assertFalse(resp.safety.is_safe)
        self.assertEqual(len(resp.safety.allergen_violations), 1)
        self.assertEqual(resp.nutrition.verified_ingredient_count, 2)
        self.assertEqual(resp.nutrition.unresolved_ingredient_count, 1)
        self.assertTrue(resp.nutrition.is_partial)
        self.assertIsNotNone(resp.nutrition.partial_per_serving_calories)

        # Scenario B: ALL unknown ingredients -> Unknown (None) cleanly preserved, never 0!
        all_unknown = GeneratedRecipeRaw(
            title="Alien Broth",
            description="Only unknown items",
            servings=1,
            prep_time_minutes=5,
            cook_time_minutes=5,
            ingredients=[
                GeneratedIngredientRaw(name="Alien Herb", quantity=1.0, unit="tbsp", preparation_state="raw"),
            ],
            instructions=["Steep"],
        )
        resp_unknown = validate_and_enrich_recipe(
            raw_recipe=all_unknown,
            user_profile=self.veg_profile,
            db=self.db,
            ai_metadata={"model": "gemini-3.1-flash-lite"},
        )
        self.assertEqual(resp_unknown.nutrition.verified_ingredient_count, 0)
        self.assertFalse(resp_unknown.nutrition.is_partial)
        self.assertIsNone(resp_unknown.nutrition.calories)
        self.assertIsNone(resp_unknown.nutrition.partial_per_serving_calories)


if __name__ == "__main__":
    unittest.main()
