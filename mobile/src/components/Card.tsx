/**
 * NutriScan AI Design System - Card Component
 *
 * Accessible, rounded surface container with consistent padding,
 * subtle elevation, and optional interactive press states.
 */

import React from 'react';
import {
  View,
  Pressable,
  StyleSheet,
  ViewStyle,
  StyleProp,
  AccessibilityRole,
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, shadows, spacing } from '../theme/spacing';

export interface CardProps {
  children: React.ReactNode;
  style?: StyleProp<ViewStyle>;
  elevation?: 'none' | 'subtle' | 'medium' | 'elevated';
  bordered?: boolean;
  padding?: keyof typeof spacing;
  onPress?: () => void;
  accessibilityRole?: AccessibilityRole;
  accessibilityLabel?: string;
  accessibilityHint?: string;
  testID?: string;
}

export const Card: React.FC<CardProps> = ({
  children,
  style,
  elevation = 'subtle',
  bordered = true,
  padding = 'lg',
  onPress,
  accessibilityRole = onPress ? 'button' : undefined,
  accessibilityLabel,
  accessibilityHint,
  testID,
}) => {
  const cardStyle: ViewStyle = {
    backgroundColor: colors.background.card,
    borderRadius: radii.lg,
    padding: spacing[padding],
    ...(bordered ? { borderWidth: 1, borderColor: colors.background.border } : {}),
    ...shadows[elevation],
  };

  if (onPress) {
    return (
      <Pressable
        onPress={onPress}
        style={({ pressed }) => [
          cardStyle,
          pressed && styles.pressed,
          style,
        ]}
        accessibilityRole={accessibilityRole}
        accessibilityLabel={accessibilityLabel}
        accessibilityHint={accessibilityHint}
        testID={testID}
      >
        {children}
      </Pressable>
    );
  }

  return (
    <View
      style={[cardStyle, style]}
      accessibilityRole={accessibilityRole}
      accessibilityLabel={accessibilityLabel}
      testID={testID}
    >
      {children}
    </View>
  );
};

const styles = StyleSheet.create({
  pressed: {
    opacity: 0.94,
    transform: [{ scale: 0.995 }],
  },
});
