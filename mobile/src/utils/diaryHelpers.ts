/**
 * NutriScan AI - Food Diary & Portion Calculation Helpers
 *
 * Pure utility functions for calibrated portion scaling, dynamic nutrition
 * preview generation, strict null preservation, diary date formatting,
 * and mapping backend diary summaries into mobile UI models.
 */

import type {
  FoodSearchItem,
  FoodDetailResponse,
  FoodPortion,
  DailyDiarySummary,
  DailySummary,
  MealSectionData,
  MealType,
} from '../types/nutrition';
import { mapMealEntryToFoodItem } from '../types/nutrition';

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
 * Calculates estimated nutritional breakdown for a food portion preview.
 * Strictly preserves null/unknown micronutrients without fabricating 0 values.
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
 * Resolves target diary date in strict YYYY-MM-DD format.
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
 * Returns today's local date string in YYYY-MM-DD format.
 */
export function getTodayDateString(): string {
  return resolveDiaryDate();
}

/**
 * Offsets a YYYY-MM-DD date by a given number of days.
 */
export function offsetDate(dateStr: string, deltaDays: number): string {
  const parts = dateStr.trim().split('-').map(Number);
  if (parts.length !== 3 || parts.some(isNaN)) {
    return getTodayDateString();
  }
  const [y, m, d] = parts;
  const dt = new Date(y, m - 1, d);
  dt.setDate(dt.getDate() + deltaDays);

  const year = dt.getFullYear();
  const month = String(dt.getMonth() + 1).padStart(2, '0');
  const day = String(dt.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

/**
 * Formats a YYYY-MM-DD string into a human-readable display label:
 * e.g. "Today, Oct 19", "Yesterday, Oct 18", or "Wed, Oct 15"
 */
export function formatDateDisplay(dateStr: string): string {
  const parts = dateStr.trim().split('-').map(Number);
  if (parts.length !== 3 || parts.some(isNaN)) {
    return dateStr;
  }
  const [y, m, d] = parts;
  const target = new Date(y, m - 1, d);
  const todayStr = getTodayDateString();

  if (dateStr === todayStr) {
    const monthName = target.toLocaleDateString('en-US', { month: 'short' });
    return `Today, ${monthName} ${d}`;
  }

  const yesterdayStr = offsetDate(todayStr, -1);
  if (dateStr === yesterdayStr) {
    const monthName = target.toLocaleDateString('en-US', { month: 'short' });
    return `Yesterday, ${monthName} ${d}`;
  }

  const tomorrowStr = offsetDate(todayStr, 1);
  if (dateStr === tomorrowStr) {
    const monthName = target.toLocaleDateString('en-US', { month: 'short' });
    return `Tomorrow, ${monthName} ${d}`;
  }

  const dayName = target.toLocaleDateString('en-US', { weekday: 'short' });
  const monthName = target.toLocaleDateString('en-US', { month: 'short' });
  return `${dayName}, ${monthName} ${d}`;
}

/**
 * Maps a backend DailyDiarySummary into the HomeScreen DailySummary domain model.
 */
export function mapDailyDiarySummaryToDailyData(
  summary: DailyDiarySummary,
  currentWaterMl = 0,
  currentSteps = 0
): DailySummary {
  const targetCalories = summary.target_calories || summary.calories.target || 0;

  const mealDefinitions: { type: MealType; title: string; timeRange: string; pct: number }[] = [
    { type: 'breakfast', title: 'Breakfast', timeRange: '7:00 AM - 10:00 AM', pct: 0.25 },
    { type: 'lunch', title: 'Lunch', timeRange: '12:30 PM - 2:30 PM', pct: 0.35 },
    { type: 'dinner', title: 'Dinner', timeRange: '7:30 PM - 9:30 PM', pct: 0.30 },
    { type: 'snack', title: 'Snacks & Fuel', timeRange: 'Throughout the day', pct: 0.10 },
  ];

  const meals: MealSectionData[] = mealDefinitions.map((def) => {
    const section = summary.meals[def.type];
    const items = section?.items ? section.items.map(mapMealEntryToFoodItem) : [];
    return {
      type: def.type,
      title: def.title,
      timeRange: def.timeRange,
      targetCalories: targetCalories > 0 ? Math.round(targetCalories * def.pct) : 0,
      items,
    };
  });

  return {
    date: formatDateDisplay(summary.date),
    streakDays: summary.total_entries > 0 ? 1 : 0,
    calories: {
      consumed: Math.round(summary.calories.consumed),
      target: targetCalories,
      burned: Math.round(currentSteps * 0.04),
    },
    protein: {
      current: Math.round(summary.macros.protein.consumed * 10) / 10,
      target: summary.macros.protein.target ? Math.round(summary.macros.protein.target) : 0,
      unit: summary.macros.protein.unit || 'g',
    },
    carbs: {
      current: Math.round(summary.macros.carbs.consumed * 10) / 10,
      target: summary.macros.carbs.target ? Math.round(summary.macros.carbs.target) : 0,
      unit: summary.macros.carbs.unit || 'g',
    },
    fat: {
      current: Math.round(summary.macros.fat.consumed * 10) / 10,
      target: summary.macros.fat.target ? Math.round(summary.macros.fat.target) : 0,
      unit: summary.macros.fat.unit || 'g',
    },
    water: {
      consumedMl: currentWaterMl,
      targetMl: 2500,
    },
    activity: {
      steps: currentSteps,
      stepsGoal: 10000,
      activeMinutes: Math.round(currentSteps / 100),
      activeMinutesGoal: 45,
      burnedCalories: Math.round(currentSteps * 0.04),
    },
    meals,
  };
}
