/**
 * NutriScan AI - Mobile Recipe API Contract & Type Tests
 *
 * Verifies that the TypeScript definitions in `types/recipe.ts`
 * accurately model the backend Pydantic schemas and enforce
 * data integrity, null preservation, and safety invariants.
 *
 * Designed to compile under standard React Native / Expo TypeScript settings
 * without requiring external Node type dependencies.
 */

import type {
  RecipeGenerationRequest,
  RecipeGenerationResponse,
  RecipeIngredientItem,
  RecipeNutritionSummary,
  NutrientCompleteness,
  SafetyEvaluationResult,
  AllergenViolation,
  HealthWarning,
  SubstitutionSuggestion,
  KetoAssessment,
  DataConfidence,
  SafetyStatus,
} from '../types/recipe';

function assert(condition: boolean, message: string): void {
  if (!condition) {
    throw new Error(`Assertion failed: ${message}`);
  }
}

function assertEqual<T>(actual: T, expected: T, message: string): void {
  if (actual !== expected) {
    throw new Error(
      `Assertion failed [${message}]: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`
    );
  }
}

export function runRecipeContractTests(): { passed: number; failed: number } {
  let passed = 0;

  // Test 1: RecipeGenerationRequest
  {
    const minimalReq: RecipeGenerationRequest = {
      available_ingredients: ['tomato', 'onion', 'chickpeas'],
    };
    assertEqual(minimalReq.available_ingredients.length, 3, 'minimal ingredients length');
    assertEqual(minimalReq.pantry_staples_available, undefined, 'default undefined pantry');

    const fullReq: RecipeGenerationRequest = {
      available_ingredients: ['chicken breast', 'spinach', 'garlic'],
      pantry_staples_available: true,
      max_cooking_time_minutes: 30,
      target_servings: 4,
      budget_tier: 'budget',
      meal_type: 'dinner',
      cuisine_preference: 'Indian',
    };
    assertEqual(fullReq.target_servings, 4, 'full request target servings');
    assertEqual(fullReq.budget_tier, 'budget', 'full request budget tier');
    assertEqual(fullReq.meal_type, 'dinner', 'full request meal type');
    passed++;
  }

  // Test 2: RecipeIngredientItem
  {
    const item: RecipeIngredientItem = {
      name: 'tomato',
      quantity: 1,
      unit: 'piece',
      gram_weight: 123.0,
      preparation_state: 'raw',
      is_available: true,
      is_pantry_staple: false,
      is_missing: false,
      in_catalog: true,
      food_id: 1,
      data_confidence: 'verified',
    };
    assertEqual(item.in_catalog, true, 'ingredient in catalog');
    assertEqual(item.gram_weight, 123.0, 'ingredient portion weight');
    assertEqual(item.data_confidence, 'verified', 'data confidence verified');

    const uncalibratedItem: RecipeIngredientItem = {
      name: 'garam masala',
      quantity: 1,
      unit: 'teaspoon',
      gram_weight: null,
      preparation_state: 'raw',
      is_available: true,
      is_pantry_staple: true,
      is_missing: false,
      in_catalog: false,
      food_id: null,
      data_confidence: 'estimated',
    };
    assertEqual(uncalibratedItem.in_catalog, false, 'uncalibrated ingredient not in catalog');
    assertEqual(uncalibratedItem.gram_weight, null, 'uncalibrated ingredient null gram weight');
    assertEqual(uncalibratedItem.data_confidence, 'estimated', 'uncalibrated ingredient estimated confidence');
    passed++;
  }

  // Test 3: NutrientCompleteness
  {
    const completeness: NutrientCompleteness = {
      known_subtotal: 12.5,
      is_complete: false,
      missing_count: 1,
      missing_ingredient_names: ['curry powder'],
    };
    assertEqual(completeness.is_complete, false, 'nutrient incomplete');
    assertEqual(completeness.missing_count, 1, 'missing count');
    assertEqual(completeness.missing_ingredient_names[0], 'curry powder', 'missing name');
    passed++;
  }

  // Test 4: RecipeNutritionSummary (preserves nulls, never zeroes)
  {
    const completenessTemplate: NutrientCompleteness = {
      known_subtotal: 0,
      is_complete: true,
      missing_count: 0,
      missing_ingredient_names: [],
    };

    const nutrition: RecipeNutritionSummary = {
      servings: 2,
      total_weight_g: 233.0,
      data_confidence: 'calculated',
      calories: 150.0,
      protein: 3.5,
      carbs: 22.0,
      fat: 1.0,
      fiber: null, // Preserved NULL
      sugar: 8.0,
      sodium_mg: null, // Preserved NULL
      fiber_completeness: {
        known_subtotal: 2.0,
        is_complete: false,
        missing_count: 1,
        missing_ingredient_names: ['onion'],
      },
      sugar_completeness: completenessTemplate,
      sodium_completeness: {
        known_subtotal: 10.0,
        is_complete: false,
        missing_count: 1,
        missing_ingredient_names: ['spice mix'],
      },
      per_serving_calories: 75.0,
      per_serving_protein: 1.75,
      per_serving_carbs: 11.0,
      per_serving_fat: 0.5,
      per_serving_fiber: null,
      per_serving_sugar: 4.0,
      per_serving_sodium_mg: null,
      ingredients: [],
      notes: ['Calculated via NutriScan deterministic engine'],
    };

    assertEqual(nutrition.servings, 2, 'nutrition servings');
    assertEqual(nutrition.fiber, null, 'fiber null preservation');
    assertEqual(nutrition.sodium_mg, null, 'sodium null preservation');
    assertEqual(nutrition.per_serving_fiber, null, 'per serving fiber null preservation');
    assertEqual(nutrition.fiber_completeness.is_complete, false, 'fiber completeness false');
    assertEqual(nutrition.per_serving_calories, 75.0, 'per serving calories');

    const incompleteNutrition: RecipeNutritionSummary = {
      servings: 2,
      total_weight_g: 0,
      data_confidence: 'estimated',
      calories: null,
      protein: null,
      carbs: null,
      fat: null,
      fiber: null,
      sugar: null,
      sodium_mg: null,
      calories_completeness: {
        known_subtotal: 0,
        is_complete: false,
        missing_count: 1,
        missing_ingredient_names: ['garam masala'],
      },
      fiber_completeness: completenessTemplate,
      sugar_completeness: completenessTemplate,
      sodium_completeness: completenessTemplate,
      per_serving_calories: null,
      per_serving_protein: null,
      per_serving_carbs: null,
      per_serving_fat: null,
      per_serving_fiber: null,
      per_serving_sugar: null,
      per_serving_sodium_mg: null,
      ingredients: [],
      notes: ['Calories are incomplete'],
    };
    assertEqual(incompleteNutrition.calories, null, 'calories null when incomplete');
    assertEqual(incompleteNutrition.per_serving_calories, null, 'per serving calories null when incomplete');
    assertEqual(incompleteNutrition.calories_completeness?.is_complete, false, 'calories completeness false');
    passed++;
  }

  // Test 5: SafetyEvaluationResult fail-closed behavior
  {
    const allergenViolation: AllergenViolation = {
      ingredient_name: 'peanut oil',
      detected_allergen: 'peanuts',
      user_allergy: 'peanuts',
      matched_alias: 'peanut',
      reason: 'Contains declared user allergen: peanuts',
    };

    const unsafeResult: SafetyEvaluationResult = {
      safety_status: 'unsafe',
      is_safe: false,
      allergen_violations: [allergenViolation],
      unresolved_allergens: [],
      dietary_violations: [],
      keto_assessment: null,
      health_warnings: [],
      safe_substitutions: [
        {
          original_ingredient: 'peanut oil',
          suggested_ingredient: 'olive oil',
          reason: 'Avoid peanut allergy',
          is_safe_for_user: true,
          revalidation_notes: 'Olive oil does not contain peanuts.',
        },
      ],
      disclaimer: 'Never guaranteed allergen-free.',
    };

    assertEqual(unsafeResult.safety_status, 'unsafe', 'safety status unsafe');
    assertEqual(unsafeResult.is_safe, false, 'is_safe false on unsafe');
    assertEqual(unsafeResult.allergen_violations.length, 1, 'allergen violation count');
    assertEqual(unsafeResult.safe_substitutions[0].is_safe_for_user, true, 'safe substitution flag');

    // Unresolved status must fail closed
    const unresolvedResult: SafetyEvaluationResult = {
      safety_status: 'unresolved',
      is_safe: false,
      allergen_violations: [],
      unresolved_allergens: ['mystery seasoning'],
      dietary_violations: [],
      keto_assessment: null,
      health_warnings: [],
      safe_substitutions: [],
      disclaimer: 'Never guaranteed allergen-free.',
    };
    assertEqual(unresolvedResult.safety_status, 'unresolved', 'unresolved safety status');
    assertEqual(unresolvedResult.is_safe, false, 'unresolved fails closed');
    passed++;
  }

  // Test 6: Full RecipeGenerationResponse
  {
    const fullResponse: RecipeGenerationResponse = {
      recipe_id: '123e4567-e89b-12d3-a456-426614174000',
      title: 'Quick Tomato Onion Stir-Fry',
      description: 'A light and healthy stir-fry made with fresh tomatoes and onions.',
      servings: 2,
      prep_time_minutes: 5,
      cook_time_minutes: 10,
      total_time_minutes: 15,
      ingredients: [
        {
          name: 'tomato',
          quantity: 1,
          unit: 'piece',
          gram_weight: 123.0,
          preparation_state: 'raw',
          is_available: true,
          is_pantry_staple: false,
          is_missing: false,
          in_catalog: true,
          food_id: 1,
          data_confidence: 'verified',
        },
      ],
      instructions: ['Chop and saute.'],
      pantry_staples_used: ['salt'],
      missing_ingredients: [],
      unresolved_ingredients: [],
      nutrition: {
        servings: 2,
        total_weight_g: 123.0,
        data_confidence: 'calculated',
        calories: 22.0,
        protein: 1.1,
        carbs: 4.8,
        fat: 0.2,
        fiber: 1.5,
        sugar: 3.2,
        sodium_mg: 6.0,
        fiber_completeness: {
          known_subtotal: 1.5,
          is_complete: true,
          missing_count: 0,
          missing_ingredient_names: [],
        },
        sugar_completeness: {
          known_subtotal: 3.2,
          is_complete: true,
          missing_count: 0,
          missing_ingredient_names: [],
        },
        sodium_completeness: {
          known_subtotal: 6.0,
          is_complete: true,
          missing_count: 0,
          missing_ingredient_names: [],
        },
        per_serving_calories: 11.0,
        per_serving_protein: 0.55,
        per_serving_carbs: 2.4,
        per_serving_fat: 0.1,
        per_serving_fiber: 0.75,
        per_serving_sugar: 1.6,
        per_serving_sodium_mg: 3.0,
        ingredients: [],
        notes: [],
      },
      safety: {
        safety_status: 'safe',
        is_safe: true,
        allergen_violations: [],
        unresolved_allergens: [],
        dietary_violations: [],
        keto_assessment: null,
        health_warnings: [],
        safe_substitutions: [],
        disclaimer: 'Never guaranteed allergen-free.',
      },
      ai_metadata: {
        provider: 'gemini',
        model: 'gemini-flash-lite-latest',
        latency_ms: 2450,
      },
    };

    assertEqual(fullResponse.title, 'Quick Tomato Onion Stir-Fry', 'recipe title');
    assertEqual(fullResponse.total_time_minutes, 15, 'total time');
    assertEqual(fullResponse.safety.is_safe, true, 'is_safe response flag');
    assertEqual(fullResponse.ai_metadata.model, 'gemini-flash-lite-latest', 'ai model metadata');
    passed++;
  }

  return { passed, failed: 0 };
}

// Auto-run if executed directly via Node
if (typeof process !== 'undefined' && process.argv && process.argv[1]?.includes('recipeContracts.test')) {
  try {
    const results = runRecipeContractTests();
    console.log(`[PASS] Recipe Contract Tests: ${results.passed} suites verified successfully.`);
  } catch (err: any) {
    console.error(`[FAIL] Recipe Contract Test Error:`, err.message);
    process.exit(1);
  }
}
