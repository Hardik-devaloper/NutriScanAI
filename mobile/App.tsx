/**
 * NutriScan AI - Main Application Entry Point
 *
 * Root container mounting the Phase 3A Premium Mobile UI Foundation
 * and interactive Home Dashboard.
 */

import React from 'react';
import { StatusBar } from 'expo-status-bar';
import { StyleSheet, View } from 'react-native';
import { HomeScreen } from './src/screens/HomeScreen';
import { colors } from './src/theme/colors';

export default function App() {
  return (
    <View style={styles.rootContainer}>
      <StatusBar style="dark" />
      <HomeScreen />
    </View>
  );
}

const styles = StyleSheet.create({
  rootContainer: {
    flex: 1,
    backgroundColor: colors.background.main,
  },
});
