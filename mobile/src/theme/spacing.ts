/**
 * NutriScan AI Design System - Spacing, Radii & Elevation
 *
 * Consistent 4pt/8pt grid layout, rounded card geometry,
 * cross-platform shadows, and accessible minimum touch targets.
 */

import { Platform, ViewStyle } from 'react-native';

export const spacing = {
  xxs: 2,
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
  huge: 40,
  massive: 48,
} as const;

export const radii = {
  xs: 6,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 28,
  full: 9999,
} as const;

export const shadows: Record<string, ViewStyle> = {
  none: {
    ...Platform.select({
      ios: {
        shadowColor: 'transparent',
        shadowOffset: { width: 0, height: 0 },
        shadowOpacity: 0,
        shadowRadius: 0,
      },
      android: {
        elevation: 0,
      },
    }),
  },

  // Subtle card elevation for crisp white cards on warm background
  subtle: {
    ...Platform.select({
      ios: {
        shadowColor: '#1A2E26',
        shadowOffset: { width: 0, height: 2 },
        shadowOpacity: 0.05,
        shadowRadius: 6,
      },
      android: {
        elevation: 2,
      },
    }),
  },

  // Medium elevation for interactive buttons & active cards
  medium: {
    ...Platform.select({
      ios: {
        shadowColor: '#1A2E26',
        shadowOffset: { width: 0, height: 4 },
        shadowOpacity: 0.08,
        shadowRadius: 10,
      },
      android: {
        elevation: 4,
      },
    }),
  },

  // High elevation for modals, bottom sheets, and floating action buttons
  elevated: {
    ...Platform.select({
      ios: {
        shadowColor: '#093226',
        shadowOffset: { width: 0, height: 8 },
        shadowOpacity: 0.14,
        shadowRadius: 16,
      },
      android: {
        elevation: 8,
      },
    }),
  },
};

export const layout = {
  minTouchTarget: 48, // Accessibility: minimum 48x48dp target on Android/iOS
  screenPadding: spacing.lg,
  cardPadding: spacing.lg,
  maxContentWidth: 640, // Keeps layout centered & tidy on large screens/tablets
} as const;
