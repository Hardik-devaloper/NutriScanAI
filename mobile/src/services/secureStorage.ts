/**
 * NutriScan AI - Secure Storage Service
 *
 * Safely stores authentication credentials (e.g. JWT tokens).
 * Dynamically checks for Expo SecureStore (backed by Android Keystore and
 * EncryptedSharedPreferences) when native support is present.
 *
 * If native hardware-backed storage is unavailable (e.g., in development runtimes
 * lacking compiled native modules or unsupported environments), gracefully falls
 * back to an in-memory session cache while explicitly reporting the fallback status
 * so security state is never misrepresented.
 */

let SecureStoreModule: typeof import('expo-secure-store') | null = null;
try {
  SecureStoreModule = require('expo-secure-store');
} catch {
  SecureStoreModule = null;
}

const TOKEN_KEY = 'nutriscan_access_token';

// In-memory fallback cache (volatile, lives only for current JS execution context)
let memoryTokenCache: string | null = null;

export interface StorageSaveResult {
  /** Whether the token was stored in either secure storage or fallback */
  persisted: boolean;
  /** True ONLY if backed by native hardware Keystore / EncryptedSharedPreferences */
  isSecureHardware: boolean;
  /** Storage mechanism actually utilized */
  storageType: 'secure_store' | 'memory_fallback';
  /** Informative warning when secure hardware storage could not be used */
  warning?: string;
}

export interface StorageStatus {
  isSecureStoreAvailable: boolean;
  hasCachedToken: boolean;
  activeStorageType: 'secure_store' | 'memory_fallback' | 'none';
}

export const secureStorage = {
  /**
   * Check whether hardware-backed SecureStore is functional and available.
   */
  async isAvailable(): Promise<boolean> {
    try {
      if (SecureStoreModule && typeof SecureStoreModule.isAvailableAsync === 'function') {
        return await SecureStoreModule.isAvailableAsync();
      }
      return false;
    } catch {
      return false;
    }
  },

  /**
   * Store access token.
   * Attempts hardware-backed encryption first. If unavailable or if an error occurs,
   * falls back to the in-memory cache and returns an explicit status indicating that
   * hardware-backed security is NOT active.
   */
  async setToken(token: string): Promise<StorageSaveResult> {
    memoryTokenCache = token;

    try {
      if (SecureStoreModule && typeof SecureStoreModule.isAvailableAsync === 'function') {
        const available = await SecureStoreModule.isAvailableAsync();
        if (available) {
          await SecureStoreModule.setItemAsync(TOKEN_KEY, token);
          return {
            persisted: true,
            isSecureHardware: true,
            storageType: 'secure_store',
          };
        }
      }

      const warningMsg =
        'SecureStore native module is not available on this runtime. Token stored in volatile in-memory fallback.';
      console.warn(`[NutriScan SecureStorage] ${warningMsg}`);
      return {
        persisted: true,
        isSecureHardware: false,
        storageType: 'memory_fallback',
        warning: warningMsg,
      };
    } catch (err: any) {
      const warningMsg = `SecureStore write failed (${err?.message || 'unknown error'}). Falling back to in-memory session cache.`;
      console.warn(`[NutriScan SecureStorage] ${warningMsg}`);
      return {
        persisted: true,
        isSecureHardware: false,
        storageType: 'memory_fallback',
        warning: warningMsg,
      };
    }
  },

  /**
   * Retrieve stored access token.
   * Checks native SecureStore first; if unavailable or empty, falls back to the in-memory cache.
   */
  async getToken(): Promise<string | null> {
    try {
      if (SecureStoreModule && typeof SecureStoreModule.isAvailableAsync === 'function') {
        const available = await SecureStoreModule.isAvailableAsync();
        if (available) {
          const stored = await SecureStoreModule.getItemAsync(TOKEN_KEY);
          if (stored) {
            memoryTokenCache = stored;
            return stored;
          }
        }
      }
    } catch (err: any) {
      console.warn(
        `[NutriScan SecureStorage] SecureStore read failed (${err?.message || 'unknown error'}). Falling back to in-memory cache.`
      );
    }

    return memoryTokenCache;
  },

  /**
   * Remove stored access token from both native secure storage and in-memory cache.
   */
  async removeToken(): Promise<{ removed: boolean; isSecureHardwareCleared: boolean }> {
    memoryTokenCache = null;
    let isSecureHardwareCleared = false;

    try {
      if (SecureStoreModule && typeof SecureStoreModule.isAvailableAsync === 'function') {
        const available = await SecureStoreModule.isAvailableAsync();
        if (available) {
          await SecureStoreModule.deleteItemAsync(TOKEN_KEY);
          isSecureHardwareCleared = true;
        }
      }
    } catch (err: any) {
      console.warn(
        `[NutriScan SecureStorage] SecureStore delete failed (${err?.message || 'unknown error'}).`
      );
    }

    return {
      removed: true,
      isSecureHardwareCleared,
    };
  },

  /**
   * Query current storage capability and status.
   */
  async getStatus(): Promise<StorageStatus> {
    const isAvailable = await this.isAvailable();
    return {
      isSecureStoreAvailable: isAvailable,
      hasCachedToken: memoryTokenCache !== null,
      activeStorageType: isAvailable
        ? 'secure_store'
        : memoryTokenCache !== null
        ? 'memory_fallback'
        : 'none',
    };
  },
};
