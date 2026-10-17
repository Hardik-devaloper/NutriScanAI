/**
 * NutriScan AI - Preview & Sample Data
 *
 * [SAMPLE DATA NOTICE]:
 * All values in this file are simulated sample data for design system
 * previewing and local development. They are clearly identified as
 * sample mock records and will be replaced by authenticated backend
 * database queries in upcoming phases.
 */

import { DailySummary, FoodItem, MealSectionData, calculateMealTotals } from '../types/nutrition';

export const SAMPLE_DATA_BANNER = {
  isSample: true,
  badgeText: 'PREVIEW MODE • SAMPLE DATA',
  description: 'Simulated nutrition metrics for UI testing and layout validation.',
};

export const SAMPLE_MEALS: MealSectionData[] = [
  {
    type: 'breakfast',
    title: 'Breakfast',
    timeRange: '7:00 AM - 10:00 AM',
    targetCalories: 550,
    items: [
      {
        id: 'sample-bf-1',
        name: 'Rolled Oats with Almond Milk & Blueberries',
        portion: '1 bowl (60g oats, 150ml milk)',
        calories: 340,
        protein: 14,
        carbs: 58,
        fat: 6,
        loggedAt: '8:15 AM',
      },
      {
        id: 'sample-bf-2',
        name: 'Boiled Free-Range Eggs',
        portion: '2 large eggs',
        calories: 140,
        protein: 12,
        carbs: 1,
        fat: 10,
        loggedAt: '8:25 AM',
      },
    ],
  },
  {
    type: 'lunch',
    title: 'Lunch',
    timeRange: '12:00 PM - 2:30 PM',
    targetCalories: 750,
    items: [
      {
        id: 'sample-ln-1',
        name: 'Grilled Salmon Bowl with Quinoa & Steamed Broccoli',
        portion: '1 plate (150g salmon, 100g quinoa)',
        calories: 620,
        protein: 46,
        carbs: 48,
        fat: 18,
        loggedAt: '1:10 PM',
      },
      {
        id: 'sample-ln-2',
        name: 'Virgin Olive Oil Dressing & Lemon',
        portion: '1 tbsp',
        calories: 110,
        protein: 0,
        carbs: 0,
        fat: 12,
        loggedAt: '1:10 PM',
      },
    ],
  },
  {
    type: 'dinner',
    title: 'Dinner',
    timeRange: '6:30 PM - 9:00 PM',
    targetCalories: 600,
    items: [], // Demonstrates empty meal state with "Add Food" call to action
  },
  {
    type: 'snack',
    title: 'Snacks & Hydration',
    timeRange: 'Anytime',
    targetCalories: 300,
    items: [
      {
        id: 'sample-sn-1',
        name: 'Plain Greek Yogurt with Chia Seeds',
        portion: '150g cup',
        calories: 160,
        protein: 17,
        carbs: 8,
        fat: 5,
        loggedAt: '4:30 PM',
      },
      {
        id: 'sample-sn-2',
        name: 'Raw California Almonds',
        portion: '20 nuts (25g)',
        calories: 150,
        protein: 5,
        carbs: 5,
        fat: 13,
        loggedAt: '4:45 PM',
      },
    ],
  },
];

// Calculated exact initial meal totals: 1,520 kcal, 94g protein, 120g carbs, 64g fat
const sampleTotals = calculateMealTotals(SAMPLE_MEALS);

export const SAMPLE_DAILY_SUMMARY: DailySummary = {
  date: 'Today, Oct 17',
  streakDays: 5,
  calories: {
    consumed: sampleTotals.calories, // 1520 kcal
    target: 2200,
    burned: 420,
  },
  protein: {
    current: sampleTotals.protein, // 94 g
    target: 150,
    unit: 'g',
  },
  carbs: {
    current: sampleTotals.carbs, // 120 g
    target: 245,
    unit: 'g',
  },
  fat: {
    current: sampleTotals.fat, // 64 g
    target: 65,
    unit: 'g',
  },
  water: {
    consumedMl: 1750,
    targetMl: 2500,
  },
  activity: {
    steps: 7420,
    stepsGoal: 10000,
    activeMinutes: 42,
    activeMinutesGoal: 45,
    burnedCalories: 420,
  },
  meals: SAMPLE_MEALS,
};

export const EMPTY_DAILY_SUMMARY: DailySummary = {
  date: 'Today, Oct 17',
  streakDays: 0,
  calories: {
    consumed: 0,
    target: 2200,
    burned: 0,
  },
  protein: {
    current: 0,
    target: 150,
    unit: 'g',
  },
  carbs: {
    current: 0,
    target: 245,
    unit: 'g',
  },
  fat: {
    current: 0,
    target: 65,
    unit: 'g',
  },
  water: {
    consumedMl: 0,
    targetMl: 2500,
  },
  activity: {
    steps: 0,
    stepsGoal: 10000,
    activeMinutes: 0,
    activeMinutesGoal: 45,
    burnedCalories: 0,
  },
  meals: [
    { type: 'breakfast', title: 'Breakfast', timeRange: '7:00 AM - 10:00 AM', targetCalories: 550, items: [] },
    { type: 'lunch', title: 'Lunch', timeRange: '12:00 PM - 2:30 PM', targetCalories: 750, items: [] },
    { type: 'dinner', title: 'Dinner', timeRange: '6:30 PM - 9:00 PM', targetCalories: 600, items: [] },
    { type: 'snack', title: 'Snacks & Hydration', timeRange: 'Anytime', targetCalories: 300, items: [] },
  ],
};

export const QUICK_ADD_PRESETS: FoodItem[] = [
  {
    id: 'preset-1',
    name: 'Grilled Chicken Breast',
    portion: '150g fillet',
    calories: 240,
    protein: 45,
    carbs: 0,
    fat: 5,
    category: 'Protein',
  },
  {
    id: 'preset-2',
    name: 'Brown Rice with Steamed Edamame',
    portion: '1 cup cooked (180g)',
    calories: 260,
    protein: 10,
    carbs: 46,
    fat: 3,
    category: 'Grains',
  },
  {
    id: 'preset-3',
    name: 'Hass Avocado Toast with Sourdough',
    portion: '1 slice with half avocado',
    calories: 220,
    protein: 5,
    carbs: 22,
    fat: 13,
    category: 'Healthy Fats',
  },
  {
    id: 'preset-4',
    name: 'Whey Isolate Shake with Water',
    portion: '1 scoop (30g powder)',
    calories: 120,
    protein: 25,
    carbs: 2,
    fat: 1,
    category: 'Supplement',
  },
  {
    id: 'preset-5',
    name: 'Crisp Honeycrisp Apple',
    portion: '1 medium fruit (180g)',
    calories: 95,
    protein: 0,
    carbs: 25,
    fat: 0,
    category: 'Fruit',
  },
];
