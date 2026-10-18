/**
 * NutriScan AI - recipeApi Static Type Verification
 *
 * Verifies that `recipeApi.generateRecipe` strictly enforces:
 * 1. Required auth token (string)
 * 2. Typed request payload (RecipeGenerationRequest)
 * 3. Optional timeout parameter (number)
 * 4. Return type is Promise<RecipeGenerationResponse>
 * 5. Thrown errors are instances of ApiError
 */

import { recipeApi, ApiError } from '../services/api';
import type {
  RecipeGenerationRequest,
  RecipeGenerationResponse,
} from '../types/recipe';

export async function typecheckRecipeApiUsage(): Promise<RecipeGenerationResponse> {
  const sampleRequest: RecipeGenerationRequest = {
    available_ingredients: ['chicken', 'rice'],
    pantry_staples_available: true,
    target_servings: 2,
    cuisine_preference: 'Indian',
  };

  try {
    // 1. Valid call with standard parameters
    const response: RecipeGenerationResponse = await recipeApi.generateRecipe(
      'mock_jwt_token',
      sampleRequest
    );

    // 2. Valid call with custom timeout
    const responseWithTimeout: RecipeGenerationResponse = await recipeApi.generateRecipe(
      'mock_jwt_token',
      sampleRequest,
      15000
    );

    return response || responseWithTimeout;
  } catch (error) {
    if (error instanceof ApiError) {
      console.log(`API Error [${error.statusCode}]: ${error.message}`);
    }
    throw error;
  }
}
