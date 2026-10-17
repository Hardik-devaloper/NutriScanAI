/**
 * NutriScan AI - Authentication Type Definitions
 */

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
}

export interface AuthTokens {
  access_token: string;
  token_type: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
}

export interface ApiErrorResponse {
  detail?: string | Array<{ loc: string[]; msg: string; type: string }>;
  message?: string;
}

export interface AuthContextType {
  user: AuthUser | null;
  token: string | null;
  isLoading: boolean;
  isSubmitting: boolean;
  error: string | null;
  storageWarning: string | null;
  login: (payload: LoginPayload) => Promise<boolean>;
  register: (payload: RegisterPayload) => Promise<boolean>;
  logout: () => Promise<void>;
  clearError: () => void;
  clearStorageWarning: () => void;
  isGuestMode: boolean;
  setGuestMode: (enabled: boolean) => void;
}
