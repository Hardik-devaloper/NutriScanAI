/**
 * NutriScan AI Design System - Central Theme Export
 */

export * from './colors';
export * from './typography';
export * from './spacing';

import { colors } from './colors';
import { typography } from './typography';
import { spacing, radii, shadows, layout } from './spacing';

export const theme = {
  colors,
  typography,
  spacing,
  radii,
  shadows,
  layout,
} as const;

export type Theme = typeof theme;
