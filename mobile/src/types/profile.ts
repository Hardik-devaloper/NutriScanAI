/**
 * NutriScan AI - Profile & Onboarding Type Definitions
 */

export type DietaryPreference =
  | 'omnivore'
  | 'vegetarian'
  | 'vegan'
  | 'eggitarian'
  | 'pescatarian'
  | 'keto'
  | 'other';

export type ActivityLevel =
  | 'sedentary'
  | 'lightly_active'
  | 'moderately_active'
  | 'very_active';

export type FitnessGoal =
  | 'weight_loss'
  | 'muscle_gain'
  | 'maintenance'
  | 'healthy_lifestyle';

export type Gender =
  | 'male'
  | 'female'
  | 'other'
  | 'prefer_not_to_say';

export interface UserProfile {
  id: number;
  user_id: number;
  age: number;
  height_cm: number;
  weight_kg: number;
  gender?: Gender;
  dietary_preference: DietaryPreference;
  activity_level: ActivityLevel;
  fitness_goal: FitnessGoal;
  allergies: string[];
  health_conditions: string[];
  health_data_consent: boolean;
  health_data_consent_at?: string;
  onboarding_completed: boolean;
  bmi?: number;
  estimated_daily_calories?: number;
  created_at: string;
  updated_at: string;
}

export interface ProfileCreatePayload {
  age: number;
  height_cm: number;
  weight_kg: number;
  gender?: Gender;
  dietary_preference: DietaryPreference;
  activity_level: ActivityLevel;
  fitness_goal: FitnessGoal;
  allergies?: string[];
  health_conditions?: string[];
  health_data_consent: boolean;
}

export interface ProfileUpdatePayload {
  age?: number;
  height_cm?: number;
  weight_kg?: number;
  gender?: Gender;
  dietary_preference?: DietaryPreference;
  activity_level?: ActivityLevel;
  fitness_goal?: FitnessGoal;
  allergies?: string[];
  health_conditions?: string[];
  health_data_consent?: boolean;
}
