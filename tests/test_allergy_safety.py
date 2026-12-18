import unittest

from app.schemas.nutrition import (
    NutrientCompleteness,
    RecipeNutritionSummary,
    SafetyStatus,
)
from app.services.allergy_safety import (
    ALLERGEN_TAXONOMY,
    check_ingredient_for_allergen,
    evaluate_allergy_safety,
    evaluate_complete_safety,
    evaluate_dietary_preference,
    evaluate_health_conditions,
    evaluate_keto_suitability,
    find_canonical_allergen,
    propose_and_validate_substitutions,
)


class TestAllergySafety(unittest.TestCase):

    def test_canonical_allergen_mapping(self):
        self.assertEqual(find_canonical_allergen("dairy"), "dairy")
        self.assertEqual(find_canonical_allergen("milk"), "dairy")
        self.assertEqual(find_canonical_allergen("lactose"), "dairy")
        self.assertEqual(find_canonical_allergen("gluten"), "gluten")
        self.assertEqual(find_canonical_allergen("wheat"), "gluten")
        self.assertEqual(find_canonical_allergen("groundnuts"), "peanuts")
        self.assertEqual(find_canonical_allergen("tree nuts"), "tree_nuts")
        self.assertEqual(find_canonical_allergen("badam"), "tree_nuts")

    def test_allergen_detection_and_aliases(self):
        # Indian culinary aliases for dairy
        self.assertIsNotNone(check_ingredient_for_allergen("cow milk", "dairy"))
        self.assertIsNotNone(check_ingredient_for_allergen("plain curd", "dairy"))
        self.assertIsNotNone(check_ingredient_for_allergen("fresh dahi", "dairy"))
        self.assertIsNotNone(check_ingredient_for_allergen("paneer tikka", "dairy"))
        self.assertIsNotNone(check_ingredient_for_allergen("desi ghee", "dairy"))
        self.assertIsNotNone(check_ingredient_for_allergen("malai kofta", "dairy"))

        # Gluten aliases
        self.assertIsNotNone(check_ingredient_for_allergen("whole wheat flour", "gluten"))
        self.assertIsNotNone(check_ingredient_for_allergen("chakki atta", "gluten"))
        self.assertIsNotNone(check_ingredient_for_allergen("rava sooji", "gluten"))
        self.assertIsNotNone(check_ingredient_for_allergen("maida", "gluten"))

        # Peanut aliases
        self.assertIsNotNone(check_ingredient_for_allergen("roasted groundnuts", "peanuts"))

    def test_allergy_safety_fails_closed_on_unresolved_metadata(self):
        # Empty ingredient identifier fails closed
        status, violations, unresolved = evaluate_allergy_safety([""], ["dairy"])
        self.assertEqual(status, SafetyStatus.UNRESOLVED)
        self.assertTrue(len(unresolved) > 0)

        # Unrecognized allergy category fails closed
        status2, violations2, unresolved2 = evaluate_allergy_safety(
            ["rolled oats"], ["unknown_synthetic_additive_xyz"]
        )
        self.assertEqual(status2, SafetyStatus.UNRESOLVED)
        self.assertIn("Unrecognized allergy category", unresolved2[0])

    def test_dietary_conflicts_enforcement(self):
        ingredients = [
            "chicken breast",
            "salmon fillet",
            "egg white",
            "whole milk",
            "pure ghee",
            "wild honey",
            "rolled oats",
            "spinach",
        ]

        # 1. Vegan rejects meat, fish, eggs, dairy, honey
        vegan_v = evaluate_dietary_preference(ingredients, "vegan")
        violating_items = [v.ingredient_name for v in vegan_v]
        self.assertIn("chicken breast", violating_items)
        self.assertIn("salmon fillet", violating_items)
        self.assertIn("egg white", violating_items)
        self.assertIn("whole milk", violating_items)
        self.assertIn("pure ghee", violating_items)
        self.assertIn("wild honey", violating_items)
        self.assertNotIn("rolled oats", violating_items)
        self.assertNotIn("spinach", violating_items)

        # 2. Vegetarian rejects meat, fish, eggs. Allows dairy.
        veg_v = evaluate_dietary_preference(ingredients, "vegetarian")
        veg_violating = [v.ingredient_name for v in veg_v]
        self.assertIn("chicken breast", veg_violating)
        self.assertIn("salmon fillet", veg_violating)
        self.assertIn("egg white", veg_violating)
        self.assertNotIn("whole milk", veg_violating)
        self.assertNotIn("pure ghee", veg_violating)

        # 3. Eggitarian rejects meat and fish. Allows eggs and dairy.
        egg_v = evaluate_dietary_preference(ingredients, "eggitarian")
        egg_violating = [v.ingredient_name for v in egg_v]
        self.assertIn("chicken breast", egg_violating)
        self.assertIn("salmon fillet", egg_violating)
        self.assertNotIn("egg white", egg_violating)

        # 4. Pescatarian rejects meat. Allows fish, eggs, dairy.
        pesc_v = evaluate_dietary_preference(ingredients, "pescatarian")
        pesc_violating = [v.ingredient_name for v in pesc_v]
        self.assertIn("chicken breast", pesc_violating)
        self.assertNotIn("salmon fillet", pesc_violating)

        # 5. Omnivore allows all
        omni_v = evaluate_dietary_preference(ingredients, "omnivore")
        self.assertEqual(len(omni_v), 0)

    def test_unsafe_substitution_revalidation(self):
        # Scenario: User is allergic to BOTH Dairy and Tree Nuts
        # Recipe has "whole milk".
        # Candidates for whole milk include: almond milk, soy milk, coconut milk.
        # Almond milk contains Tree Nuts -> MUST BE REVALIDATED and flagged as UNSAFE for this user!
        _, violations, _ = evaluate_allergy_safety(["whole milk"], ["dairy", "tree nuts"])
        self.assertEqual(len(violations), 1)

        suggestions = propose_and_validate_substitutions(
            violations, user_allergies=["dairy", "tree nuts"], dietary_preference="vegetarian"
        )
        self.assertTrue(len(suggestions) > 0)

        # Inspect almond milk suggestion
        almond_sug = next((s for s in suggestions if s.suggested_ingredient == "almond milk"), None)
        self.assertIsNotNone(almond_sug)
        self.assertFalse(
            almond_sug.is_safe_for_user,
            "Almond milk must be flagged unsafe because user has a declared tree nuts allergy!"
        )
        self.assertIn("Contains user allergen: tree_nuts", almond_sug.revalidation_notes)

        # Inspect coconut milk suggestion (safe for nut allergy unless specified)
        coconut_sug = next((s for s in suggestions if s.suggested_ingredient == "coconut milk"), None)
        self.assertIsNotNone(coconut_sug)
        self.assertTrue(coconut_sug.is_safe_for_user)
        self.assertIn("Verified safe", coconut_sug.revalidation_notes)

    def test_keto_estimated_suitability_assessment(self):
        # Mock high carb recipe
        summary_high_carb = RecipeNutritionSummary(
            servings=1,
            total_weight_g=200.0,
            calories=400.0,
            protein=10.0,
            carbs=70.0,
            fat=5.0,
            fiber=5.0,
            fiber_completeness=NutrientCompleteness(known_subtotal=5.0, is_complete=True, missing_count=0),
            sugar_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            sodium_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            per_serving_calories=400.0,
            per_serving_protein=10.0,
            per_serving_carbs=70.0,
            per_serving_fat=5.0,
            per_serving_fiber=5.0,
        )
        keto_high = evaluate_keto_suitability(summary_high_carb)
        self.assertFalse(keto_high.is_keto_friendly)
        self.assertEqual(keto_high.net_carbs_per_serving, 65.0)
        self.assertIn("Estimated suitability assessment, not a guarantee", keto_high.disclaimer)

        # Mock low carb recipe
        summary_low_carb = RecipeNutritionSummary(
            servings=1,
            total_weight_g=150.0,
            calories=300.0,
            protein=20.0,
            carbs=6.0,
            fat=22.0,
            fiber=3.0,
            fiber_completeness=NutrientCompleteness(known_subtotal=3.0, is_complete=True, missing_count=0),
            sugar_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            sodium_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            per_serving_calories=300.0,
            per_serving_protein=20.0,
            per_serving_carbs=6.0,
            per_serving_fat=22.0,
            per_serving_fiber=3.0,
        )
        keto_low = evaluate_keto_suitability(summary_low_carb)
        self.assertTrue(keto_low.is_keto_friendly)
        self.assertEqual(keto_low.net_carbs_per_serving, 3.0)

    def test_health_condition_informational_warnings(self):
        # Hypertension: high sodium > 600mg
        summary_hypertension = RecipeNutritionSummary(
            servings=1,
            total_weight_g=200.0,
            calories=300.0,
            protein=10.0,
            carbs=20.0,
            fat=5.0,
            sodium_mg=750.0,
            fiber_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            sugar_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            sodium_completeness=NutrientCompleteness(known_subtotal=750.0, is_complete=True, missing_count=0),
            per_serving_calories=300.0,
            per_serving_protein=10.0,
            per_serving_carbs=20.0,
            per_serving_fat=5.0,
            per_serving_sodium_mg=750.0,
        )
        warnings_ht = evaluate_health_conditions(["Hypertension"], summary_hypertension, ["soup"])
        self.assertEqual(len(warnings_ht), 1)
        self.assertEqual(warnings_ht[0].warning_type, "high_sodium")
        self.assertIn("General informational guidance only", warnings_ht[0].disclaimer)

        # Diabetes: high sugar and high glycemic ingredients
        summary_diabetes = RecipeNutritionSummary(
            servings=1,
            total_weight_g=200.0,
            calories=300.0,
            protein=5.0,
            carbs=60.0,
            fat=2.0,
            sugar=25.0,
            fiber_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            sugar_completeness=NutrientCompleteness(known_subtotal=25.0, is_complete=True, missing_count=0),
            sodium_completeness=NutrientCompleteness(known_subtotal=0.0, is_complete=True, missing_count=0),
            per_serving_calories=300.0,
            per_serving_protein=5.0,
            per_serving_carbs=60.0,
            per_serving_fat=2.0,
            per_serving_sugar=25.0,
        )
        warnings_dm = evaluate_health_conditions(
            ["Diabetes"], summary_diabetes, ["white rice", "cane sugar"]
        )
        self.assertTrue(len(warnings_dm) >= 2)
        warning_types = [w.warning_type for w in warnings_dm]
        self.assertIn("high_sugar", warning_types)
        self.assertIn("high_glycemic_ingredients", warning_types)

        # Celiac Disease: gluten items
        warnings_celiac = evaluate_health_conditions(
            ["Celiac Disease"], summary_diabetes, ["whole wheat flour", "spinach"]
        )
        self.assertEqual(len(warnings_celiac), 1)
        self.assertEqual(warnings_celiac[0].warning_type, "gluten_present")

    def test_complete_safety_evaluation_fail_closed(self):
        # 1. Safe case
        res_safe = evaluate_complete_safety(
            ingredient_names=["spinach", "olive oil"],
            user_allergies=["dairy"],
            dietary_preference="vegan",
            health_conditions=[],
        )
        self.assertEqual(res_safe.safety_status, SafetyStatus.SAFE)
        self.assertTrue(res_safe.is_safe)
        self.assertIn("Never guaranteed allergen-free", res_safe.disclaimer)

        # 2. Unsafe case (allergen violation)
        res_unsafe = evaluate_complete_safety(
            ingredient_names=["spinach", "pure ghee"],
            user_allergies=["dairy"],
            dietary_preference="vegan",
            health_conditions=[],
        )
        self.assertEqual(res_unsafe.safety_status, SafetyStatus.UNSAFE)
        self.assertFalse(res_unsafe.is_safe)
        self.assertTrue(len(res_unsafe.allergen_violations) > 0)
        self.assertTrue(len(res_unsafe.safe_substitutions) > 0)

        # 3. Unresolved case (unrecognized allergy category) fails closed
        res_unresolved = evaluate_complete_safety(
            ingredient_names=["spinach"],
            user_allergies=["some_mysterious_allergen"],
            dietary_preference="vegetarian",
            health_conditions=[],
        )
        self.assertEqual(res_unresolved.safety_status, SafetyStatus.UNRESOLVED)
        self.assertFalse(res_unresolved.is_safe, "Must fail closed (is_safe=False) on unresolved safety data!")


if __name__ == "__main__":
    unittest.main()
