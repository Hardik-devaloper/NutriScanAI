/**
 * NutriScan AI - Onboarding Screen
 *
 * Professional, accessible health profile onboarding:
 * - Adults-only policy (18+)
 * - Body metrics (Height cm, Weight kg)
 * - Dietary preferences, activity levels, fitness goals
 * - Optional allergies & health conditions with explicit consent
 * - Full client & server validation handling
 */

import React, { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ScrollView,
  StyleSheet,
  SafeAreaView,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';
import { Button } from '../components/Button';
import { useAuth } from '../context/AuthContext';
import {
  ActivityLevel,
  DietaryPreference,
  FitnessGoal,
  Gender,
  ProfileCreatePayload,
} from '../types/profile';

const COMMON_ALLERGIES = [
  'Dairy',
  'Peanuts',
  'Tree Nuts',
  'Gluten',
  'Soy',
  'Eggs',
  'Shellfish',
  'Fish',
];

export const OnboardingScreen: React.FC = () => {
  const { user, saveProfile, isSubmitting, error, clearError, logout } = useAuth();

  // Step 1: Body Metrics
  const [age, setAge] = useState<string>('');
  const [height, setHeight] = useState<string>('');
  const [weight, setWeight] = useState<string>('');
  const [gender, setGender] = useState<Gender | undefined>(undefined);

  // Step 2: Lifestyle & Goals
  const [dietaryPreference, setDietaryPreference] = useState<DietaryPreference>('omnivore');
  const [activityLevel, setActivityLevel] = useState<ActivityLevel>('moderately_active');
  const [fitnessGoal, setFitnessGoal] = useState<FitnessGoal>('healthy_lifestyle');

  // Step 3: Optional Health & Allergies
  const [selectedAllergies, setSelectedAllergies] = useState<string[]>([]);
  const [customHealthNotes, setCustomHealthNotes] = useState<string>('');
  const [healthDataConsent, setHealthDataConsent] = useState<boolean>(false);

  // Validation message
  const [validationError, setValidationError] = useState<string | null>(null);

  const toggleAllergy = (allergy: string) => {
    setSelectedAllergies((prev) =>
      prev.includes(allergy)
        ? prev.filter((item) => item !== allergy)
        : [...prev, allergy]
    );
  };

  const validateAndSubmit = async () => {
    setValidationError(null);
    clearError();

    const parsedAge = parseInt(age.trim(), 10);
    const parsedHeight = parseFloat(height.trim());
    const parsedWeight = parseFloat(weight.trim());

    if (isNaN(parsedAge) || parsedAge < 18 || parsedAge > 120) {
      setValidationError('Please enter a valid adult age (18 to 120 years).');
      return;
    }

    if (isNaN(parsedHeight) || parsedHeight < 50 || parsedHeight > 260) {
      setValidationError('Please enter a valid height (50 to 260 cm).');
      return;
    }

    if (isNaN(parsedWeight) || parsedWeight < 20 || parsedWeight > 400) {
      setValidationError('Please enter a valid weight (20 to 400 kg).');
      return;
    }

    const hasHealthData =
      selectedAllergies.length > 0 || customHealthNotes.trim().length > 0;

    if (hasHealthData && !healthDataConsent) {
      setValidationError(
        'Please check the consent box to securely store optional allergy or health information, or remove these fields.'
      );
      return;
    }

    const payload: ProfileCreatePayload = {
      age: parsedAge,
      height_cm: parsedHeight,
      weight_kg: parsedWeight,
      gender: gender,
      dietary_preference: dietaryPreference,
      activity_level: activityLevel,
      fitness_goal: fitnessGoal,
      allergies: selectedAllergies,
      health_conditions: customHealthNotes.trim()
        ? [customHealthNotes.trim()]
        : [],
      health_data_consent: healthDataConsent,
    };

    await saveProfile(payload);
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <KeyboardAvoidingView
        style={styles.keyboardContainer}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          contentContainerStyle={styles.scrollContent}
          showsVerticalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
        >
          {/* Header */}
          <View style={styles.header}>
            <View style={styles.brandBadge}>
              <Text style={styles.brandIcon}>🌿</Text>
            </View>
            <Text style={styles.title}>Personalize NutriScan</Text>
            <Text style={styles.subtitle}>
              Hello {user?.full_name?.split(' ')[0] || 'there'}! Let's tailor your
              daily energy targets and nutrition preferences.
            </Text>
          </View>

          {/* Validation & Server Error Banners */}
          {(validationError || error) && (
            <View style={styles.errorBanner}>
              <Text style={styles.errorBannerText}>
                ⚠️ {validationError || error}
              </Text>
            </View>
          )}

          {/* Section 1: Demographics & Body Metrics */}
          <View style={styles.card}>
            <Text style={styles.cardSectionTitle}>1. Body Metrics & Age</Text>
            <Text style={styles.cardSectionSubtitle}>
              Adults-only first release (18+). Used strictly to estimate daily energy needs.
            </Text>

            <View style={styles.inputGroup}>
              <Text style={styles.inputLabel}>Age (Years) *</Text>
              <TextInput
                style={styles.input}
                placeholder="e.g. 28 (must be 18+)"
                placeholderTextColor={colors.text.muted}
                keyboardType="numeric"
                value={age}
                onChangeText={(text) => {
                  setAge(text);
                  setValidationError(null);
                }}
                maxLength={3}
                accessibilityLabel="Age input field"
              />
            </View>

            <View style={styles.row}>
              <View style={[styles.inputGroup, { flex: 1, marginRight: spacing.sm }]}>
                <Text style={styles.inputLabel}>Height (cm) *</Text>
                <TextInput
                  style={styles.input}
                  placeholder="e.g. 175"
                  placeholderTextColor={colors.text.muted}
                  keyboardType="numeric"
                  value={height}
                  onChangeText={(text) => {
                    setHeight(text);
                    setValidationError(null);
                  }}
                  maxLength={5}
                  accessibilityLabel="Height in centimeters"
                />
              </View>

              <View style={[styles.inputGroup, { flex: 1, marginLeft: spacing.sm }]}>
                <Text style={styles.inputLabel}>Weight (kg) *</Text>
                <TextInput
                  style={styles.input}
                  placeholder="e.g. 70"
                  placeholderTextColor={colors.text.muted}
                  keyboardType="numeric"
                  value={weight}
                  onChangeText={(text) => {
                    setWeight(text);
                    setValidationError(null);
                  }}
                  maxLength={5}
                  accessibilityLabel="Weight in kilograms"
                />
              </View>
            </View>

            <View style={styles.inputGroup}>
              <Text style={styles.inputLabel}>Gender (Optional)</Text>
              <View style={styles.chipRow}>
                {(
                  [
                    ['male', 'Male'],
                    ['female', 'Female'],
                    ['other', 'Other'],
                    ['prefer_not_to_say', 'Prefer not to say'],
                  ] as [Gender, string][]
                ).map(([val, label]) => (
                  <TouchableOpacity
                    key={val}
                    style={[
                      styles.chip,
                      gender === val && styles.chipActive,
                    ]}
                    onPress={() => setGender(val)}
                    accessibilityRole="radio"
                    accessibilityState={{ selected: gender === val }}
                  >
                    <Text
                      style={[
                        styles.chipText,
                        gender === val && styles.chipTextActive,
                      ]}
                    >
                      {label}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>
            </View>
          </View>

          {/* Section 2: Dietary Preferences */}
          <View style={styles.card}>
            <Text style={styles.cardSectionTitle}>2. Dietary Preference</Text>
            <Text style={styles.cardSectionSubtitle}>
              Select your primary eating pattern:
            </Text>

            <View style={styles.chipRow}>
              {(
                [
                  ['omnivore', '🍖 Omnivore'],
                  ['vegetarian', '🥦 Vegetarian'],
                  ['vegan', '🌱 Vegan'],
                  ['eggitarian', '🍳 Eggitarian'],
                  ['pescatarian', '🐟 Pescatarian'],
                  ['keto', '🥑 Keto'],
                  ['other', '✨ Other'],
                ] as [DietaryPreference, string][]
              ).map(([val, label]) => (
                <TouchableOpacity
                  key={val}
                  style={[
                    styles.chip,
                    dietaryPreference === val && styles.chipActive,
                  ]}
                  onPress={() => setDietaryPreference(val)}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: dietaryPreference === val }}
                >
                  <Text
                    style={[
                      styles.chipText,
                      dietaryPreference === val && styles.chipTextActive,
                    ]}
                  >
                    {label}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </View>

          {/* Section 3: Activity Level & Goal */}
          <View style={styles.card}>
            <Text style={styles.cardSectionTitle}>3. Activity & Fitness Goal</Text>

            <Text style={styles.inputLabel}>Activity Level *</Text>
            <View style={styles.optionsColumn}>
              {(
                [
                  ['sedentary', 'Sedentary', 'Little to no exercise / desk job'],
                  ['lightly_active', 'Lightly Active', 'Light exercise 1-3 days/week'],
                  ['moderately_active', 'Moderately Active', 'Moderate exercise 3-5 days/week'],
                  ['very_active', 'Very Active', 'Intense training 6-7 days/week'],
                ] as [ActivityLevel, string, string][]
              ).map(([val, title, desc]) => (
                <TouchableOpacity
                  key={val}
                  style={[
                    styles.optionCard,
                    activityLevel === val && styles.optionCardActive,
                  ]}
                  onPress={() => setActivityLevel(val)}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: activityLevel === val }}
                >
                  <View style={styles.optionRadio}>
                    {activityLevel === val && <View style={styles.optionRadioInner} />}
                  </View>
                  <View style={styles.optionTextContainer}>
                    <Text style={styles.optionTitle}>{title}</Text>
                    <Text style={styles.optionDesc}>{desc}</Text>
                  </View>
                </TouchableOpacity>
              ))}
            </View>

            <Text style={[styles.inputLabel, { marginTop: spacing.md }]}>
              Fitness Goal *
            </Text>
            <View style={styles.chipRow}>
              {(
                [
                  ['weight_loss', '🔥 Weight Loss'],
                  ['muscle_gain', '💪 Muscle Gain'],
                  ['maintenance', '⚖️ Maintain Weight'],
                  ['healthy_lifestyle', '🥗 Healthy Lifestyle'],
                ] as [FitnessGoal, string][]
              ).map(([val, label]) => (
                <TouchableOpacity
                  key={val}
                  style={[
                    styles.chip,
                    fitnessGoal === val && styles.chipActive,
                  ]}
                  onPress={() => setFitnessGoal(val)}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: fitnessGoal === val }}
                >
                  <Text
                    style={[
                      styles.chipText,
                      fitnessGoal === val && styles.chipTextActive,
                    ]}
                  >
                    {label}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </View>

          {/* Section 4: Allergies & Health Consent */}
          <View style={styles.card}>
            <Text style={styles.cardSectionTitle}>
              4. Allergies & Health (Optional)
            </Text>
            <Text style={styles.cardSectionSubtitle}>
              Only provide allergies if you want food safety warning badges.
              Explicit consent is required to process health information.
            </Text>

            <View style={styles.chipRow}>
              {COMMON_ALLERGIES.map((allergy) => {
                const isSelected = selectedAllergies.includes(allergy);
                return (
                  <TouchableOpacity
                    key={allergy}
                    style={[styles.chip, isSelected && styles.chipSelectedWarning]}
                    onPress={() => toggleAllergy(allergy)}
                    accessibilityRole="checkbox"
                    accessibilityState={{ checked: isSelected }}
                  >
                    <Text
                      style={[
                        styles.chipText,
                        isSelected && styles.chipSelectedWarningText,
                      ]}
                    >
                      {isSelected ? '✓ ' : '+ '}
                      {allergy}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </View>

            <View style={[styles.inputGroup, { marginTop: spacing.md }]}>
              <Text style={styles.inputLabel}>
                Other Dietary Notes or Health Concerns (Optional)
              </Text>
              <TextInput
                style={[styles.input, styles.textArea]}
                placeholder="e.g. Mild lactose intolerance, low sodium preference"
                placeholderTextColor={colors.text.muted}
                value={customHealthNotes}
                onChangeText={(text) => {
                  setCustomHealthNotes(text);
                  setValidationError(null);
                }}
                multiline
                numberOfLines={2}
                maxLength={200}
                accessibilityLabel="Optional dietary notes"
              />
            </View>

            {/* Explicit Consent Checkbox */}
            <TouchableOpacity
              style={styles.consentRow}
              onPress={() => {
                setHealthDataConsent(!healthDataConsent);
                setValidationError(null);
              }}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: healthDataConsent }}
            >
              <View
                style={[
                  styles.checkbox,
                  healthDataConsent && styles.checkboxChecked,
                ]}
              >
                {healthDataConsent && <Text style={styles.checkboxCheckmark}>✓</Text>}
              </View>
              <Text style={styles.consentText}>
                I explicitly consent to NutriScan AI storing and processing my
                optional allergy and health data to highlight food warnings. I
                understand this is an estimate and not medical advice, and I can
                withdraw consent anytime from my Profile.
              </Text>
            </TouchableOpacity>
          </View>

          {/* Action Buttons */}
          <View style={styles.actionContainer}>
            <Button
              title={isSubmitting ? 'Saving Profile...' : 'Complete Profile & Continue'}
              variant="primary"
              fullWidth
              disabled={isSubmitting}
              onPress={validateAndSubmit}
              accessibilityLabel="Complete profile and go to dashboard"
            />

            <TouchableOpacity
              style={styles.logoutButton}
              onPress={logout}
              accessibilityLabel="Log out of account"
            >
              <Text style={styles.logoutButtonText}>Log out of this account</Text>
            </TouchableOpacity>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background.main,
  },
  keyboardContainer: {
    flex: 1,
  },
  scrollContent: {
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.lg,
    paddingBottom: spacing.xxl,
  },
  header: {
    alignItems: 'center',
    marginBottom: spacing.lg,
  },
  brandBadge: {
    width: 56,
    height: 56,
    borderRadius: radii.full,
    backgroundColor: colors.primary.soft,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.sm,
  },
  brandIcon: {
    fontSize: 26,
  },
  title: {
    ...typography.headlineMedium,
    color: colors.text.primary,
    fontWeight: '700',
    textAlign: 'center',
  },
  subtitle: {
    ...typography.bodyMedium,
    color: colors.text.secondary,
    textAlign: 'center',
    marginTop: spacing.xs,
    paddingHorizontal: spacing.sm,
  },
  errorBanner: {
    backgroundColor: '#FEF2F2',
    borderColor: '#F87171',
    borderWidth: 1,
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.md,
  },
  errorBannerText: {
    ...typography.bodyMedium,
    color: colors.status.error,
    fontWeight: '600',
  },
  card: {
    backgroundColor: colors.background.card,
    borderRadius: radii.lg,
    padding: spacing.lg,
    marginBottom: spacing.lg,
    borderWidth: 1,
    borderColor: colors.background.border,
    ...shadows.sm,
  },
  cardSectionTitle: {
    ...typography.titleMedium,
    color: colors.text.primary,
    fontWeight: '700',
    marginBottom: spacing.xxs,
  },
  cardSectionSubtitle: {
    ...typography.bodySmall,
    color: colors.text.muted,
    marginBottom: spacing.md,
  },
  inputGroup: {
    marginBottom: spacing.md,
  },
  row: {
    flexDirection: 'row',
  },
  inputLabel: {
    ...typography.labelMedium,
    color: colors.text.secondary,
    fontWeight: '600',
    marginBottom: spacing.xs,
  },
  input: {
    backgroundColor: colors.background.main,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    ...typography.bodyLarge,
    color: colors.text.primary,
    minHeight: 48,
  },
  textArea: {
    minHeight: 64,
    textAlignVertical: 'top',
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.xs,
  },
  chip: {
    backgroundColor: colors.background.main,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.full,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    marginBottom: spacing.xs,
  },
  chipActive: {
    backgroundColor: colors.primary.soft,
    borderColor: colors.primary.base,
  },
  chipText: {
    ...typography.bodyMedium,
    color: colors.text.secondary,
    fontWeight: '500',
  },
  chipTextActive: {
    color: colors.primary.base,
    fontWeight: '700',
  },
  chipSelectedWarning: {
    backgroundColor: '#FEF3C7',
    borderColor: '#F59E0B',
  },
  chipSelectedWarningText: {
    color: '#B45309',
    fontWeight: '700',
  },
  optionsColumn: {
    gap: spacing.xs,
    marginTop: spacing.xs,
  },
  optionCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.background.main,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.xs,
  },
  optionCardActive: {
    backgroundColor: colors.primary.soft,
    borderColor: colors.primary.base,
  },
  optionRadio: {
    width: 20,
    height: 20,
    borderRadius: 10,
    borderWidth: 2,
    borderColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: spacing.md,
  },
  optionRadioInner: {
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: colors.primary.base,
  },
  optionTextContainer: {
    flex: 1,
  },
  optionTitle: {
    ...typography.titleSmall,
    color: colors.text.primary,
    fontWeight: '600',
  },
  optionDesc: {
    ...typography.bodySmall,
    color: colors.text.muted,
    marginTop: 2,
  },
  consentRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginTop: spacing.sm,
    paddingVertical: spacing.xs,
  },
  checkbox: {
    width: 22,
    height: 22,
    borderRadius: radii.xs,
    borderWidth: 2,
    borderColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: spacing.sm,
    marginTop: 2,
    backgroundColor: colors.background.main,
  },
  checkboxChecked: {
    backgroundColor: colors.primary.base,
  },
  checkboxCheckmark: {
    color: '#FFFFFF',
    fontWeight: 'bold',
    fontSize: 14,
  },
  consentText: {
    ...typography.bodySmall,
    color: colors.text.secondary,
    flex: 1,
    lineHeight: 18,
  },
  actionContainer: {
    marginTop: spacing.md,
    marginBottom: spacing.xl,
  },
  logoutButton: {
    alignItems: 'center',
    marginTop: spacing.md,
    paddingVertical: spacing.sm,
  },
  logoutButtonText: {
    ...typography.labelMedium,
    color: colors.text.muted,
    textDecorationLine: 'underline',
  },
});
