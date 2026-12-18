/**
 * NutriScan AI - API Configuration
 *
 * Centralized API endpoints and network configurations.
 *
 * Development Host Resolution:
 * 1. Honors explicit override via EXPO_PUBLIC_API_URL environment variable.
 * 2. Dynamically extracts Metro packager host IP from TurboModules (SourceCode)
 *    or Expo Go project configuration (e.g., http://192.168.29.54:8000).
 * 3. On physical Android devices, routes to host PC Wi-Fi IP (http://192.168.29.54:8000).
 * 4. Preserves Android Emulator loopback support (http://10.0.2.2:8000).
 * 5. Preserves iOS simulator and web fallback (http://localhost:8000).
 *
 * Production / Development separation:
 * - In production (__DEV__ === false), uses EXPO_PUBLIC_API_URL or canonical production endpoint.
 */

import { NativeModules, Platform } from 'react-native';

/**
 * Known host PC Wi-Fi IP for physical device development.
 */
const DEV_MACHINE_WIFI_IP = '192.168.29.54';

/**
 * Checks whether the current device is an Android emulator vs physical phone.
 */
function isAndroidEmulator(): boolean {
  if (Platform.OS !== 'android') return false;
  const constants: any = Platform.constants || {};
  const brand = String(constants.Brand || '').toLowerCase();
  const model = String(constants.Model || '').toLowerCase();
  const fingerprint = String(constants.Fingerprint || '').toLowerCase();
  return (
    (brand.includes('google') && model.includes('sdk')) ||
    model.includes('emulator') ||
    model.includes('sdk_gphone') ||
    fingerprint.includes('generic') ||
    fingerprint.includes('vbox')
  );
}

/**
 * Dynamically extracts host IP from Metro bundler in Expo / React Native.
 */
function getMetroHost(): string | null {
  // 1. React Native TurboModules / Bridgeless SourceCode
  try {
    const turboSourceCode = (globalThis as any).__turboModuleProxy?.('SourceCode');
    const scriptURL = turboSourceCode?.getConstants?.()?.scriptURL;
    if (typeof scriptURL === 'string' && scriptURL.length > 0) {
      const match = scriptURL.match(/^https?:\/\/([^:/]+)/);
      if (match && match[1]) return match[1];
    }
  } catch {}

  // 2. Legacy NativeModules SourceCode (both property and getConstants)
  try {
    const sourceCode = NativeModules.SourceCode as any;
    const scriptURL: string | undefined =
      (typeof sourceCode?.scriptURL === 'string' ? sourceCode.scriptURL : undefined) ??
      sourceCode?.getConstants?.()?.scriptURL;
    if (typeof scriptURL === 'string' && scriptURL.length > 0) {
      const match = scriptURL.match(/^https?:\/\/([^:/]+)/);
      if (match && match[1]) return match[1];
    }
  } catch {}

  // 3. Expo Go project configuration (debuggerHost is e.g. "192.168.29.54:8081")
  try {
    // eslint-disable-next-line @typescript-eslint/no-var-requires
    const { getExpoGoProjectConfig } = require('expo');
    const debuggerHost: string | undefined = getExpoGoProjectConfig()?.debuggerHost;
    if (typeof debuggerHost === 'string' && debuggerHost.length > 0) {
      const host = debuggerHost.split(':')[0];
      if (host) return host;
    }
  } catch {}

  return null;
}

/**
 * Resolves development API base URL
 */
function getDevApiHost(): string {
  // 1. Explicit override via EXPO_PUBLIC_API_URL
  const envApiUrl = typeof process !== 'undefined' ? process.env?.EXPO_PUBLIC_API_URL : undefined;
  if (envApiUrl && envApiUrl.trim().length > 0) {
    return envApiUrl.trim();
  }

  // 2. Dynamic host detection from Metro bundler
  const metroHost = getMetroHost();
  if (metroHost && metroHost !== 'localhost' && metroHost !== '127.0.0.1') {
    return `http://${metroHost}:8000`;
  }

  // 3. Platform & device specific routing
  if (Platform.OS === 'android') {
    // Android emulator routes to host loopback via 10.0.2.2
    if (isAndroidEmulator()) {
      return 'http://10.0.2.2:8000';
    }
    // Physical Android device over Wi-Fi
    return `http://${DEV_MACHINE_WIFI_IP}:8000`;
  }

  // iOS simulator / web default
  return 'http://localhost:8000';
}

/**
 * Production API base URL
 */
function getProdApiHost(): string {
  const envApiUrl = typeof process !== 'undefined' ? process.env?.EXPO_PUBLIC_API_URL : undefined;
  return envApiUrl?.trim() || 'https://api.nutriscan.ai';
}

const isDev = typeof __DEV__ !== 'undefined' ? __DEV__ : (typeof process !== 'undefined' && process.env?.NODE_ENV !== 'production');

export const API_CONFIG = {
  // Dynamic getter so runtime resolution happens when called
  get BASE_URL(): string {
    return isDev ? getDevApiHost() : getProdApiHost();
  },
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
