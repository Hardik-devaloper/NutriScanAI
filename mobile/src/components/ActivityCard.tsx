/**
 * NutriScan AI Design System - ActivityCard Component
 *
 * Daily movement and calorie burn summary:
 * - Step count progress against 10,000 daily goal
 * - Active workout minutes
 * - Active calories burned
 * - Interactive step quick-add for testing/simulation.
 */

import React from 'react';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { Card } from './Card';
import { colors } from '../theme/colors';
import { radii, spacing, layout } from '../theme/spacing';
import { typography } from '../theme/typography';
import { ActivitySummary } from '../types/nutrition';

export interface ActivityCardProps {
  activity: ActivitySummary;
  onAddSteps?: (steps: number) => void;
}

export const ActivityCard: React.FC<ActivityCardProps> = ({
  activity,
  onAddSteps,
}) => {
  const stepsPercent = Math.min(100, Math.round((activity.steps / (activity.stepsGoal || 1)) * 100));
  const minutesPercent = Math.min(100, Math.round((activity.activeMinutes / (activity.activeMinutesGoal || 1)) * 100));

  return (
    <Card elevation="subtle" bordered padding="lg" style={styles.cardContainer}>
      {/* Header */}
      <View style={styles.headerRow}>
        <View style={styles.titleArea}>
          <Text style={styles.icon}>⚡</Text>
          <View>
            <Text style={styles.title}>Daily Activity</Text>
            <Text style={styles.subtitle}>Movement & active energy</Text>
          </View>
        </View>

        <View style={styles.burnedBadge}>
          <Text style={styles.burnedText}>
            🔥 {activity.burnedCalories} <Text style={styles.burnedUnit}>kcal burned</Text>
          </Text>
        </View>
      </View>

      {/* Metrics Row */}
      <View style={styles.metricsGrid}>
        {/* Steps Column */}
        <View style={styles.metricColumn}>
          <View style={styles.metricHeader}>
            <Text style={styles.metricLabel}>Steps</Text>
            <Text style={styles.metricValue}>
              {activity.steps.toLocaleString()}
              <Text style={styles.metricTarget}>/{activity.stepsGoal.toLocaleString()}</Text>
            </Text>
          </View>
          <View style={styles.progressBarBackground}>
            <View style={[styles.progressBarFillEmerald, { width: `${stepsPercent}%` }]} />
          </View>
          <Text style={styles.metricFooter}>{stepsPercent}% of goal</Text>
        </View>

        {/* Active Minutes Column */}
        <View style={styles.metricColumn}>
          <View style={styles.metricHeader}>
            <Text style={styles.metricLabel}>Active Time</Text>
            <Text style={styles.metricValue}>
              {activity.activeMinutes}
              <Text style={styles.metricTarget}>/{activity.activeMinutesGoal} min</Text>
            </Text>
          </View>
          <View style={styles.progressBarBackground}>
            <View style={[styles.progressBarFillAmber, { width: `${minutesPercent}%` }]} />
          </View>
          <Text style={styles.metricFooter}>{minutesPercent}% of goal</Text>
        </View>
      </View>

      {/* Interactive Quick Step Log Button */}
      {onAddSteps && (
        <View style={styles.actionRow}>
          <Pressable
            onPress={() => onAddSteps(1000)}
            style={({ pressed }) => [
              styles.quickStepButton,
              pressed && styles.quickStepButtonPressed,
            ]}
            accessibilityRole="button"
            accessibilityLabel="Add 1,000 steps"
            accessibilityHint="Simulates logging a walking session"
          >
            <Text style={styles.quickStepText}>👟 +1,000 Steps</Text>
          </Pressable>
        </View>
      )}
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
    fontSize: 22,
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
  burnedBadge: {
    backgroundColor: '#FEF3C7',
    paddingVertical: 4,
    paddingHorizontal: spacing.sm,
    borderRadius: radii.full,
    borderWidth: 1,
    borderColor: '#FDE68A',
  },
  burnedText: {
    ...typography.caption,
    color: '#92400E',
    fontWeight: '700',
  },
  burnedUnit: {
    fontWeight: '400',
  },
  metricsGrid: {
    flexDirection: 'row',
    gap: spacing.md,
  },
  metricColumn: {
    flex: 1,
    backgroundColor: colors.background.subtle,
    padding: spacing.md,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  metricHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'baseline',
    marginBottom: spacing.xs,
  },
  metricLabel: {
    ...typography.caption,
    color: colors.text.muted,
    fontWeight: '600',
  },
  metricValue: {
    ...typography.bodyMedium,
    color: colors.text.primary,
    fontWeight: '700',
  },
  metricTarget: {
    ...typography.micro,
    color: colors.text.muted,
    fontWeight: '400',
  },
  progressBarBackground: {
    height: 6,
    backgroundColor: colors.background.border,
    borderRadius: radii.full,
    overflow: 'hidden',
    marginVertical: 4,
  },
  progressBarFillEmerald: {
    height: '100%',
    backgroundColor: colors.primary.base,
    borderRadius: radii.full,
  },
  progressBarFillAmber: {
    height: '100%',
    backgroundColor: colors.macros.carbs.main,
    borderRadius: radii.full,
  },
  metricFooter: {
    ...typography.micro,
    color: colors.text.muted,
    marginTop: 2,
  },
  actionRow: {
    marginTop: spacing.md,
  },
  quickStepButton: {
    minHeight: layout.minTouchTarget, // 48dp minimum touch target
    backgroundColor: colors.background.subtle,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  quickStepButtonPressed: {
    backgroundColor: '#E8E5DD',
  },
  quickStepText: {
    ...typography.callout,
    color: colors.text.primary,
    fontWeight: '600',
  },
});
