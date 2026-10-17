/**
 * NutriScan AI Design System - Typography
 *
 * Legible, balanced type scale designed for Android and iOS readability.
 * Supports dynamic scaling with sensible line heights.
 */

import { Platform, TextStyle } from 'react-native';

const fontFamily = Platform.select({
  ios: 'System',
  android: 'sans-serif',
  default: 'System',
});

const fontBold = Platform.select({
  ios: 'System',
  android: 'sans-serif-medium',
  default: 'System',
});

export const typography: Record<string, TextStyle> = {
  // Large Hero / Display Headings
  display: {
    fontFamily: fontBold,
    fontSize: 32,
    fontWeight: '700',
    lineHeight: 38,
    letterSpacing: -0.5,
  },

  // Primary Screen Title
  h1: {
    fontFamily: fontBold,
    fontSize: 26,
    fontWeight: '700',
    lineHeight: 32,
    letterSpacing: -0.4,
  },

  // Section Headers
  h2: {
    fontFamily: fontBold,
    fontSize: 20,
    fontWeight: '700',
    lineHeight: 26,
    letterSpacing: -0.2,
  },

  // Card Headers / Sub-headings
  h3: {
    fontFamily: fontBold,
    fontSize: 16,
    fontWeight: '600',
    lineHeight: 22,
  },

  // Standard Body Text
  body: {
    fontFamily,
    fontSize: 15,
    fontWeight: '400',
    lineHeight: 21,
  },

  // Emphasized Body Text
  bodyMedium: {
    fontFamily: fontBold,
    fontSize: 15,
    fontWeight: '500',
    lineHeight: 21,
  },

  // Compact Descriptive Text
  callout: {
    fontFamily,
    fontSize: 13,
    fontWeight: '400',
    lineHeight: 18,
  },

  // Small Captions & Microcopy
  caption: {
    fontFamily,
    fontSize: 12,
    fontWeight: '500',
    lineHeight: 16,
  },

  // Tiny Tags & Badges
  micro: {
    fontFamily: fontBold,
    fontSize: 10,
    fontWeight: '700',
    lineHeight: 14,
    letterSpacing: 0.4,
  },

  // Large Stat / Calorie Numbers
  statHero: {
    fontFamily: fontBold,
    fontSize: 36,
    fontWeight: '800',
    lineHeight: 42,
    letterSpacing: -0.6,
  },

  // Standard Metric Values
  statValue: {
    fontFamily: fontBold,
    fontSize: 20,
    fontWeight: '700',
    lineHeight: 24,
  },

  // Metric Units (e.g. "kcal", "g", "ml")
  statUnit: {
    fontFamily,
    fontSize: 12,
    fontWeight: '500',
    lineHeight: 16,
  },
};

export type Typography = typeof typography;
