/**
 * NutriScan AI - Authentication API Service
 *
 * Handles HTTP requests to the FastAPI backend with timeout protection,
 * comprehensive status code handling, and structured error responses.
 */

import { API_CONFIG } from '../config/api';
import {
  AuthTokens,
  AuthUser,
  LoginPayload,
  RegisterPayload,
} from '../types/auth';
import {
  ProfileCreatePayload,
  ProfileUpdatePayload,
  UserProfile,
} from '../types/profile';
import {
  RecipeGenerationRequest,
  RecipeGenerationResponse,
} from '../types/recipe';
import {
  DailyDiarySummary,
  DiaryDeleteResponse,
  FoodDetailResponse,
  FoodSearchItem,
  MealEntry,
  MealEntryCreate,
  MealEntryUpdate,
  MealType,
} from '../types/nutrition';

/**
 * Standardized API error parser
 */
export class ApiError extends Error {
  statusCode: number;

  constructor(message: string, statusCode: number = 0) {
    super(message);
    this.name = 'ApiError';
    this.statusCode = statusCode;
  }
}

/**
 * Perform a fetch request with timeout support
 */
async function fetchWithTimeout(
  url: string,
  options: RequestInit = {},
  timeoutMs: number = API_CONFIG.TIMEOUT_MS
): Promise<Response> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
    });
    return response;
  } catch (error: any) {
    if (typeof __DEV__ !== 'undefined' && __DEV__) {
      console.warn(`[NutriScan API Diagnostic] Network request failed for: ${url} | Error: ${error?.message || error}`);
    }
    if (error.name === 'AbortError') {
      throw new ApiError(
        'Request timed out. Please check your network connection.',
        408
      );
    }
    const devContext = (typeof __DEV__ !== 'undefined' && __DEV__) ? ` (target: ${url})` : '';
    throw new ApiError(
      `Unable to connect to NutriScan server${devContext}. Please ensure the backend is running.`,
      0
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Parse JSON or return fallback error message
 */
async function extractErrorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data.detail === 'string') {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail[0].msg || 'Validation error.';
    }
    if (data.message) {
      return data.message;
    }
  } catch {
    // If not JSON
  }

  switch (response.status) {
    case 400:
      return 'Bad request. Please check your input.';
    case 401:
      return 'Invalid email or password.';
    case 403:
      return 'Account is inactive. Please contact support.';
    case 409:
      return 'An account with this email address already exists.';
    case 422:
      return 'Please check that your email and password meet the requirements.';
    case 429:
      return 'Too many attempts. Please wait a minute before trying again.';
    case 500:
    case 502:
    case 503:
    case 504:
      return 'Server error occurred. Please try again later.';
    default:
      return `Unexpected error occurred (${response.status}).`;
  }
}

export const authApi = {
  /**
   * Register a new user account
   */
  async register(payload: RegisterPayload): Promise<AuthUser> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.REGISTER}`;
    const response = await fetchWithTimeout(url, {
      method: 'POST',
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Log in an existing user and obtain JWT access token
   */
  async login(payload: LoginPayload): Promise<AuthTokens> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.LOGIN}`;
    const response = await fetchWithTimeout(url, {
      method: 'POST',
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Retrieve current authenticated user profile
   */
  async getMe(token: string): Promise<AuthUser> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.ME}`;
    const response = await fetchWithTimeout(url, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Health check to confirm server reachability
   */
  async checkHealth(): Promise<boolean> {
    try {
      const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.HEALTH}`;
      const response = await fetchWithTimeout(url, { method: 'GET' });
      return response.ok;
    } catch {
      return false;
    }
  },
};

export const profileApi = {
  /**
   * Retrieve the current authenticated user's profile
   */
  async getProfile(token: string): Promise<UserProfile> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.PROFILE_ME}`;
    const response = await fetchWithTimeout(url, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Create profile (onboarding)
   */
  async createProfile(
    token: string,
    payload: ProfileCreatePayload
  ): Promise<UserProfile> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.PROFILE_ME}`;
    const response = await fetchWithTimeout(url, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Partial update of profile
   */
  async updateProfile(
    token: string,
    payload: ProfileUpdatePayload
  ): Promise<UserProfile> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.PROFILE_ME}`;
    const response = await fetchWithTimeout(url, {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },
};

export const recipeApi = {
  /**
   * Dynamically generate a recipe using AI tailored to user's available ingredients & profile.
   * Uses a longer timeout (default 25s) to allow Gemini AI generation and deterministic validation.
   */
  async generateRecipe(
    token: string,
    payload: RecipeGenerationRequest,
    timeoutMs: number = API_CONFIG.RECIPE_TIMEOUT_MS
  ): Promise<RecipeGenerationResponse> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.RECIPES_GENERATE}`;
    const response = await fetchWithTimeout(
      url,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      },
      timeoutMs
    );

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },
};

export const foodApi = {
  /**
   * Search food catalog case-insensitively by name, regional name, or category.
   * Empty/whitespace queries return empty array [] immediately without calling backend.
   */
  async searchFoods(
    query: string,
    limit: number = 20,
    token?: string
  ): Promise<FoodSearchItem[]> {
    const trimmed = query.trim();
    if (!trimmed) {
      return [];
    }

    const safeLimit = Math.min(100, Math.max(1, limit));
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.FOODS_SEARCH}?q=${encodeURIComponent(trimmed)}&limit=${safeLimit}`;
    const headers: Record<string, string> = {};
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetchWithTimeout(url, {
      method: 'GET',
      headers,
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Get detailed nutrition profile and all calibrated portion options for a food by ID.
   */
  async getFoodDetail(
    foodId: number | string,
    token?: string
  ): Promise<FoodDetailResponse> {
    const endpoint = typeof API_CONFIG.ENDPOINTS.FOODS_DETAIL === 'function'
      ? API_CONFIG.ENDPOINTS.FOODS_DETAIL(foodId)
      : `/api/v1/foods/${foodId}`;
    const url = `${API_CONFIG.BASE_URL}${endpoint}`;
    const headers: Record<string, string> = {};
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetchWithTimeout(url, {
      method: 'GET',
      headers,
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },
};

export const diaryApi = {
  /**
   * Log a new verified meal entry for the authenticated user.
   */
  async createEntry(
    token: string,
    payload: MealEntryCreate
  ): Promise<MealEntry> {
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.DIARY_ENTRIES}`;
    const response = await fetchWithTimeout(url, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * List diary entries for the authenticated user for a specific date (optional meal_type filter).
   */
  async getEntries(
    token: string,
    date?: string,
    mealType?: MealType | string
  ): Promise<MealEntry[]> {
    const queryParts: string[] = [];
    if (date) queryParts.push(`date=${encodeURIComponent(date)}`);
    if (mealType) queryParts.push(`meal_type=${encodeURIComponent(mealType)}`);
    const qs = queryParts.length > 0 ? `?${queryParts.join('&')}` : '';
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.DIARY_ENTRIES}${qs}`;

    const response = await fetchWithTimeout(url, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Get daily nutritional summary with target comparisons, canonical meal sections, and completeness.
   */
  async getSummary(
    token: string,
    date?: string
  ): Promise<DailyDiarySummary> {
    const qs = date ? `?date=${encodeURIComponent(date)}` : '';
    const url = `${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.DIARY_SUMMARY}${qs}`;

    const response = await fetchWithTimeout(url, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Update a meal entry's quantity, portion unit, meal type, or date.
   * Recalculates nutrition snapshot if portion/quantity changed.
   */
  async updateEntry(
    token: string,
    entryId: number | string,
    payload: MealEntryUpdate
  ): Promise<MealEntry> {
    const endpoint = typeof API_CONFIG.ENDPOINTS.DIARY_ENTRY === 'function'
      ? API_CONFIG.ENDPOINTS.DIARY_ENTRY(entryId)
      : `/api/v1/diary/entries/${entryId}`;
    const url = `${API_CONFIG.BASE_URL}${endpoint}`;

    const response = await fetchWithTimeout(url, {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },

  /**
   * Delete a meal entry strictly scoped to the authenticated user.
   */
  async deleteEntry(
    token: string,
    entryId: number | string
  ): Promise<DiaryDeleteResponse> {
    const endpoint = typeof API_CONFIG.ENDPOINTS.DIARY_ENTRY === 'function'
      ? API_CONFIG.ENDPOINTS.DIARY_ENTRY(entryId)
      : `/api/v1/diary/entries/${entryId}`;
    const url = `${API_CONFIG.BASE_URL}${endpoint}`;

    const response = await fetchWithTimeout(url, {
      method: 'DELETE',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(errorMsg, response.status);
    }

    return response.json();
  },
};


