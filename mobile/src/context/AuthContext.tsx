/**
 * NutriScan AI - Authentication Context & Provider
 *
 * Provides application-wide authentication state, secure session persistence,
 * automatic token verification on app start, and login/register/logout actions.
 */

import React, { createContext, useContext, useEffect, useState } from 'react';
import { authApi } from '../services/api';
import { secureStorage } from '../services/secureStorage';
import {
  AuthContextType,
  AuthUser,
  LoginPayload,
  RegisterPayload,
} from '../types/auth';

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [storageWarning, setStorageWarning] = useState<string | null>(null);
  const [isGuestMode, setIsGuestMode] = useState<boolean>(false);

  // Restore authenticated session on mount
  useEffect(() => {
    let isMounted = true;

    const restoreSession = async () => {
      try {
        const storedToken = await secureStorage.getToken();
        if (storedToken && isMounted) {
          try {
            const currentUser = await authApi.getMe(storedToken);
            if (isMounted) {
              setToken(storedToken);
              setUser(currentUser);

              const status = await secureStorage.getStatus();
              if (!status.isSecureStoreAvailable) {
                setStorageWarning(
                  'Hardware-backed secure storage is unavailable on this device. Your session is temporary and may be lost when the app closes.'
                );
              } else {
                setStorageWarning(null);
              }
            }
          } catch {
            // Token is expired or invalid, purge it safely
            await secureStorage.removeToken();
            if (isMounted) {
              setToken(null);
              setUser(null);
              setStorageWarning(null);
            }
          }
        }
      } catch {
        // Fallback to unauthenticated state on storage failure
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    restoreSession();

    return () => {
      isMounted = false;
    };
  }, []);

  const login = async (payload: LoginPayload): Promise<boolean> => {
    setIsSubmitting(true);
    setError(null);
    try {
      const tokens = await authApi.login(payload);
      const saveResult = await secureStorage.setToken(tokens.access_token);
      setToken(tokens.access_token);

      if (!saveResult.isSecureHardware) {
        setStorageWarning(
          'Hardware-backed secure storage is unavailable on this device. Your session is temporary and may be lost when the app closes.'
        );
      } else {
        setStorageWarning(null);
      }

      const profile = await authApi.getMe(tokens.access_token);
      setUser(profile);
      setIsGuestMode(false);
      return true;
    } catch (err: any) {
      setError(err.message || 'Login failed.');
      return false;
    } finally {
      setIsSubmitting(false);
    }
  };

  const register = async (payload: RegisterPayload): Promise<boolean> => {
    setIsSubmitting(true);
    setError(null);
    try {
      await authApi.register(payload);

      // Automatically log in after registration
      const tokens = await authApi.login({
        email: payload.email,
        password: payload.password,
      });

      const saveResult = await secureStorage.setToken(tokens.access_token);
      setToken(tokens.access_token);

      if (!saveResult.isSecureHardware) {
        setStorageWarning(
          'Hardware-backed secure storage is unavailable on this device. Your session is temporary and may be lost when the app closes.'
        );
      } else {
        setStorageWarning(null);
      }

      const profile = await authApi.getMe(tokens.access_token);
      setUser(profile);
      setIsGuestMode(false);
      return true;
    } catch (err: any) {
      setError(err.message || 'Registration failed.');
      return false;
    } finally {
      setIsSubmitting(false);
    }
  };

  const logout = async (): Promise<void> => {
    setIsSubmitting(true);
    try {
      await secureStorage.removeToken();
    } finally {
      setUser(null);
      setToken(null);
      setIsGuestMode(false);
      setError(null);
      setStorageWarning(null);
      setIsSubmitting(false);
    }
  };

  const clearError = () => {
    setError(null);
  };

  const clearStorageWarning = () => {
    setStorageWarning(null);
  };

  const setGuestMode = (enabled: boolean) => {
    setIsGuestMode(enabled);
    if (enabled) {
      setError(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        isSubmitting,
        error,
        storageWarning,
        login,
        register,
        logout,
        clearError,
        clearStorageWarning,
        isGuestMode,
        setGuestMode,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
