/**
 * NutriScan AI Design System - BottomTabBar Component
 *
 * Accessible bottom tab navigation bar featuring:
 * - High-contrast active tab indicators in deep emerald
 * - 4 core destinations: Home, Food Diary, Workouts, Profile
 * - Minimum 48dp touchable targets
 * - Smooth visual feedback on tap.
 */

import React from 'react';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';
import { NavigationTab } from '../types/nutrition';

export interface BottomTabBarProps {
  activeTab: NavigationTab;
  onTabSelect: (tab: NavigationTab) => void;
}

interface TabItem {
  key: NavigationTab;
  label: string;
  icon: string;
}

const TABS: TabItem[] = [
  { key: 'home', label: 'Home', icon: '🏠' },
  { key: 'food', label: 'Food Diary', icon: '🥗' },
  { key: 'workouts', label: 'Workouts', icon: '⚡' },
  { key: 'profile', label: 'Profile', icon: '👤' },
];

export const BottomTabBar: React.FC<BottomTabBarProps> = ({
  activeTab,
  onTabSelect,
}) => {
  return (
    <View style={styles.container} accessibilityRole="tablist">
      {TABS.map((tab) => {
        const isActive = activeTab === tab.key;

        return (
          <Pressable
            key={tab.key}
            onPress={() => onTabSelect(tab.key)}
            style={({ pressed }) => [
              styles.tabItem,
              pressed && styles.tabItemPressed,
            ]}
            accessibilityRole="tab"
            accessibilityState={{ selected: isActive }}
            accessibilityLabel={`${tab.label} tab`}
          >
            <View
              style={[
                styles.iconBubble,
                isActive && styles.iconBubbleActive,
              ]}
            >
              <Text style={styles.tabIcon}>{tab.icon}</Text>
            </View>
            <Text
              style={[
                styles.tabLabel,
                isActive ? styles.tabLabelActive : styles.tabLabelInactive,
              ]}
            >
              {tab.label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    backgroundColor: colors.background.card,
    borderTopWidth: 1,
    borderTopColor: colors.background.border,
    paddingTop: spacing.xs + 2,
    paddingBottom: spacing.sm,
    paddingHorizontal: spacing.sm,
    ...shadows.subtle,
  },
  tabItem: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: layout.minTouchTarget, // 48dp minimum touch target
    paddingVertical: 2,
  },
  tabItemPressed: {
    opacity: 0.75,
  },
  iconBubble: {
    width: 38,
    height: 28,
    borderRadius: radii.full,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 2,
  },
  iconBubbleActive: {
    backgroundColor: colors.primary.soft,
  },
  tabIcon: {
    fontSize: 18,
  },
  tabLabel: {
    ...typography.caption,
    fontSize: 11,
    fontWeight: '500',
  },
  tabLabelActive: {
    color: colors.primary.base,
    fontWeight: '700',
  },
  tabLabelInactive: {
    color: colors.text.muted,
  },
});
