/**
 * NutriScan AI - Core Domain Types & Food Diary API Contracts
 *
 * Modeled strictly from backend Pydantic schemas:
 * - backend/app/schemas/food.py
 * - backend/app/schemas/diary.py
 * - backend/app/schemas/nutrition.py
 */

export type DataConfidence = 'verified' | 'calculated' | 'estimated';

export interface MacroTarget {
  current: number;
  target: number;
  unit: string;
}

export interface CalorieSummary {
  consumed: number;
  target: number;
  burned: number;
}

export interface WaterSummary {
  consumedMl: number;
  targetMl: number;
}

/**
 * UI Food Item Representation
 * Extended to support full verified catalog & diary fields without breaking existing screens.
 */
export interface FoodItem {
  id: string;
  name: string;
  portion: string;
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
  fiber?: number | null;
  sugar?: number | null;
  sodium_mg?: number | null;
  category?: string;
  loggedAt?: string;
  food_id?: number | null;
  portion_id?: number | null;
  portion_unit?: string;
  portion_quantity?: number;
  gram_weight_consumed?: number;
  data_confidence?: DataConfidence | string;
}

export type MealType = 'breakfast' | 'lunch' | 'dinner' | 'snack';

export interface MealSectionData {
  type: MealType;
  title: string;
  timeRange: string;
  targetCalories: number;
  items: FoodItem[];
}

export interface ActivitySummary {
  steps: number;
  stepsGoal: number;
  activeMinutes: number;
  activeMinutesGoal: number;
  burnedCalories: number;
}

export interface DailySummary {
  date: string;
  calories: CalorieSummary;
  protein: MacroTarget;
  carbs: MacroTarget;
  fat: MacroTarget;
  water: WaterSummary;
  activity: ActivitySummary;
  meals: MealSectionData[];
  streakDays: number;
}

export type DashboardMode = 'normal' | 'empty' | 'loading';
export type NavigationTab = 'home' | 'food' | 'workouts' | 'profile';

export interface MealNutritionalTotals {
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
}

/**
 * Calibrated Food Portion option from catalog
 * Maps to backend `FoodPortionResponse`
 */
export interface FoodPortion {
  id: number;
  food_id: number;
  unit_name: string;
  gram_weight: number;
  description?: string | null;
  is_default: boolean;
}

/**
 * Food item returned from catalog search
 * Maps to backend `FoodSearchItem`
 */
export interface FoodSearchItem {
  id: number;
  name: string;
  regional_name?: string | null;
  category: string;
  dietary_type: string;
  brand?: string | null;
  barcode?: string | null;
  data_source: string;
  source_attribution?: string | null;
  preparation_type: string;
  data_confidence: DataConfidence | string;
  serving_basis: string;
  calories_per_100g: number;
  protein_per_100g: number;
  carbs_per_100g: number;
  fat_per_100g: number;
  fiber_per_100g?: number | null;
  sugar_per_100g?: number | null;
  sodium_mg_per_100g?: number | null;
  portions: FoodPortion[];
}

export type FoodDetailResponse = FoodSearchItem;

/**
 * Client payload to log a meal entry
 * Maps to backend `MealEntryCreate`
 */
export interface MealEntryCreate {
  food_id: number;
  meal_type: MealType;
  portion_unit: string;
  portion_quantity: number;
  date?: string | null;
  preparation_state?: 'raw' | 'cooked' | string;
}

/**
 * Client payload to update an existing meal entry
 * Maps to backend `MealEntryUpdate`
 */
export interface MealEntryUpdate {
  portion_quantity?: number | null;
  portion_unit?: string | null;
  meal_type?: MealType | null;
  date?: string | null;
  preparation_state?: 'raw' | 'cooked' | string | null;
}

/**
 * Logged meal entry response snapshot
 * Maps to backend `MealEntryResponse`
 */
export interface MealEntry {
  id: number;
  user_id: number;
  date: string;
  meal_type: MealType | string;
  food_id: number | null;
  portion_id: number | null;
  food_name: string;
  portion_unit: string;
  portion_quantity: number;
  gram_weight_consumed: number;
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
  fiber: number | null;
  sugar: number | null;
  sodium_mg: number | null;
  data_confidence: DataConfidence | string;
  logged_at: string;
  created_at: string;
  updated_at: string;
}

/**
 * Single nutrient target and consumption metric
 */
export interface DailyNutrientSummary {
  consumed: number;
  target?: number | null;
  unit: string;
}

/**
 * Calorie budget progress
 */
export interface DailyCalorieSummary {
  consumed: number;
  target?: number | null;
  remaining?: number | null;
  unit: string;
}

/**
 * Micronutrient completeness indicator (preserves NULLs without fabricating zero)
 */
export interface MicronutrientSummaryItem {
  known_subtotal: number;
  is_complete: boolean;
  missing_count: number;
  unit: string;
}

/**
 * Grouped meal section in daily summary
 */
export interface MealSectionSummary {
  meal_type: MealType | string;
  total_calories: number;
  total_protein: number;
  total_carbs: number;
  total_fat: number;
  items: MealEntry[];
}

/**
 * Aggregated daily diary summary returned by `GET /api/v1/diary/summary`
 * Maps to backend `DailyDiarySummaryResponse`
 */
export interface DailyDiarySummary {
  date: string;
  target_calories?: number | null;
  calories: DailyCalorieSummary;
  macros: {
    protein: DailyNutrientSummary;
    carbs: DailyNutrientSummary;
    fat: DailyNutrientSummary;
    [key: string]: DailyNutrientSummary;
  };
  micronutrients: {
    fiber: MicronutrientSummaryItem;
    sugar: MicronutrientSummaryItem;
    sodium_mg: MicronutrientSummaryItem;
    [key: string]: MicronutrientSummaryItem;
  };
  meals: {
    breakfast: MealSectionSummary;
    lunch: MealSectionSummary;
    dinner: MealSectionSummary;
    snack: MealSectionSummary;
    [key: string]: MealSectionSummary;
  };
  total_entries: number;
}

/**
 * Response when a diary entry is deleted
 */
export interface DiaryDeleteResponse {
  success: boolean;
  message: string;
}

/**
 * Converts a backend `MealEntry` snapshot into a UI `FoodItem`.
 */
export function mapMealEntryToFoodItem(entry: MealEntry): FoodItem {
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

/**
 * Calculates total nutritional metrics across all meal sections.
 * Ensures consistent calculation logic across initial summary and dynamic updates.
 */
export function calculateMealTotals(meals: MealSectionData[]): MealNutritionalTotals {
  let calories = 0;
  let protein = 0;
  let carbs = 0;
  let fat = 0;

  for (const meal of meals) {
    for (const item of meal.items) {
      calories += item.calories || 0;
      protein += item.protein || 0;
      carbs += item.carbs || 0;
      fat += item.fat || 0;
    }
  }

  return {
    calories: Math.round(calories * 100) / 100,
    protein: Math.round(protein * 100) / 100,
    carbs: Math.round(carbs * 100) / 100,
    fat: Math.round(fat * 100) / 100,
  };
}
