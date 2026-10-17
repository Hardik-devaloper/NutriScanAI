/**
 * NutriScan AI - Authentication & Profile Context & Provider
 *
 * Provides application-wide authentication state, secure session persistence,
 * automatic token & profile verification on app start, onboarding detection,
 * profile creation/updates, and login/register/logout actions.
 */

import React, { createContext, useContext, useEffect, useState } from 'react';
import { authApi, profileApi, ApiError } from '../services/api';
import { secureStorage } from '../services/secureStorage';
import {
  AuthContextType,
  AuthUser,
  LoginPayload,
  RegisterPayload,
} from '../types/auth';
import {
  ProfileCreatePayload,
  ProfileUpdatePayload,
  UserProfile,
} from '../types/profile';

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [hasCompletedOnboarding, setHasCompletedOnboarding] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [storageWarning, setStorageWarning] = useState<string | null>(null);
  const [isGuestMode, setIsGuestMode] = useState<boolean>(false);

  // Helper to fetch profile for token
  const fetchProfileForToken = async (activeToken: string) => {
    try {
      const userProfile = await profileApi.getProfile(activeToken);
      setProfile(userProfile);
      setHasCompletedOnboarding(userProfile.onboarding_completed);
      setProfileError(null);
    } catch (err: any) {
      if (err instanceof ApiError && err.statusCode === 404) {
        // Confirmed 404: user has not completed onboarding
        setProfile(null);
        setHasCompletedOnboarding(false);
        setProfileError(null);
      } else {
        // Network failure, timeout, 5xx: keep session alive, record error for retry
        setProfileError(
          err.message || 'Unable to connect to server to verify profile.'
        );
      }
    }
  };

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

              // Load profile & check onboarding state
              await fetchProfileForToken(storedToken);
            }
          } catch (authErr: any) {
            if (authErr instanceof ApiError && authErr.statusCode === 401) {
              // Token is expired or invalid, purge it safely
              await secureStorage.removeToken();
              if (isMounted) {
                setToken(null);
                setUser(null);
                setProfile(null);
                setHasCompletedOnboarding(false);
                setStorageWarning(null);
              }
            } else {
              // Transient network failure during auth/me verification
              if (isMounted) {
                setProfileError(
                  authErr.message || 'Network error verifying account.'
                );
              }
            }
          }
        }
      } catch {
        // Storage failure fallback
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
    setProfileError(null);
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

      const currentUser = await authApi.getMe(tokens.access_token);
      setUser(currentUser);
      setIsGuestMode(false);

      // Load profile to determine if onboarding is needed
      await fetchProfileForToken(tokens.access_token);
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
    setProfileError(null);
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

      const currentUser = await authApi.getMe(tokens.access_token);
      setUser(currentUser);
      setIsGuestMode(false);

      // New users have not completed onboarding
      setProfile(null);
      setHasCompletedOnboarding(false);
      return true;
    } catch (err: any) {
      setError(err.message || 'Registration failed.');
      return false;
    } finally {
      setIsSubmitting(false);
    }
  };

  const saveProfile = async (
    payload: ProfileCreatePayload
  ): Promise<boolean> => {
    if (!token) {
      setError('You must be logged in to save your profile.');
      return false;
    }

    setIsSubmitting(true);
    setError(null);
    setProfileError(null);
    try {
      const newProfile = await profileApi.createProfile(token, payload);
      setProfile(newProfile);
      setHasCompletedOnboarding(newProfile.onboarding_completed);
      return true;
    } catch (err: any) {
      setError(err.message || 'Failed to save profile.');
      return false;
    } finally {
      setIsSubmitting(false);
    }
  };

  const updateProfile = async (
    payload: ProfileUpdatePayload
  ): Promise<boolean> => {
    if (!token) {
      setError('You must be logged in to update your profile.');
      return false;
    }

    setIsSubmitting(true);
    setError(null);
    setProfileError(null);
    try {
      const updated = await profileApi.updateProfile(token, payload);
      setProfile(updated);
      setHasCompletedOnboarding(updated.onboarding_completed);
      return true;
    } catch (err: any) {
      setError(err.message || 'Failed to update profile.');
      return false;
    } finally {
      setIsSubmitting(false);
    }
  };

  const retryProfileLoad = async (): Promise<void> => {
    if (!token) return;
    setIsLoading(true);
    setProfileError(null);
    try {
      await fetchProfileForToken(token);
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async (): Promise<void> => {
    setIsSubmitting(true);
    try {
      await secureStorage.removeToken();
    } finally {
      // Clear account-specific state completely
      setUser(null);
      setToken(null);
      setProfile(null);
      setHasCompletedOnboarding(false);
      setIsGuestMode(false);
      setError(null);
      setProfileError(null);
      setStorageWarning(null);
      setIsSubmitting(false);
    }
  };

  const clearError = () => {
    setError(null);
    setProfileError(null);
  };

  const clearStorageWarning = () => {
    setStorageWarning(null);
  };

  const setGuestMode = (enabled: boolean) => {
    setIsGuestMode(enabled);
    if (enabled) {
      setError(null);
      setProfileError(null);
      setHasCompletedOnboarding(true);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        profile,
        hasCompletedOnboarding,
        isLoading,
        isSubmitting,
        error,
        profileError,
        storageWarning,
        login,
        register,
        logout,
        saveProfile,
        updateProfile,
        retryProfileLoad,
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
