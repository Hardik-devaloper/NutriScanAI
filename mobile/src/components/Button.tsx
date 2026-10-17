/**
 * NutriScan AI Design System - Button Component
 *
 * Accessible button with minimum 48dp touch target, high-contrast states,
 * loading indicator, and press feedback.
 */

import React from 'react';
import {
  Pressable,
  Text,
  ActivityIndicator,
  StyleSheet,
  ViewStyle,
  TextStyle,
  StyleProp,
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout } from '../theme/spacing';
import { typography } from '../theme/typography';

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps {
  title: string;
  onPress: () => void;
  variant?: ButtonVariant;
  size?: ButtonSize;
  disabled?: boolean;
  loading?: boolean;
  icon?: React.ReactNode;
  iconPosition?: 'left' | 'right';
  fullWidth?: boolean;
  style?: StyleProp<ViewStyle>;
  textStyle?: StyleProp<TextStyle>;
  accessibilityLabel?: string;
  accessibilityHint?: string;
  testID?: string;
}

export const Button: React.FC<ButtonProps> = ({
  title,
  onPress,
  variant = 'primary',
  size = 'md',
  disabled = false,
  loading = false,
  icon,
  iconPosition = 'left',
  fullWidth = false,
  style,
  textStyle,
  accessibilityLabel,
  accessibilityHint,
  testID,
}) => {
  const isInteractive = !disabled && !loading;

  // Base container styles
  const getContainerStyle = (pressed: boolean): ViewStyle => {
    let bg: string = colors.primary.base;
    let borderColor: string = 'transparent';
    let borderWidth: number = 0;

    switch (variant) {
      case 'primary':
        bg = colors.primary.base;
        break;
      case 'secondary':
        bg = colors.primary.soft;
        break;
      case 'outline':
        bg = colors.background.card;
        borderColor = colors.primary.base;
        borderWidth = 1.5;
        break;
      case 'ghost':
        bg = 'transparent';
        break;
      case 'danger':
        bg = colors.macros.fats.main;
        break;
    }

    if (disabled) {
      bg = colors.interactive.disabled;
      borderColor = 'transparent';
    }

    // Size metrics
    let minHeight: number = layout.minTouchTarget; // default 48dp
    let paddingVertical: number = spacing.sm;
    let paddingHorizontal: number = spacing.lg;

    if (size === 'sm') {
      minHeight = 40;
      paddingVertical = spacing.xs + 2;
      paddingHorizontal = spacing.md;
    } else if (size === 'lg') {
      minHeight = 54;
      paddingVertical = spacing.md;
      paddingHorizontal = spacing.xl;
    }

    return {
      backgroundColor: bg,
      borderColor,
      borderWidth,
      borderRadius: radii.md,
      minHeight,
      paddingVertical,
      paddingHorizontal,
      alignItems: 'center',
      justifyContent: 'center',
      flexDirection: 'row',
      alignSelf: fullWidth ? 'stretch' : 'auto',
      opacity: pressed && isInteractive ? 0.88 : 1,
      transform: pressed && isInteractive ? [{ scale: 0.985 }] : [{ scale: 1 }],
    };
  };

  // Base text styles
  const getTextStyle = (): TextStyle => {
    let textColor: string = colors.text.inverse;

    switch (variant) {
      case 'primary':
        textColor = colors.text.inverse;
        break;
      case 'secondary':
        textColor = colors.primary.dark;
        break;
      case 'outline':
        textColor = colors.primary.base;
        break;
      case 'ghost':
        textColor = colors.primary.base;
        break;
      case 'danger':
        textColor = colors.text.inverse;
        break;
    }

    if (disabled) {
      textColor = colors.interactive.disabledText;
    }

    const baseTypography = size === 'sm' ? typography.callout : typography.bodyMedium;

    return {
      ...baseTypography,
      color: textColor,
      fontWeight: '600',
      textAlign: 'center',
    };
  };

  const spinnerColor = variant === 'primary' || variant === 'danger'
    ? colors.text.inverse
    : colors.primary.base;

  return (
    <Pressable
      onPress={isInteractive ? onPress : undefined}
      disabled={!isInteractive}
      style={({ pressed }) => [getContainerStyle(pressed), style]}
      accessibilityRole="button"
      accessibilityState={{ disabled: !isInteractive, busy: loading }}
      accessibilityLabel={accessibilityLabel || title}
      accessibilityHint={accessibilityHint}
      hitSlop={size === 'sm' ? { top: 6, bottom: 6, left: 6, right: 6 } : undefined}
      testID={testID}
    >
      {loading ? (
        <ActivityIndicator size="small" color={spinnerColor} />
      ) : (
        <>
          {icon && iconPosition === 'left' ? <>{icon}</> : null}
          <Text style={[getTextStyle(), icon && iconPosition === 'left' ? styles.iconLeft : null, icon && iconPosition === 'right' ? styles.iconRight : null, textStyle]}>
            {title}
          </Text>
          {icon && iconPosition === 'right' ? <>{icon}</> : null}
        </>
      )}
    </Pressable>
  );
};

const styles = StyleSheet.create({
  iconLeft: {
    marginLeft: spacing.sm,
  },
  iconRight: {
    marginRight: spacing.sm,
  },
});
