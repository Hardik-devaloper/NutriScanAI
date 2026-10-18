import unittest
from unittest.mock import MagicMock

from app.models.food import Food, FoodPortion
from app.schemas.nutrition import (
    DataConfidence,
    IngredientNutrientBreakdown,
    RecipeNutritionSummary,
)
from app.services.nutrition_calculator import (
    convert_portion_to_grams,
    calculate_ingredient_nutrition,
    calculate_recipe_nutrition,
    lookup_density,
)


class TestNutritionCalculator(unittest.TestCase):

    def setUp(self):
        # Sample mocked FoodPortions
        self.portion_cup = FoodPortion(id=1, food_id=1, unit_name="1 cup (120g)", gram_weight=120.0)
        self.portion_tbsp = FoodPortion(id=2, food_id=1, unit_name="1 tbsp (15g)", gram_weight=15.0)

        # Sample verified Food with all nutrients known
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
            portions=[self.portion_cup, self.portion_tbsp],
        )

        # Food with unknown fiber and sodium (NULL)
        self.food_oil = Food(
            id=2,
            name="Olive oil",
            category="fats_oils",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=884.0,
            protein_per_100g=0.0,
            carbs_per_100g=0.0,
            fat_per_100g=100.0,
            fiber_per_100g=None,  # Unknown / not applicable
            sugar_per_100g=0.0,
            sodium_mg_per_100g=None,  # Unknown
            portions=[],
        )

        # Tomato portions with default medium portion
        self.portions_tomato = [
            FoodPortion(id=3, food_id=3, unit_name="medium tomato", gram_weight=123.0, is_default=True),
            FoodPortion(id=4, food_id=3, unit_name="small tomato", gram_weight=91.0, is_default=False),
            FoodPortion(id=5, food_id=3, unit_name="slice", gram_weight=20.0, is_default=False),
            FoodPortion(id=6, food_id=3, unit_name="g", gram_weight=1.0, is_default=False),
        ]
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
            portions=self.portions_tomato,
        )

        # Onion portions with default medium portion
        self.portions_onion = [
            FoodPortion(id=7, food_id=4, unit_name="medium onion", gram_weight=110.0, is_default=True),
            FoodPortion(id=8, food_id=4, unit_name="small onion", gram_weight=70.0, is_default=False),
            FoodPortion(id=9, food_id=4, unit_name="tablespoon chopped", gram_weight=10.0, is_default=False),
            FoodPortion(id=10, food_id=4, unit_name="g", gram_weight=1.0, is_default=False),
        ]
        self.food_onion = Food(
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
            fiber_per_100g=1.7,
            sugar_per_100g=4.24,
            sodium_mg_per_100g=4.0,
            portions=self.portions_onion,
        )

        # Non-produce food (Whole wheat flour) lacking whole-item portions
        self.portions_flour = [
            FoodPortion(id=11, food_id=5, unit_name="katori", gram_weight=100.0, is_default=True),
            FoodPortion(id=12, food_id=5, unit_name="cup", gram_weight=120.0, is_default=False),
            FoodPortion(id=13, food_id=5, unit_name="g", gram_weight=1.0, is_default=False),
        ]
        self.food_flour = Food(
            id=5,
            name="Whole Wheat Flour",
            category="Grains & Flours",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=340.0,
            protein_per_100g=13.21,
            carbs_per_100g=71.97,
            fat_per_100g=2.5,
            portions=self.portions_flour,
        )

        # Food with ambiguous whole portions (different weights, no default, no medium)
        self.portions_ambiguous = [
            FoodPortion(id=14, food_id=6, unit_name="small loaf", gram_weight=150.0, is_default=False),
            FoodPortion(id=15, food_id=6, unit_name="large loaf", gram_weight=450.0, is_default=False),
        ]

    # 1. Portions and conversions tests
    def test_convert_portion_grams_direct(self):
        w1 = convert_portion_to_grams("Any Food", 150.0, "g")
        w2 = convert_portion_to_grams("Any Food", 75.5, "grams")
        w3 = convert_portion_to_grams("Any Food", 20.0, "gram")
        self.assertEqual(w1, 150.0)
        self.assertEqual(w2, 75.5)
        self.assertEqual(w3, 20.0)

    def test_convert_portion_ml_with_documented_density(self):
        # Milk density: 1.03
        w_milk = convert_portion_to_grams("Whole milk", 200.0, "ml")
        self.assertAlmostEqual(w_milk, 206.0, places=2)

        # Ghee density: 0.90
        w_ghee = convert_portion_to_grams("Ghee", 50.0, "ml")
        self.assertAlmostEqual(w_ghee, 45.0, places=2)

        # Olive oil density: 0.92
        w_oil = convert_portion_to_grams("Olive oil", 10.0, "ml")
        self.assertAlmostEqual(w_oil, 9.2, places=2)

    def test_convert_portion_ml_without_documented_density_raises(self):
        # Undocumented liquid should fail closed and NOT assume 1 ml = 1 g
        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams("Exotic fruit nectar", 100.0, "ml")
        self.assertIn("no documented density available", str(ctx.exception))
        self.assertIn("Millilitres cannot be assumed to equal grams", str(ctx.exception))

    def test_reject_zero_or_negative_quantity(self):
        with self.assertRaises(ValueError):
            convert_portion_to_grams("Rolled oats", 0.0, "g")
        with self.assertRaises(ValueError):
            convert_portion_to_grams("Rolled oats", -5.0, "g")

    def test_catalog_portion_matching(self):
        weight = convert_portion_to_grams(
            "Rolled oats", 2.0, "1 cup (120g)", portions=self.food_oats.portions
        )
        self.assertEqual(weight, 240.0)

    def test_unknown_portion_unit_raises(self):
        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams(
                "Rolled oats", 1.0, "handful", portions=self.food_oats.portions
            )
        self.assertIn("Unknown or uncalibrated portion unit", str(ctx.exception))

    def test_convert_portion_tomato_piece_normalization(self):
        """Verify tomato 'piece', 'pieces', and 'whole' map to 123g medium tomato."""
        w1 = convert_portion_to_grams("Tomato", 1.0, "piece", portions=self.portions_tomato)
        self.assertEqual(w1, 123.0)

        w2 = convert_portion_to_grams("Tomato", 2.0, "pieces", portions=self.portions_tomato)
        self.assertEqual(w2, 246.0)

        w_whole = convert_portion_to_grams("Tomato", 1.0, "whole", portions=self.portions_tomato)
        self.assertEqual(w_whole, 123.0)

    def test_convert_portion_onion_piece_normalization(self):
        """Verify onion 'piece', 'pieces', and 'whole' map to 110g medium onion."""
        w1 = convert_portion_to_grams("Onion", 1.0, "piece", portions=self.portions_onion)
        self.assertEqual(w1, 110.0)

        w3 = convert_portion_to_grams("Onion", 3.0, "pieces", portions=self.portions_onion)
        self.assertEqual(w3, 330.0)

        w_whole = convert_portion_to_grams("Onion", 1.0, "whole", portions=self.portions_onion)
        self.assertEqual(w_whole, 110.0)

    def test_convert_portion_non_produce_rejects_piece(self):
        """Non-produce foods lacking whole-item portions must never accept 'piece' or 'pieces'."""
        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams("Whole Wheat Flour", 1.0, "piece", portions=self.portions_flour)
        self.assertIn("Unknown or uncalibrated portion unit", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams("Whole Wheat Flour", 2.0, "pieces", portions=self.portions_flour)
        self.assertIn("Unknown or uncalibrated portion unit", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams("Olive oil", 1.0, "piece", portions=[])
        self.assertIn("Unknown or uncalibrated portion unit", str(ctx.exception))

    def test_convert_portion_unknown_unit_on_produce_raises(self):
        """Produce with unknown/uncalibrated kitchen units (e.g. 'bucket', 'handful') must fail closed."""
        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams("Tomato", 1.0, "bucket", portions=self.portions_tomato)
        self.assertIn("Unknown or uncalibrated portion unit", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams("Tomato", 1.0, "handful", portions=self.portions_tomato)
        self.assertIn("Unknown or uncalibrated portion unit", str(ctx.exception))

    def test_convert_portion_ambiguous_portions_raises(self):
        """When multiple whole candidates exist with conflicting weights and no clear default, fail closed."""
        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams("Mystery Bread", 1.0, "piece", portions=self.portions_ambiguous)
        self.assertIn("Unknown or uncalibrated portion unit", str(ctx.exception))

    def test_raw_vs_cooked_weight_distinction(self):
        # Should raise error when trying to apply raw nutrient profile directly to cooked weight
        with self.assertRaises(ValueError) as ctx:
            convert_portion_to_grams(
                ingredient_name="Rolled oats",
                quantity=100.0,
                unit="g",
                preparation_state="cooked",
                food_preparation_type="raw",
            )
        self.assertIn("Cannot apply raw nutrition values of 'Rolled oats' directly to a cooked weight", str(ctx.exception))

    # 2. Nutrition arithmetic and scaling
    def test_scale_nutrients_arithmetic(self):
        # 50g of oats = exactly half of 100g values
        bd = calculate_ingredient_nutrition(self.food_oats, 50.0, "g")
        self.assertEqual(bd.gram_weight, 50.0)
        self.assertAlmostEqual(bd.calories, 189.5, places=1)
        self.assertAlmostEqual(bd.protein, 6.58, places=2)
        self.assertAlmostEqual(bd.carbs, 33.85, places=2)
        self.assertAlmostEqual(bd.fat, 3.26, places=2)
        self.assertAlmostEqual(bd.fiber, 5.05, places=2)
        self.assertAlmostEqual(bd.sugar, 0.49, places=2)
        self.assertAlmostEqual(bd.sodium_mg, 3.0, places=1)

    def test_scale_nutrients_null_preservation(self):
        # Olive oil has NULL fiber and NULL sodium. Scaled result MUST remain NULL, never 0.0!
        bd = calculate_ingredient_nutrition(self.food_oil, 10.0, "ml")
        self.assertEqual(bd.gram_weight, 9.2)  # 10 ml * 0.92
        self.assertIsNone(bd.fiber, "Fiber must remain None for oil, never converted to 0.0")
        self.assertIsNone(bd.sodium_mg, "Sodium must remain None for oil, never converted to 0.0")
        self.assertEqual(bd.sugar, 0.0)  # Verified 0.0 sugar preserved as 0.0

    # 3. Recipe nutrition aggregation and NULL propagation
    def test_recipe_aggregation_with_null_propagation(self):
        bd_oats = calculate_ingredient_nutrition(self.food_oats, 100.0, "g")
        bd_oil = calculate_ingredient_nutrition(self.food_oil, 10.0, "g")

        recipe = calculate_recipe_nutrition([bd_oats, bd_oil], servings=2)

        # Total weight
        self.assertEqual(recipe.total_weight_g, 110.0)

        # Macros must sum accurately
        self.assertAlmostEqual(recipe.calories, 379.0 + 88.4, places=1)
        self.assertAlmostEqual(recipe.protein, 13.15, places=2)
        self.assertAlmostEqual(recipe.carbs, 67.7, places=2)
        self.assertAlmostEqual(recipe.fat, 6.52 + 10.0, places=2)

        # Fiber: Oats has 10.1, Oil has None -> Recipe total MUST BE None
        self.assertIsNone(recipe.fiber, "Recipe total fiber must be None when any ingredient has None")
        self.assertFalse(recipe.fiber_completeness.is_complete)
        self.assertEqual(recipe.fiber_completeness.known_subtotal, 10.1)
        self.assertEqual(recipe.fiber_completeness.missing_count, 1)
        self.assertIn("Olive oil", recipe.fiber_completeness.missing_ingredient_names)

        # Sodium: Oats has 6.0, Oil has None -> Recipe total MUST BE None
        self.assertIsNone(recipe.sodium_mg, "Recipe total sodium must be None when any ingredient has None")
        self.assertFalse(recipe.sodium_completeness.is_complete)
        self.assertEqual(recipe.sodium_completeness.known_subtotal, 6.0)
        self.assertEqual(recipe.sodium_completeness.missing_count, 1)
        self.assertIn("Olive oil", recipe.sodium_completeness.missing_ingredient_names)

        # Sugar: Oats has 0.99, Oil has 0.0 -> Both known! Total MUST be 0.99
        self.assertIsNotNone(recipe.sugar)
        self.assertAlmostEqual(recipe.sugar, 0.99, places=2)
        self.assertTrue(recipe.sugar_completeness.is_complete)
        self.assertEqual(recipe.sugar_completeness.missing_count, 0)

        # Per serving values (servings = 2)
        self.assertAlmostEqual(recipe.per_serving_calories, (379.0 + 88.4) / 2, places=1)
        self.assertIsNone(recipe.per_serving_fiber)
        self.assertIsNone(recipe.per_serving_sodium_mg)
        self.assertAlmostEqual(recipe.per_serving_sugar, 0.49, places=2)

    def test_recipe_servings_validation(self):
        bd_oats = calculate_ingredient_nutrition(self.food_oats, 50.0, "g")
        with self.assertRaises(ValueError):
            calculate_recipe_nutrition([bd_oats], servings=0)
        with self.assertRaises(ValueError):
            calculate_recipe_nutrition([bd_oats], servings=-2)

    def test_recipe_data_confidence_tagging(self):
        # All verified ingredients -> calculated
        bd_verified = calculate_ingredient_nutrition(self.food_oats, 50.0, "g")
        recipe_calc = calculate_recipe_nutrition([bd_verified], servings=1)
        self.assertEqual(recipe_calc.data_confidence, DataConfidence.CALCULATED.value)

        # Add an estimated ingredient -> recipe confidence becomes estimated
        bd_estimated = IngredientNutrientBreakdown(
            name="Custom Home-cooked Mix",
            quantity=100.0,
            unit="g",
            gram_weight=100.0,
            data_confidence=DataConfidence.ESTIMATED.value,
            calories=150.0,
            protein=5.0,
            carbs=20.0,
            fat=3.0,
        )
        recipe_est = calculate_recipe_nutrition([bd_verified, bd_estimated], servings=1)
        self.assertEqual(recipe_est.data_confidence, DataConfidence.ESTIMATED.value)

    def test_recipe_uncalibrated_portion_handling(self):
        """When an ingredient has uncalibrated portion (gram_weight is None),
        calculate_recipe_nutrition must handle it safely without raising TypeError,
        exclude it from total_weight_g, tag data_confidence as estimated,
        and append a note to notes."""
        bd_verified = calculate_ingredient_nutrition(self.food_oats, 50.0, "g")
        bd_uncalibrated = IngredientNutrientBreakdown(
            name="Uncalibrated Spice",
            quantity=1.0,
            unit="pinch",
            gram_weight=None,
            data_confidence=DataConfidence.ESTIMATED.value,
            calories=None,
            protein=None,
            carbs=None,
            fat=None,
        )
        recipe = calculate_recipe_nutrition([bd_verified, bd_uncalibrated], servings=1)

        # total_weight_g must equal oats weight only (50.0g) without crashing on None
        self.assertEqual(recipe.total_weight_g, 50.0)
        self.assertEqual(recipe.data_confidence, DataConfidence.ESTIMATED.value)
        self.assertTrue(any("excludes uncalibrated ingredients" in note for note in recipe.notes))
        self.assertTrue(any("Uncalibrated Spice" in note for note in recipe.notes))
        self.assertIsNone(recipe.calories)
        self.assertIsNone(recipe.per_serving_calories)
        self.assertFalse(recipe.calories_completeness.is_complete)
        self.assertEqual(recipe.calories_completeness.known_subtotal, 189.5)


if __name__ == "__main__":
    unittest.main()
