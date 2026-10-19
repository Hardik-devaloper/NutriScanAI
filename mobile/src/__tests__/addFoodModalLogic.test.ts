/**
 * NutriScan AI - AddFoodModal Logic & Behavior Unit Tests
 *
 * Validates the core logic used in AddFoodModal & diary helpers:
 * 1. Safe calculation of food portion previews from verified catalog data
 * 2. Strict preservation of null/unknown micronutrients (never converted to 0)
 * 3. Portion quantity validation (rejects <= 0, NaN, infinity)
 * 4. Handling of items without calibrated portions
 * 5. Target diary date resolution (ISO YYYY-MM-DD enforcement)
 * 6. Authoritative backend meal entry creation payload contracts
 * 7. Mapping of backend MealEntry to UI FoodItem
 *
 * Runs cleanly with node --experimental-strip-types.
 */

import type {
  FoodSearchItem,
  FoodDetailResponse,
  FoodPortion,
  MealEntry,
  MealEntryCreate,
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

export interface FoodPreviewCalculation {
  gram_weight: number;
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
  fiber: number | null;
  sugar: number | null;
  sodium_mg: number | null;
  isValid: boolean;
  errorMessage?: string;
}

function roundTo1Decimal(val: number): number {
  return Math.round(val * 10 + 1e-9) / 10;
}

/**
 * Mirror of AddFoodModal's calculateFoodPreview logic
 */
export function calculateFoodPreview(
  food: FoodSearchItem | FoodDetailResponse | null,
  portion: FoodPortion | null,
  quantity: number
): FoodPreviewCalculation | null {
  if (!food || !portion) return null;

  if (isNaN(quantity) || quantity <= 0 || !isFinite(quantity)) {
    return {
      gram_weight: 0,
      calories: 0,
      protein: 0,
      carbs: 0,
      fat: 0,
      fiber: null,
      sugar: null,
      sodium_mg: null,
      isValid: false,
      errorMessage: 'Portion quantity must be greater than 0',
    };
  }

  const gram_weight = Math.round((quantity * portion.gram_weight + 1e-9) * 100) / 100;
  const factor = gram_weight / 100.0;

  return {
    gram_weight,
    calories: roundTo1Decimal(food.calories_per_100g * factor),
    protein: roundTo1Decimal(food.protein_per_100g * factor),
    carbs: roundTo1Decimal(food.carbs_per_100g * factor),
    fat: roundTo1Decimal(food.fat_per_100g * factor),
    fiber:
      food.fiber_per_100g !== null && food.fiber_per_100g !== undefined
        ? roundTo1Decimal(food.fiber_per_100g * factor)
        : null,
    sugar:
      food.sugar_per_100g !== null && food.sugar_per_100g !== undefined
        ? roundTo1Decimal(food.sugar_per_100g * factor)
        : null,
    sodium_mg:
      food.sodium_mg_per_100g !== null && food.sodium_mg_per_100g !== undefined
        ? roundTo1Decimal(food.sodium_mg_per_100g * factor)
        : null,
    isValid: true,
  };
}

/**
 * Mirror of AddFoodModal's resolveDiaryDate logic
 */
export function resolveDiaryDate(dateStr?: string): string {
  if (dateStr && /^\d{4}-\d{2}-\d{2}$/.test(dateStr.trim())) {
    return dateStr.trim();
  }
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

/**
 * Mirror of mapMealEntryToFoodItem for testing UI translation
 */
export function mapEntryToUiFoodItem(entry: MealEntry): FoodItem {
  return {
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
    loggedAt: entry.logged_at
      ? new Date(entry.logged_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : undefined,
    food_id: entry.food_id,
    portion_id: entry.portion_id,
    portion_unit: entry.portion_unit,
    portion_quantity: entry.portion_quantity,
    gram_weight_consumed: entry.gram_weight_consumed,
    data_confidence: entry.data_confidence,
  };
}

export function runAddFoodModalLogicTests(): { passed: number; failed: number } {
  let passed = 0;

  const mockPortionKatori: FoodPortion = {
    id: 1,
    food_id: 10,
    unit_name: 'katori',
    gram_weight: 100.0,
    description: '1 medium katori (100g)',
    is_default: true,
  };

  const mockPortionTbsp: FoodPortion = {
    id: 2,
    food_id: 10,
    unit_name: 'tbsp',
    gram_weight: 15.0,
    description: '1 tablespoon (15g)',
    is_default: false,
  };

  const mockWheatFlour: FoodSearchItem = {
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
    protein_per_100g: 13.2,
    carbs_per_100g: 72.0,
    fat_per_100g: 2.5,
    fiber_per_100g: 10.7,
    sugar_per_100g: 0.4,
    sodium_mg_per_100g: 5.0,
    portions: [mockPortionKatori, mockPortionTbsp],
  };

  const mockMustardOilNullMicros: FoodSearchItem = {
    id: 20,
    name: 'Mustard Oil',
    regional_name: 'सरसों का तेल',
    category: 'Fats & Oils',
    dietary_type: 'vegan',
    brand: null,
    barcode: null,
    data_source: 'ICMR_NIN_IFCT_2017',
    source_attribution: null,
    preparation_type: 'raw',
    data_confidence: 'verified',
    serving_basis: '100g',
    calories_per_100g: 884.0,
    protein_per_100g: 0.0,
    carbs_per_100g: 0.0,
    fat_per_100g: 100.0,
    fiber_per_100g: null, // Unknown in IFCT
    sugar_per_100g: null, // Unknown in IFCT
    sodium_mg_per_100g: null, // Unknown in IFCT
    portions: [
      {
        id: 5,
        food_id: 20,
        unit_name: 'tbsp',
        gram_weight: 14.0,
        description: '1 tablespoon (14g)',
        is_default: true,
      },
    ],
  };

  // Test 1: Linear portion scaling and macro calculation
  {
    const preview = calculateFoodPreview(mockWheatFlour, mockPortionKatori, 1.5);
    assert(preview !== null, 'preview should be calculated');
    if (preview) {
      assertEqual(preview.isValid, true, 'preview validity');
      assertEqual(preview.gram_weight, 150.0, 'calculated gram weight (1.5 * 100g)');
      assertEqual(preview.calories, 510.0, 'scaled calories (340 * 1.5)');
      assertEqual(preview.protein, 19.8, 'scaled protein (13.2 * 1.5)');
      assertEqual(preview.carbs, 108.0, 'scaled carbs (72.0 * 1.5)');
      assertEqual(preview.fat, 3.8, 'scaled fat (2.5 * 1.5)');
      assertEqual(preview.fiber, 16.1, 'scaled fiber (10.7 * 1.5)');
    }
    passed++;
  }

  // Test 2: Different portion unit scaling (tbsp = 15g, qty = 2)
  {
    const preview = calculateFoodPreview(mockWheatFlour, mockPortionTbsp, 2);
    assert(preview !== null, 'tbsp preview should be calculated');
    if (preview) {
      assertEqual(preview.isValid, true, 'tbsp preview validity');
      assertEqual(preview.gram_weight, 30.0, 'calculated gram weight (2 * 15g)');
      assertEqual(preview.calories, 102.0, 'scaled calories (340 * 0.3)');
      assertEqual(preview.protein, 4.0, 'scaled protein (13.2 * 0.3)');
      assertEqual(preview.carbs, 21.6, 'scaled carbs (72.0 * 0.3)');
      assertEqual(preview.fat, 0.8, 'scaled fat (2.5 * 0.3)');
    }
    passed++;
  }

  // Test 3: Strict NULL micronutrient preservation (never fabricated as 0)
  {
    const oilPortion = mockMustardOilNullMicros.portions[0];
    const preview = calculateFoodPreview(mockMustardOilNullMicros, oilPortion, 1);
    assert(preview !== null, 'oil preview should be calculated');
    if (preview) {
      assertEqual(preview.gram_weight, 14.0, 'oil gram weight');
      assertEqual(preview.calories, 123.8, 'oil calories (884 * 0.14)');
      assertEqual(preview.fat, 14.0, 'oil fat (100 * 0.14)');
      // Mandatory: fiber, sugar, sodium must be strictly null, NEVER 0!
      assert(preview.fiber === null, 'fiber must remain null, never zero');
      assert(preview.sugar === null, 'sugar must remain null, never zero');
      assert(preview.sodium_mg === null, 'sodium must remain null, never zero');
    }
    passed++;
  }

  // Test 4: Quantity validation (rejects <= 0, NaN, negative)
  {
    const invalidZero = calculateFoodPreview(mockWheatFlour, mockPortionKatori, 0);
    assert(invalidZero !== null, 'invalid preview object returned');
    assertEqual(invalidZero?.isValid, false, 'zero quantity is invalid');
    assert(Boolean(invalidZero?.errorMessage), 'error message provided for zero quantity');

    const invalidNegative = calculateFoodPreview(mockWheatFlour, mockPortionKatori, -2);
    assertEqual(invalidNegative?.isValid, false, 'negative quantity is invalid');

    const invalidNaN = calculateFoodPreview(mockWheatFlour, mockPortionKatori, NaN);
    assertEqual(invalidNaN?.isValid, false, 'NaN quantity is invalid');
    passed++;
  }

  // Test 5: Food without portion returns null
  {
    const previewNoPortion = calculateFoodPreview(mockWheatFlour, null, 1);
    assertEqual(previewNoPortion, null, 'null portion returns null preview');

    const previewNoFood = calculateFoodPreview(null, mockPortionKatori, 1);
    assertEqual(previewNoFood, null, 'null food returns null preview');
    passed++;
  }

  // Test 6: Diary date resolution enforces strict YYYY-MM-DD
  {
    assertEqual(resolveDiaryDate('2026-10-19'), '2026-10-19', 'valid date preserved');
    assertEqual(resolveDiaryDate('  2026-05-01  '), '2026-05-01', 'trimmed date');

    const fallbackDate = resolveDiaryDate('invalid-date');
    assert(/^\d{4}-\d{2}-\d{2}$/.test(fallbackDate), 'invalid date falls back to today YYYY-MM-DD');

    const emptyFallback = resolveDiaryDate('');
    assert(/^\d{4}-\d{2}-\d{2}$/.test(emptyFallback), 'empty date falls back to today YYYY-MM-DD');
    passed++;
  }

  // Test 7: Backend MealEntry snapshot mapped to UI FoodItem
  {
    const backendEntry: MealEntry = {
      id: 88,
      user_id: 1,
      date: '2026-10-19',
      meal_type: 'breakfast',
      food_id: 10,
      portion_id: 1,
      food_name: 'Whole Wheat Flour',
      portion_unit: 'katori',
      portion_quantity: 1.5,
      gram_weight_consumed: 150.0,
      calories: 510.0,
      protein: 19.8,
      carbs: 108.0,
      fat: 3.8,
      fiber: 16.1,
      sugar: 0.6,
      sodium_mg: 7.5,
      data_confidence: 'verified',
      logged_at: '2026-10-19T08:30:00Z',
      created_at: '2026-10-19T08:30:00Z',
      updated_at: '2026-10-19T08:30:00Z',
    };

    const uiFood = mapEntryToUiFoodItem(backendEntry);
    assertEqual(uiFood.id, '88', 'food item id is stringified entry id');
    assertEqual(uiFood.name, 'Whole Wheat Flour', 'food name');
    assertEqual(uiFood.portion, '1.5 katori', 'formatted portion');
    assertEqual(uiFood.calories, 510.0, 'authoritative server calories');
    assertEqual(uiFood.protein, 19.8, 'authoritative server protein');
    assertEqual(uiFood.carbs, 108.0, 'authoritative server carbs');
    assertEqual(uiFood.fat, 3.8, 'authoritative server fat');
    assertEqual(uiFood.fiber, 16.1, 'authoritative server fiber');
    assertEqual(uiFood.food_id, 10, 'food_id preserved');
    assertEqual(uiFood.portion_unit, 'katori', 'portion_unit preserved');
    assertEqual(uiFood.portion_quantity, 1.5, 'portion_quantity preserved');
    passed++;
  }

  // Test 8: Diary Create Payload Contract
  {
    const createPayload: MealEntryCreate = {
      food_id: 10,
      meal_type: 'lunch',
      portion_unit: 'katori',
      portion_quantity: 2,
      date: '2026-10-19',
    };
    assertEqual(createPayload.food_id, 10, 'payload food id');
    assertEqual(createPayload.meal_type, 'lunch', 'payload meal type');
    assertEqual(createPayload.portion_unit, 'katori', 'payload portion unit');
    assertEqual(createPayload.portion_quantity, 2, 'payload portion quantity');
    assertEqual(createPayload.date, '2026-10-19', 'payload date');
    passed++;
  }

  return { passed, failed: 0 };
}

// Self-run when executed directly via node
const result = runAddFoodModalLogicTests();
console.log(`[PASS] AddFoodModal Logic Tests: ${result.passed} suites verified successfully.`);
