/**
 * NutriScan AI - API Configuration
 *
 * Centralized API endpoints and network configurations.
 * On Android Emulator, '10.0.2.2' maps to the host machine's loopback interface.
 * When reverse port forwarding is active (`adb reverse tcp:8000 tcp:8000`),
 * '127.0.0.1' or 'localhost' is also reachable.
 */

import { Platform } from 'react-native';

const DEV_API_HOST = Platform.select({
  android: 'http://10.0.2.2:8000',
  default: 'http://localhost:8000',
});

export const API_CONFIG = {
  // Configurable base URL with Android emulator compatibility
  BASE_URL: DEV_API_HOST,
  TIMEOUT_MS: 10000,
  RECIPE_TIMEOUT_MS: 25000,
  ENDPOINTS: {
    REGISTER: '/api/v1/auth/register',
    LOGIN: '/api/v1/auth/login',
    ME: '/api/v1/auth/me',
    PROFILE_ME: '/api/v1/profile/me',
    RECIPES_GENERATE: '/api/v1/recipes/generate',
    HEALTH: '/health',
    // Food Catalog Endpoints (Checkpoint C)
    FOODS_SEARCH: '/api/v1/foods/search',
    FOODS_DETAIL: (id: number | string) => `/api/v1/foods/${id}`,
    // Food Diary Endpoints (Checkpoint C)
    DIARY_ENTRIES: '/api/v1/diary/entries',
    DIARY_ENTRY: (id: number | string) => `/api/v1/diary/entries/${id}`,
    DIARY_SUMMARY: '/api/v1/diary/summary',
  },
};
