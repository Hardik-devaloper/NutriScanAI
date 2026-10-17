/**
 * NutriScan AI Design System - WaterTracker Component
 *
 * Interactive hydration tracking card with immediate visual updates:
 * - Current vs target volume in milliliters (ml)
 * - Fluid progress bar in accessible ocean blue
 * - Quick-log actions (+250ml, +500ml, -250ml, Reset)
 * - Minimum 48dp touch targets on all interactive buttons.
 */

import React from 'react';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { Card } from './Card';
import { colors } from '../theme/colors';
import { radii, spacing, layout } from '../theme/spacing';
import { typography } from '../theme/typography';
import { WaterSummary } from '../types/nutrition';

export interface WaterTrackerProps {
  water: WaterSummary;
  onAddWater: (amountMl: number) => void;
  onResetWater?: () => void;
}

export const WaterTracker: React.FC<WaterTrackerProps> = ({
  water,
  onAddWater,
  onResetWater,
}) => {
  const percent = Math.min(100, Math.round((water.consumedMl / (water.targetMl || 1)) * 100));
  const isGoalReached = water.consumedMl >= water.targetMl;

  return (
    <Card elevation="subtle" bordered padding="lg" style={styles.cardContainer}>
      {/* Header */}
      <View style={styles.headerRow}>
        <View style={styles.titleArea}>
          <Text style={styles.icon}>💧</Text>
          <View>
            <Text style={styles.title}>Hydration Tracker</Text>
            <Text style={styles.subtitle}>Daily water intake</Text>
          </View>
        </View>

        <View style={styles.volumeBadge}>
          <Text style={styles.volumeText}>
            {water.consumedMl}
            <Text style={styles.volumeTargetText}>/{water.targetMl} ml</Text>
          </Text>
        </View>
      </View>

      {/* Progress Bar */}
      <View style={styles.progressContainer}>
        <View
          style={styles.progressBarBackground}
          accessible={true}
          accessibilityRole="progressbar"
          accessibilityValue={{ min: 0, max: 100, now: percent }}
          accessibilityLabel={`Water intake: ${water.consumedMl} of ${water.targetMl} ml, ${percent}% logged`}
        >
          <View style={[styles.progressBarFill, { width: `${percent}%` }]} />
        </View>
        <View style={styles.progressLabelRow}>
          <Text style={styles.progressPercent}>{percent}% completed</Text>
          {isGoalReached ? (
            <Text style={styles.goalBadge}>🎉 Goal reached!</Text>
          ) : (
            <Text style={styles.remainingText}>
              {Math.max(0, water.targetMl - water.consumedMl)} ml remaining
            </Text>
          )}
        </View>
      </View>

      {/* Quick Logging Buttons (Min 48dp touchable) */}
      <View style={styles.actionsRow}>
        <Pressable
          onPress={() => onAddWater(250)}
          style={({ pressed }) => [
            styles.actionButton,
            styles.actionButtonPrimary,
            pressed && styles.actionButtonPressed,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Add 250 milliliters of water"
          accessibilityHint="Logs one glass of water"
        >
          <Text style={styles.actionButtonIcon}>🥛</Text>
          <Text style={styles.actionButtonTextPrimary}>+250 ml</Text>
        </Pressable>

        <Pressable
          onPress={() => onAddWater(500)}
          style={({ pressed }) => [
            styles.actionButton,
            styles.actionButtonPrimary,
            pressed && styles.actionButtonPressed,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Add 500 milliliters of water"
          accessibilityHint="Logs one standard bottle of water"
        >
          <Text style={styles.actionButtonIcon}>🍶</Text>
          <Text style={styles.actionButtonTextPrimary}>+500 ml</Text>
        </Pressable>

        <Pressable
          onPress={() => onAddWater(-250)}
          disabled={water.consumedMl <= 0}
          style={({ pressed }) => [
            styles.actionButton,
            styles.actionButtonSecondary,
            water.consumedMl <= 0 && styles.actionButtonDisabled,
            pressed && styles.actionButtonPressed,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Subtract 250 milliliters of water"
        >
          <Text style={styles.actionButtonTextSecondary}>-250 ml</Text>
        </Pressable>

        {onResetWater && (
          <Pressable
            onPress={onResetWater}
            style={({ pressed }) => [
              styles.actionButtonSmall,
              pressed && styles.actionButtonPressed,
            ]}
            accessibilityRole="button"
            accessibilityLabel="Reset water intake to 0"
          >
            <Text style={styles.resetButtonText}>Reset</Text>
          </Pressable>
        )}
      </View>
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
  icon: {
    fontSize: 24,
    marginRight: spacing.sm,
  },
  title: {
    ...typography.h3,
    color: colors.text.primary,
  },
  subtitle: {
    ...typography.caption,
    color: colors.text.muted,
  },
  volumeBadge: {
    alignItems: 'flex-end',
  },
  volumeText: {
    ...typography.bodyMedium,
    color: colors.macros.water.main,
    fontWeight: '700',
  },
  volumeTargetText: {
    ...typography.caption,
    color: colors.text.muted,
    fontWeight: '400',
  },
  progressContainer: {
    marginBottom: spacing.md,
  },
  progressBarBackground: {
    height: 10,
    backgroundColor: colors.macros.water.light,
    borderRadius: radii.full,
    overflow: 'hidden',
  },
  progressBarFill: {
    height: '100%',
    backgroundColor: colors.macros.water.main,
    borderRadius: radii.full,
  },
  progressLabelRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: spacing.xs + 2,
  },
  progressPercent: {
    ...typography.caption,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  remainingText: {
    ...typography.caption,
    color: colors.text.muted,
  },
  goalBadge: {
    ...typography.caption,
    color: colors.status.success,
    fontWeight: '700',
  },
  actionsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  actionButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: layout.minTouchTarget, // 48dp minimum touch target
    borderRadius: radii.md,
    paddingHorizontal: spacing.sm,
  },
  actionButtonPrimary: {
    backgroundColor: colors.macros.water.light,
    borderWidth: 1,
    borderColor: '#BAE6FD',
  },
  actionButtonSecondary: {
    backgroundColor: colors.background.subtle,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  actionButtonSmall: {
    minHeight: layout.minTouchTarget,
    paddingHorizontal: spacing.md,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.background.subtle,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  actionButtonDisabled: {
    opacity: 0.4,
  },
  actionButtonPressed: {
    opacity: 0.8,
  },
  actionButtonIcon: {
    fontSize: 14,
    marginRight: 4,
  },
  actionButtonTextPrimary: {
    ...typography.callout,
    color: colors.macros.water.main,
    fontWeight: '700',
  },
  actionButtonTextSecondary: {
    ...typography.callout,
    color: colors.text.secondary,
    fontWeight: '600',
  },
  resetButtonText: {
    ...typography.caption,
    color: colors.text.muted,
    fontWeight: '600',
  },
});
