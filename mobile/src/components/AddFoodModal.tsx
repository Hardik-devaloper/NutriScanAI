/**
 * NutriScan AI Design System - AddFoodModal Component
 *
 * Interactive food logging dialog connected to the real catalog:
 * - Real-time catalog food search with debouncing & stale response prevention
 * - Calibrated portion unit selection & positive quantity validation
 * - Dynamic nutritional preview preserving null/unknown nutrients
 * - Authoritative backend diary persistence via diaryApi.createEntry
 * - Graceful guest mode fallback with consistent domain types
 */

import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  Modal,
  View,
  Text,
  TextInput,
  StyleSheet,
  Pressable,
  ScrollView,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';
import { Button } from './Button';
import {
  FoodItem,
  MealType,
  FoodSearchItem,
  FoodPortion,
  FoodDetailResponse,
  MealEntryCreate,
  mapMealEntryToFoodItem,
} from '../types/nutrition';
import { foodApi, diaryApi, ApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';

export interface AddFoodModalProps {
  visible: boolean;
  initialMealType?: MealType;
  onClose: () => void;
  onAddFood: (mealType: MealType, food: FoodItem) => void;
  selectedDate?: string;
  token?: string | null;
}

import {
  calculateFoodPreview,
  resolveDiaryDate,
  FoodPreviewCalculation,
} from '../utils/diaryHelpers';

export { calculateFoodPreview, resolveDiaryDate, FoodPreviewCalculation };

export const AddFoodModal: React.FC<AddFoodModalProps> = ({
  visible,
  initialMealType = 'breakfast',
  onClose,
  onAddFood,
  selectedDate,
  token: explicitToken,
}) => {
  const auth = useAuth();
  const effectiveToken = explicitToken !== undefined ? explicitToken : auth.token;
  const isGuest = auth.isGuestMode || !effectiveToken;

  // Meal selection
  const [mealType, setMealType] = useState<MealType>(initialMealType);

  // Search state
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<FoodSearchItem[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  // Selected food state
  const [selectedFood, setSelectedFood] = useState<FoodDetailResponse | null>(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [selectedPortion, setSelectedPortion] = useState<FoodPortion | null>(null);
  const [quantityText, setQuantityText] = useState('1');

  // Submission state
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  // Search debounce and stale-request guards
  const searchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeSearchIdRef = useRef<number>(0);

  // Reset modal state on open/close
  useEffect(() => {
    if (visible) {
      setMealType(initialMealType);
      setSearchQuery('');
      setSearchResults([]);
      setIsSearching(false);
      setSearchError(null);
      setHasSearched(false);
      setSelectedFood(null);
      setSelectedPortion(null);
      setQuantityText('1');
      setIsSaving(false);
      setSaveError(null);
    } else {
      if (searchTimerRef.current) {
        clearTimeout(searchTimerRef.current);
      }
    }
  }, [visible, initialMealType]);

  // Clean up debounce timer on unmount
  useEffect(() => {
    return () => {
      if (searchTimerRef.current) {
        clearTimeout(searchTimerRef.current);
      }
    };
  }, []);

  // Handle Search Input Change with Debounce & Stale Response Prevention
  const handleSearchChange = (text: string) => {
    setSearchQuery(text);
    setSearchError(null);

    if (searchTimerRef.current) {
      clearTimeout(searchTimerRef.current);
    }

    const trimmed = text.trim();
    if (trimmed.length < 2) {
      setSearchResults([]);
      setIsSearching(false);
      setHasSearched(false);
      return;
    }

    setIsSearching(true);
    searchTimerRef.current = setTimeout(async () => {
      const currentReqId = ++activeSearchIdRef.current;
      try {
        const results = await foodApi.searchFoods(
          trimmed,
          20,
          effectiveToken || undefined
        );
        if (currentReqId === activeSearchIdRef.current) {
          setSearchResults(results);
          setIsSearching(false);
          setHasSearched(true);
        }
      } catch (err: any) {
        if (currentReqId === activeSearchIdRef.current) {
          setIsSearching(false);
          setSearchError(
            err instanceof ApiError
              ? err.message
              : 'Failed to search food catalog. Please check connection.'
          );
        }
      }
    }, 300);
  };

  // User selects a food item from search results
  const handleSelectFoodItem = async (item: FoodSearchItem) => {
    // Clear any pending search
    if (searchTimerRef.current) {
      clearTimeout(searchTimerRef.current);
    }
    activeSearchIdRef.current++;

    setIsLoadingDetail(true);
    setSaveError(null);
    setQuantityText('1');

    try {
      const detail = await foodApi.getFoodDetail(
        item.id,
        effectiveToken || undefined
      );
      setSelectedFood(detail);
      const defaultPortion =
        detail.portions.find((p) => p.is_default) || detail.portions[0] || null;
      setSelectedPortion(defaultPortion);
    } catch {
      // Fallback to item from search results
      setSelectedFood(item);
      const defaultPortion =
        item.portions.find((p) => p.is_default) || item.portions[0] || null;
      setSelectedPortion(defaultPortion);
    } finally {
      setIsLoadingDetail(false);
    }
  };

  // Clear selected food to return to search
  const handleClearSelectedFood = () => {
    setSelectedFood(null);
    setSelectedPortion(null);
    setQuantityText('1');
    setSaveError(null);
  };

  // Parse quantity and compute live nutrition preview
  const parsedQuantity = parseFloat(quantityText);
  const preview = useMemo(() => {
    return calculateFoodPreview(selectedFood, selectedPortion, parsedQuantity);
  }, [selectedFood, selectedPortion, parsedQuantity]);

  // Handle Save to Diary
  const handleSave = async () => {
    if (!selectedFood) {
      setSaveError('Please select a food from the catalog.');
      return;
    }

    if (!selectedPortion) {
      setSaveError(
        'A calibrated portion unit is required to log this food accurately.'
      );
      return;
    }

    if (!preview || !preview.isValid) {
      setSaveError('Please enter a portion quantity greater than 0.');
      return;
    }

    setIsSaving(true);
    setSaveError(null);

    const targetDate = resolveDiaryDate(selectedDate);

    try {
      if (effectiveToken && !isGuest) {
        // Authenticated Backend Persistence
        const payload: MealEntryCreate = {
          food_id: selectedFood.id,
          meal_type: mealType,
          portion_unit: selectedPortion.unit_name,
          portion_quantity: parsedQuantity,
          date: targetDate,
        };

        const createdEntry = await diaryApi.createEntry(effectiveToken, payload);
        const foodItem = mapMealEntryToFoodItem(createdEntry);
        onAddFood(mealType, foodItem);
        onClose();
      } else {
        // Guest mode / unauthenticated session fallback
        const guestFoodItem: FoodItem = {
          id: `guest-${Date.now()}`,
          name: selectedFood.name,
          portion: `${parsedQuantity} ${selectedPortion.unit_name} (${Math.round(preview.gram_weight)}g)`,
          calories: preview.calories,
          protein: preview.protein,
          carbs: preview.carbs,
          fat: preview.fat,
          fiber: preview.fiber,
          sugar: preview.sugar,
          sodium_mg: preview.sodium_mg,
          category: selectedFood.category,
          loggedAt: new Date().toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit',
          }),
          food_id: selectedFood.id,
          portion_id: selectedPortion.id,
          portion_unit: selectedPortion.unit_name,
          portion_quantity: parsedQuantity,
          gram_weight_consumed: preview.gram_weight,
          data_confidence: selectedFood.data_confidence,
        };
        onAddFood(mealType, guestFoodItem);
        onClose();
      }
    } catch (err: any) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err?.message || 'Failed to save entry to diary.';
      setSaveError(msg);
    } finally {
      setIsSaving(false);
    }
  };

  const mealOptions: { label: string; value: MealType; icon: string }[] = [
    { label: 'Breakfast', value: 'breakfast', icon: '☀️' },
    { label: 'Lunch', value: 'lunch', icon: '🥗' },
    { label: 'Dinner', value: 'dinner', icon: '🍲' },
    { label: 'Snack', value: 'snack', icon: '🍎' },
  ];

  const canSave =
    Boolean(selectedFood) &&
    Boolean(selectedPortion) &&
    Boolean(preview?.isValid) &&
    !isSaving &&
    !isLoadingDetail &&
    (selectedFood?.portions?.length ?? 0) > 0;

  return (
    <Modal
      visible={visible}
      animationType="slide"
      transparent={true}
      onRequestClose={onClose}
    >
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        style={styles.overlay}
      >
        <View style={styles.sheetContainer}>
          {/* Header */}
          <View style={styles.headerRow}>
            <View>
              <Text style={styles.sheetTitle}>Log Food</Text>
              <Text style={styles.sheetSubtitle}>
                Search catalog & log verified portions
              </Text>
            </View>
            <Pressable
              onPress={onClose}
              style={({ pressed }) => [
                styles.closeButton,
                pressed && styles.closeButtonPressed,
              ]}
              accessibilityRole="button"
              accessibilityLabel="Close food log modal"
              hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
            >
              <Text style={styles.closeIcon}>✕</Text>
            </Pressable>
          </View>

          <ScrollView
            showsVerticalScrollIndicator={false}
            contentContainerStyle={styles.scrollContent}
            keyboardShouldPersistTaps="handled"
          >
            {/* Meal Selector Tabs */}
            <Text style={styles.fieldLabel}>TARGET MEAL</Text>
            <View style={styles.mealSelectorRow}>
              {mealOptions.map((opt) => {
                const isSelected = mealType === opt.value;
                return (
                  <Pressable
                    key={opt.value}
                    onPress={() => setMealType(opt.value)}
                    style={[
                      styles.mealTab,
                      isSelected && styles.mealTabSelected,
                    ]}
                    accessibilityRole="radio"
                    accessibilityState={{ selected: isSelected }}
                    accessibilityLabel={opt.label}
                  >
                    <Text style={styles.mealTabIcon}>{opt.icon}</Text>
                    <Text
                      style={[
                        styles.mealTabText,
                        isSelected && styles.mealTabTextSelected,
                      ]}
                    >
                      {opt.label}
                    </Text>
                  </Pressable>
                );
              })}
            </View>

            {/* If no food is selected yet: Search Box & Catalog Results */}
            {!selectedFood ? (
              <View style={styles.searchSection}>
                <Text style={[styles.fieldLabel, { marginTop: spacing.sm }]}>
                  SEARCH FOOD CATALOG *
                </Text>
                <View style={styles.searchInputContainer}>
                  <Text style={styles.searchIcon}>🔍</Text>
                  <TextInput
                    value={searchQuery}
                    onChangeText={handleSearchChange}
                    placeholder="Search by name (e.g. Oats, Egg, Apple, Dahi)..."
                    placeholderTextColor={colors.text.muted}
                    style={styles.searchInput}
                    accessibilityLabel="Food catalog search input"
                    autoFocus={false}
                  />
                  {searchQuery.length > 0 && (
                    <Pressable
                      onPress={() => handleSearchChange('')}
                      style={styles.clearSearchButton}
                      accessibilityLabel="Clear search text"
                      hitSlop={{ top: 6, bottom: 6, left: 6, right: 6 }}
                    >
                      <Text style={styles.clearSearchIcon}>✕</Text>
                    </Pressable>
                  )}
                </View>

                {/* Search Loading Indicator */}
                {isSearching && (
                  <View style={styles.loadingBox}>
                    <ActivityIndicator size="small" color={colors.primary.base} />
                    <Text style={styles.loadingText}>Searching catalog...</Text>
                  </View>
                )}

                {/* Search Error Notice */}
                {searchError && (
                  <View style={styles.errorBanner}>
                    <Text style={styles.errorText}>⚠️ {searchError}</Text>
                  </View>
                )}

                {/* Empty State */}
                {!isSearching && hasSearched && searchResults.length === 0 && (
                  <View style={styles.emptyContainer}>
                    <Text style={styles.emptyEmoji}>🍽️</Text>
                    <Text style={styles.emptyTitle}>No foods found</Text>
                    <Text style={styles.emptySubtitle}>
                      No matches found for &quot;{searchQuery}&quot;. Try searching by common
                      English name or regional term (e.g., &quot;Dahi&quot;, &quot;Palak&quot;, &quot;Roti&quot;).
                    </Text>
                  </View>
                )}

                {/* Search Results List */}
                {!isSearching && searchResults.length > 0 && (
                  <View style={styles.resultsContainer}>
                    <Text style={styles.resultsHeaderLabel}>
                      CATALOG RESULTS ({searchResults.length})
                    </Text>
                    {searchResults.map((item) => (
                      <Pressable
                        key={item.id}
                        onPress={() => handleSelectFoodItem(item)}
                        style={({ pressed }) => [
                          styles.searchResultCard,
                          pressed && styles.searchResultCardPressed,
                        ]}
                        accessibilityRole="button"
                        accessibilityLabel={`Select ${item.name}`}
                      >
                        <View style={styles.resultMainRow}>
                          <View style={{ flex: 1 }}>
                            <View style={styles.foodTitleRow}>
                              <Text style={styles.resultFoodName}>
                                {item.name}
                              </Text>
                              {item.regional_name ? (
                                <Text style={styles.resultRegionalName}>
                                  ({item.regional_name})
                                </Text>
                              ) : null}
                            </View>
                            <View style={styles.tagsRow}>
                              <View style={styles.categoryBadge}>
                                <Text style={styles.categoryBadgeText}>
                                  {item.category}
                                </Text>
                              </View>
                              <View style={styles.confidenceBadge}>
                                <Text style={styles.confidenceBadgeText}>
                                  ✓ {item.data_confidence}
                                </Text>
                              </View>
                            </View>
                          </View>
                          <Text style={styles.selectArrow}>→</Text>
                        </View>

                        <View style={styles.resultNutritionRow}>
                          <Text style={styles.resultNutritionText}>
                            {item.calories_per_100g} kcal / 100g
                          </Text>
                          <Text style={styles.macroDivider}>•</Text>
                          <Text style={styles.resultMacroProtein}>
                            P: {item.protein_per_100g}g
                          </Text>
                          <Text style={styles.macroDivider}>•</Text>
                          <Text style={styles.resultMacroCarbs}>
                            C: {item.carbs_per_100g}g
                          </Text>
                          <Text style={styles.macroDivider}>•</Text>
                          <Text style={styles.resultMacroFat}>
                            F: {item.fat_per_100g}g
                          </Text>
                        </View>
                        <Text style={styles.portionsCountText}>
                          {item.portions.length > 0
                            ? `${item.portions.length} calibrated portion${item.portions.length === 1 ? '' : 's'} available`
                            : 'No calibrated portions registered'}
                        </Text>
                      </Pressable>
                    ))}
                  </View>
                )}
              </View>
            ) : (
              /* Selected Food Configuration Screen */
              <View style={styles.selectedFoodSection}>
                {/* Selected Food Summary Header Card */}
                <View style={styles.selectedHeaderCard}>
                  <View style={styles.selectedHeaderTopRow}>
                    <View style={{ flex: 1 }}>
                      <Text style={styles.selectedFoodName}>
                        {selectedFood.name}
                      </Text>
                      {selectedFood.regional_name ? (
                        <Text style={styles.selectedRegionalName}>
                          ({selectedFood.regional_name})
                        </Text>
                      ) : null}
                    </View>
                    <Pressable
                      onPress={handleClearSelectedFood}
                      style={styles.changeFoodButton}
                      accessibilityRole="button"
                      accessibilityLabel="Change selected food"
                    >
                      <Text style={styles.changeFoodButtonText}>Change</Text>
                    </Pressable>
                  </View>

                  <View style={[styles.tagsRow, { marginTop: spacing.xs }]}>
                    <View style={styles.categoryBadge}>
                      <Text style={styles.categoryBadgeText}>
                        {selectedFood.category}
                      </Text>
                    </View>
                    <View style={styles.confidenceBadge}>
                      <Text style={styles.confidenceBadgeText}>
                        ✓ {selectedFood.data_confidence}
                      </Text>
                    </View>
                    <View style={styles.sourceBadge}>
                      <Text style={styles.sourceBadgeText}>
                        {selectedFood.data_source}
                      </Text>
                    </View>
                  </View>
                </View>

                {/* Calibrated Portion Selector */}
                <Text style={[styles.fieldLabel, { marginTop: spacing.md }]}>
                  SELECT CALIBRATED PORTION *
                </Text>

                {isLoadingDetail ? (
                  <View style={styles.loadingBox}>
                    <ActivityIndicator size="small" color={colors.primary.base} />
                    <Text style={styles.loadingText}>
                      Loading verified portion weights...
                    </Text>
                  </View>
                ) : selectedFood.portions.length === 0 ? (
                  <View style={styles.noPortionsWarningBox}>
                    <Text style={styles.warningIcon}>⚠️</Text>
                    <Text style={styles.warningText}>
                      No calibrated portions are registered for this item in the
                      catalog. It cannot currently be logged with a verified
                      portion.
                    </Text>
                  </View>
                ) : (
                  <View style={styles.portionChipsContainer}>
                    {selectedFood.portions.map((portion) => {
                      const isSelected = selectedPortion?.id === portion.id;
                      return (
                        <Pressable
                          key={portion.id}
                          onPress={() => setSelectedPortion(portion)}
                          style={[
                            styles.portionChip,
                            isSelected && styles.portionChipSelected,
                          ]}
                          accessibilityRole="radio"
                          accessibilityState={{ selected: isSelected }}
                          accessibilityLabel={`${portion.unit_name}, ${portion.gram_weight} grams`}
                        >
                          <View style={styles.portionChipHeader}>
                            <Text
                              style={[
                                styles.portionChipUnit,
                                isSelected && styles.portionChipUnitSelected,
                              ]}
                            >
                              {portion.unit_name}
                            </Text>
                            <Text
                              style={[
                                styles.portionChipWeight,
                                isSelected && styles.portionChipWeightSelected,
                              ]}
                            >
                              {portion.gram_weight}g
                            </Text>
                          </View>
                          {portion.description ? (
                            <Text
                              style={[
                                styles.portionChipDesc,
                                isSelected && styles.portionChipDescSelected,
                              ]}
                              numberOfLines={1}
                            >
                              {portion.description}
                            </Text>
                          ) : null}
                        </Pressable>
                      );
                    })}
                  </View>
                )}

                {/* Quantity Input */}
                <Text style={[styles.fieldLabel, { marginTop: spacing.md }]}>
                  PORTION QUANTITY *
                </Text>
                <View style={styles.quantityRow}>
                  <TextInput
                    value={quantityText}
                    onChangeText={(val) => {
                      setQuantityText(val);
                      setSaveError(null);
                    }}
                    placeholder="1"
                    placeholderTextColor={colors.text.muted}
                    keyboardType="decimal-pad"
                    style={[
                      styles.textInput,
                      styles.quantityInput,
                      !preview?.isValid &&
                        quantityText.trim().length > 0 &&
                        styles.inputErrorBorder,
                    ]}
                    accessibilityLabel="Portion quantity input"
                  />
                  <Text style={styles.quantityUnitLabel}>
                    {selectedPortion ? selectedPortion.unit_name : 'portion'}
                    {preview?.isValid && preview.gram_weight > 0
                      ? ` (${preview.gram_weight}g)`
                      : ''}
                  </Text>
                </View>
                {!preview?.isValid && quantityText.trim().length > 0 && (
                  <Text style={styles.fieldErrorText}>
                    Please enter a quantity greater than 0 (e.g. 1, 1.5, 2).
                  </Text>
                )}

                {/* Live Nutrition Preview Card */}
                {selectedFood && selectedPortion && preview?.isValid ? (
                  <View style={styles.previewCard}>
                    <View style={styles.previewHeaderRow}>
                      <Text style={styles.previewTitle}>ESTIMATED PREVIEW</Text>
                      <View style={styles.previewBadge}>
                        <Text style={styles.previewBadgeText}>Catalog Estimate</Text>
                      </View>
                    </View>
                    <Text style={styles.previewSubtitle}>
                      Based on {preview.gram_weight}g portion weight. Server calculates authoritative final values.
                    </Text>

                    {/* Macro Grid */}
                    <View style={styles.previewMacroGrid}>
                      <View style={styles.previewMacroCol}>
                        <Text style={styles.previewMacroLabel}>CALORIES</Text>
                        <Text
                          style={[
                            styles.previewMacroVal,
                            { color: colors.macros.calories.main },
                          ]}
                        >
                          {preview.calories}{' '}
                          <Text style={styles.previewMacroUnit}>kcal</Text>
                        </Text>
                      </View>
                      <View style={styles.previewMacroCol}>
                        <Text style={styles.previewMacroLabel}>PROTEIN</Text>
                        <Text
                          style={[
                            styles.previewMacroVal,
                            { color: colors.macros.protein.main },
                          ]}
                        >
                          {preview.protein}{' '}
                          <Text style={styles.previewMacroUnit}>g</Text>
                        </Text>
                      </View>
                      <View style={styles.previewMacroCol}>
                        <Text style={styles.previewMacroLabel}>CARBS</Text>
                        <Text
                          style={[
                            styles.previewMacroVal,
                            { color: colors.macros.carbs.main },
                          ]}
                        >
                          {preview.carbs}{' '}
                          <Text style={styles.previewMacroUnit}>g</Text>
                        </Text>
                      </View>
                      <View style={styles.previewMacroCol}>
                        <Text style={styles.previewMacroLabel}>FAT</Text>
                        <Text
                          style={[
                            styles.previewMacroVal,
                            { color: colors.macros.fats.main },
                          ]}
                        >
                          {preview.fat}{' '}
                          <Text style={styles.previewMacroUnit}>g</Text>
                        </Text>
                      </View>
                    </View>

                    {/* Optional Micronutrients: Strictly preserve Unknown / null */}
                    <View style={styles.previewMicroRow}>
                      <Text style={styles.previewMicroText}>
                        Fiber: {preview.fiber !== null ? `${preview.fiber}g` : '— Unknown'}
                      </Text>
                      <Text style={styles.macroDivider}>•</Text>
                      <Text style={styles.previewMicroText}>
                        Sugar: {preview.sugar !== null ? `${preview.sugar}g` : '— Unknown'}
                      </Text>
                      <Text style={styles.macroDivider}>•</Text>
                      <Text style={styles.previewMicroText}>
                        Sodium: {preview.sodium_mg !== null ? `${preview.sodium_mg}mg` : '— Unknown'}
                      </Text>
                    </View>
                  </View>
                ) : null}

                {/* Guest Mode Indicator */}
                {isGuest && (
                  <View style={styles.guestNoticeBox}>
                    <Text style={styles.guestNoticeText}>
                      ℹ️ Guest Mode: Entry will be logged to your active local diary session.
                    </Text>
                  </View>
                )}

                {/* Save Error Notice */}
                {saveError ? (
                  <View style={styles.errorBanner}>
                    <Text style={styles.errorText}>⚠️ {saveError}</Text>
                  </View>
                ) : null}
              </View>
            )}

            {/* Action Buttons */}
            <View style={styles.actionsRow}>
              {selectedFood ? (
                <>
                  <Button
                    title={isSaving ? 'Logging Food...' : 'Log Food'}
                    variant="primary"
                    size="lg"
                    fullWidth
                    loading={isSaving}
                    disabled={!canSave}
                    onPress={handleSave}
                    accessibilityLabel="Save and log food entry"
                  />
                  <Button
                    title="Change Food"
                    variant="ghost"
                    size="md"
                    fullWidth
                    disabled={isSaving}
                    onPress={handleClearSelectedFood}
                    style={{ marginTop: spacing.xs }}
                    accessibilityLabel="Return to catalog search"
                  />
                </>
              ) : (
                <Button
                  title="Cancel"
                  variant="ghost"
                  size="md"
                  fullWidth
                  onPress={onClose}
                  style={{ marginTop: spacing.sm }}
                  accessibilityLabel="Cancel food logging"
                />
              )}
            </View>
          </ScrollView>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
};

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    justifyContent: 'flex-end',
  },
  sheetContainer: {
    backgroundColor: colors.background.card,
    borderTopLeftRadius: radii.xxl,
    borderTopRightRadius: radii.xxl,
    maxHeight: '90%',
    paddingTop: spacing.lg,
    paddingHorizontal: spacing.lg,
    ...shadows.elevated,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  sheetTitle: {
    ...typography.h2,
    color: colors.text.primary,
  },
  sheetSubtitle: {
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
    backgroundColor: colors.background.border,
  },
  closeIcon: {
    fontSize: 16,
    color: colors.text.secondary,
    fontWeight: '700',
  },
  scrollContent: {
    paddingBottom: spacing.massive,
  },
  fieldLabel: {
    ...typography.micro,
    color: colors.text.secondary,
    marginBottom: spacing.xs,
    letterSpacing: 0.5,
  },
  mealSelectorRow: {
    flexDirection: 'row',
    gap: spacing.xs,
    marginBottom: spacing.sm,
  },
  mealTab: {
    flex: 1,
    minHeight: layout.minTouchTarget,
    paddingVertical: spacing.xs,
    paddingHorizontal: 4,
    borderRadius: radii.md,
    backgroundColor: colors.background.subtle,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  mealTabSelected: {
    backgroundColor: colors.primary.soft,
    borderColor: colors.primary.base,
  },
  mealTabIcon: {
    fontSize: 16,
    marginBottom: 2,
  },
  mealTabText: {
    ...typography.micro,
    color: colors.text.secondary,
  },
  mealTabTextSelected: {
    color: colors.primary.base,
    fontWeight: '700',
  },
  searchSection: {
    marginTop: spacing.xs,
  },
  searchInputContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.background.subtle,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    paddingHorizontal: spacing.md,
    minHeight: layout.minTouchTarget,
  },
  searchIcon: {
    fontSize: 16,
    marginRight: spacing.sm,
  },
  searchInput: {
    flex: 1,
    ...typography.body,
    color: colors.text.primary,
    paddingVertical: spacing.sm,
  },
  clearSearchButton: {
    padding: spacing.xs,
  },
  clearSearchIcon: {
    fontSize: 14,
    color: colors.text.muted,
    fontWeight: '700',
  },
  loadingBox: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: spacing.lg,
    gap: spacing.sm,
  },
  loadingText: {
    ...typography.caption,
    color: colors.text.muted,
  },
  emptyContainer: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: spacing.xxl,
    paddingHorizontal: spacing.lg,
  },
  emptyEmoji: {
    fontSize: 32,
    marginBottom: spacing.xs,
  },
  emptyTitle: {
    ...typography.h3,
    color: colors.text.primary,
    marginBottom: spacing.xxs,
  },
  emptySubtitle: {
    ...typography.caption,
    color: colors.text.muted,
    textAlign: 'center',
    lineHeight: 18,
  },
  resultsContainer: {
    marginTop: spacing.md,
  },
  resultsHeaderLabel: {
    ...typography.micro,
    color: colors.text.muted,
    marginBottom: spacing.xs,
    letterSpacing: 0.5,
  },
  searchResultCard: {
    backgroundColor: colors.background.card,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.sm,
    ...shadows.subtle,
  },
  searchResultCardPressed: {
    backgroundColor: colors.background.subtle,
    borderColor: colors.primary.light,
  },
  resultMainRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  foodTitleRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    gap: spacing.xs,
  },
  resultFoodName: {
    ...typography.body,
    fontWeight: '700',
    color: colors.text.primary,
  },
  resultRegionalName: {
    ...typography.caption,
    color: colors.text.muted,
    fontStyle: 'italic',
  },
  tagsRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.xs,
    marginTop: spacing.xs,
  },
  categoryBadge: {
    backgroundColor: colors.background.subtle,
    paddingHorizontal: spacing.xs,
    paddingVertical: 2,
    borderRadius: radii.xs,
  },
  categoryBadgeText: {
    ...typography.micro,
    color: colors.text.secondary,
  },
  confidenceBadge: {
    backgroundColor: colors.status.successLight,
    paddingHorizontal: spacing.xs,
    paddingVertical: 2,
    borderRadius: radii.xs,
  },
  confidenceBadgeText: {
    ...typography.micro,
    color: colors.status.success,
    fontWeight: '600',
  },
  sourceBadge: {
    backgroundColor: colors.status.infoLight,
    paddingHorizontal: spacing.xs,
    paddingVertical: 2,
    borderRadius: radii.xs,
  },
  sourceBadgeText: {
    ...typography.micro,
    color: colors.status.info,
    fontWeight: '600',
  },
  selectArrow: {
    fontSize: 18,
    color: colors.primary.base,
    fontWeight: '700',
    marginLeft: spacing.sm,
  },
  resultNutritionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    marginTop: spacing.xs,
  },
  resultNutritionText: {
    ...typography.caption,
    fontWeight: '600',
    color: colors.text.primary,
  },
  macroDivider: {
    marginHorizontal: spacing.xs,
    color: colors.text.muted,
    fontSize: 10,
  },
  resultMacroProtein: {
    ...typography.caption,
    color: colors.macros.protein.main,
    fontWeight: '600',
  },
  resultMacroCarbs: {
    ...typography.caption,
    color: colors.macros.carbs.main,
    fontWeight: '600',
  },
  resultMacroFat: {
    ...typography.caption,
    color: colors.macros.fats.main,
    fontWeight: '600',
  },
  portionsCountText: {
    ...typography.micro,
    color: colors.text.muted,
    marginTop: spacing.xxs,
  },
  selectedFoodSection: {
    marginTop: spacing.xs,
  },
  selectedHeaderCard: {
    backgroundColor: colors.background.subtle,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    padding: spacing.md,
  },
  selectedHeaderTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  selectedFoodName: {
    ...typography.h3,
    color: colors.text.primary,
  },
  selectedRegionalName: {
    ...typography.caption,
    color: colors.text.muted,
    fontStyle: 'italic',
    marginTop: 2,
  },
  changeFoodButton: {
    paddingVertical: spacing.xxs,
    paddingHorizontal: spacing.sm,
    backgroundColor: colors.background.card,
    borderRadius: radii.sm,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  changeFoodButtonText: {
    ...typography.micro,
    color: colors.primary.base,
    fontWeight: '700',
  },
  noPortionsWarningBox: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.status.warningLight,
    padding: spacing.md,
    borderRadius: radii.md,
    gap: spacing.sm,
  },
  warningIcon: {
    fontSize: 20,
  },
  warningText: {
    ...typography.caption,
    color: colors.status.warning,
    fontWeight: '600',
    flex: 1,
  },
  portionChipsContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
  },
  portionChip: {
    minHeight: layout.minTouchTarget,
    paddingVertical: spacing.xs,
    paddingHorizontal: spacing.md,
    borderRadius: radii.md,
    backgroundColor: colors.background.subtle,
    borderWidth: 1,
    borderColor: colors.background.border,
    justifyContent: 'center',
  },
  portionChipSelected: {
    backgroundColor: colors.primary.soft,
    borderColor: colors.primary.base,
  },
  portionChipHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
  },
  portionChipUnit: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.text.primary,
  },
  portionChipUnitSelected: {
    color: colors.primary.base,
  },
  portionChipWeight: {
    ...typography.micro,
    color: colors.text.muted,
  },
  portionChipWeightSelected: {
    color: colors.primary.base,
    fontWeight: '600',
  },
  portionChipDesc: {
    ...typography.micro,
    color: colors.text.muted,
    marginTop: 2,
  },
  portionChipDescSelected: {
    color: colors.primary.dark,
  },
  quantityRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
  },
  textInput: {
    backgroundColor: colors.background.subtle,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    minHeight: layout.minTouchTarget,
    paddingHorizontal: spacing.md,
    ...typography.body,
    color: colors.text.primary,
  },
  quantityInput: {
    width: 100,
    textAlign: 'center',
    fontWeight: '700',
  },
  quantityUnitLabel: {
    ...typography.body,
    color: colors.text.secondary,
    fontWeight: '600',
    flex: 1,
  },
  inputErrorBorder: {
    borderColor: colors.status.error,
  },
  fieldErrorText: {
    ...typography.micro,
    color: colors.status.error,
    marginTop: spacing.xxs,
  },
  previewCard: {
    marginTop: spacing.md,
    backgroundColor: colors.background.card,
    borderWidth: 1,
    borderColor: colors.background.borderStrong,
    borderRadius: radii.lg,
    padding: spacing.md,
    ...shadows.subtle,
  },
  previewHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  previewTitle: {
    ...typography.micro,
    color: colors.text.secondary,
    letterSpacing: 0.5,
  },
  previewBadge: {
    backgroundColor: colors.primary.soft,
    paddingHorizontal: spacing.xs,
    paddingVertical: 2,
    borderRadius: radii.xs,
  },
  previewBadgeText: {
    ...typography.micro,
    color: colors.primary.base,
    fontWeight: '700',
  },
  previewSubtitle: {
    ...typography.micro,
    color: colors.text.muted,
    marginTop: spacing.xxs,
  },
  previewMacroGrid: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: spacing.md,
    paddingVertical: spacing.xs,
    borderTopWidth: 1,
    borderBottomWidth: 1,
    borderColor: colors.background.border,
  },
  previewMacroCol: {
    alignItems: 'center',
    flex: 1,
  },
  previewMacroLabel: {
    ...typography.micro,
    color: colors.text.muted,
    marginBottom: 2,
  },
  previewMacroVal: {
    ...typography.body,
    fontWeight: '700',
  },
  previewMacroUnit: {
    fontSize: 10,
    fontWeight: '400',
    color: colors.text.muted,
  },
  previewMicroRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    flexWrap: 'wrap',
    marginTop: spacing.sm,
  },
  previewMicroText: {
    ...typography.micro,
    color: colors.text.secondary,
  },
  guestNoticeBox: {
    backgroundColor: colors.status.infoLight,
    padding: spacing.sm,
    borderRadius: radii.sm,
    marginTop: spacing.md,
  },
  guestNoticeText: {
    ...typography.micro,
    color: colors.status.info,
  },
  errorBanner: {
    backgroundColor: colors.status.errorLight,
    padding: spacing.sm,
    borderRadius: radii.sm,
    marginTop: spacing.sm,
  },
  errorText: {
    ...typography.caption,
    color: colors.status.error,
    fontWeight: '600',
  },
  actionsRow: {
    marginTop: spacing.lg,
  },
});
