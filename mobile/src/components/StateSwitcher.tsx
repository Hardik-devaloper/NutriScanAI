/**
 * NutriScan AI Design System - StateSwitcher Component
 *
 * Interactive preview control allowing reviewers and testers to easily
 * toggle between normal populated state, empty day state, and loading state.
 */

import React from 'react';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout } from '../theme/spacing';
import { typography } from '../theme/typography';
import { DashboardMode } from '../types/nutrition';

export interface StateSwitcherProps {
  currentMode: DashboardMode;
  onSelectMode: (mode: DashboardMode) => void;
  onResetData: () => void;
}

export const StateSwitcher: React.FC<StateSwitcherProps> = ({
  currentMode,
  onSelectMode,
  onResetData,
}) => {
  return (
    <View style={styles.container}>
      <View style={styles.noticeRow}>
        <View style={styles.indicatorDot} />
        <Text style={styles.noticeText}>PREVIEW MODE • SAMPLE DATA</Text>
      </View>

      <View style={styles.pillsRow}>
        <Pressable
          onPress={() => onSelectMode('normal')}
          style={[
            styles.pill,
            currentMode === 'normal' && styles.pillActive,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Switch to Normal Day populated view"
        >
          <Text
            style={[
              styles.pillText,
              currentMode === 'normal' && styles.pillTextActive,
            ]}
          >
            Normal Day
          </Text>
        </Pressable>

        <Pressable
          onPress={() => onSelectMode('empty')}
          style={[
            styles.pill,
            currentMode === 'empty' && styles.pillActive,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Switch to Empty Day view"
        >
          <Text
            style={[
              styles.pillText,
              currentMode === 'empty' && styles.pillTextActive,
            ]}
          >
            Empty Day
          </Text>
        </Pressable>

        <Pressable
          onPress={() => onSelectMode('loading')}
          style={[
            styles.pill,
            currentMode === 'loading' && styles.pillActive,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Switch to Loading simulation"
        >
          <Text
            style={[
              styles.pillText,
              currentMode === 'loading' && styles.pillTextActive,
            ]}
          >
            Loading State
          </Text>
        </Pressable>

        <Pressable
          onPress={onResetData}
          style={styles.pillReset}
          accessibilityRole="button"
          accessibilityLabel="Reset sample state to original defaults"
        >
          <Text style={styles.pillResetText}>↺ Reset</Text>
        </Pressable>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    backgroundColor: '#FEF3C7',
    borderWidth: 1,
    borderColor: '#FDE68A',
    borderRadius: radii.md,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    marginBottom: spacing.md,
  },
  noticeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: spacing.xs,
  },
  indicatorDot: {
    width: 8,
    height: 8,
    borderRadius: radii.full,
    backgroundColor: '#D97706',
    marginRight: 6,
  },
  noticeText: {
    ...typography.micro,
    color: '#92400E',
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  pillsRow: {
    flexDirection: 'row',
    gap: spacing.xs,
    flexWrap: 'wrap',
  },
  pill: {
    minHeight: 34,
    paddingHorizontal: spacing.sm + 2,
    paddingVertical: 6,
    borderRadius: radii.full,
    backgroundColor: 'rgba(255, 255, 255, 0.7)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  pillActive: {
    backgroundColor: colors.primary.base,
  },
  pillText: {
    ...typography.caption,
    color: '#78350F',
    fontWeight: '600',
  },
  pillTextActive: {
    color: colors.text.inverse,
    fontWeight: '700',
  },
  pillReset: {
    minHeight: 34,
    paddingHorizontal: spacing.sm,
    paddingVertical: 6,
    borderRadius: radii.full,
    backgroundColor: 'transparent',
    alignItems: 'center',
    justifyContent: 'center',
  },
  pillResetText: {
    ...typography.caption,
    color: '#92400E',
    fontWeight: '600',
  },
});
