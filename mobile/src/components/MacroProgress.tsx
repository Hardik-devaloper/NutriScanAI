/**
 * NutriScan AI Design System - MacroProgress Component
 *
 * High-clarity nutrition summary featuring:
 * - Calorie budget overview (consumed, remaining, target, burned)
 * - Individual macronutrient progress bars (Protein, Carbs, Fats)
 * - Accessible progress indicators with WCAG AA compliant colors.
 */

import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { Card } from './Card';
import { colors } from '../theme/colors';
import { radii, spacing } from '../theme/spacing';
import { typography } from '../theme/typography';
import { CalorieSummary, MacroTarget } from '../types/nutrition';

export interface MacroProgressProps {
  calories: CalorieSummary;
  protein: MacroTarget;
  carbs: MacroTarget;
  fat: MacroTarget;
  streakDays?: number;
  onPressCalories?: () => void;
}

export const MacroProgress: React.FC<MacroProgressProps> = ({
  calories,
  protein,
  carbs,
  fat,
  streakDays = 5,
  onPressCalories,
}) => {
  const remainingCalories = Math.max(0, calories.target - calories.consumed);
  const caloriePercent = Math.min(100, Math.round((calories.consumed / (calories.target || 1)) * 100));

  return (
    <Card elevation="subtle" bordered padding="lg" style={styles.container}>
      {/* Header with Title and Streak */}
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.sectionOverline}>TODAY'S NUTRITION</Text>
          <Text style={styles.sectionTitle}>Daily Fuel Target</Text>
        </View>
        <View style={styles.streakBadge}>
          <Text style={styles.streakEmoji}>🔥</Text>
          <Text style={styles.streakText}>{streakDays}d streak</Text>
        </View>
      </View>

      {/* Hero Calorie Callout */}
      <View style={styles.heroRow}>
        <View style={styles.heroLeft}>
          <Text style={styles.calorieNumber}>{calories.consumed.toLocaleString()}</Text>
          <Text style={styles.calorieUnit}>kcal consumed</Text>
        </View>

        <View style={styles.heroDivider} />

        <View style={styles.heroRight}>
          <View style={styles.metricItem}>
            <Text style={styles.metricLabel}>Remaining</Text>
            <Text style={styles.metricValueEmerald}>{remainingCalories.toLocaleString()} <Text style={styles.metricUnitSmall}>kcal</Text></Text>
          </View>
          <View style={[styles.metricItem, { marginTop: spacing.xs }]}>
            <Text style={styles.metricLabel}>Target</Text>
            <Text style={styles.metricValueNeutral}>{calories.target.toLocaleString()} <Text style={styles.metricUnitSmall}>kcal</Text></Text>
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
          accessibilityLabel={`Calories: ${calories.consumed} of ${calories.target} kcal, ${caloriePercent}% consumed`}
        >
          <View style={[styles.progressBarFillEmerald, { width: `${caloriePercent}%` }]} />
        </View>
        <View style={styles.progressPercentRow}>
          <Text style={styles.progressPercentText}>{caloriePercent}% of daily budget</Text>
          <Text style={styles.progressBurnedText}>🔥 {calories.burned} kcal burned</Text>
        </View>
      </View>

      {/* Macronutrient Cards (Protein, Carbs, Fats) */}
      <View style={styles.macrosContainer}>
        {/* Protein */}
        <MacroColumn
          name="Protein"
          current={protein.current}
          target={protein.target}
          unit={protein.unit}
          barColor={colors.macros.protein.main}
          bgColor={colors.macros.protein.light}
          tagText="PRO"
        />

        {/* Carbs */}
        <MacroColumn
          name="Carbs"
          current={carbs.current}
          target={carbs.target}
          unit={carbs.unit}
          barColor={colors.macros.carbs.main}
          bgColor={colors.macros.carbs.light}
          tagText="CARB"
        />

        {/* Fats */}
        <MacroColumn
          name="Fats"
          current={fat.current}
          target={fat.target}
          unit={fat.unit}
          barColor={colors.macros.fats.main}
          bgColor={colors.macros.fats.light}
          tagText="FAT"
        />
      </View>
    </Card>
  );
};

interface MacroColumnProps {
  name: string;
  current: number;
  target: number;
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
  const percent = Math.min(100, Math.round((current / (target || 1)) * 100));
  const remaining = Math.max(0, target - current);

  return (
    <View
      style={styles.macroCard}
      accessible={true}
      accessibilityRole="summary"
      accessibilityLabel={`${name}: ${current}${unit} of ${target}${unit}, ${percent}% logged`}
    >
      <View style={styles.macroHeader}>
        <View style={[styles.macroTag, { backgroundColor: bgColor }]}>
          <Text style={[styles.macroTagText, { color: barColor }]}>{tagText}</Text>
        </View>
        <Text style={styles.macroPercentText}>{percent}%</Text>
      </View>

      <Text style={styles.macroName}>{name}</Text>

      <View style={styles.macroValuesRow}>
        <Text style={styles.macroCurrentValue}>{current}</Text>
        <Text style={styles.macroTargetValue}>/{target}{unit}</Text>
      </View>

      {/* Progress Bar */}
      <View style={styles.macroBarTrack}>
        <View
          style={[
            styles.macroBarFill,
            { width: `${percent}%`, backgroundColor: barColor },
          ]}
        />
      </View>

      <Text style={styles.macroRemainingText}>
        {remaining === 0 ? 'Goal reached' : `${remaining}${unit} left`}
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
    color: colors.primary.base,
    marginBottom: 2,
  },
  sectionTitle: {
    ...typography.h3,
    color: colors.text.primary,
  },
  streakBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FEF3C7',
    paddingVertical: 4,
    paddingHorizontal: spacing.sm,
    borderRadius: radii.full,
    borderWidth: 1,
    borderColor: '#FDE68A',
  },
  streakEmoji: {
    fontSize: 12,
    marginRight: 4,
  },
  streakText: {
    ...typography.caption,
    color: '#92400E',
    fontWeight: '700',
  },
  heroRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: spacing.sm,
  },
  heroLeft: {
    flex: 1.2,
  },
  calorieNumber: {
    ...typography.statHero,
    color: colors.primary.base,
  },
  calorieUnit: {
    ...typography.callout,
    color: colors.text.secondary,
    fontWeight: '500',
  },
  heroDivider: {
    width: 1,
    height: 48,
    backgroundColor: colors.background.border,
    marginHorizontal: spacing.md,
  },
  heroRight: {
    flex: 1,
    justifyContent: 'center',
  },
  metricItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  metricLabel: {
    ...typography.callout,
    color: colors.text.muted,
  },
  metricValueEmerald: {
    ...typography.bodyMedium,
    color: colors.primary.base,
    fontWeight: '700',
  },
  metricValueNeutral: {
    ...typography.bodyMedium,
    color: colors.text.primary,
    fontWeight: '600',
  },
  metricUnitSmall: {
    ...typography.caption,
    fontWeight: '400',
    color: colors.text.muted,
  },
  progressBarContainer: {
    marginTop: spacing.md,
    marginBottom: spacing.lg,
  },
  progressBarBackground: {
    height: 10,
    backgroundColor: colors.background.subtle,
    borderRadius: radii.full,
    overflow: 'hidden',
  },
  progressBarFillEmerald: {
    height: '100%',
    backgroundColor: colors.primary.base,
    borderRadius: radii.full,
  },
  progressPercentRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: spacing.xs + 2,
  },
  progressPercentText: {
    ...typography.caption,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  progressBurnedText: {
    ...typography.caption,
    color: colors.macros.carbs.main,
    fontWeight: '600',
  },
  macrosContainer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: spacing.sm,
  },
  macroCard: {
    flex: 1,
    backgroundColor: colors.background.subtle,
    borderRadius: radii.md,
    padding: spacing.md,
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
    ...typography.micro,
  },
  macroPercentText: {
    ...typography.caption,
    color: colors.text.muted,
    fontWeight: '600',
  },
  macroName: {
    ...typography.callout,
    color: colors.text.primary,
    fontWeight: '600',
    marginTop: 2,
  },
  macroValuesRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
    marginVertical: 4,
  },
  macroCurrentValue: {
    ...typography.h3,
    color: colors.text.primary,
    fontWeight: '700',
  },
  macroTargetValue: {
    ...typography.caption,
    color: colors.text.muted,
  },
  macroBarTrack: {
    height: 5,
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
    ...typography.micro,
    color: colors.text.muted,
    marginTop: 2,
  },
});
