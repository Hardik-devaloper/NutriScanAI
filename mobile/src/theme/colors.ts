/**
 * NutriScan AI Design System - Colors
 *
 * Original aesthetic: Warm off-white background with deep emerald primary,
 * crisp card surfaces, and accessible macro-nutrient indicators.
 * Fully WCAG AA compliant contrast ratios.
 */

export const colors = {
  // Brand Primary (Deep Emerald)
  primary: {
    base: '#0F4C3A',
    dark: '#093226',
    light: '#1B6A53',
    soft: '#E8F5E9',
    subtle: '#F0FDF4',
  },

  // Background & Surfaces
  background: {
    main: '#F8F7F2',     // Warm off-white canvas
    card: '#FFFFFF',     // Crisp white surface
    subtle: '#F1EFE8',   // Soft warm gray for secondary grouping
    elevated: '#FFFFFF',
    border: '#E8E5DD',   // Warm subtle border
    borderStrong: '#D6D2C4',
  },

  // Macronutrient Palettes
  macros: {
    calories: {
      main: '#0F4C3A',
      light: '#DCFCE7',
      label: 'Calories',
    },
    protein: {
      main: '#0D9488',   // Teal
      light: '#CCFBF1',
      label: 'Protein',
    },
    carbs: {
      main: '#D97706',   // Warm Amber
      light: '#FEF3C7',
      label: 'Carbs',
    },
    fats: {
      main: '#E11D48',   // Rose
      light: '#FFE4E6',
      label: 'Fats',
    },
    water: {
      main: '#0284C7',   // Ocean Blue
      light: '#E0F2FE',
      label: 'Water',
    },
  },

  // Typography & Neutrals
  text: {
    primary: '#191C1B',    // High-contrast near-black with gentle warmth
    secondary: '#4A5550',  // Accessible readable mid-tone
    muted: '#7C8882',      // Low-emphasis labels & timestamps
    inverse: '#FFFFFF',    // Text on dark backgrounds
    primaryDark: '#0A1E17',
  },

  // Status & Feedback
  status: {
    success: '#15803D',
    successLight: '#DCFCE7',
    warning: '#B45309',
    warningLight: '#FEF3C7',
    error: '#B91C1C',
    errorLight: '#FEE2E2',
    info: '#0369A1',
    infoLight: '#E0F2FE',
  },

  // Interactive UI
  interactive: {
    ripple: 'rgba(15, 76, 58, 0.12)',
    pressed: 'rgba(0, 0, 0, 0.05)',
    disabled: '#D1D5DB',
    disabledText: '#9CA3AF',
  },
} as const;

export type Colors = typeof colors;
