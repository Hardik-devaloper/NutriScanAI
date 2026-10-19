/**
 * NutriScan AI Design System - MacroProgress Component
 *
 * High-clarity nutrition summary featuring:
 * - Authoritative Calorie budget overview (consumed, remaining, target, burned)
 * - Safe target handling (never assumes target exists when null or 0)
 * - Honest over-target status instead of negative remaining calories
 * - Individual macronutrient progress bars (Protein, Carbs, Fats)
 * - Micronutrient completeness tracking with known subtotals (Fiber, Sugar, Sodium)
 * - Accessible progress indicators with WCAG AA compliant colors.
 */

import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { Card } from './Card';
import { colors } from '../theme/colors';
import { radii, spacing } from '../theme/spacing';
import { typography } from '../theme/typography';
import { CalorieSummary, MacroTarget, MicronutrientSummaryItem } from '../types/nutrition';

export interface MacroProgressProps {
  calories: CalorieSummary;
  protein: MacroTarget;
  carbs: MacroTarget;
  fat: MacroTarget;
  streakDays?: number;
  onPressCalories?: () => void;
  micronutrients?: {
    fiber?: MicronutrientSummaryItem;
    sugar?: MicronutrientSummaryItem;
    sodium_mg?: MicronutrientSummaryItem;
    [key: string]: MicronutrientSummaryItem | undefined;
  };
}

export const MacroProgress: React.FC<MacroProgressProps> = ({
  calories,
  protein,
  carbs,
  fat,
  streakDays = 0,
  onPressCalories,
  micronutrients,
}) => {
  const hasCalorieTarget = Boolean(calories.target && calories.target > 0);
  const targetCals = calories.target || 0;
  const isOverBudget = hasCalorieTarget && calories.consumed > targetCals;
  const remainingCalories = hasCalorieTarget
    ? targetCals - calories.consumed
    : null;
  const caloriePercent = hasCalorieTarget
    ? Math.min(100, Math.round((calories.consumed / targetCals) * 100))
    : 0;

  const hasIncompleteMicros = Boolean(
    micronutrients &&
      ((micronutrients.fiber && !micronutrients.fiber.is_complete) ||
        (micronutrients.sugar && !micronutrients.sugar.is_complete) ||
        (micronutrients.sodium_mg && !micronutrients.sodium_mg.is_complete))
  );

  return (
    <Card elevation="subtle" bordered padding="lg" style={styles.container}>
      {/* Header with Title and Streak */}
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.sectionOverline}>DAILY NUTRITION</Text>
          <Text style={styles.sectionTitle}>Fuel & Energy Target</Text>
        </View>
        <View style={styles.streakBadge}>
          <Text style={styles.streakEmoji}>🔥</Text>
          <Text style={styles.streakText}>
            {streakDays > 0 ? `${streakDays}d streak` : 'Active'}
          </Text>
        </View>
      </View>

      {/* Hero Calorie Callout */}
      <View style={styles.heroRow}>
        <View style={styles.heroLeft}>
          <Text style={styles.calorieNumber}>
            {Math.round(calories.consumed).toLocaleString()}
          </Text>
          <Text style={styles.calorieUnit}>kcal consumed</Text>
        </View>

        <View style={styles.heroDivider} />

        <View style={styles.heroRight}>
          <View style={styles.metricItem}>
            <Text style={styles.metricLabel}>
              {hasCalorieTarget
                ? isOverBudget
                  ? 'Over Budget'
                  : 'Remaining'
                : 'Budget'}
            </Text>
            {hasCalorieTarget ? (
              isOverBudget ? (
                <Text style={styles.metricValueWarning}>
                  +{Math.round(Math.abs(remainingCalories as number)).toLocaleString()}{' '}
                  <Text style={styles.metricUnitSmall}>kcal</Text>
                </Text>
              ) : (
                <Text style={styles.metricValueEmerald}>
                  {Math.round(remainingCalories as number).toLocaleString()}{' '}
                  <Text style={styles.metricUnitSmall}>kcal</Text>
                </Text>
              )
            ) : (
              <Text style={styles.metricValueNeutral}>
                No goal set
              </Text>
            )}
          </View>
          <View style={[styles.metricItem, { marginTop: spacing.xs }]}>
            <Text style={styles.metricLabel}>Target</Text>
            <Text style={styles.metricValueNeutral}>
              {hasCalorieTarget
                ? `${targetCals.toLocaleString()} `
                : '— '}
              <Text style={styles.metricUnitSmall}>kcal</Text>
            </Text>
          </View>
        </View>
      </View>

      {/* Main Calorie Progress Bar */}
      <View style={styles.progressBarContainer}>
        <View
          style={styles.progressBarBackground}
          accessible={true}
          accessibilityRole="progressbar"
          accessibilityValue={{ min: 0, max: 100, now: caloriePercent }}
          accessibilityLabel={
            hasCalorieTarget
              ? `Calories: ${calories.consumed} of ${targetCals} kcal, ${caloriePercent}% consumed`
              : `Calories: ${calories.consumed} kcal consumed (no target)`
          }
        >
          <View
            style={[
              isOverBudget
                ? styles.progressBarFillWarning
                : styles.progressBarFillEmerald,
              { width: `${caloriePercent}%` },
            ]}
          />
        </View>
        <View style={styles.progressPercentRow}>
          <Text style={styles.progressPercentText}>
            {hasCalorieTarget
              ? isOverBudget
                ? `${Math.round((calories.consumed / targetCals) * 100)}% (Goal exceeded)`
                : `${caloriePercent}% of daily budget`
              : 'Logged intake'}
          </Text>
          <Text style={styles.progressBurnedText}>
            🔥 {calories.burned || 0} kcal burned
          </Text>
        </View>
      </View>

      {/* Macronutrient Cards (Protein, Carbs, Fats) */}
      <View style={styles.macrosContainer}>
        {/* Protein */}
        <MacroColumn
          name="Protein"
          current={Math.round(protein.current * 10) / 10}
          target={protein.target}
          unit={protein.unit || 'g'}
          barColor={colors.macros.protein.main}
          bgColor={colors.macros.protein.light}
          tagText="PRO"
        />

        {/* Carbs */}
        <MacroColumn
          name="Carbs"
          current={Math.round(carbs.current * 10) / 10}
          target={carbs.target}
          unit={carbs.unit || 'g'}
          barColor={colors.macros.carbs.main}
          bgColor={colors.macros.carbs.light}
          tagText="CARB"
        />

        {/* Fats */}
        <MacroColumn
          name="Fats"
          current={Math.round(fat.current * 10) / 10}
          target={fat.target}
          unit={fat.unit || 'g'}
          barColor={colors.macros.fats.main}
          bgColor={colors.macros.fats.light}
          tagText="FAT"
        />
      </View>

      {/* Micronutrient Completeness Section */}
      {micronutrients && (
        <View style={styles.microContainer}>
          <View style={styles.microHeaderRow}>
            <Text style={styles.microSectionTitle}>MICRONUTRIENT SUB-TOTALS</Text>
            {hasIncompleteMicros && (
              <View style={styles.incompleteBadge}>
                <Text style={styles.incompleteBadgeText}>Subtotal (unrecorded data)</Text>
              </View>
            )}
          </View>

          <View style={styles.microGrid}>
            <View style={styles.microCol}>
              <Text style={styles.microLabel}>Fiber</Text>
              <Text style={styles.microValue}>
                {micronutrients.fiber ? `${micronutrients.fiber.known_subtotal}g` : '—'}
              </Text>
              <Text style={styles.microStatus}>
                {micronutrients.fiber?.is_complete
                  ? '✓ Complete'
                  : `Known (${micronutrients.fiber?.missing_count || 0} null)`}
              </Text>
            </View>

            <View style={styles.microCol}>
              <Text style={styles.microLabel}>Sugar</Text>
              <Text style={styles.microValue}>
                {micronutrients.sugar ? `${micronutrients.sugar.known_subtotal}g` : '—'}
              </Text>
              <Text style={styles.microStatus}>
                {micronutrients.sugar?.is_complete
                  ? '✓ Complete'
                  : `Known (${micronutrients.sugar?.missing_count || 0} null)`}
              </Text>
            </View>

            <View style={styles.microCol}>
              <Text style={styles.microLabel}>Sodium</Text>
              <Text style={styles.microValue}>
                {micronutrients.sodium_mg ? `${micronutrients.sodium_mg.known_subtotal}mg` : '—'}
              </Text>
              <Text style={styles.microStatus}>
                {micronutrients.sodium_mg?.is_complete
                  ? '✓ Complete'
                  : `Known (${micronutrients.sodium_mg?.missing_count || 0} null)`}
              </Text>
            </View>
          </View>

          {hasIncompleteMicros && (
            <Text style={styles.microDisclaimer}>
              ℹ️ Unrecorded micronutrients are kept as null and never assumed to be zero.
            </Text>
          )}
        </View>
      )}
    </Card>
  );
};

interface MacroColumnProps {
  name: string;
  current: number;
  target?: number | null;
  unit: string;
  barColor: string;
  bgColor: string;
  tagText: string;
}

const MacroColumn: React.FC<MacroColumnProps> = ({
  name,
  current,
  target,
  unit,
  barColor,
  bgColor,
  tagText,
}) => {
  const hasTarget = Boolean(target && target > 0);
  const targetVal = target || 0;
  const isOver = Boolean(hasTarget && current > targetVal);
  const percent = hasTarget
    ? Math.min(100, Math.round((current / targetVal) * 100))
    : 0;
  const remaining = hasTarget ? Math.max(0, targetVal - current) : null;

  return (
    <View
      style={styles.macroCard}
      accessible={true}
      accessibilityRole="summary"
      accessibilityLabel={`${name}: ${current}${unit}${hasTarget ? ` of ${targetVal}${unit}` : ''}`}
    >
      <View style={styles.macroHeader}>
        <View style={[styles.macroTag, { backgroundColor: bgColor }]}>
          <Text style={[styles.macroTagText, { color: barColor }]}>{tagText}</Text>
        </View>
        <Text style={styles.macroPercentText}>
          {hasTarget ? `${percent}%` : '—'}
        </Text>
      </View>

      <Text style={styles.macroName}>{name}</Text>

      <View style={styles.macroValuesRow}>
        <Text style={styles.macroCurrentValue}>{current}</Text>
        <Text style={styles.macroTargetValue}>
          {hasTarget ? `/${targetVal}${unit}` : ` ${unit}`}
        </Text>
      </View>

      {/* Progress Bar */}
      <View style={styles.macroBarTrack}>
        <View
          style={[
            styles.macroBarFill,
            {
              width: `${percent}%`,
              backgroundColor: isOver ? colors.status.warning : barColor,
            },
          ]}
        />
      </View>

      <Text
        style={[
          styles.macroRemainingText,
          isOver && { color: colors.status.warning, fontWeight: '700' },
        ]}
      >
        {hasTarget
          ? isOver
            ? `${Math.round(current - targetVal)}${unit} over`
            : remaining === 0
            ? 'Goal reached'
            : `${remaining}${unit} left`
          : 'Logged'}
      </Text>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    marginBottom: spacing.md,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  sectionOverline: {
    ...typography.micro,
    color: colors.text.secondary,
    letterSpacing: 0.5,
  },
  sectionTitle: {
    ...typography.h3,
    color: colors.text.primary,
  },
  streakBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.background.subtle,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    borderRadius: radii.full,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  streakEmoji: {
    fontSize: 12,
    marginRight: 4,
  },
  streakText: {
    ...typography.caption,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  heroRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: spacing.xs,
  },
  heroLeft: {
    flex: 1.2,
  },
  calorieNumber: {
    ...typography.hero,
    fontSize: 32,
    lineHeight: 38,
    color: colors.primary.base,
    fontWeight: '800',
  },
  calorieUnit: {
    ...typography.caption,
    color: colors.text.muted,
  },
  heroDivider: {
    width: 1,
    height: 48,
    backgroundColor: colors.background.border,
    marginHorizontal: spacing.md,
  },
  heroRight: {
    flex: 1,
  },
  metricItem: {
    flexDirection: 'column',
  },
  metricLabel: {
    ...typography.micro,
    color: colors.text.muted,
  },
  metricValueEmerald: {
    ...typography.bodyMedium,
    color: colors.primary.base,
    fontWeight: '700',
  },
  metricValueWarning: {
    ...typography.bodyMedium,
    color: colors.status.warning,
    fontWeight: '700',
  },
  metricValueNeutral: {
    ...typography.bodyMedium,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  metricUnitSmall: {
    ...typography.micro,
    color: colors.text.muted,
    fontWeight: '400',
  },
  progressBarContainer: {
    marginTop: spacing.md,
  },
  progressBarBackground: {
    height: 8,
    backgroundColor: colors.background.subtle,
    borderRadius: radii.full,
    overflow: 'hidden',
  },
  progressBarFillEmerald: {
    height: '100%',
    backgroundColor: colors.primary.base,
    borderRadius: radii.full,
  },
  progressBarFillWarning: {
    height: '100%',
    backgroundColor: colors.status.warning,
    borderRadius: radii.full,
  },
  progressPercentRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: spacing.xs,
  },
  progressPercentText: {
    ...typography.micro,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  progressBurnedText: {
    ...typography.micro,
    color: colors.text.muted,
  },
  macrosContainer: {
    flexDirection: 'row',
    gap: spacing.sm,
    marginTop: spacing.md,
  },
  macroCard: {
    flex: 1,
    backgroundColor: colors.background.subtle,
    borderRadius: radii.md,
    padding: spacing.sm,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  macroHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.xs,
  },
  macroTag: {
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: radii.xs,
  },
  macroTagText: {
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  macroPercentText: {
    ...typography.micro,
    color: colors.text.muted,
    fontWeight: '600',
  },
  macroName: {
    ...typography.micro,
    color: colors.text.secondary,
  },
  macroValuesRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
    marginVertical: 2,
  },
  macroCurrentValue: {
    ...typography.bodyMedium,
    color: colors.text.primary,
    fontWeight: '700',
  },
  macroTargetValue: {
    ...typography.micro,
    color: colors.text.muted,
  },
  macroBarTrack: {
    height: 4,
    backgroundColor: colors.background.border,
    borderRadius: radii.full,
    overflow: 'hidden',
    marginVertical: 4,
  },
  macroBarFill: {
    height: '100%',
    borderRadius: radii.full,
  },
  macroRemainingText: {
    fontSize: 10,
    color: colors.text.muted,
  },
  microContainer: {
    marginTop: spacing.md,
    paddingTop: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.background.border,
  },
  microHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.xs,
  },
  microSectionTitle: {
    ...typography.micro,
    color: colors.text.secondary,
    letterSpacing: 0.5,
  },
  incompleteBadge: {
    backgroundColor: colors.status.warningLight,
    paddingHorizontal: spacing.xs,
    paddingVertical: 1,
    borderRadius: radii.xs,
  },
  incompleteBadgeText: {
    fontSize: 9,
    color: colors.status.warning,
    fontWeight: '700',
  },
  microGrid: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  microCol: {
    flex: 1,
    backgroundColor: colors.background.subtle,
    borderRadius: radii.sm,
    padding: spacing.xs,
    alignItems: 'center',
  },
  microLabel: {
    ...typography.micro,
    color: colors.text.muted,
  },
  microValue: {
    ...typography.caption,
    fontWeight: '700',
    color: colors.text.primary,
    marginTop: 1,
  },
  microStatus: {
    fontSize: 8,
    color: colors.text.muted,
    marginTop: 1,
  },
  microDisclaimer: {
    ...typography.micro,
    color: colors.text.muted,
    marginTop: spacing.xs,
    lineHeight: 14,
  },
});
