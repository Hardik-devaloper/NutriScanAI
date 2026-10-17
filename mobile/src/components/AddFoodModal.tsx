/**
 * NutriScan AI Design System - AddFoodModal Component
 *
 * Interactive food logging dialog that enables:
 * - Selecting target meal (Breakfast, Lunch, Dinner, Snack)
 * - 1-tap quick autofill from nutritional presets
 * - Custom input for food name, portion, calories, and macros
 * - Direct state updates to the active daily summary with immediate feedback.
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
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';
import { Button } from './Button';
import { FoodItem, MealType } from '../types/nutrition';
import { QUICK_ADD_PRESETS } from '../data/sampleData';

export interface AddFoodModalProps {
  visible: boolean;
  initialMealType?: MealType;
  onClose: () => void;
  onAddFood: (mealType: MealType, food: FoodItem) => void;
}

export const AddFoodModal: React.FC<AddFoodModalProps> = ({
  visible,
  initialMealType = 'breakfast',
  onClose,
  onAddFood,
}) => {
  const [mealType, setMealType] = useState<MealType>(initialMealType);
  const [name, setName] = useState('');
  const [portion, setPortion] = useState('');
  const [calories, setCalories] = useState('');
  const [protein, setProtein] = useState('');
  const [carbs, setCarbs] = useState('');
  const [fat, setFat] = useState('');
  const [errorMessage, setErrorMessage] = useState('');

  // Synchronize when opened with a specific meal type
  useEffect(() => {
    if (visible) {
      setMealType(initialMealType);
      setErrorMessage('');
    }
  }, [visible, initialMealType]);

  const handleSelectPreset = (preset: FoodItem) => {
    setName(preset.name);
    setPortion(preset.portion);
    setCalories(preset.calories.toString());
    setProtein(preset.protein.toString());
    setCarbs(preset.carbs.toString());
    setFat(preset.fat.toString());
    setErrorMessage('');
  };

  const handleSave = () => {
    if (!name.trim()) {
      setErrorMessage('Please enter a food name');
      return;
    }

    const calNum = parseInt(calories, 10);
    if (isNaN(calNum) || calNum < 0) {
      setErrorMessage('Please enter valid calories (e.g., 250)');
      return;
    }

    const newFood: FoodItem = {
      id: `food-${Date.now()}`,
      name: name.trim(),
      portion: portion.trim() || '1 serving',
      calories: calNum,
      protein: parseInt(protein, 10) || 0,
      carbs: parseInt(carbs, 10) || 0,
      fat: parseInt(fat, 10) || 0,
      loggedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    onAddFood(mealType, newFood);

    // Reset form
    setName('');
    setPortion('');
    setCalories('');
    setProtein('');
    setCarbs('');
    setFat('');
    setErrorMessage('');
    onClose();
  };

  const mealOptions: { label: string; value: MealType; icon: string }[] = [
    { label: 'Breakfast', value: 'breakfast', icon: '☀️' },
    { label: 'Lunch', value: 'lunch', icon: '🥗' },
    { label: 'Dinner', value: 'dinner', icon: '🍲' },
    { label: 'Snack', value: 'snack', icon: '🍎' },
  ];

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
              <Text style={styles.sheetSubtitle}>Add to your daily nutrition log</Text>
            </View>
            <Pressable
              onPress={onClose}
              style={({ pressed }) => [styles.closeButton, pressed && styles.closeButtonPressed]}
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

            {/* Quick-Add Presets Chips */}
            <Text style={[styles.fieldLabel, { marginTop: spacing.md }]}>QUICK PRESETS (TAP TO FILL)</Text>
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={styles.presetsRow}
            >
              {QUICK_ADD_PRESETS.map((preset) => (
                <Pressable
                  key={preset.id}
                  onPress={() => handleSelectPreset(preset)}
                  style={({ pressed }) => [
                    styles.presetChip,
                    pressed && styles.presetChipPressed,
                  ]}
                  accessibilityRole="button"
                  accessibilityLabel={`Autofill ${preset.name}`}
                >
                  <Text style={styles.presetChipName}>{preset.name}</Text>
                  <Text style={styles.presetChipCal}>{preset.calories} kcal</Text>
                </Pressable>
              ))}
            </ScrollView>

            {/* Food Form Fields */}
            <View style={styles.formContainer}>
              <Text style={styles.fieldLabel}>FOOD NAME *</Text>
              <TextInput
                value={name}
                onChangeText={(val) => {
                  setName(val);
                  if (errorMessage) setErrorMessage('');
                }}
                placeholder="e.g., Avocado Toast with Poached Egg"
                placeholderTextColor={colors.text.muted}
                style={styles.textInput}
                accessibilityLabel="Food name input"
              />

              <Text style={[styles.fieldLabel, { marginTop: spacing.sm }]}>PORTION / SERVING</Text>
              <TextInput
                value={portion}
                onChangeText={setPortion}
                placeholder="e.g., 1 slice (120g)"
                placeholderTextColor={colors.text.muted}
                style={styles.textInput}
                accessibilityLabel="Portion size input"
              />

              {/* Nutrition Numeric Grid */}
              <View style={styles.macrosInputGrid}>
                {/* Calories */}
                <View style={styles.macroInputCol}>
                  <Text style={styles.fieldLabel}>CALORIES *</Text>
                  <TextInput
                    value={calories}
                    onChangeText={setCalories}
                    placeholder="250"
                    placeholderTextColor={colors.text.muted}
                    keyboardType="numeric"
                    style={[styles.textInput, styles.numericInput]}
                    accessibilityLabel="Calories input"
                  />
                </View>

                {/* Protein */}
                <View style={styles.macroInputCol}>
                  <Text style={[styles.fieldLabel, { color: colors.macros.protein.main }]}>PROTEIN (g)</Text>
                  <TextInput
                    value={protein}
                    onChangeText={setProtein}
                    placeholder="20"
                    placeholderTextColor={colors.text.muted}
                    keyboardType="numeric"
                    style={[styles.textInput, styles.numericInput]}
                    accessibilityLabel="Protein grams input"
                  />
                </View>
              </View>

              <View style={styles.macrosInputGrid}>
                {/* Carbs */}
                <View style={styles.macroInputCol}>
                  <Text style={[styles.fieldLabel, { color: colors.macros.carbs.main }]}>CARBS (g)</Text>
                  <TextInput
                    value={carbs}
                    onChangeText={setCarbs}
                    placeholder="25"
                    placeholderTextColor={colors.text.muted}
                    keyboardType="numeric"
                    style={[styles.textInput, styles.numericInput]}
                    accessibilityLabel="Carbohydrates grams input"
                  />
                </View>

                {/* Fat */}
                <View style={styles.macroInputCol}>
                  <Text style={[styles.fieldLabel, { color: colors.macros.fats.main }]}>FAT (g)</Text>
                  <TextInput
                    value={fat}
                    onChangeText={setFat}
                    placeholder="8"
                    placeholderTextColor={colors.text.muted}
                    keyboardType="numeric"
                    style={[styles.textInput, styles.numericInput]}
                    accessibilityLabel="Fat grams input"
                  />
                </View>
              </View>

              {/* Error Notice */}
              {errorMessage ? (
                <View style={styles.errorBanner}>
                  <Text style={styles.errorText}>⚠️ {errorMessage}</Text>
                </View>
              ) : null}
            </View>

            {/* Action Buttons */}
            <View style={styles.actionsRow}>
              <Button
                title="Log Food"
                variant="primary"
                size="lg"
                fullWidth
                onPress={handleSave}
                accessibilityLabel="Save and log food entry"
              />
              <Button
                title="Cancel"
                variant="ghost"
                size="md"
                fullWidth
                onPress={onClose}
                style={{ marginTop: spacing.xs }}
                accessibilityLabel="Cancel food logging"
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
    maxHeight: '88%',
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
    paddingBottom: spacing.xxxl,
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
  presetsRow: {
    flexDirection: 'row',
    gap: spacing.sm,
    paddingVertical: spacing.xs,
  },
  presetChip: {
    backgroundColor: colors.background.subtle,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  presetChipPressed: {
    backgroundColor: colors.primary.soft,
    borderColor: colors.primary.base,
  },
  presetChipName: {
    ...typography.caption,
    color: colors.text.primary,
    fontWeight: '600',
  },
  presetChipCal: {
    ...typography.micro,
    color: colors.primary.base,
    marginTop: 2,
  },
  formContainer: {
    marginTop: spacing.md,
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
  macrosInputGrid: {
    flexDirection: 'row',
    gap: spacing.md,
    marginTop: spacing.sm,
  },
  macroInputCol: {
    flex: 1,
  },
  numericInput: {
    textAlign: 'center',
    fontWeight: '700',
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
