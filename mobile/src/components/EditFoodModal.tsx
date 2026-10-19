/**
 * NutriScan AI Design System - EditFoodModal Component
 *
 * Interactive dialog to edit an existing logged food diary entry:
 * - Update meal category (Breakfast, Lunch, Dinner, Snack)
 * - Modify portion quantity with positive number validation (> 0)
 * - Live nutritional recalculation preview
 * - Authoritative persistence via diaryApi.updateEntry
 */

import React, { useState, useEffect, useMemo } from 'react';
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
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';
import { Button } from './Button';
import { FoodItem, MealType, MealEntryUpdate, mapMealEntryToFoodItem } from '../types/nutrition';
import { diaryApi, ApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';

export interface EditFoodModalProps {
  visible: boolean;
  item: FoodItem | null;
  currentMealType: MealType;
  onClose: () => void;
  onSaveSuccess: (updatedMealType: MealType, updatedFood: FoodItem) => void;
  selectedDate?: string;
  token?: string | null;
}

export const EditFoodModal: React.FC<EditFoodModalProps> = ({
  visible,
  item,
  currentMealType,
  onClose,
  onSaveSuccess,
  selectedDate,
  token: explicitToken,
}) => {
  const auth = useAuth();
  const effectiveToken = explicitToken !== undefined ? explicitToken : auth.token;
  const isGuest = auth.isGuestMode || !effectiveToken;

  const [mealType, setMealType] = useState<MealType>(currentMealType);
  const [quantityText, setQuantityText] = useState('1');
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  // Sync state when opened with an item
  useEffect(() => {
    if (visible && item) {
      setMealType(currentMealType);
      const initialQty = item.portion_quantity !== undefined && item.portion_quantity > 0
        ? String(item.portion_quantity)
        : '1';
      setQuantityText(initialQty);
      setSaveError(null);
      setIsSaving(false);
    }
  }, [visible, item, currentMealType]);

  const parsedQuantity = parseFloat(quantityText);
  const isValidQuantity = !isNaN(parsedQuantity) && parsedQuantity > 0 && isFinite(parsedQuantity);

  // Live scaled nutrition preview based on quantity ratio
  const preview = useMemo(() => {
    if (!item || !isValidQuantity) return null;
    const baseQty = item.portion_quantity && item.portion_quantity > 0 ? item.portion_quantity : 1;
    const scale = parsedQuantity / baseQty;

    const scaledCalories = Math.round(item.calories * scale * 10) / 10;
    const scaledProtein = Math.round(item.protein * scale * 10) / 10;
    const scaledCarbs = Math.round(item.carbs * scale * 10) / 10;
    const scaledFat = Math.round(item.fat * scale * 10) / 10;
    const scaledFiber = item.fiber !== null && item.fiber !== undefined
      ? Math.round(item.fiber * scale * 10) / 10
      : null;

    const baseWeight = item.gram_weight_consumed || 100;
    const scaledWeight = Math.round(baseWeight * scale * 10) / 10;

    return {
      calories: scaledCalories,
      protein: scaledProtein,
      carbs: scaledCarbs,
      fat: scaledFat,
      fiber: scaledFiber,
      gram_weight: scaledWeight,
    };
  }, [item, parsedQuantity, isValidQuantity]);

  const handleSave = async () => {
    if (!item) return;

    if (!isValidQuantity) {
      setSaveError('Please enter a quantity greater than 0.');
      return;
    }

    setIsSaving(true);
    setSaveError(null);

    try {
      if (effectiveToken && !isGuest) {
        // Authenticated Backend Update
        const payload: MealEntryUpdate = {
          portion_quantity: parsedQuantity,
          meal_type: mealType,
        };

        const updatedEntry = await diaryApi.updateEntry(
          effectiveToken,
          item.id,
          payload
        );
        const updatedFoodItem = mapMealEntryToFoodItem(updatedEntry);
        onSaveSuccess(mealType, updatedFoodItem);
        onClose();
      } else {
        // Guest mode / local fallback
        const updatedFoodItem: FoodItem = {
          ...item,
          portion_quantity: parsedQuantity,
          portion: `${parsedQuantity} ${item.portion_unit || 'portion'}`,
          calories: preview?.calories ?? item.calories,
          protein: preview?.protein ?? item.protein,
          carbs: preview?.carbs ?? item.carbs,
          fat: preview?.fat ?? item.fat,
          fiber: preview?.fiber ?? item.fiber,
          gram_weight_consumed: preview?.gram_weight ?? item.gram_weight_consumed,
        };
        onSaveSuccess(mealType, updatedFoodItem);
        onClose();
      }
    } catch (err: any) {
      const msg = err instanceof ApiError ? err.message : (err?.message || 'Failed to update entry.');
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

  if (!item) return null;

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
              <Text style={styles.sheetTitle}>Edit Food Entry</Text>
              <Text style={styles.sheetSubtitle}>Update meal section or quantity</Text>
            </View>
            <Pressable
              onPress={onClose}
              style={({ pressed }) => [
                styles.closeButton,
                pressed && styles.closeButtonPressed,
              ]}
              accessibilityRole="button"
              accessibilityLabel="Close edit modal"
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
            {/* Food Title Card */}
            <View style={styles.foodInfoCard}>
              <Text style={styles.foodName}>{item.name}</Text>
              <Text style={styles.foodPortionUnit}>
                Unit: {item.portion_unit || item.portion || 'serving'}
              </Text>
            </View>

            {/* Target Meal Tabs */}
            <Text style={[styles.fieldLabel, { marginTop: spacing.md }]}>TARGET MEAL</Text>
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

            {/* Quantity Input */}
            <Text style={[styles.fieldLabel, { marginTop: spacing.md }]}>PORTION QUANTITY *</Text>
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
                  !isValidQuantity && quantityText.trim().length > 0 && styles.inputErrorBorder,
                ]}
                accessibilityLabel="Quantity input"
              />
              <Text style={styles.quantityUnitLabel}>
                {item.portion_unit || 'portion'}
                {preview?.gram_weight ? ` (${preview.gram_weight}g)` : ''}
              </Text>
            </View>
            {!isValidQuantity && quantityText.trim().length > 0 && (
              <Text style={styles.fieldErrorText}>Please enter a quantity greater than 0.</Text>
            )}

            {/* Live Recalculated Preview */}
            {preview && (
              <View style={styles.previewCard}>
                <Text style={styles.previewTitle}>RECALCULATED NUTRITION</Text>
                <View style={styles.previewMacroGrid}>
                  <View style={styles.previewMacroCol}>
                    <Text style={styles.previewMacroLabel}>CALORIES</Text>
                    <Text style={[styles.previewMacroVal, { color: colors.macros.calories.main }]}>
                      {preview.calories} <Text style={styles.previewMacroUnit}>kcal</Text>
                    </Text>
                  </View>
                  <View style={styles.previewMacroCol}>
                    <Text style={styles.previewMacroLabel}>PROTEIN</Text>
                    <Text style={[styles.previewMacroVal, { color: colors.macros.protein.main }]}>
                      {preview.protein} <Text style={styles.previewMacroUnit}>g</Text>
                    </Text>
                  </View>
                  <View style={styles.previewMacroCol}>
                    <Text style={styles.previewMacroLabel}>CARBS</Text>
                    <Text style={[styles.previewMacroVal, { color: colors.macros.carbs.main }]}>
                      {preview.carbs} <Text style={styles.previewMacroUnit}>g</Text>
                    </Text>
                  </View>
                  <View style={styles.previewMacroCol}>
                    <Text style={styles.previewMacroLabel}>FAT</Text>
                    <Text style={[styles.previewMacroVal, { color: colors.macros.fats.main }]}>
                      {preview.fat} <Text style={styles.previewMacroUnit}>g</Text>
                    </Text>
                  </View>
                </View>
              </View>
            )}

            {/* Save Error Notice */}
            {saveError && (
              <View style={styles.errorBanner}>
                <Text style={styles.errorText}>⚠️ {saveError}</Text>
              </View>
            )}

            {/* Action Buttons */}
            <View style={styles.actionsRow}>
              <Button
                title={isSaving ? 'Updating...' : 'Save Changes'}
                variant="primary"
                size="lg"
                fullWidth
                loading={isSaving}
                disabled={!isValidQuantity || isSaving}
                onPress={handleSave}
                accessibilityLabel="Save updated entry"
              />
              <Button
                title="Cancel"
                variant="ghost"
                size="md"
                fullWidth
                disabled={isSaving}
                onPress={onClose}
                style={{ marginTop: spacing.xs }}
                accessibilityLabel="Cancel editing"
              />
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
    maxHeight: '85%',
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
  foodInfoCard: {
    backgroundColor: colors.background.subtle,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    padding: spacing.md,
  },
  foodName: {
    ...typography.h3,
    color: colors.text.primary,
  },
  foodPortionUnit: {
    ...typography.caption,
    color: colors.text.muted,
    marginTop: 2,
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
  previewTitle: {
    ...typography.micro,
    color: colors.text.secondary,
    letterSpacing: 0.5,
  },
  previewMacroGrid: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: spacing.sm,
    paddingVertical: spacing.xs,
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
