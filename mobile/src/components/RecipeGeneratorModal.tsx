/**
 * NutriScan AI Design System - RecipeGeneratorModal Component
 *
 * Comprehensive AI Recipe Generator interface:
 * 1. Ingredient input with chip management, quick suggestions & duplicate prevention
 * 2. Backend-supported constraint controls (servings, time limit, budget, cuisine, meal type, pantry toggle)
 * 3. Asynchronous generation with progress indicators and robust error handling (429, 503, 504, network)
 * 4. Dual-phase validated recipe results display:
 *    - Strict 3-state Allergy & Dietary Safety Banner (SAFE, UNSAFE, UNRESOLVED)
 *    - Transparent Nutrition Summary with strict NULL preservation (never zeroing unknown nutrients)
 *    - Enriched ingredients checklist with USDA catalog confidence badges ('verified' vs 'estimated')
 *    - Numbered step-by-step culinary instructions
 */

import React, { useState, useEffect } from 'react';
import {
  Modal,
  View,
  Text,
  TextInput,
  StyleSheet,
  Pressable,
  ScrollView,
  ActivityIndicator,
  Switch,
  SafeAreaView,
  Platform,
  KeyboardAvoidingView,
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';
import { Button } from './Button';
import { Card } from './Card';
import { useAuth } from '../context/AuthContext';
import { recipeApi, ApiError } from '../services/api';
import {
  RecipeGenerationRequest,
  RecipeGenerationResponse,
  BudgetTier,
  MealType,
} from '../types/recipe';

export interface RecipeGeneratorModalProps {
  visible: boolean;
  onClose: () => void;
}

// Quick ingredient starter suggestions for fast mobile input
const QUICK_SUGGESTIONS = [
  'Tomato',
  'Onion',
  'Garlic',
  'Spinach',
  'Chicken breast',
  'Chickpeas',
  'Eggs',
  'Rice',
  'Paneer',
  'Potato',
];

const COOKING_TIMES: Array<{ label: string; value: number | null }> = [
  { label: 'Any', value: null },
  { label: '15m', value: 15 },
  { label: '30m', value: 30 },
  { label: '45m', value: 45 },
  { label: '60m', value: 60 },
];

const MEAL_TYPES: Array<{ label: string; value: MealType | null }> = [
  { label: 'Any', value: null },
  { label: 'Breakfast', value: 'breakfast' },
  { label: 'Lunch', value: 'lunch' },
  { label: 'Dinner', value: 'dinner' },
  { label: 'Snack', value: 'snack' },
];

const BUDGET_TIERS: Array<{ label: string; value: BudgetTier }> = [
  { label: 'Budget', value: 'budget' },
  { label: 'Moderate', value: 'moderate' },
  { label: 'Flexible', value: 'flexible' },
];

const CUISINE_OPTIONS = [
  'Indian',
  'North Indian',
  'South Indian',
  'Continental',
  'Mediterranean',
];

export const RecipeGeneratorModal: React.FC<RecipeGeneratorModalProps> = ({
  visible,
  onClose,
}) => {
  const { token, user, isGuestMode } = useAuth();

  // Form state
  const [ingredients, setIngredients] = useState<string[]>(['tomato', 'onion']);
  const [inputText, setInputText] = useState('');
  const [inputError, setInputError] = useState<string | null>(null);

  const [servings, setServings] = useState<number>(2);
  const [maxCookingTime, setMaxCookingTime] = useState<number | null>(null);
  const [mealType, setMealType] = useState<MealType | null>(null);
  const [budgetTier, setBudgetTier] = useState<BudgetTier>('moderate');
  const [cuisinePreference, setCuisinePreference] = useState<string>('Indian');
  const [pantryStaples, setPantryStaples] = useState<boolean>(true);

  // Async generation state
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [generationError, setGenerationError] = useState<string | null>(null);
  const [recipe, setRecipe] = useState<RecipeGenerationResponse | null>(null);
  const [showResults, setShowResults] = useState<boolean>(false);

  // Clear transient error when modal is opened
  useEffect(() => {
    if (visible) {
      setInputError(null);
      setGenerationError(null);
    }
  }, [visible]);

  // Handle adding ingredient chip
  const handleAddIngredient = (rawName?: string) => {
    const raw = (rawName || inputText).trim();
    if (!raw) {
      setInputError('Please enter an ingredient name.');
      return;
    }

    // Split on comma if user typed comma-separated entries
    const itemsToAdd = raw
      .split(',')
      .map((i) => i.trim().toLowerCase())
      .filter((i) => i.length > 0);

    const existingLower = ingredients.map((i) => i.toLowerCase());
    const duplicates: string[] = [];
    const newItems: string[] = [];

    for (const item of itemsToAdd) {
      if (existingLower.includes(item) || newItems.includes(item)) {
        duplicates.push(item);
      } else {
        newItems.push(item);
      }
    }

    if (ingredients.length + newItems.length > 25) {
      setInputError('Maximum 25 ingredients supported by the recipe generator.');
      return;
    }

    if (newItems.length === 0 && duplicates.length > 0) {
      setInputError(`"${duplicates.join(', ')}" is already in your ingredients list.`);
      return;
    }

    setIngredients([...ingredients, ...newItems]);
    setInputText('');
    setInputError(null);
  };

  // Handle removing ingredient chip
  const handleRemoveIngredient = (indexToRemove: number) => {
    setIngredients(ingredients.filter((_, idx) => idx !== indexToRemove));
    setInputError(null);
  };

  // Handle Generate API call
  const handleGenerate = async () => {
    if (ingredients.length === 0) {
      setInputError('Please add at least one ingredient to generate a recipe.');
      return;
    }

    if (!token) {
      setGenerationError(
        isGuestMode
          ? 'Authentication Required: Please sign in or create an account to generate personalized AI recipes. Guest preview mode does not support live AI generation.'
          : 'Authentication Required: Please sign in to your account to generate recipes.'
      );
      return;
    }

    setIsGenerating(true);
    setGenerationError(null);

    const payload: RecipeGenerationRequest = {
      available_ingredients: ingredients,
      pantry_staples_available: pantryStaples,
      max_cooking_time_minutes: maxCookingTime,
      target_servings: servings,
      budget_tier: budgetTier,
      meal_type: mealType,
      cuisine_preference: cuisinePreference,
    };

    try {
      const result = await recipeApi.generateRecipe(token, payload);

      setRecipe(result);
      setShowResults(true);
      setIsGenerating(false);
    } catch (err: any) {
      setIsGenerating(false);
      if (err instanceof ApiError) {
        if (err.statusCode === 429) {
          setGenerationError('Rate limit exceeded: You have reached the recipe generation limit. Please wait a minute before requesting another recipe.');
        } else if (err.statusCode === 503) {
          setGenerationError('AI Service Unavailable: The recipe generation service is temporarily offline. Please try again shortly.');
        } else if (err.statusCode === 502) {
          setGenerationError('AI Service Error: The AI provider returned an invalid or unparseable response. Please try again.');
        } else if (err.statusCode === 504 || err.statusCode === 408) {
          setGenerationError('Request Timed Out: The AI took longer than 25 seconds to generate. Please try again with fewer or simpler ingredients.');
        } else if (err.statusCode === 401) {
          setGenerationError('Session Expired: Please log out and sign in again to generate recipes.');
        } else {
          setGenerationError(err.message || 'Failed to generate recipe. Please try again.');
        }
      } else {
        setGenerationError('Network Error: Unable to reach NutriScan server. Please ensure the backend is running.');
      }
    }
  };

  const handleReturnToForm = () => {
    setShowResults(false);
    setGenerationError(null);
  };

  const handleClose = () => {
    setShowResults(false);
    setIsGenerating(false);
    setGenerationError(null);
    onClose();
  };

  return (
    <Modal
      visible={visible}
      animationType="slide"
      presentationStyle="pageSheet"
      onRequestClose={handleClose}
    >
      <SafeAreaView style={styles.safeArea}>
        <KeyboardAvoidingView
          behavior={Platform.OS === 'ios' ? 'padding' : undefined}
          style={styles.keyboardView}
        >
          {/* Header */}
          <View style={styles.header}>
            <View style={styles.headerTitleGroup}>
              <View style={styles.badgeIcon}>
                <Text style={styles.badgeEmoji}>🍳</Text>
              </View>
              <View>
                <Text style={styles.headerTitle}>AI Recipe Generator</Text>
                <Text style={styles.headerSubtitle}>
                  {showResults ? 'Validated Recipe & Nutrition' : 'Craft meals from what you have'}
                </Text>
              </View>
            </View>
            <Pressable
              onPress={handleClose}
              style={({ pressed }) => [
                styles.closeButton,
                pressed && styles.closeButtonPressed,
              ]}
              hitSlop={{ top: 12, bottom: 12, left: 12, right: 12 }}
              accessibilityRole="button"
              accessibilityLabel="Close recipe generator"
            >
              <Text style={styles.closeButtonText}>✕</Text>
            </Pressable>
          </View>

          {/* MAIN CONTENT AREA */}
          {isGenerating ? (
            /* GENERATING / LOADING STATE */
            <View style={styles.loadingContainer}>
              <View style={styles.loadingCard}>
                <ActivityIndicator size="large" color={colors.primary.base} style={styles.loadingSpinner} />
                <Text style={styles.loadingTitle}>Generating Your Recipe</Text>
                <Text style={styles.loadingSubtitle}>
                  Synthesizing ingredients with Gemini AI and verifying safety against your health profile...
                </Text>

                <View style={styles.loadingSteps}>
                  <View style={styles.loadingStepItem}>
                    <Text style={styles.loadingStepIcon}>🔒</Text>
                    <Text style={styles.loadingStepText}>Anonymizing ingredients (Zero PII transmitted)</Text>
                  </View>
                  <View style={styles.loadingStepItem}>
                    <Text style={styles.loadingStepIcon}>✨</Text>
                    <Text style={styles.loadingStepText}>Crafting culinary instructions</Text>
                  </View>
                  <View style={styles.loadingStepItem}>
                    <Text style={styles.loadingStepIcon}>📊</Text>
                    <Text style={styles.loadingStepText}>Calculating USDA catalog portions & macros</Text>
                  </View>
                  <View style={styles.loadingStepItem}>
                    <Text style={styles.loadingStepIcon}>🛡️</Text>
                    <Text style={styles.loadingStepText}>Deterministic allergy & dietary validation</Text>
                  </View>
                </View>
              </View>
            </View>
          ) : showResults && recipe ? (
            /* RECIPE RESULTS VIEW */
            <ScrollView
              style={styles.resultsScroll}
              contentContainerStyle={styles.resultsContainer}
              showsVerticalScrollIndicator={false}
            >
              {/* Recipe Title & Meta Banner */}
              <View style={styles.recipeHeaderCard}>
                <Text style={styles.recipeTitle}>{recipe.title}</Text>
                <Text style={styles.recipeDescription}>{recipe.description}</Text>

                <View style={styles.recipeMetaRow}>
                  <View style={styles.metaBadge}>
                    <Text style={styles.metaBadgeText}>⏱️ {recipe.total_time_minutes} mins</Text>
                  </View>
                  <View style={styles.metaBadge}>
                    <Text style={styles.metaBadgeText}>🍽️ {recipe.servings} servings</Text>
                  </View>
                  <View style={styles.metaBadge}>
                    <Text style={styles.metaBadgeText}>
                      🔥 {recipe.nutrition.per_serving_calories !== null && recipe.nutrition.per_serving_calories !== undefined
                        ? `${Math.round(recipe.nutrition.per_serving_calories)} kcal/serv`
                        : recipe.nutrition.calories_completeness && recipe.nutrition.calories_completeness.known_subtotal > 0
                          ? `~${Math.round(recipe.nutrition.calories_completeness.known_subtotal / recipe.servings)} kcal/serv*`
                          : 'Calories Unknown'}
                    </Text>
                  </View>
                </View>
              </View>

              {/* CRITICAL: ALLERGY & DIETARY SAFETY BANNER (3 DISTINCT STATES) */}
              {recipe.safety.safety_status === 'safe' && recipe.safety.is_safe ? (
                <View style={[styles.safetyCard, styles.safetySafe]}>
                  <View style={styles.safetyHeaderRow}>
                    <Text style={styles.safetyIcon}>✅</Text>
                    <Text style={[styles.safetyTitle, styles.safetySafeText]}>
                      Safe for Your Health Profile
                    </Text>
                  </View>
                  <Text style={styles.safetyDescription}>
                    No allergen or dietary conflicts detected for your registered health profile.
                  </Text>
                  <Text style={styles.safetyDisclaimer}>* {recipe.safety.disclaimer}</Text>
                </View>
              ) : recipe.safety.safety_status === 'unsafe' ? (
                <View style={[styles.safetyCard, styles.safetyUnsafe]}>
                  <View style={styles.safetyHeaderRow}>
                    <Text style={styles.safetyIcon}>🚨</Text>
                    <Text style={[styles.safetyTitle, styles.safetyUnsafeText]}>
                      Safety Warning: Conflict Detected
                    </Text>
                  </View>

                  {/* Allergen Violations */}
                  {recipe.safety.allergen_violations.map((violation, idx) => (
                    <View key={idx} style={styles.violationItem}>
                      <Text style={styles.violationTitle}>
                        ⚠️ Allergen Conflict: {violation.detected_allergen.toUpperCase()}
                      </Text>
                      <Text style={styles.violationReason}>{violation.reason}</Text>
                    </View>
                  ))}

                  {/* Dietary Violations */}
                  {recipe.safety.dietary_violations.map((violation, idx) => (
                    <View key={idx} style={styles.violationItem}>
                      <Text style={styles.violationTitle}>
                        ⚠️ Dietary Restriction: {violation.dietary_type}
                      </Text>
                      <Text style={styles.violationReason}>{violation.reason}</Text>
                    </View>
                  ))}

                  {/* Safe Substitutions */}
                  {recipe.safety.safe_substitutions && recipe.safety.safe_substitutions.length > 0 && (
                    <View style={styles.substitutionsContainer}>
                      <Text style={styles.substitutionsHeader}>🔄 Suggested Safe Alternatives:</Text>
                      {recipe.safety.safe_substitutions.map((sub, idx) => (
                        <View key={idx} style={styles.substitutionItem}>
                          <Text style={styles.substitutionText}>
                            Replace <Text style={{ fontWeight: '700' }}>{sub.original_ingredient}</Text> with{' '}
                            <Text style={{ fontWeight: '700', color: colors.status.success }}>{sub.suggested_ingredient}</Text>
                          </Text>
                          <Text style={styles.substitutionNotes}>{sub.revalidation_notes}</Text>
                        </View>
                      ))}
                    </View>
                  )}

                  <Text style={styles.safetyDisclaimer}>* {recipe.safety.disclaimer}</Text>
                </View>
              ) : (
                /* UNRESOLVED SAFETY STATE */
                <View style={[styles.safetyCard, styles.safetyUnresolved]}>
                  <View style={styles.safetyHeaderRow}>
                    <Text style={styles.safetyIcon}>⚠️</Text>
                    <Text style={[styles.safetyTitle, styles.safetyUnresolvedText]}>
                      Safety Could Not Be Confirmed
                    </Text>
                  </View>
                  <Text style={styles.safetyDescription}>
                    One or more ingredients have uncalibrated safety metadata. User discretion and ingredient inspection is strictly advised.
                  </Text>
                  {recipe.safety.unresolved_allergens.length > 0 && (
                    <Text style={styles.unresolvedList}>
                      Unverified ingredients: {recipe.safety.unresolved_allergens.join(', ')}
                    </Text>
                  )}
                  <Text style={styles.safetyDisclaimer}>* {recipe.safety.disclaimer}</Text>
                </View>
              )}

              {/* Health Warnings & Chronic Conditions */}
              {recipe.safety.health_warnings && recipe.safety.health_warnings.length > 0 && (
                <View style={styles.healthWarningBox}>
                  <Text style={styles.healthWarningTitle}>ℹ️ Health Consideration</Text>
                  {recipe.safety.health_warnings.map((hw, idx) => (
                    <Text key={idx} style={styles.healthWarningText}>
                      • {hw.condition}: {hw.message}
                    </Text>
                  ))}
                </View>
              )}

              {/* Keto Suitability Assessment */}
              {recipe.safety.keto_assessment && (
                <View style={styles.ketoCard}>
                  <View style={styles.ketoHeaderRow}>
                    <Text style={styles.ketoIcon}>🥑</Text>
                    <Text style={styles.ketoTitle}>
                      {recipe.safety.keto_assessment.is_keto_friendly ? 'Keto Friendly' : 'Not Keto Friendly'}
                    </Text>
                    {recipe.safety.keto_assessment.net_carbs_per_serving !== null && (
                      <View style={styles.ketoNetCarbsBadge}>
                        <Text style={styles.ketoNetCarbsText}>
                          {recipe.safety.keto_assessment.net_carbs_per_serving}g net carbs/serv
                        </Text>
                      </View>
                    )}
                  </View>
                  <Text style={styles.ketoAssessmentText}>{recipe.safety.keto_assessment.assessment}</Text>
                </View>
              )}

              {/* NUTRITION PROFILE CARD (WITH TRANSPARENT NULL PRESERVATION) */}
              <View style={styles.nutritionCard}>
                <View style={styles.nutritionHeaderRow}>
                  <Text style={styles.nutritionTitle}>Nutritional Profile (Per Serving)</Text>
                  <View style={styles.confidenceBadge}>
                    <Text style={styles.confidenceText}>
                      {recipe.nutrition.data_confidence === 'verified'
                        ? '✓ Catalog Verified'
                        : recipe.nutrition.calories_completeness && !recipe.nutrition.calories_completeness.is_complete
                          ? '⚠ Incomplete Estimate'
                          : '~ Calculated / Estimated'}
                    </Text>
                  </View>
                </View>

                {/* Macro Split Grid */}
                <View style={styles.macroGrid}>
                  <View style={[styles.macroItem, { borderLeftColor: colors.macros.calories.main }]}>
                    <Text style={styles.macroValue}>
                      {recipe.nutrition.per_serving_calories !== null && recipe.nutrition.per_serving_calories !== undefined
                        ? Math.round(recipe.nutrition.per_serving_calories)
                        : recipe.nutrition.calories_completeness && recipe.nutrition.calories_completeness.known_subtotal > 0
                          ? `~${Math.round(recipe.nutrition.calories_completeness.known_subtotal / recipe.servings)}*`
                          : 'Unknown'}
                    </Text>
                    <Text style={styles.macroLabel}>Calories (kcal)</Text>
                  </View>

                  <View style={[styles.macroItem, { borderLeftColor: colors.macros.protein.main }]}>
                    <Text style={styles.macroValue}>
                      {recipe.nutrition.per_serving_protein !== null && recipe.nutrition.per_serving_protein !== undefined
                        ? `${recipe.nutrition.per_serving_protein.toFixed(1)}g`
                        : recipe.nutrition.protein_completeness && recipe.nutrition.protein_completeness.known_subtotal > 0
                          ? `~${(recipe.nutrition.protein_completeness.known_subtotal / recipe.servings).toFixed(1)}g*`
                          : 'Unknown'}
                    </Text>
                    <Text style={styles.macroLabel}>Protein</Text>
                  </View>

                  <View style={[styles.macroItem, { borderLeftColor: colors.macros.carbs.main }]}>
                    <Text style={styles.macroValue}>
                      {recipe.nutrition.per_serving_carbs !== null && recipe.nutrition.per_serving_carbs !== undefined
                        ? `${recipe.nutrition.per_serving_carbs.toFixed(1)}g`
                        : recipe.nutrition.carbs_completeness && recipe.nutrition.carbs_completeness.known_subtotal > 0
                          ? `~${(recipe.nutrition.carbs_completeness.known_subtotal / recipe.servings).toFixed(1)}g*`
                          : 'Unknown'}
                    </Text>
                    <Text style={styles.macroLabel}>Carbs</Text>
                  </View>

                  <View style={[styles.macroItem, { borderLeftColor: colors.macros.fats.main }]}>
                    <Text style={styles.macroValue}>
                      {recipe.nutrition.per_serving_fat !== null && recipe.nutrition.per_serving_fat !== undefined
                        ? `${recipe.nutrition.per_serving_fat.toFixed(1)}g`
                        : recipe.nutrition.fat_completeness && recipe.nutrition.fat_completeness.known_subtotal > 0
                          ? `~${(recipe.nutrition.fat_completeness.known_subtotal / recipe.servings).toFixed(1)}g*`
                          : 'Unknown'}
                    </Text>
                    <Text style={styles.macroLabel}>Fats</Text>
                  </View>
                </View>

                {/* Optional Micronutrients: Preserving NULLs transparently without zeroing */}
                <View style={styles.microDivider} />
                <View style={styles.microRow}>
                  <View style={styles.microItem}>
                    <Text style={styles.microLabel}>Dietary Fiber</Text>
                    <Text style={styles.microValue}>
                      {recipe.nutrition.per_serving_fiber !== null && recipe.nutrition.per_serving_fiber !== undefined
                        ? `${recipe.nutrition.per_serving_fiber.toFixed(1)}g`
                        : 'Unknown / Not available'}
                    </Text>
                  </View>

                  <View style={styles.microItem}>
                    <Text style={styles.microLabel}>Sugars</Text>
                    <Text style={styles.microValue}>
                      {recipe.nutrition.per_serving_sugar !== null && recipe.nutrition.per_serving_sugar !== undefined
                        ? `${recipe.nutrition.per_serving_sugar.toFixed(1)}g`
                        : 'Unknown / Not available'}
                    </Text>
                  </View>

                  <View style={styles.microItem}>
                    <Text style={styles.microLabel}>Sodium</Text>
                    <Text style={styles.microValue}>
                      {recipe.nutrition.per_serving_sodium_mg !== null && recipe.nutrition.per_serving_sodium_mg !== undefined
                        ? `${Math.round(recipe.nutrition.per_serving_sodium_mg)}mg`
                        : 'Unknown / Not available'}
                    </Text>
                  </View>
                </View>

                <Text style={styles.nutritionCompletenessNote}>
                  * Values marked with '~' or 'Unknown' indicate incomplete nutrition data from uncalibrated/uncataloged ingredients and are strictly never zeroed out. Total recipe weight: {Math.round(recipe.nutrition.total_weight_g)}g.
                </Text>
              </View>

              {/* INGREDIENTS LIST */}
              <View style={styles.sectionCard}>
                <Text style={styles.sectionHeaderTitle}>
                  Ingredients ({recipe.ingredients.length})
                </Text>

                {recipe.ingredients.map((ing, idx) => (
                  <View key={idx} style={styles.ingredientRow}>
                    <View style={styles.ingredientMain}>
                      <Text style={styles.ingredientName}>
                        {ing.name.charAt(0).toUpperCase() + ing.name.slice(1)}
                      </Text>
                      <Text style={styles.ingredientPortion}>
                        {ing.quantity} {ing.unit}
                        {ing.gram_weight !== null && ing.gram_weight !== undefined
                          ? ` (${Math.round(ing.gram_weight)}g)`
                          : ''}{' '}
                        • {ing.preparation_state}
                      </Text>
                    </View>

                    <View style={styles.ingredientBadges}>
                      {ing.in_catalog ? (
                        <View style={styles.verifiedBadge}>
                          <Text style={styles.verifiedBadgeText}>Verified</Text>
                        </View>
                      ) : (
                        <View style={styles.estimatedBadge}>
                          <Text style={styles.estimatedBadgeText}>Estimated</Text>
                        </View>
                      )}

                      {ing.is_pantry_staple && (
                        <View style={styles.pantryBadge}>
                          <Text style={styles.pantryBadgeText}>Pantry</Text>
                        </View>
                      )}

                      {ing.is_missing && (
                        <View style={styles.missingBadge}>
                          <Text style={styles.missingBadgeText}>Missing</Text>
                        </View>
                      )}
                    </View>
                  </View>
                ))}
              </View>

              {/* INSTRUCTIONS */}
              <View style={styles.sectionCard}>
                <Text style={styles.sectionHeaderTitle}>Cooking Instructions</Text>
                {recipe.instructions.map((step, idx) => (
                  <View key={idx} style={styles.instructionRow}>
                    <View style={styles.stepNumberBadge}>
                      <Text style={styles.stepNumberText}>{idx + 1}</Text>
                    </View>
                    <Text style={styles.instructionText}>{step}</Text>
                  </View>
                ))}
              </View>

              {/* AI METADATA FOOTNOTE */}
              <View style={styles.aiMetadataBox}>
                <Text style={styles.aiMetadataText}>
                  AI Model: {recipe.ai_metadata.model || 'Gemini'} • Provider: {recipe.ai_metadata.provider || 'Google'} • Latency: {recipe.ai_metadata.latency_ms || 0}ms
                </Text>
              </View>

              {/* ACTION BUTTONS */}
              <View style={styles.resultActions}>
                <Button
                  title="Generate Another Recipe"
                  variant="primary"
                  fullWidth
                  onPress={handleReturnToForm}
                  style={{ marginBottom: spacing.sm }}
                />
                <Button
                  title="Done & Close"
                  variant="outline"
                  fullWidth
                  onPress={handleClose}
                />
              </View>
            </ScrollView>
          ) : (
            /* INGREDIENT & PREFERENCES INPUT FORM */
            <ScrollView
              style={styles.formScroll}
              contentContainerStyle={styles.formContainer}
              keyboardShouldPersistTaps="handled"
              showsVerticalScrollIndicator={false}
            >
              {/* Error Banner from previous request */}
              {generationError && (
                <View style={styles.errorBanner}>
                  <Text style={styles.errorBannerTitle}>⚠️ Recipe Generation Issue</Text>
                  <Text style={styles.errorBannerText}>{generationError}</Text>
                </View>
              )}

              {/* Informational Guest Mode Notice */}
              {(!token || isGuestMode) && (
                <View style={styles.guestNoticeCard}>
                  <Text style={styles.guestNoticeIcon}>ℹ️</Text>
                  <View style={styles.guestNoticeContent}>
                    <Text style={styles.guestNoticeTitle}>Guest Preview Mode</Text>
                    <Text style={styles.guestNoticeText}>
                      Customize ingredients and preferences below. To generate live AI recipes with personalized health and allergy safety validation, sign in to your NutriScan account.
                    </Text>
                  </View>
                </View>
              )}

              {/* SECTION 1: INGREDIENTS */}
              <View style={styles.formSection}>
                <View style={styles.sectionTitleRow}>
                  <Text style={styles.formSectionTitle}>What ingredients do you have?</Text>
                  <Text style={styles.ingredientCount}>
                    {ingredients.length}/25 items
                  </Text>
                </View>

                {/* Input Row */}
                <View style={styles.inputRow}>
                  <TextInput
                    style={[styles.textInput, inputError && styles.textInputError]}
                    placeholder="e.g. tomato, onion, chicken"
                    placeholderTextColor={colors.text.muted}
                    value={inputText}
                    onChangeText={(val) => {
                      setInputText(val);
                      if (inputError) setInputError(null);
                    }}
                    onSubmitEditing={() => handleAddIngredient()}
                    returnKeyType="done"
                    autoCapitalize="none"
                    autoCorrect={false}
                  />
                  <Pressable
                    onPress={() => handleAddIngredient()}
                    style={({ pressed }) => [
                      styles.addChipButton,
                      pressed && styles.addChipButtonPressed,
                    ]}
                    accessibilityRole="button"
                    accessibilityLabel="Add ingredient"
                  >
                    <Text style={styles.addChipButtonText}>＋ Add</Text>
                  </Pressable>
                </View>

                {/* Local validation error */}
                {inputError && (
                  <Text style={styles.inputErrorText}>{inputError}</Text>
                )}

                {/* Ingredient Chips List */}
                <View style={styles.chipContainer}>
                  {ingredients.map((item, idx) => (
                    <View key={idx} style={styles.chip}>
                      <Text style={styles.chipText}>{item}</Text>
                      <Pressable
                        onPress={() => handleRemoveIngredient(idx)}
                        style={({ pressed }) => [
                          styles.chipRemove,
                          pressed && styles.chipRemovePressed,
                        ]}
                        hitSlop={{ top: 10, bottom: 10, left: 10, right: 10 }}
                        accessibilityRole="button"
                        accessibilityLabel={`Remove ${item}`}
                      >
                        <Text style={styles.chipRemoveText}>✕</Text>
                      </Pressable>
                    </View>
                  ))}
                </View>

                {/* Quick Add Suggestions */}
                <Text style={styles.suggestionTitle}>Tap to add quickly:</Text>
                <View style={styles.suggestionRow}>
                  {QUICK_SUGGESTIONS.map((sugg, idx) => {
                    const isAdded = ingredients.map((i) => i.toLowerCase()).includes(sugg.toLowerCase());
                    return (
                      <Pressable
                        key={idx}
                        onPress={() => handleAddIngredient(sugg)}
                        disabled={isAdded}
                        style={[
                          styles.suggestionPill,
                          isAdded && styles.suggestionPillDisabled,
                        ]}
                      >
                        <Text
                          style={[
                            styles.suggestionPillText,
                            isAdded && styles.suggestionPillTextDisabled,
                          ]}
                        >
                          {isAdded ? `✓ ${sugg}` : `+ ${sugg}`}
                        </Text>
                      </Pressable>
                    );
                  })}
                </View>
              </View>

              {/* SECTION 2: TARGET SERVINGS */}
              <View style={styles.formSection}>
                <Text style={styles.formSectionTitle}>Target Servings</Text>
                <View style={styles.stepperContainer}>
                  <Pressable
                    onPress={() => setServings(Math.max(1, servings - 1))}
                    disabled={servings <= 1}
                    style={[styles.stepperButton, servings <= 1 && styles.stepperButtonDisabled]}
                    accessibilityRole="button"
                    accessibilityLabel="Decrease servings"
                  >
                    <Text style={styles.stepperButtonText}>−</Text>
                  </Pressable>
                  <Text style={styles.stepperValue}>{servings} {servings === 1 ? 'serving' : 'servings'}</Text>
                  <Pressable
                    onPress={() => setServings(Math.min(12, servings + 1))}
                    disabled={servings >= 12}
                    style={[styles.stepperButton, servings >= 12 && styles.stepperButtonDisabled]}
                    accessibilityRole="button"
                    accessibilityLabel="Increase servings"
                  >
                    <Text style={styles.stepperButtonText}>＋</Text>
                  </Pressable>
                </View>
              </View>

              {/* SECTION 3: MAX COOKING TIME */}
              <View style={styles.formSection}>
                <Text style={styles.formSectionTitle}>Max Cooking Time</Text>
                <View style={styles.segmentedRow}>
                  {COOKING_TIMES.map((time, idx) => {
                    const isSelected = maxCookingTime === time.value;
                    return (
                      <Pressable
                        key={idx}
                        onPress={() => setMaxCookingTime(time.value)}
                        style={[
                          styles.segmentButton,
                          isSelected && styles.segmentButtonActive,
                        ]}
                      >
                        <Text
                          style={[
                            styles.segmentButtonText,
                            isSelected && styles.segmentButtonTextActive,
                          ]}
                        >
                          {time.label}
                        </Text>
                      </Pressable>
                    );
                  })}
                </View>
              </View>

              {/* SECTION 4: MEAL TYPE */}
              <View style={styles.formSection}>
                <Text style={styles.formSectionTitle}>Meal Category</Text>
                <View style={styles.segmentedRow}>
                  {MEAL_TYPES.map((m, idx) => {
                    const isSelected = mealType === m.value;
                    return (
                      <Pressable
                        key={idx}
                        onPress={() => setMealType(m.value)}
                        style={[
                          styles.segmentButton,
                          isSelected && styles.segmentButtonActive,
                        ]}
                      >
                        <Text
                          style={[
                            styles.segmentButtonText,
                            isSelected && styles.segmentButtonTextActive,
                          ]}
                        >
                          {m.label}
                        </Text>
                      </Pressable>
                    );
                  })}
                </View>
              </View>

              {/* SECTION 5: BUDGET TIER */}
              <View style={styles.formSection}>
                <Text style={styles.formSectionTitle}>Budget Preference</Text>
                <View style={styles.segmentedRow}>
                  {BUDGET_TIERS.map((tier, idx) => {
                    const isSelected = budgetTier === tier.value;
                    return (
                      <Pressable
                        key={idx}
                        onPress={() => setBudgetTier(tier.value)}
                        style={[
                          styles.segmentButton,
                          isSelected && styles.segmentButtonActive,
                        ]}
                      >
                        <Text
                          style={[
                            styles.segmentButtonText,
                            isSelected && styles.segmentButtonTextActive,
                          ]}
                        >
                          {tier.label}
                        </Text>
                      </Pressable>
                    );
                  })}
                </View>
              </View>

              {/* SECTION 6: CUISINE PREFERENCE */}
              <View style={styles.formSection}>
                <Text style={styles.formSectionTitle}>Cuisine Style</Text>
                <ScrollView
                  horizontal
                  showsHorizontalScrollIndicator={false}
                  contentContainerStyle={styles.cuisineRow}
                >
                  {CUISINE_OPTIONS.map((c, idx) => {
                    const isSelected = cuisinePreference === c;
                    return (
                      <Pressable
                        key={idx}
                        onPress={() => setCuisinePreference(c)}
                        style={[
                          styles.cuisinePill,
                          isSelected && styles.cuisinePillActive,
                        ]}
                      >
                        <Text
                          style={[
                            styles.cuisinePillText,
                            isSelected && styles.cuisinePillTextActive,
                          ]}
                        >
                          {c}
                        </Text>
                      </Pressable>
                    );
                  })}
                </ScrollView>
              </View>

              {/* SECTION 7: PANTRY STAPLES TOGGLE */}
              <View style={styles.toggleRow}>
                <View style={styles.toggleTextGroup}>
                  <Text style={styles.toggleTitle}>Assume Common Pantry Staples</Text>
                  <Text style={styles.toggleSubtitle}>
                    Water, salt, black pepper, common spices, and basic cooking oil
                  </Text>
                </View>
                <Switch
                  value={pantryStaples}
                  onValueChange={setPantryStaples}
                  trackColor={{ false: colors.background.border, true: colors.primary.light }}
                  thumbColor={pantryStaples ? colors.primary.base : '#FFFFFF'}
                />
              </View>

              {/* SUBMIT BUTTON */}
              <View style={styles.submitContainer}>
                <Button
                  title={ingredients.length === 0 ? 'Add ingredients to generate' : '✨ Generate Recipe with AI'}
                  variant="primary"
                  size="lg"
                  fullWidth
                  disabled={ingredients.length === 0}
                  onPress={handleGenerate}
                  accessibilityLabel="Generate personalized recipe"
                />
              </View>
            </ScrollView>
          )}
        </KeyboardAvoidingView>
      </SafeAreaView>
    </Modal>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background.main,
  },
  keyboardView: {
    flex: 1,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: colors.background.border,
    backgroundColor: colors.background.card,
  },
  headerTitleGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  badgeIcon: {
    width: 38,
    height: 38,
    borderRadius: radii.md,
    backgroundColor: colors.primary.soft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  badgeEmoji: {
    fontSize: 20,
  },
  headerTitle: {
    ...typography.h3,
    color: colors.text.primary,
  },
  headerSubtitle: {
    ...typography.caption,
    color: colors.text.muted,
  },
  closeButton: {
    width: 36,
    height: 36,
    borderRadius: radii.full,
    backgroundColor: colors.background.subtle,
    alignItems: 'center',
    justifyContent: 'center',
  },
  closeButtonPressed: {
    opacity: 0.7,
  },
  closeButtonText: {
    fontSize: 16,
    fontWeight: '700',
    color: colors.text.secondary,
  },

  // Form Styles
  formScroll: {
    flex: 1,
  },
  formContainer: {
    padding: spacing.lg,
    paddingBottom: spacing.massive,
  },
  errorBanner: {
    backgroundColor: colors.status.errorLight,
    borderWidth: 1,
    borderColor: colors.status.error,
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.lg,
  },
  errorBannerTitle: {
    ...typography.bodyBold,
    color: colors.status.error,
    marginBottom: 4,
  },
  errorBannerText: {
    ...typography.bodySmall,
    color: colors.status.error,
    lineHeight: 18,
  },
  guestNoticeCard: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    backgroundColor: '#EFF6FF',
    borderWidth: 1,
    borderColor: '#BFDBFE',
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.lg,
    gap: spacing.sm,
  },
  guestNoticeIcon: {
    fontSize: 18,
    marginTop: 1,
  },
  guestNoticeContent: {
    flex: 1,
  },
  guestNoticeTitle: {
    ...typography.bodyBold,
    color: '#1E40AF',
    marginBottom: 2,
  },
  guestNoticeText: {
    ...typography.caption,
    color: '#1E3A8A',
    lineHeight: 16,
  },
  formSection: {
    marginBottom: spacing.xl,
  },
  sectionTitleRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.xs,
  },
  formSectionTitle: {
    ...typography.h4,
    color: colors.text.primary,
    marginBottom: spacing.xs,
  },
  ingredientCount: {
    ...typography.caption,
    color: colors.text.muted,
  },
  inputRow: {
    flexDirection: 'row',
    gap: spacing.sm,
    marginTop: spacing.xs,
  },
  textInput: {
    flex: 1,
    minHeight: layout.minTouchTarget,
    borderWidth: 1,
    borderColor: colors.background.borderStrong,
    borderRadius: radii.md,
    paddingHorizontal: spacing.md,
    backgroundColor: colors.background.card,
    color: colors.text.primary,
    ...typography.body,
  },
  textInputError: {
    borderColor: colors.status.error,
  },
  addChipButton: {
    minHeight: layout.minTouchTarget,
    paddingHorizontal: spacing.lg,
    borderRadius: radii.md,
    backgroundColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
  },
  addChipButtonPressed: {
    opacity: 0.8,
  },
  addChipButtonText: {
    ...typography.button,
    color: colors.text.inverse,
  },
  inputErrorText: {
    ...typography.caption,
    color: colors.status.error,
    marginTop: spacing.xs,
  },
  chipContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
    marginTop: spacing.sm,
  },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.primary.soft,
    borderRadius: radii.full,
    paddingVertical: 6,
    paddingLeft: spacing.md,
    paddingRight: 6,
    borderWidth: 1,
    borderColor: '#C7E6D6',
  },
  chipText: {
    ...typography.bodySmall,
    fontWeight: '600',
    color: colors.primary.dark,
    marginRight: 4,
  },
  chipRemove: {
    width: 22,
    height: 22,
    borderRadius: radii.full,
    backgroundColor: colors.background.card,
    alignItems: 'center',
    justifyContent: 'center',
  },
  chipRemovePressed: {
    backgroundColor: '#FFE4E6',
  },
  chipRemoveText: {
    fontSize: 11,
    fontWeight: '800',
    color: colors.text.secondary,
  },
  suggestionTitle: {
    ...typography.caption,
    color: colors.text.muted,
    marginTop: spacing.md,
    marginBottom: spacing.xs,
  },
  suggestionRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.xs,
  },
  suggestionPill: {
    paddingVertical: 4,
    paddingHorizontal: spacing.sm,
    backgroundColor: colors.background.card,
    borderRadius: radii.full,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  suggestionPillDisabled: {
    backgroundColor: colors.background.subtle,
    borderColor: 'transparent',
    opacity: 0.6,
  },
  suggestionPillText: {
    ...typography.micro,
    color: colors.primary.light,
    fontWeight: '600',
  },
  suggestionPillTextDisabled: {
    color: colors.text.muted,
  },

  // Stepper
  stepperContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.background.card,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    padding: spacing.xs,
    width: 180,
    justifyContent: 'space-between',
  },
  stepperButton: {
    width: 38,
    height: 38,
    borderRadius: radii.sm,
    backgroundColor: colors.background.subtle,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepperButtonDisabled: {
    opacity: 0.3,
  },
  stepperButtonText: {
    fontSize: 20,
    fontWeight: '700',
    color: colors.primary.base,
  },
  stepperValue: {
    ...typography.bodyBold,
    color: colors.text.primary,
  },

  // Segmented row
  segmentedRow: {
    flexDirection: 'row',
    backgroundColor: colors.background.card,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
    padding: 3,
    gap: 4,
  },
  segmentButton: {
    flex: 1,
    minHeight: 38,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radii.sm,
  },
  segmentButtonActive: {
    backgroundColor: colors.primary.base,
  },
  segmentButtonText: {
    ...typography.bodySmall,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  segmentButtonTextActive: {
    color: colors.text.inverse,
    fontWeight: '700',
  },

  // Cuisine pills
  cuisineRow: {
    gap: spacing.xs,
  },
  cuisinePill: {
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: radii.full,
    backgroundColor: colors.background.card,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  cuisinePillActive: {
    backgroundColor: colors.primary.base,
    borderColor: colors.primary.base,
  },
  cuisinePillText: {
    ...typography.bodySmall,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  cuisinePillTextActive: {
    color: colors.text.inverse,
    fontWeight: '700',
  },

  // Toggle row
  toggleRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: colors.background.card,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
    padding: spacing.md,
    marginBottom: spacing.xl,
  },
  toggleTextGroup: {
    flex: 1,
    paddingRight: spacing.md,
  },
  toggleTitle: {
    ...typography.bodyBold,
    color: colors.text.primary,
  },
  toggleSubtitle: {
    ...typography.caption,
    color: colors.text.muted,
    marginTop: 2,
  },

  submitContainer: {
    marginTop: spacing.sm,
  },

  // Loading View
  loadingContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.xl,
  },
  loadingCard: {
    backgroundColor: colors.background.card,
    borderRadius: radii.xl,
    padding: spacing.xxl,
    alignItems: 'center',
    width: '100%',
    ...shadows.subtle,
  },
  loadingSpinner: {
    marginBottom: spacing.lg,
  },
  loadingTitle: {
    ...typography.h3,
    color: colors.text.primary,
    marginBottom: spacing.xs,
  },
  loadingSubtitle: {
    ...typography.bodySmall,
    color: colors.text.muted,
    textAlign: 'center',
    marginBottom: spacing.xl,
    lineHeight: 20,
  },
  loadingSteps: {
    width: '100%',
    backgroundColor: colors.background.main,
    borderRadius: radii.md,
    padding: spacing.md,
    gap: spacing.sm,
  },
  loadingStepItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  loadingStepIcon: {
    fontSize: 16,
  },
  loadingStepText: {
    ...typography.caption,
    color: colors.text.secondary,
  },

  // Results View
  resultsScroll: {
    flex: 1,
  },
  resultsContainer: {
    padding: spacing.lg,
    paddingBottom: spacing.massive,
  },
  recipeHeaderCard: {
    backgroundColor: colors.background.card,
    borderRadius: radii.lg,
    padding: spacing.lg,
    marginBottom: spacing.md,
    ...shadows.subtle,
  },
  recipeTitle: {
    ...typography.h2,
    color: colors.text.primary,
    marginBottom: spacing.xs,
  },
  recipeDescription: {
    ...typography.body,
    color: colors.text.secondary,
    lineHeight: 22,
    marginBottom: spacing.md,
  },
  recipeMetaRow: {
    flexDirection: 'row',
    gap: spacing.xs,
    flexWrap: 'wrap',
  },
  metaBadge: {
    backgroundColor: colors.background.subtle,
    borderRadius: radii.full,
    paddingVertical: 4,
    paddingHorizontal: spacing.sm,
  },
  metaBadgeText: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.text.primary,
  },

  // Safety Card
  safetyCard: {
    borderRadius: radii.lg,
    padding: spacing.lg,
    marginBottom: spacing.md,
    borderWidth: 1.5,
  },
  safetySafe: {
    backgroundColor: colors.status.successLight,
    borderColor: colors.status.success,
  },
  safetyUnsafe: {
    backgroundColor: colors.status.errorLight,
    borderColor: colors.status.error,
  },
  safetyUnresolved: {
    backgroundColor: colors.status.warningLight,
    borderColor: colors.status.warning,
  },
  safetyHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    marginBottom: spacing.xs,
  },
  safetyIcon: {
    fontSize: 18,
  },
  safetyTitle: {
    ...typography.bodyBold,
  },
  safetySafeText: {
    color: colors.status.success,
  },
  safetyUnsafeText: {
    color: colors.status.error,
  },
  safetyUnresolvedText: {
    color: colors.status.warning,
  },
  safetyDescription: {
    ...typography.bodySmall,
    color: colors.text.secondary,
    lineHeight: 18,
    marginBottom: spacing.xs,
  },
  safetyDisclaimer: {
    fontSize: 11,
    color: colors.text.muted,
    fontStyle: 'italic',
    marginTop: spacing.xs,
  },
  violationItem: {
    backgroundColor: '#FFFFFF',
    borderRadius: radii.sm,
    padding: spacing.sm,
    marginTop: spacing.xs,
  },
  violationTitle: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.status.error,
  },
  violationReason: {
    ...typography.caption,
    color: colors.text.primary,
    marginTop: 2,
  },
  substitutionsContainer: {
    marginTop: spacing.sm,
  },
  substitutionsHeader: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.text.primary,
    marginBottom: 4,
  },
  substitutionItem: {
    backgroundColor: '#FFFFFF',
    borderRadius: radii.sm,
    padding: spacing.sm,
    marginBottom: 4,
  },
  substitutionText: {
    ...typography.bodySmall,
    color: colors.text.primary,
  },
  substitutionNotes: {
    fontSize: 11,
    color: colors.text.muted,
    marginTop: 2,
  },
  unresolvedList: {
    ...typography.caption,
    fontWeight: '600',
    color: colors.status.warning,
    marginTop: 4,
  },

  // Health warnings
  healthWarningBox: {
    backgroundColor: '#EFF6FF',
    borderWidth: 1,
    borderColor: '#93C5FD',
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.md,
  },
  healthWarningTitle: {
    ...typography.caption,
    fontWeight: '700',
    color: '#1E40AF',
    marginBottom: 2,
  },
  healthWarningText: {
    ...typography.caption,
    color: '#1E3A8A',
    lineHeight: 18,
  },

  // Keto card
  ketoCard: {
    backgroundColor: '#ECFDF5',
    borderWidth: 1,
    borderColor: '#6EE7B7',
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.md,
  },
  ketoHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    marginBottom: 4,
  },
  ketoIcon: {
    fontSize: 16,
  },
  ketoTitle: {
    ...typography.bodyBold,
    color: '#065F46',
  },
  ketoNetCarbsBadge: {
    marginLeft: 'auto',
    backgroundColor: '#D1FAE5',
    paddingVertical: 2,
    paddingHorizontal: spacing.sm,
    borderRadius: radii.full,
  },
  ketoNetCarbsText: {
    fontSize: 11,
    fontWeight: '700',
    color: '#065F46',
  },
  ketoAssessmentText: {
    ...typography.caption,
    color: '#047857',
  },

  // Nutrition Card
  nutritionCard: {
    backgroundColor: colors.background.card,
    borderRadius: radii.lg,
    padding: spacing.lg,
    marginBottom: spacing.md,
    ...shadows.subtle,
  },
  nutritionHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  nutritionTitle: {
    ...typography.h4,
    color: colors.text.primary,
  },
  confidenceBadge: {
    backgroundColor: colors.primary.soft,
    borderRadius: radii.full,
    paddingVertical: 2,
    paddingHorizontal: spacing.sm,
  },
  confidenceText: {
    fontSize: 11,
    fontWeight: '700',
    color: colors.primary.base,
  },
  macroGrid: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: spacing.xs,
  },
  macroItem: {
    flex: 1,
    backgroundColor: colors.background.subtle,
    borderRadius: radii.md,
    padding: spacing.sm,
    borderLeftWidth: 3,
    alignItems: 'center',
  },
  macroValue: {
    ...typography.h3,
    color: colors.text.primary,
  },
  macroLabel: {
    fontSize: 10,
    color: colors.text.muted,
    fontWeight: '600',
    marginTop: 2,
  },
  microDivider: {
    height: 1,
    backgroundColor: colors.background.border,
    marginVertical: spacing.md,
  },
  microRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: spacing.xs,
  },
  microItem: {
    flex: 1,
    alignItems: 'center',
  },
  microLabel: {
    fontSize: 11,
    color: colors.text.muted,
    fontWeight: '600',
  },
  microValue: {
    ...typography.bodyBold,
    color: colors.text.primary,
    marginTop: 2,
    textAlign: 'center',
  },
  nutritionCompletenessNote: {
    fontSize: 11,
    color: colors.text.muted,
    fontStyle: 'italic',
    marginTop: spacing.md,
    lineHeight: 16,
  },

  // Section Card
  sectionCard: {
    backgroundColor: colors.background.card,
    borderRadius: radii.lg,
    padding: spacing.lg,
    marginBottom: spacing.md,
    ...shadows.subtle,
  },
  sectionHeaderTitle: {
    ...typography.h4,
    color: colors.text.primary,
    marginBottom: spacing.md,
  },
  ingredientRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.background.border,
  },
  ingredientMain: {
    flex: 1,
  },
  ingredientName: {
    ...typography.bodyBold,
    color: colors.text.primary,
  },
  ingredientPortion: {
    ...typography.caption,
    color: colors.text.muted,
    marginTop: 2,
  },
  ingredientBadges: {
    flexDirection: 'row',
    gap: 4,
  },
  verifiedBadge: {
    backgroundColor: colors.primary.soft,
    borderRadius: radii.sm,
    paddingVertical: 2,
    paddingHorizontal: 6,
  },
  verifiedBadgeText: {
    fontSize: 10,
    fontWeight: '700',
    color: colors.primary.base,
  },
  estimatedBadge: {
    backgroundColor: colors.background.subtle,
    borderRadius: radii.sm,
    paddingVertical: 2,
    paddingHorizontal: 6,
  },
  estimatedBadgeText: {
    fontSize: 10,
    fontWeight: '700',
    color: colors.text.muted,
  },
  pantryBadge: {
    backgroundColor: '#FEF3C7',
    borderRadius: radii.sm,
    paddingVertical: 2,
    paddingHorizontal: 6,
  },
  pantryBadgeText: {
    fontSize: 10,
    fontWeight: '700',
    color: '#B45309',
  },
  missingBadge: {
    backgroundColor: '#FEE2E2',
    borderRadius: radii.sm,
    paddingVertical: 2,
    paddingHorizontal: 6,
  },
  missingBadgeText: {
    fontSize: 10,
    fontWeight: '700',
    color: '#B91C1C',
  },

  // Instruction Row
  instructionRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.md,
    marginBottom: spacing.md,
  },
  stepNumberBadge: {
    width: 26,
    height: 26,
    borderRadius: radii.full,
    backgroundColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 2,
  },
  stepNumberText: {
    fontSize: 12,
    fontWeight: '700',
    color: colors.text.inverse,
  },
  instructionText: {
    flex: 1,
    ...typography.body,
    color: colors.text.primary,
    lineHeight: 22,
  },

  aiMetadataBox: {
    padding: spacing.sm,
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  aiMetadataText: {
    fontSize: 11,
    color: colors.text.muted,
  },

  resultActions: {
    marginTop: spacing.sm,
  },
});
