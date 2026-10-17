/**
 * NutriScan AI Design System - QuickActions Component
 *
 * Prominent 4-action grid for fast logging and AI features:
 * 1. AI Food Scan (Camera recognition workflow)
 * 2. Add Food (Direct manual & preset logging)
 * 3. Barcode Scanner (UPC database lookup)
 * 4. AI Coach / Assistant (Personalized nutrition advice)
 *
 * Every action is fully interactive with immediate modal or alert feedback.
 */

import React from 'react';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';

export interface QuickActionsProps {
  onScanFood: () => void;
  onAddFood: () => void;
  onBarcodeScan: () => void;
  onOpenAssistant: () => void;
}

export const QuickActions: React.FC<QuickActionsProps> = ({
  onScanFood,
  onAddFood,
  onBarcodeScan,
  onOpenAssistant,
}) => {
  return (
    <View style={styles.container}>
      <Text style={styles.sectionHeader}>QUICK LOGGING & AI TOOLS</Text>
      <View style={styles.grid}>
        {/* Scan Food (Primary Hero Action) */}
        <Pressable
          onPress={onScanFood}
          style={({ pressed }) => [
            styles.actionCard,
            styles.actionCardPrimary,
            pressed && styles.actionCardPressed,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Scan Food with AI Camera"
          accessibilityHint="Opens the AI food recognition scanner"
        >
          <View style={styles.primaryIconContainer}>
            <Text style={styles.actionIconPrimary}>📷</Text>
          </View>
          <Text style={styles.actionTitlePrimary}>Scan Food</Text>
          <Text style={styles.actionSubtitlePrimary}>AI recognition</Text>
        </Pressable>

        {/* Add Food */}
        <Pressable
          onPress={onAddFood}
          style={({ pressed }) => [
            styles.actionCard,
            styles.actionCardSecondary,
            pressed && styles.actionCardPressed,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Add Food manually"
          accessibilityHint="Opens the food logging form"
        >
          <View style={styles.iconContainer}>
            <Text style={styles.actionIcon}>＋</Text>
          </View>
          <Text style={styles.actionTitle}>Add Food</Text>
          <Text style={styles.actionSubtitle}>Manual entry</Text>
        </Pressable>

        {/* Barcode Scan */}
        <Pressable
          onPress={onBarcodeScan}
          style={({ pressed }) => [
            styles.actionCard,
            styles.actionCardSecondary,
            pressed && styles.actionCardPressed,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Scan Barcode"
          accessibilityHint="Scans a packaged food barcode"
        >
          <View style={styles.iconContainer}>
            <Text style={styles.actionIcon}>🏷️</Text>
          </View>
          <Text style={styles.actionTitle}>Barcode</Text>
          <Text style={styles.actionSubtitle}>Package scan</Text>
        </Pressable>

        {/* AI Assistant */}
        <Pressable
          onPress={onOpenAssistant}
          style={({ pressed }) => [
            styles.actionCard,
            styles.actionCardSecondary,
            pressed && styles.actionCardPressed,
          ]}
          accessibilityRole="button"
          accessibilityLabel="NutriScan AI Assistant"
          accessibilityHint="Asks personalized nutrition recommendations"
        >
          <View style={styles.iconContainer}>
            <Text style={styles.actionIcon}>✨</Text>
          </View>
          <Text style={styles.actionTitle}>AI Coach</Text>
          <Text style={styles.actionSubtitle}>Smart advice</Text>
        </Pressable>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    marginBottom: spacing.md,
  },
  sectionHeader: {
    ...typography.micro,
    color: colors.primary.base,
    marginBottom: spacing.sm,
    letterSpacing: 0.5,
  },
  grid: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  actionCard: {
    flex: 1,
    minHeight: 88,
    borderRadius: radii.md,
    padding: spacing.sm + 2,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadows.subtle,
  },
  actionCardPrimary: {
    backgroundColor: colors.primary.base,
    borderWidth: 1,
    borderColor: colors.primary.dark,
  },
  actionCardSecondary: {
    backgroundColor: colors.background.card,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  actionCardPressed: {
    transform: [{ scale: 0.96 }],
    opacity: 0.9,
  },
  primaryIconContainer: {
    width: 36,
    height: 36,
    borderRadius: radii.full,
    backgroundColor: 'rgba(255, 255, 255, 0.18)',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 4,
  },
  iconContainer: {
    width: 36,
    height: 36,
    borderRadius: radii.full,
    backgroundColor: colors.primary.soft,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 4,
  },
  actionIconPrimary: {
    fontSize: 16,
  },
  actionIcon: {
    fontSize: 16,
    color: colors.primary.base,
    fontWeight: '700',
  },
  actionTitlePrimary: {
    ...typography.caption,
    color: colors.text.inverse,
    fontWeight: '700',
    textAlign: 'center',
  },
  actionSubtitlePrimary: {
    ...typography.micro,
    color: 'rgba(255, 255, 255, 0.8)',
    textAlign: 'center',
    marginTop: 1,
  },
  actionTitle: {
    ...typography.caption,
    color: colors.text.primary,
    fontWeight: '700',
    textAlign: 'center',
  },
  actionSubtitle: {
    ...typography.micro,
    color: colors.text.muted,
    textAlign: 'center',
    marginTop: 1,
  },
});
