/**
 * NutriScan AI - Main Application Entry Point
 *
 * Root container mounting the AuthProvider, session restoration,
 * conditional authentication navigation (Login / Register), and the
 * interactive Home Dashboard.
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
import { colors } from './src/theme/colors';
import { radii, spacing } from './src/theme/spacing';
import { typography } from './src/theme/typography';

type AuthScreen = 'login' | 'register';

const MainAppContent: React.FC = () => {
  const { user, isGuestMode, isLoading } = useAuth();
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

  // If user is authenticated or exploring in guest preview mode, show Dashboard
  if (user || isGuestMode) {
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
  },
  splashBrandBadge: {
    width: 64,
    height: 64,
    borderRadius: radii.full,
    backgroundColor: colors.primary.soft,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.md,
    borderWidth: 2,
    borderColor: colors.primary.base,
  },
  splashBadgeIcon: {
    fontSize: 32,
  },
  splashTitle: {
    ...typography.display,
    fontSize: 28,
    color: colors.primary.base,
    fontWeight: '800',
    letterSpacing: -0.5,
  },
  splashTitleAi: {
    color: colors.macros.protein.main,
  },
  splashTagline: {
    ...typography.caption,
    color: colors.text.secondary,
    marginTop: 4,
    marginBottom: spacing.xxl,
  },
  splashSpinner: {
    marginBottom: spacing.sm,
  },
  splashLoadingText: {
    ...typography.callout,
    color: colors.text.muted,
  },
});
