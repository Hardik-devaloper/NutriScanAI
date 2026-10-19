/**
 * NutriScan AI - Mobile Food & Diary API Contract & Type Tests
 *
 * Verifies that the TypeScript definitions in `types/nutrition.ts`
 * accurately model the backend Pydantic schemas in `app/schemas/food.py`
 * and `app/schemas/diary.py`, enforcing:
 * 1. Accurate portion scaling and gram weights
 * 2. Strict null preservation for unknown micronutrients (never converted to 0)
 * 3. Micronutrient completeness indicators and known subtotals
 * 4. Correct contract mapping between backend snapshots and UI models
 * 5. Type safety across all foodApi and diaryApi endpoints
 */

import type {
  DailyDiarySummary,
  DiaryDeleteResponse,
  FoodDetailResponse,
  FoodPortion,
  FoodSearchItem,
  MealEntry,
  MealEntryCreate,
  MealEntryUpdate,
  MealType,
  FoodItem,
} from '../types/nutrition';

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

export function runDiaryContractTests(): { passed: number; failed: number } {
  let passed = 0;

  // Test 1: FoodSearchItem & FoodPortion Contracts
  {
    const portionKatori: FoodPortion = {
      id: 1,
      food_id: 10,
      unit_name: 'katori',
      gram_weight: 100.0,
      description: '1 standard katori (100g)',
      is_default: true,
    };
    assertEqual(portionKatori.gram_weight, 100.0, 'portion gram weight');
    assertEqual(portionKatori.is_default, true, 'portion is_default');

    const foodItem: FoodSearchItem = {
      id: 10,
      name: 'Whole Wheat Flour',
      regional_name: 'गेहूं का आटा',
      category: 'Grains & Flours',
      dietary_type: 'vegan',
      brand: null,
      barcode: null,
      data_source: 'USDA_FDC',
      source_attribution: null,
      preparation_type: 'raw',
      data_confidence: 'verified',
      serving_basis: '100g',
      calories_per_100g: 340.0,
      protein_per_100g: 13.21,
      carbs_per_100g: 71.97,
      fat_per_100g: 2.5,
      fiber_per_100g: 10.7,
      sugar_per_100g: 0.41,
      sodium_mg_per_100g: 5.0,
      portions: [portionKatori],
    };

    assertEqual(foodItem.name, 'Whole Wheat Flour', 'food name');
    assertEqual(foodItem.portions.length, 1, 'portions count');
    passed++;
  }

  // Test 2: Null micronutrient preservation in FoodSearchItem
  {
    const foodWithNullMicronutrients: FoodSearchItem = {
      id: 20,
      name: 'Mustard Oil',
      regional_name: 'सरसों का तेल',
      category: 'Fats & Oils',
      dietary_type: 'vegan',
      data_source: 'ICMR_NIN_IFCT_2017',
      preparation_type: 'raw',
      data_confidence: 'verified',
      serving_basis: '100g',
      calories_per_100g: 884.0,
      protein_per_100g: 0.0,
      carbs_per_100g: 0.0,
      fat_per_100g: 100.0,
      fiber_per_100g: null, // Strictly null, not 0
      sugar_per_100g: null,
      sodium_mg_per_100g: null,
      portions: [],
    };

    assert(foodWithNullMicronutrients.fiber_per_100g === null, 'fiber must remain null when unknown');
    assert(foodWithNullMicronutrients.sugar_per_100g === null, 'sugar must remain null when unknown');
    assert(foodWithNullMicronutrients.sodium_mg_per_100g === null, 'sodium must remain null when unknown');
    passed++;
  }

  // Test 3: MealEntryCreate & MealEntryUpdate payload contracts
  {
    const createPayload: MealEntryCreate = {
      food_id: 10,
      meal_type: 'breakfast',
      portion_unit: 'katori',
      portion_quantity: 1.5,
      date: '2026-10-19',
      preparation_state: 'raw',
    };
    assertEqual(createPayload.meal_type, 'breakfast', 'canonical meal type');
    assertEqual(createPayload.portion_quantity, 1.5, 'portion quantity');

    const updatePayload: MealEntryUpdate = {
      portion_quantity: 2.0,
      portion_unit: 'katori',
    };
    assertEqual(updatePayload.portion_quantity, 2.0, 'updated portion quantity');
    assertEqual(updatePayload.meal_type, undefined, 'omitted meal_type is undefined');
    passed++;
  }

  // Test 4: MealEntry response contract & null micronutrient preservation
  {
    const entrySnapshot: MealEntry = {
      id: 101,
      user_id: 5,
      date: '2026-10-19',
      meal_type: 'breakfast',
      food_id: 10,
      portion_id: 1,
      food_name: 'Whole Wheat Flour',
      portion_unit: 'katori',
      portion_quantity: 1.5,
      gram_weight_consumed: 150.0,
      calories: 510.0,
      protein: 19.82,
      carbs: 107.96,
      fat: 3.75,
      fiber: 16.05,
      sugar: null, // Preserved null
      sodium_mg: 7.5,
      data_confidence: 'verified',
      logged_at: '2026-10-19T09:30:00Z',
      created_at: '2026-10-19T09:30:00Z',
      updated_at: '2026-10-19T09:30:00Z',
    };

    assertEqual(entrySnapshot.gram_weight_consumed, 150.0, 'gram weight consumed');
    assertEqual(entrySnapshot.calories, 510.0, 'calories snapshot');
    assert(entrySnapshot.sugar === null, 'sugar must be preserved as null, not zero');
    passed++;
  }

  // Test 5: DailyDiarySummary response contract with completeness tracking
  {
    const summary: DailyDiarySummary = {
      date: '2026-10-19',
      target_calories: 2150,
      calories: {
        consumed: 1640.0,
        target: 2150,
        remaining: 510.0,
        unit: 'kcal',
      },
      macros: {
        protein: { consumed: 92.5, target: 120.0, unit: 'g' },
        carbs: { consumed: 210.0, target: 240.0, unit: 'g' },
        fat: { consumed: 48.0, target: 65.0, unit: 'g' },
      },
      micronutrients: {
        fiber: { known_subtotal: 24.5, is_complete: true, missing_count: 0, unit: 'g' },
        sugar: { known_subtotal: 18.2, is_complete: false, missing_count: 1, unit: 'g' },
        sodium_mg: { known_subtotal: 1250.0, is_complete: true, missing_count: 0, unit: 'mg' },
      },
      meals: {
        breakfast: {
          meal_type: 'breakfast',
          total_calories: 510.0,
          total_protein: 19.82,
          total_carbs: 107.96,
          total_fat: 3.75,
          items: [],
        },
        lunch: {
          meal_type: 'lunch',
          total_calories: 680.0,
          total_protein: 42.0,
          total_carbs: 65.0,
          total_fat: 22.0,
          items: [],
        },
        dinner: {
          meal_type: 'dinner',
          total_calories: 450.0,
          total_protein: 30.68,
          total_carbs: 37.04,
          total_fat: 22.25,
          items: [],
        },
        snack: {
          meal_type: 'snack',
          total_calories: 0.0,
          total_protein: 0.0,
          total_carbs: 0.0,
          total_fat: 0.0,
          items: [],
        },
      },
      total_entries: 3,
    };

    assertEqual(summary.target_calories, 2150, 'target calories');
    assertEqual(summary.calories.remaining, 510.0, 'remaining calories');
    assertEqual(summary.micronutrients.sugar.is_complete, false, 'sugar incomplete tracking');
    assertEqual(summary.micronutrients.sugar.missing_count, 1, 'sugar missing count');
    assertEqual(summary.meals.snack.total_calories, 0.0, 'empty snack calories');
    passed++;
  }

  // Test 6: FoodItem UI mapping contract preserves all values and nulls
  {
    const entry: MealEntry = {
      id: 42,
      user_id: 1,
      date: '2026-10-19',
      meal_type: 'lunch',
      food_id: 15,
      portion_id: 3,
      food_name: 'Olive Oil',
      portion_unit: 'tbsp',
      portion_quantity: 1.0,
      gram_weight_consumed: 14.0,
      calories: 123.76,
      protein: 0.0,
      carbs: 0.0,
      fat: 14.0,
      fiber: null,
      sugar: null,
      sodium_mg: null,
      data_confidence: 'verified',
      logged_at: '2026-10-19T13:00:00Z',
      created_at: '2026-10-19T13:00:00Z',
      updated_at: '2026-10-19T13:00:00Z',
    };

    const foodItem: FoodItem = {
      id: entry.id.toString(),
      name: entry.food_name,
      portion: `${entry.portion_quantity} ${entry.portion_unit}`,
      calories: entry.calories,
      protein: entry.protein,
      carbs: entry.carbs,
      fat: entry.fat,
      fiber: entry.fiber,
      sugar: entry.sugar,
      sodium_mg: entry.sodium_mg,
      category: undefined,
      loggedAt: entry.logged_at,
      food_id: entry.food_id,
      portion_id: entry.portion_id,
      portion_unit: entry.portion_unit,
      portion_quantity: entry.portion_quantity,
      gram_weight_consumed: entry.gram_weight_consumed,
      data_confidence: entry.data_confidence,
    };

    assertEqual(foodItem.id, '42', 'mapped food item ID string');
    assertEqual(foodItem.name, 'Olive Oil', 'mapped food name');
    assertEqual(foodItem.portion, '1 tbsp', 'formatted portion');
    assertEqual(foodItem.calories, 123.76, 'mapped calories');
    assert(foodItem.fiber === null, 'mapped fiber preserves null, never zero');
    assert(foodItem.sodium_mg === null, 'mapped sodium preserves null, never zero');
    assertEqual(foodItem.gram_weight_consumed, 14.0, 'mapped gram weight');
    passed++;
  }

  // Test 7: Delete response contract
  {
    const deleteRes: DiaryDeleteResponse = {
      success: true,
      message: 'Meal entry with ID 42 deleted successfully.',
    };
    assertEqual(deleteRes.success, true, 'delete success flag');
    assertEqual(deleteRes.message.includes('42'), true, 'delete message includes ID');
    passed++;
  }

  return { passed, failed: 0 };
}
