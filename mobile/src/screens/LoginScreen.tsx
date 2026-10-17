/**
 * NutriScan AI - Login Screen
 *
 * Secure, accessible authentication screen supporting email/password login,
 * validation feedback, loading states, error presentation, and dashboard preview.
 */

import React, { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  StyleSheet,
  Pressable,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
} from 'react-native';
import { Button } from '../components/Button';
import { useAuth } from '../context/AuthContext';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';

export interface LoginScreenProps {
  onNavigateToRegister: () => void;
}

export const LoginScreen: React.FC<LoginScreenProps> = ({
  onNavigateToRegister,
}) => {
  const { login, isSubmitting, error, clearError, setGuestMode, storageWarning } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [localValidationError, setLocalValidationError] = useState<string | null>(null);

  const validate = (): boolean => {
    setLocalValidationError(null);
    clearError();

    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setLocalValidationError('Please enter your email address.');
      return false;
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(trimmedEmail)) {
      setLocalValidationError('Please enter a valid email address.');
      return false;
    }

    if (!password) {
      setLocalValidationError('Please enter your password.');
      return false;
    }

    return true;
  };

  const handleLogin = async () => {
    if (!validate()) {
      return;
    }

    await login({
      email: email.trim(),
      password,
    });
  };

  const activeError = localValidationError || error;

  return (
    <KeyboardAvoidingView
      style={styles.keyboardContainer}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView
        contentContainerStyle={styles.scrollContent}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        {/* Brand Header */}
        <View style={styles.brandHeader}>
          <View style={styles.brandBadge}>
            <Text style={styles.brandBadgeIcon}>🌿</Text>
          </View>
          <Text style={styles.brandTitle}>
            NutriScan<Text style={styles.brandTitleAccent}>AI</Text>
          </Text>
          <Text style={styles.brandTagline}>Intelligent Nutrition & Daily Energy</Text>
        </View>

        {/* Auth Form Card */}
        <View style={styles.formCard}>
          <Text style={styles.formTitle}>Welcome back</Text>
          <Text style={styles.formSubtitle}>
            Sign in to access your personalized nutrition dashboard
          </Text>

          {/* Error Banner */}
          {activeError && (
            <View style={styles.errorBanner} accessibilityRole="alert">
              <Text style={styles.errorIcon}>⚠️</Text>
              <Text style={styles.errorText}>{activeError}</Text>
            </View>
          )}

          {/* Storage Fallback Warning Banner */}
          {storageWarning && !activeError && (
            <View style={styles.warningBanner} accessibilityRole="alert">
              <Text style={styles.warningIcon}>ℹ️</Text>
              <Text style={styles.warningText}>{storageWarning}</Text>
            </View>
          )}

          {/* Email Field */}
          <View style={styles.inputGroup}>
            <Text style={styles.inputLabel}>EMAIL ADDRESS</Text>
            <TextInput
              style={styles.textInput}
              placeholder="alex@nutriscan.ai"
              placeholderTextColor={colors.text.muted}
              value={email}
              onChangeText={(text) => {
                setEmail(text);
                if (localValidationError) setLocalValidationError(null);
              }}
              autoCapitalize="none"
              keyboardType="email-address"
              autoComplete="email"
              editable={!isSubmitting}
              accessibilityLabel="Email input field"
            />
          </View>

          {/* Password Field */}
          <View style={styles.inputGroup}>
            <Text style={styles.inputLabel}>PASSWORD</Text>
            <View style={styles.passwordInputWrapper}>
              <TextInput
                style={[styles.textInput, styles.passwordInput]}
                placeholder="Enter your password"
                placeholderTextColor={colors.text.muted}
                value={password}
                onChangeText={(text) => {
                  setPassword(text);
                  if (localValidationError) setLocalValidationError(null);
                }}
                secureTextEntry={!showPassword}
                autoCapitalize="none"
                autoComplete="password"
                editable={!isSubmitting}
                accessibilityLabel="Password input field"
              />
              <Pressable
                onPress={() => setShowPassword(!showPassword)}
                style={styles.eyeToggle}
                accessibilityRole="button"
                accessibilityLabel={showPassword ? 'Hide password' : 'Show password'}
              >
                <Text style={styles.eyeToggleText}>{showPassword ? '🙈' : '👁️'}</Text>
              </Pressable>
            </View>
          </View>

          {/* Sign In Button */}
          <Button
            title={isSubmitting ? 'Signing In...' : 'Sign In'}
            onPress={handleLogin}
            variant="primary"
            fullWidth
            loading={isSubmitting}
            disabled={isSubmitting}
            style={styles.submitButton}
            accessibilityLabel="Sign in button"
          />

          {/* Navigation to Registration */}
          <View style={styles.footerRow}>
            <Text style={styles.footerPrompt}>Don't have an account?</Text>
            <Pressable
              onPress={onNavigateToRegister}
              disabled={isSubmitting}
              accessibilityRole="button"
              accessibilityLabel="Navigate to create account"
            >
              <Text style={styles.footerLink}> Create Account</Text>
            </Pressable>
          </View>

          {/* Divider */}
          <View style={styles.dividerRow}>
            <View style={styles.dividerLine} />
            <Text style={styles.dividerText}>OR</Text>
            <View style={styles.dividerLine} />
          </View>

          {/* Preview as Guest Button */}
          <Button
            title="Preview Dashboard as Guest"
            onPress={() => setGuestMode(true)}
            variant="outline"
            fullWidth
            disabled={isSubmitting}
            accessibilityLabel="Preview dashboard without signing in"
          />
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
};

const styles = StyleSheet.create({
  keyboardContainer: {
    flex: 1,
    backgroundColor: colors.background.main,
  },
  scrollContent: {
    flexGrow: 1,
    justifyContent: 'center',
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.xxl,
  },
  brandHeader: {
    alignItems: 'center',
    marginBottom: spacing.xl,
  },
  brandBadge: {
    width: 56,
    height: 56,
    borderRadius: radii.md,
    backgroundColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.sm,
    ...shadows.subtle,
  },
  brandBadgeIcon: {
    fontSize: 28,
  },
  brandTitle: {
    ...typography.h1,
    fontSize: 28,
    color: colors.primary.base,
    letterSpacing: -0.5,
  },
  brandTitleAccent: {
    color: colors.macros.protein.main,
  },
  brandTagline: {
    ...typography.caption,
    color: colors.text.secondary,
    marginTop: 4,
  },
  formCard: {
    backgroundColor: colors.background.card,
    borderRadius: radii.lg,
    padding: spacing.xl,
    borderWidth: 1,
    borderColor: colors.background.border,
    ...shadows.elevated,
  },
  formTitle: {
    ...typography.h2,
    color: colors.text.primary,
    marginBottom: 4,
  },
  formSubtitle: {
    ...typography.caption,
    color: colors.text.secondary,
    marginBottom: spacing.lg,
  },
  errorBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FEF2F2',
    borderWidth: 1,
    borderColor: '#FCA5A5',
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.lg,
  },
  errorIcon: {
    fontSize: 16,
    marginRight: spacing.sm,
  },
  errorText: {
    ...typography.caption,
    color: '#991B1B',
    fontWeight: '600',
    flex: 1,
  },
  warningBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFBEB',
    borderWidth: 1,
    borderColor: '#FCD34D',
    borderRadius: radii.md,
    padding: spacing.md,
    marginBottom: spacing.lg,
  },
  warningIcon: {
    fontSize: 16,
    marginRight: spacing.sm,
  },
  warningText: {
    ...typography.caption,
    color: '#92400E',
    fontWeight: '600',
    flex: 1,
  },
  inputGroup: {
    marginBottom: spacing.md,
  },
  inputLabel: {
    ...typography.micro,
    color: colors.text.secondary,
    fontWeight: '700',
    letterSpacing: 0.5,
    marginBottom: spacing.xs,
  },
  textInput: {
    backgroundColor: colors.background.main,
    borderWidth: 1,
    borderColor: colors.background.border,
    borderRadius: radii.md,
    paddingHorizontal: spacing.md,
    paddingVertical: Platform.OS === 'ios' ? spacing.md : spacing.sm + 2,
    fontSize: 15,
    color: colors.text.primary,
  },
  passwordInputWrapper: {
    position: 'relative',
    justifyContent: 'center',
  },
  passwordInput: {
    paddingRight: 48,
  },
  eyeToggle: {
    position: 'absolute',
    right: spacing.md,
    height: '100%',
    justifyContent: 'center',
  },
  eyeToggleText: {
    fontSize: 18,
  },
  submitButton: {
    marginTop: spacing.sm,
    marginBottom: spacing.lg,
  },
  footerRow: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  footerPrompt: {
    ...typography.callout,
    color: colors.text.secondary,
  },
  footerLink: {
    ...typography.callout,
    color: colors.primary.base,
    fontWeight: '700',
  },
  dividerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginVertical: spacing.md,
  },
  dividerLine: {
    flex: 1,
    height: 1,
    backgroundColor: colors.background.border,
  },
  dividerText: {
    ...typography.micro,
    color: colors.text.muted,
    paddingHorizontal: spacing.sm,
    fontWeight: '600',
  },
});
