/**
 * NutriScan AI - Core Domain Types
 */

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

export interface FoodItem {
  id: string;
  name: string;
  portion: string;
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
  category?: string;
  loggedAt?: string;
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
      calories += item.calories;
      protein += item.protein;
      carbs += item.carbs;
      fat += item.fat;
    }
  }

  return { calories, protein, carbs, fat };
}
