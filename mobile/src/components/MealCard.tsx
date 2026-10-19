/**
 * NutriScan AI Design System - MealCard Component
 *
 * Section card for Breakfast, Lunch, Dinner, and Snacks.
 * Features:
 * - Clear meal header with total calories & target budget
 * - Detailed food list with portion sizes & macro breakdowns
 * - Empty state with encouraging prompt
 * - Prominent, accessible "+ Add Food" action button (48dp target)
 */

import React from 'react';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { Card } from './Card';
import { colors } from '../theme/colors';
import { radii, spacing, layout } from '../theme/spacing';
import { typography } from '../theme/typography';
import { MealSectionData, FoodItem, MealType } from '../types/nutrition';

export interface MealCardProps {
  meal: MealSectionData;
  onAddFood: (mealType: MealType) => void;
  onRemoveFood?: (mealType: MealType, foodId: string) => void;
  onEditFood?: (mealType: MealType, food: FoodItem) => void;
}

export const MealCard: React.FC<MealCardProps> = ({
  meal,
  onAddFood,
  onRemoveFood,
  onEditFood,
}) => {
  const totalCalories = meal.items.reduce((sum, item) => sum + item.calories, 0);
  const totalProtein = meal.items.reduce((sum, item) => sum + item.protein, 0);
  const totalCarbs = meal.items.reduce((sum, item) => sum + item.carbs, 0);
  const totalFat = meal.items.reduce((sum, item) => sum + item.fat, 0);

  const getMealIcon = (type: MealType): string => {
    switch (type) {
      case 'breakfast':
        return '☀️';
      case 'lunch':
        return '🥗';
      case 'dinner':
        return '🍲';
      case 'snack':
        return '🍎';
    }
  };

  const hasTarget = Boolean(meal.targetCalories && meal.targetCalories > 0);

  return (
    <Card elevation="subtle" bordered padding="lg" style={styles.cardContainer}>
      {/* Meal Header */}
      <View style={styles.headerRow}>
        <View style={styles.titleArea}>
          <Text style={styles.mealIcon}>{getMealIcon(meal.type)}</Text>
          <View>
            <Text style={styles.mealTitle}>{meal.title}</Text>
            <Text style={styles.mealTimeRange}>{meal.timeRange}</Text>
          </View>
        </View>

        <View style={styles.calorieBudgetArea}>
          <Text style={styles.calorieBudgetNumber}>
            {totalCalories}
            {hasTarget ? (
              <Text style={styles.calorieBudgetTarget}>/{meal.targetCalories} kcal</Text>
            ) : (
              <Text style={styles.calorieBudgetTarget}> kcal</Text>
            )}
          </Text>
        </View>
      </View>

      {/* Food Items List */}
      {meal.items.length > 0 ? (
        <View style={styles.itemsContainer}>
          {meal.items.map((item, index) => (
            <View
              key={item.id || index}
              style={[
                styles.foodItemRow,
                index === meal.items.length - 1 && styles.foodItemRowLast,
              ]}
              accessible={true}
              accessibilityRole="text"
              accessibilityLabel={`${item.name}, ${item.portion}, ${item.calories} calories, ${item.protein} grams protein`}
            >
              <View style={styles.foodInfoCol}>
                <Text style={styles.foodName}>{item.name}</Text>
                <Text style={styles.foodPortion}>{item.portion}</Text>
                <View style={styles.macroPillRow}>
                  <Text style={styles.macroPillCalories}>{item.calories} kcal</Text>
                  <Text style={styles.macroPillDivider}>•</Text>
                  <Text style={styles.macroPillProtein}>P: {item.protein}g</Text>
                  <Text style={styles.macroPillDivider}>•</Text>
                  <Text style={styles.macroPillCarbs}>C: {item.carbs}g</Text>
                  <Text style={styles.macroPillDivider}>•</Text>
                  <Text style={styles.macroPillFat}>F: {item.fat}g</Text>
                </View>
              </View>

              <View style={styles.itemActionsRow}>
                {onEditFood && (
                  <Pressable
                    onPress={() => onEditFood(meal.type, item)}
                    style={({ pressed }) => [
                      styles.actionButton,
                      pressed && styles.actionButtonPressed,
                    ]}
                    accessibilityRole="button"
                    accessibilityLabel={`Edit ${item.name}`}
                    hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
                  >
                    <Text style={styles.editButtonText}>✎</Text>
                  </Pressable>
                )}

                {onRemoveFood && (
                  <Pressable
                    onPress={() => onRemoveFood(meal.type, item.id)}
                    style={({ pressed }) => [
                      styles.actionButton,
                      styles.removeButton,
                      pressed && styles.removeButtonPressed,
                    ]}
                    accessibilityRole="button"
                    accessibilityLabel={`Remove ${item.name}`}
                    hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
                  >
                    <Text style={styles.removeButtonText}>✕</Text>
                  </Pressable>
                )}
              </View>
            </View>
          ))}

          {/* Macro Subtotal Row */}
          <View style={styles.subtotalRow}>
            <Text style={styles.subtotalLabel}>Meal Macros:</Text>
            <Text style={styles.subtotalValues}>
              <Text style={{ color: colors.macros.protein.main, fontWeight: '700' }}>{totalProtein}g</Text> P  •
              <Text style={{ color: colors.macros.carbs.main, fontWeight: '700' }}> {totalCarbs}g</Text> C  •
              <Text style={{ color: colors.macros.fats.main, fontWeight: '700' }}> {totalFat}g</Text> F
            </Text>
          </View>
        </View>
      ) : (
        /* Empty State */
        <View style={styles.emptyContainer}>
          <Text style={styles.emptyTitle}>No food logged for {meal.title.toLowerCase()} yet</Text>
          <Text style={styles.emptySubtitle}>
            Log your meal to keep your daily macro and energy targets accurate.
          </Text>
        </View>
      )}

      {/* Accessible Add Food Action (min 48dp touchable) */}
      <Pressable
        onPress={() => onAddFood(meal.type)}
        style={({ pressed }) => [
          styles.addFoodButton,
          pressed && styles.addFoodButtonPressed,
        ]}
        accessibilityRole="button"
        accessibilityLabel={`Add food to ${meal.title}`}
        accessibilityHint="Opens the food logger for this meal"
      >
        <Text style={styles.addFoodPlus}>＋</Text>
        <Text style={styles.addFoodText}>Add Food to {meal.title}</Text>
      </Pressable>
    </Card>
  );
};

const styles = StyleSheet.create({
  cardContainer: {
    marginBottom: spacing.md,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  titleArea: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  mealIcon: {
    fontSize: 22,
    marginRight: spacing.sm,
  },
  mealTitle: {
    ...typography.h3,
    color: colors.text.primary,
  },
  mealTimeRange: {
    ...typography.caption,
    color: colors.text.muted,
  },
  calorieBudgetArea: {
    alignItems: 'flex-end',
  },
  calorieBudgetNumber: {
    ...typography.bodyMedium,
    color: colors.primary.base,
    fontWeight: '700',
  },
  calorieBudgetTarget: {
    ...typography.caption,
    color: colors.text.muted,
    fontWeight: '400',
  },
  itemsContainer: {
    borderTopWidth: 1,
    borderTopColor: colors.background.border,
    paddingTop: spacing.sm,
  },
  foodItemRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.background.subtle,
  },
  foodItemRowLast: {
    borderBottomWidth: 0,
  },
  foodInfoCol: {
    flex: 1,
  },
  foodName: {
    ...typography.bodyMedium,
    color: colors.text.primary,
    fontWeight: '600',
  },
  foodPortion: {
    ...typography.callout,
    color: colors.text.secondary,
    marginTop: 2,
  },
  macroPillRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 4,
  },
  macroPillCalories: {
    ...typography.caption,
    color: colors.primary.base,
    fontWeight: '700',
  },
  macroPillDivider: {
    marginHorizontal: 5,
    color: colors.text.muted,
    fontSize: 10,
  },
  macroPillProtein: {
    ...typography.caption,
    color: colors.macros.protein.main,
    fontWeight: '600',
  },
  macroPillCarbs: {
    ...typography.caption,
    color: colors.macros.carbs.main,
    fontWeight: '600',
  },
  macroPillFat: {
    ...typography.caption,
    color: colors.macros.fats.main,
    fontWeight: '600',
  },
  itemActionsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    marginLeft: spacing.sm,
  },
  actionButton: {
    width: 34,
    height: 34,
    borderRadius: radii.full,
    backgroundColor: colors.background.subtle,
    alignItems: 'center',
    justifyContent: 'center',
  },
  actionButtonPressed: {
    backgroundColor: colors.background.border,
  },
  editButtonText: {
    fontSize: 14,
    color: colors.primary.base,
    fontWeight: '700',
  },
  removeButton: {
    backgroundColor: colors.background.subtle,
  },
  removeButtonPressed: {
    backgroundColor: '#FEE2E2',
  },
  removeButtonText: {
    fontSize: 14,
    color: colors.text.muted,
    fontWeight: '700',
  },
  subtotalRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingTop: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.background.border,
    marginTop: spacing.xs,
  },
  subtotalLabel: {
    ...typography.caption,
    color: colors.text.muted,
    fontWeight: '600',
  },
  subtotalValues: {
    ...typography.caption,
    color: colors.text.secondary,
  },
  emptyContainer: {
    paddingVertical: spacing.lg,
    paddingHorizontal: spacing.sm,
    alignItems: 'center',
    backgroundColor: colors.background.subtle,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderStyle: 'dashed',
    marginVertical: spacing.xs,
  },
  emptyTitle: {
    ...typography.bodyMedium,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  emptySubtitle: {
    ...typography.caption,
    color: colors.text.muted,
    textAlign: 'center',
    marginTop: 4,
    maxWidth: 260,
  },
  addFoodButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: layout.minTouchTarget, // 48dp minimum touch target
    backgroundColor: colors.primary.soft,
    borderRadius: radii.md,
    marginTop: spacing.md,
    paddingVertical: spacing.sm,
  },
  addFoodButtonPressed: {
    backgroundColor: '#D1E7DD',
    opacity: 0.9,
  },
  addFoodPlus: {
    fontSize: 18,
    color: colors.primary.base,
    fontWeight: '700',
    marginRight: 6,
  },
  addFoodText: {
    ...typography.bodyMedium,
    color: colors.primary.base,
    fontWeight: '600',
  },
});
