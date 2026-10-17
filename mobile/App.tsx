/**
 * NutriScan AI - Main Application Entry Point
 *
 * Root container mounting the AuthProvider, session restoration,
 * conditional authentication navigation (Login / Register / Onboarding),
 * network retry handling, and the interactive Home Dashboard.
 */

import React, { useState } from 'react';
import { StatusBar } from 'expo-status-bar';
import {
  StyleSheet,
  View,
  Text,
  ActivityIndicator,
  SafeAreaView,
} from 'react-native';
import { AuthProvider, useAuth } from './src/context/AuthContext';
import { HomeScreen } from './src/screens/HomeScreen';
import { LoginScreen } from './src/screens/LoginScreen';
import { RegisterScreen } from './src/screens/RegisterScreen';
import { OnboardingScreen } from './src/screens/OnboardingScreen';
import { Button } from './src/components/Button';
import { colors } from './src/theme/colors';
import { radii, spacing } from './src/theme/spacing';
import { typography } from './src/theme/typography';

type AuthScreen = 'login' | 'register';

const MainAppContent: React.FC = () => {
  const {
    user,
    isGuestMode,
    isLoading,
    hasCompletedOnboarding,
    profileError,
    retryProfileLoad,
  } = useAuth();
  const [authScreen, setAuthScreen] = useState<AuthScreen>('login');

  // Loading state while restoring secure session from storage
  if (isLoading) {
    return (
      <SafeAreaView style={styles.splashContainer}>
        <View style={styles.splashCard}>
          <View style={styles.splashBrandBadge}>
            <Text style={styles.splashBadgeIcon}>🌿</Text>
          </View>
          <Text style={styles.splashTitle}>
            NutriScan<Text style={styles.splashTitleAi}>AI</Text>
          </Text>
          <Text style={styles.splashTagline}>Your intelligent nutrition companion</Text>
          <ActivityIndicator
            size="large"
            color={colors.primary.base}
            style={styles.splashSpinner}
          />
          <Text style={styles.splashLoadingText}>Restoring secure session...</Text>
        </View>
      </SafeAreaView>
    );
  }

  // Network / server connection error during session restore (Requirement 5)
  // Preserves user session without silent failure or fallback
  if (user && profileError && !isGuestMode) {
    return (
      <SafeAreaView style={styles.splashContainer}>
        <View style={styles.splashCard}>
          <View style={[styles.splashBrandBadge, { backgroundColor: '#FEF3C7' }]}>
            <Text style={styles.splashBadgeIcon}>📡</Text>
          </View>
          <Text style={styles.splashTitle}>Connection Error</Text>
          <Text
            style={[
              styles.splashTagline,
              { marginBottom: spacing.lg, textAlign: 'center', paddingHorizontal: spacing.md },
            ]}
          >
            {profileError}
          </Text>
          <Button
            title="Retry Connection"
            variant="primary"
            onPress={retryProfileLoad}
          />
        </View>
      </SafeAreaView>
    );
  }

  // Authenticated user routing
  if (user) {
    // If onboarding is not completed, route to OnboardingScreen
    if (!hasCompletedOnboarding && !isGuestMode) {
      return <OnboardingScreen />;
    }
    return <HomeScreen />;
  }

  // Guest preview mode
  if (isGuestMode) {
    return <HomeScreen />;
  }

  // Unauthenticated: render Login or Register screen
  if (authScreen === 'register') {
    return <RegisterScreen onNavigateToLogin={() => setAuthScreen('login')} />;
  }

  return <LoginScreen onNavigateToRegister={() => setAuthScreen('register')} />;
};

export default function App() {
  return (
    <AuthProvider>
      <View style={styles.rootContainer}>
        <StatusBar style="dark" />
        <MainAppContent />
      </View>
    </AuthProvider>
  );
}

const styles = StyleSheet.create({
  rootContainer: {
    flex: 1,
    backgroundColor: colors.background.main,
  },
  splashContainer: {
    flex: 1,
    backgroundColor: colors.background.main,
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.xl,
  },
  splashCard: {
    alignItems: 'center',
    justifyContent: 'center',
    maxWidth: 340,
  },
  splashBrandBadge: {
    width: 64,
    height: 64,
    borderRadius: radii.full,
    backgroundColor: colors.primary.soft,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.md,
  },
  splashBadgeIcon: {
    fontSize: 32,
  },
  splashTitle: {
    ...typography.headlineMedium,
    color: colors.text.primary,
    fontWeight: '800',
    letterSpacing: -0.5,
  },
  splashTitleAi: {
    color: colors.primary.base,
  },
  splashTagline: {
    ...typography.bodyMedium,
    color: colors.text.secondary,
    marginTop: spacing.xs,
  },
  splashSpinner: {
    marginTop: spacing.xl,
    marginBottom: spacing.md,
  },
  splashLoadingText: {
    ...typography.bodySmall,
    color: colors.text.muted,
    letterSpacing: 0.2,
  },
});
