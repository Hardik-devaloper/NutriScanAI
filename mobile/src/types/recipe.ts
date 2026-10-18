/**
 * NutriScan AI - Recipe Generation Domain Types & API Contracts
 *
 * TypeScript definitions strictly mirrored from backend Pydantic schemas:
 * - backend/app/schemas/recipe_generator.py
 * - backend/app/schemas/nutrition.py
 *
 * Covers:
 * 1. AI dynamic recipe generation request & response
 * 2. Catalog enrichment & data confidence ('verified' | 'calculated' | 'estimated')
 * 3. Fail-closed allergy and dietary safety evaluation
 * 4. Transparent nutrient completeness records (preserving NULLs without zeroing)
 */

export type DataConfidence = 'verified' | 'calculated' | 'estimated';

export type SafetyStatus = 'safe' | 'unsafe' | 'unresolved';

export type PreparationState = 'raw' | 'cooked';

export type BudgetTier = 'budget' | 'moderate' | 'flexible';

export type MealType = 'breakfast' | 'lunch' | 'dinner' | 'snack';

/**
 * Client request payload for dynamic AI recipe generation.
 * Maps to backend `RecipeGenerationRequest`.
 */
export interface RecipeGenerationRequest {
  /**
   * List of ingredients declared by user (1 to 25 items).
   */
  available_ingredients: string[];

  /**
   * Whether common pantry staples (salt, water, common spices, basic oil) are assumed available.
   * Defaults to true.
   */
  pantry_staples_available?: boolean;

  /**
   * Optional maximum total cooking + prep time in minutes (5 to 180).
   */
  max_cooking_time_minutes?: number | null;

  /**
   * Target number of servings (1 to 12). Defaults to 2.
   */
  target_servings?: number;

  /**
   * Budget preference tier: 'budget', 'moderate', or 'flexible'. Defaults to 'moderate'.
   */
  budget_tier?: BudgetTier | string;

  /**
   * Optional meal category: 'breakfast', 'lunch', 'dinner', or 'snack'.
   */
  meal_type?: MealType | string | null;

  /**
   * Culinary style preference (e.g. 'Indian', 'North Indian', 'South Indian', 'Continental').
   * Defaults to 'Indian'.
   */
  cuisine_preference?: string;
}

/**
 * Enriched recipe ingredient item presented in the final API response.
 * Maps to backend `RecipeIngredientItem`.
 */
export interface RecipeIngredientItem {
  name: string;
  quantity: number;
  unit: string;
  gram_weight: number | null;
  preparation_state: PreparationState | string;
  is_available: boolean;
  is_pantry_staple: boolean;
  is_missing: boolean;
  in_catalog: boolean;
  food_id?: number | null;
  data_confidence: DataConfidence | string;
}

/**
 * Transparent record showing completeness status of an optional nutrient.
 * Strictly preserves unknown nutrients without ever replacing them with zero.
 * Maps to backend `NutrientCompleteness`.
 */
export interface NutrientCompleteness {
  known_subtotal: number;
  is_complete: boolean;
  missing_count: number;
  missing_ingredient_names: string[];
}

/**
 * Calculated nutritional values for an individual ingredient portion.
 * Maps to backend `IngredientNutrientBreakdown`.
 */
export interface IngredientNutrientBreakdown {
  food_id?: number | null;
  name: string;
  quantity: number;
  unit: string;
  gram_weight: number | null;
  preparation_state: PreparationState | string;
  data_confidence: DataConfidence | string;
  calories?: number | null;
  protein?: number | null;
  carbs?: number | null;
  fat?: number | null;
  fiber?: number | null;
  sugar?: number | null;
  sodium_mg?: number | null;
}

/**
 * Aggregated nutritional profile for the entire generated recipe.
 * Preserves null when any ingredient has unknown value for that nutrient.
 * Maps to backend `RecipeNutritionSummary`.
 */
export interface RecipeNutritionSummary {
  servings: number;
  total_weight_g: number;
  data_confidence: DataConfidence | string;
  calories?: number | null;
  protein?: number | null;
  carbs?: number | null;
  fat?: number | null;
  fiber?: number | null;
  sugar?: number | null;
  sodium_mg?: number | null;
  calories_completeness?: NutrientCompleteness;
  protein_completeness?: NutrientCompleteness;
  carbs_completeness?: NutrientCompleteness;
  fat_completeness?: NutrientCompleteness;
  fiber_completeness: NutrientCompleteness;
  sugar_completeness: NutrientCompleteness;
  sodium_completeness: NutrientCompleteness;
  per_serving_calories?: number | null;
  per_serving_protein?: number | null;
  per_serving_carbs?: number | null;
  per_serving_fat?: number | null;
  per_serving_fiber?: number | null;
  per_serving_sugar?: number | null;
  per_serving_sodium_mg?: number | null;
  ingredients: IngredientNutrientBreakdown[];
  notes: string[];
}

/**
 * Detected allergen conflict against user health profile.
 * Maps to backend `AllergenViolation`.
 */
export interface AllergenViolation {
  ingredient_name: string;
  detected_allergen: string;
  user_allergy: string;
  matched_alias: string;
  reason: string;
}

/**
 * Detected dietary restriction conflict (e.g. vegetarian, vegan).
 * Maps to backend `DietaryViolation`.
 */
export interface DietaryViolation {
  ingredient_name: string;
  dietary_type: string;
  user_preference: string;
  reason: string;
}

/**
 * Informational warning for chronic health conditions (e.g. diabetes, hypertension).
 * Maps to backend `HealthWarning`.
 */
export interface HealthWarning {
  condition: string;
  warning_type: string;
  message: string;
  disclaimer?: string;
}

/**
 * Safe alternative ingredient suggested to avoid an allergen or restriction.
 * Maps to backend `SubstitutionSuggestion`.
 */
export interface SubstitutionSuggestion {
  original_ingredient: string;
  suggested_ingredient: string;
  reason: string;
  is_safe_for_user: boolean;
  revalidation_notes: string;
}

/**
 * Ketogenic diet suitability assessment.
 * Maps to backend `KetoAssessment`.
 */
export interface KetoAssessment {
  is_keto_friendly: boolean;
  net_carbs_per_serving?: number | null;
  carb_calorie_percentage?: number | null;
  assessment: string;
  disclaimer?: string;
}

/**
 * Comprehensive allergy and dietary safety evaluation result.
 * Fails closed: is_safe is true ONLY when safety_status is 'safe'.
 * Maps to backend `SafetyEvaluationResult`.
 */
export interface SafetyEvaluationResult {
  safety_status: SafetyStatus;
  is_safe: boolean;
  allergen_violations: AllergenViolation[];
  unresolved_allergens: string[];
  dietary_violations: DietaryViolation[];
  keto_assessment?: KetoAssessment | null;
  health_warnings: HealthWarning[];
  safe_substitutions: SubstitutionSuggestion[];
  disclaimer: string;
}

/**
 * Metadata recorded by backend about the AI generation process.
 */
export interface AIMetadata {
  provider: string;
  model: string;
  latency_ms: number;
  [key: string]: any;
}

/**
 * Dual-phase validated recipe response returned from backend.
 * Maps to backend `RecipeGenerationResponse`.
 */
export interface RecipeGenerationResponse {
  recipe_id: string;
  title: string;
  description: string;
  servings: number;
  prep_time_minutes: number;
  cook_time_minutes: number;
  total_time_minutes: number;
  ingredients: RecipeIngredientItem[];
  instructions: string[];
  pantry_staples_used: string[];
  missing_ingredients: string[];
  unresolved_ingredients: string[];
  nutrition: RecipeNutritionSummary;
  safety: SafetyEvaluationResult;
  ai_metadata: AIMetadata;
}
