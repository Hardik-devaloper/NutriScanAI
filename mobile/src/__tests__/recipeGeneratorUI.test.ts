/**
 * NutriScan AI - Recipe Generator UI & State Logic Tests
 *
 * Validates the core logic used in RecipeGeneratorModal:
 * 1. Ingredient input parsing, trimming, comma-splitting, deduplication & limit rules
 * 2. Strict 3-state Allergy & Safety Evaluation (SAFE, UNSAFE, UNRESOLVED)
 * 3. Transparent nutrition formatting: strict preservation of NULL without zeroing
 * 4. API error message mapping for HTTP 401, 429, 502, 503, 504
 *
 * Runs without external Node type dependencies.
 */

import type {
  RecipeGenerationResponse,
  RecipeNutritionSummary,
  SafetyEvaluationResult,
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

// Mirror of RecipeGeneratorModal's ingredient addition logic
export function parseAndValidateIngredients(
  currentList: string[],
  rawInput: string,
  maxLimit: number = 25
): { updatedList: string[]; error: string | null } {
  const trimmed = rawInput.trim();
  if (!trimmed) {
    return { updatedList: currentList, error: 'Please enter an ingredient name.' };
  }

  const itemsToAdd = trimmed
    .split(',')
    .map((i) => i.trim().toLowerCase())
    .filter((i) => i.length > 0);

  const existingLower = currentList.map((i) => i.toLowerCase());
  const duplicates: string[] = [];
  const newItems: string[] = [];

  for (const item of itemsToAdd) {
    if (existingLower.includes(item) || newItems.includes(item)) {
      duplicates.push(item);
    } else {
      newItems.push(item);
    }
  }

  if (currentList.length + newItems.length > maxLimit) {
    return {
      updatedList: currentList,
      error: `Maximum ${maxLimit} ingredients supported by the recipe generator.`,
    };
  }

  if (newItems.length === 0 && duplicates.length > 0) {
    return {
      updatedList: currentList,
      error: `"${duplicates.join(', ')}" is already in your ingredients list.`,
    };
  }

  return {
    updatedList: [...currentList, ...newItems],
    error: null,
  };
}

// Mirror of RecipeGeneratorModal's nutrition null display formatter
export function formatOptionalNutrient(
  value: number | null | undefined,
  unit: string
): string {
  if (value === null || value === undefined) {
    return 'Unknown / Not available';
  }
  return `${value}${unit}`;
}

// Mirror of RecipeGeneratorModal's 3-state safety evaluator
export function classifySafetyState(safety: SafetyEvaluationResult): 'SAFE' | 'UNSAFE' | 'UNRESOLVED' {
  if (safety.safety_status === 'safe' && safety.is_safe === true) {
    return 'SAFE';
  }
  if (safety.safety_status === 'unsafe') {
    return 'UNSAFE';
  }
  return 'UNRESOLVED';
}

// Mirror of RecipeGeneratorModal's HTTP error message mapper
export function mapApiErrorToUserMessage(statusCode: number, serverMsg?: string): string {
  switch (statusCode) {
    case 401:
      return 'Session Expired: Please log out and sign in again to generate recipes.';
    case 429:
      return 'Rate limit exceeded: You have reached the recipe generation limit. Please wait a minute before requesting another recipe.';
    case 502:
      return 'AI Service Error: The AI provider returned an invalid or unparseable response. Please try again.';
    case 503:
      return 'AI Service Unavailable: The recipe generation service is temporarily offline. Please try again shortly.';
    case 504:
    case 408:
      return 'Request Timed Out: The AI took longer than 25 seconds to generate. Please try again with fewer or simpler ingredients.';
    default:
      return serverMsg || 'Failed to generate recipe. Please try again.';
  }
}

// Mirror of RecipeGeneratorModal's guest/auth check
export function validateAuthForRecipeGeneration(
  token: string | null,
  isGuestMode: boolean
): { canGenerate: boolean; error: string | null } {
  if (!token) {
    return {
      canGenerate: false,
      error: isGuestMode
        ? 'Authentication Required: Please sign in or create an account to generate personalized AI recipes. Guest preview mode does not support live AI generation.'
        : 'Authentication Required: Please sign in to your account to generate recipes.',
    };
  }
  return { canGenerate: true, error: null };
}

export function runRecipeGeneratorUITests(): { passed: number; total: number } {
  let passed = 0;

  // 1. Ingredient input tests: trimming, comma-splitting, deduplication
  {
    const initial = ['tomato', 'onion'];
    
    // Test empty input
    const emptyRes = parseAndValidateIngredients(initial, '   ');
    assertEqual(emptyRes.error, 'Please enter an ingredient name.', 'empty input rejection');
    assertEqual(emptyRes.updatedList.length, 2, 'list unchanged on empty');
    passed++;

    // Test single valid item
    const singleRes = parseAndValidateIngredients(initial, 'Garlic');
    assertEqual(singleRes.error, null, 'single item accepted');
    assertEqual(singleRes.updatedList.length, 3, 'single item added');
    assertEqual(singleRes.updatedList[2], 'garlic', 'normalized to lowercase');
    passed++;

    // Test comma-separated items
    const commaRes = parseAndValidateIngredients(initial, 'spinach, chickpeas, ginger');
    assertEqual(commaRes.error, null, 'comma separated accepted');
    assertEqual(commaRes.updatedList.length, 5, 'three items added');
    passed++;

    // Test duplicate item (case-insensitive)
    const dupRes = parseAndValidateIngredients(initial, 'TOMATO');
    assert(dupRes.error !== null && dupRes.error.includes('already in your ingredients list'), 'duplicate detected');
    assertEqual(dupRes.updatedList.length, 2, 'duplicate not added');
    passed++;

    // Test max limit rule (25 items)
    const bigList = Array.from({ length: 24 }, (_, i) => `item_${i}`);
    const overflowRes = parseAndValidateIngredients(bigList, 'item_a, item_b');
    assert(overflowRes.error !== null && overflowRes.error.includes('Maximum 25'), 'max limit enforced');
    passed++;
  }

  // 2. Nutrition NULL preservation tests
  {
    // Present value format
    const fiberText = formatOptionalNutrient(3.2, 'g');
    assertEqual(fiberText, '3.2g', 'numeric fiber formatting');

    // Strict NULL preservation: never return 0 or fabricated value
    const nullFiber = formatOptionalNutrient(null, 'g');
    assertEqual(nullFiber, 'Unknown / Not available', 'null fiber preservation');

    const undefinedSodium = formatOptionalNutrient(undefined, 'mg');
    assertEqual(undefinedSodium, 'Unknown / Not available', 'undefined sodium preservation');

    assert(nullFiber !== '0g', 'null is never replaced by zero');
    passed++;
  }

  // 3. Safety 3-state classification tests
  {
    // SAFE state: only when status is 'safe' AND is_safe is true
    const safeSafety: SafetyEvaluationResult = {
      safety_status: 'safe',
      is_safe: true,
      allergen_violations: [],
      unresolved_allergens: [],
      dietary_violations: [],
      keto_assessment: null,
      health_warnings: [],
      safe_substitutions: [],
      disclaimer: 'disclaimer',
    };
    assertEqual(classifySafetyState(safeSafety), 'SAFE', 'safe state classified correctly');

    // UNSAFE state: when status is 'unsafe'
    const unsafeSafety: SafetyEvaluationResult = {
      safety_status: 'unsafe',
      is_safe: false,
      allergen_violations: [
        {
          ingredient_name: 'peanut oil',
          detected_allergen: 'peanuts',
          user_allergy: 'peanuts',
          matched_alias: 'peanut',
          reason: 'Allergen detected',
        },
      ],
      unresolved_allergens: [],
      dietary_violations: [],
      keto_assessment: null,
      health_warnings: [],
      safe_substitutions: [
        {
          original_ingredient: 'peanut oil',
          suggested_ingredient: 'olive oil',
          reason: 'Safe alternative',
          is_safe_for_user: true,
          revalidation_notes: 'Olive oil does not contain peanuts',
        },
      ],
      disclaimer: 'disclaimer',
    };
    assertEqual(classifySafetyState(unsafeSafety), 'UNSAFE', 'unsafe state classified correctly');
    assert(classifySafetyState(unsafeSafety) !== 'SAFE', 'unsafe is never classified as safe');

    // UNRESOLVED state: fails closed (is_safe is false)
    const unresolvedSafety: SafetyEvaluationResult = {
      safety_status: 'unresolved',
      is_safe: false,
      allergen_violations: [],
      unresolved_allergens: ['mystery paste'],
      dietary_violations: [],
      keto_assessment: null,
      health_warnings: [],
      safe_substitutions: [],
      disclaimer: 'disclaimer',
    };
    assertEqual(classifySafetyState(unresolvedSafety), 'UNRESOLVED', 'unresolved state classified correctly');
    assert(classifySafetyState(unresolvedSafety) !== 'SAFE', 'unresolved is never classified as safe');
    passed++;
  }

  // 4. API Error mapping tests
  {
    const err429 = mapApiErrorToUserMessage(429);
    assert(err429.includes('Rate limit exceeded'), '429 rate limit mapped');

    const err502 = mapApiErrorToUserMessage(502);
    assert(err502.includes('AI Service Error'), '502 error mapped');

    const err503 = mapApiErrorToUserMessage(503);
    assert(err503.includes('AI Service Unavailable'), '503 provider unavailable mapped');

    const err504 = mapApiErrorToUserMessage(504);
    assert(err504.includes('Request Timed Out'), '504 timeout mapped');

    const err401 = mapApiErrorToUserMessage(401);
    assert(err401.includes('Session Expired'), '401 session expired mapped');

    const errCustom = mapApiErrorToUserMessage(400, 'Bad Request detail');
    assertEqual(errCustom, 'Bad Request detail', 'custom message preserved');
    passed++;
  }

  // 5. Guest & Auth validation tests
  {
    // Guest user without token
    const guestRes = validateAuthForRecipeGeneration(null, true);
    assertEqual(guestRes.canGenerate, false, 'guest cannot generate');
    assert(
      guestRes.error !== null && guestRes.error.includes('Guest preview mode does not support live AI generation'),
      'clear guest auth message displayed'
    );

    // Unauthenticated user
    const unauthRes = validateAuthForRecipeGeneration(null, false);
    assertEqual(unauthRes.canGenerate, false, 'unauthenticated user cannot generate');
    assert(
      unauthRes.error !== null && unauthRes.error.includes('Please sign in to your account'),
      'clear sign-in message displayed'
    );

    // Authenticated user with token
    const authRes = validateAuthForRecipeGeneration('valid_bearer_token', false);
    assertEqual(authRes.canGenerate, true, 'authenticated user can generate');
    assertEqual(authRes.error, null, 'no error for authenticated user');
    passed++;
  }

  return { passed, total: passed };
}

// Auto-run if executed directly via Node
if (typeof process !== 'undefined' && process.argv && process.argv[1]?.includes('recipeGeneratorUI.test')) {
  try {
    const results = runRecipeGeneratorUITests();
    console.log(`[PASS] Recipe Generator UI Tests: ${results.passed} suites verified successfully.`);
  } catch (err: any) {
    console.error(`[FAIL] Recipe Generator UI Test Error:`, err.message);
    process.exit(1);
  }
}
