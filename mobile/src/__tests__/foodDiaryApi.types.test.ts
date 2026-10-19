/**
 * NutriScan AI - foodApi & diaryApi Static Type Verification
 *
 * Verifies that `foodApi` and `diaryApi` methods strictly enforce:
 * 1. Required auth tokens (string) on diary operations
 * 2. Strongly typed request payloads (MealEntryCreate, MealEntryUpdate)
 * 3. Accurate return types (FoodSearchItem[], FoodDetailResponse, MealEntry, MealEntry[], DailyDiarySummary, DiaryDeleteResponse)
 * 4. Error handling via ApiError
 */

import { foodApi, diaryApi, ApiError } from '../services/api';
import type {
  FoodSearchItem,
  FoodDetailResponse,
  MealEntry,
  MealEntryCreate,
  MealEntryUpdate,
  DailyDiarySummary,
  DiaryDeleteResponse,
} from '../types/nutrition';

export async function typecheckFoodAndDiaryApiUsage(): Promise<void> {
  const mockToken = 'mock_jwt_access_token';

  try {
    // 1. Food Catalog APIs
    const searchResults: FoodSearchItem[] = await foodApi.searchFoods('wheat', 10);
    const detail: FoodDetailResponse = await foodApi.getFoodDetail(1);

    // 2. Diary Entry Creation
    const createPayload: MealEntryCreate = {
      food_id: 1,
      meal_type: 'breakfast',
      portion_unit: 'katori',
      portion_quantity: 1.5,
      date: '2026-10-19',
    };
    const createdEntry: MealEntry = await diaryApi.createEntry(mockToken, createPayload);

    // 3. Diary Entry Listing
    const entries: MealEntry[] = await diaryApi.getEntries(mockToken, '2026-10-19', 'breakfast');

    // 4. Daily Summary
    const summary: DailyDiarySummary = await diaryApi.getSummary(mockToken, '2026-10-19');

    // 5. Update Entry
    const updatePayload: MealEntryUpdate = {
      portion_quantity: 2.0,
      meal_type: 'lunch',
    };
    const updatedEntry: MealEntry = await diaryApi.updateEntry(mockToken, 101, updatePayload);

    // 6. Delete Entry
    const deleteRes: DiaryDeleteResponse = await diaryApi.deleteEntry(mockToken, 101);

    // Verify non-null assignments to prevent unused variable warnings
    if (
      !searchResults ||
      !detail ||
      !createdEntry ||
      !entries ||
      !summary ||
      !updatedEntry ||
      !deleteRes.success
    ) {
      throw new Error('Typecheck failed');
    }
  } catch (error) {
    if (error instanceof ApiError) {
      console.log(`API Error [${error.statusCode}]: ${error.message}`);
    }
    throw error;
  }
}
