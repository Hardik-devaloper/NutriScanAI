/**
 * NutriScan AI - Home Dashboard Screen
 *
 * Premium Android nutrition & fitness dashboard:
 * - Brand header with warm off-white canvas and deep emerald styling
 * - Daily Energy & Macro progress (Calories, Protein, Carbs, Fats)
 * - Quick Actions (AI Camera Scan, Add Food, Barcode, AI Coach)
 * - Meal sections (Breakfast, Lunch, Dinner, Snacks) with live logging
 * - Interactive water intake tracker (+250ml, +500ml, decrement, reset)
 * - Daily movement & activity card
 * - State switcher to preview Normal, Empty, and Loading states
 * - Fully accessible with zero dead buttons.
 */

import React, { useState } from 'react';
import {
  View,
  Text,
  ScrollView,
  StyleSheet,
  SafeAreaView,
  StatusBar,
  Modal,
  Pressable,
  ActivityIndicator,
  Platform,
} from 'react-native';
import { colors } from '../theme/colors';
import { radii, spacing, layout, shadows } from '../theme/spacing';
import { typography } from '../theme/typography';
import {
  DailySummary,
  FoodItem,
  MealType,
  MealSectionData,
  DashboardMode,
  NavigationTab,
  calculateMealTotals,
} from '../types/nutrition';
import { SAMPLE_DAILY_SUMMARY, EMPTY_DAILY_SUMMARY } from '../data/sampleData';
import { MacroProgress } from '../components/MacroProgress';
import { MealCard } from '../components/MealCard';
import { WaterTracker } from '../components/WaterTracker';
import { ActivityCard } from '../components/ActivityCard';
import { QuickActions } from '../components/QuickActions';
import { AddFoodModal } from '../components/AddFoodModal';
import { StateSwitcher } from '../components/StateSwitcher';
import { BottomTabBar } from '../components/BottomTabBar';
import { Button } from '../components/Button';
import { useAuth } from '../context/AuthContext';

export const HomeScreen: React.FC = () => {
  const { user, logout, isGuestMode, setGuestMode, storageWarning } = useAuth();

  // Active daily summary state (starts with sample data)
  const [dailyData, setDailyData] = useState<DailySummary>(SAMPLE_DAILY_SUMMARY);
  const [dashboardMode, setDashboardMode] = useState<DashboardMode>('normal');
  const [activeTab, setActiveTab] = useState<NavigationTab>('home');

  const greetingName = user?.full_name
    ? user.full_name.trim().split(' ')[0]
    : isGuestMode
    ? 'Guest'
    : 'Alex';

  const avatarLetter = (
    user?.full_name ? user.full_name.trim().charAt(0) : isGuestMode ? 'G' : 'A'
  ).toUpperCase();

  // Modal states
  const [addFoodVisible, setAddFoodVisible] = useState(false);
  const [targetMealType, setTargetMealType] = useState<MealType>('breakfast');
  const [scannerPreviewVisible, setScannerPreviewVisible] = useState(false);
  const [scannerMode, setScannerMode] = useState<'camera' | 'barcode'>('camera');
  const [aiCoachVisible, setAiCoachVisible] = useState(false);
  const [aiPromptResponse, setAiPromptResponse] = useState<string | null>(null);

  // Recalculate daily totals whenever meals change using shared calculateMealTotals helper
  const recalculateDailyData = (updatedMeals: MealSectionData[], waterMl?: number, steps?: number): DailySummary => {
    const totals = calculateMealTotals(updatedMeals);

    return {
      ...dailyData,
      calories: {
        ...dailyData.calories,
        consumed: totals.calories,
      },
      protein: {
        ...dailyData.protein,
        current: totals.protein,
      },
      carbs: {
        ...dailyData.carbs,
        current: totals.carbs,
      },
      fat: {
        ...dailyData.fat,
        current: totals.fat,
      },
      water: {
        ...dailyData.water,
        consumedMl: waterMl !== undefined ? waterMl : dailyData.water.consumedMl,
      },
      activity: {
        ...dailyData.activity,
        steps: steps !== undefined ? steps : dailyData.activity.steps,
      },
      meals: updatedMeals,
    };
  };

  // Add food handler
  const handleAddFood = (mealType: MealType, newFood: FoodItem) => {
    const updatedMeals = dailyData.meals.map((meal) => {
      if (meal.type === mealType) {
        return {
          ...meal,
          items: [...meal.items, newFood],
        };
      }
      return meal;
    });

    setDailyData(recalculateDailyData(updatedMeals));
  };

  // Remove food handler
  const handleRemoveFood = (mealType: MealType, foodId: string) => {
    const updatedMeals = dailyData.meals.map((meal) => {
      if (meal.type === mealType) {
        return {
          ...meal,
          items: meal.items.filter((item) => item.id !== foodId),
        };
      }
      return meal;
    });

    setDailyData(recalculateDailyData(updatedMeals));
  };

  // Water handlers
  const handleAddWater = (deltaMl: number) => {
    const newAmount = Math.max(0, dailyData.water.consumedMl + deltaMl);
    setDailyData({
      ...dailyData,
      water: {
        ...dailyData.water,
        consumedMl: newAmount,
      },
    });
  };

  const handleResetWater = () => {
    setDailyData({
      ...dailyData,
      water: {
        ...dailyData.water,
        consumedMl: 0,
      },
    });
  };

  // Activity handler
  const handleAddSteps = (stepsToAdd: number) => {
    setDailyData({
      ...dailyData,
      activity: {
        ...dailyData.activity,
        steps: dailyData.activity.steps + stepsToAdd,
        burnedCalories: dailyData.activity.burnedCalories + Math.round(stepsToAdd * 0.04),
      },
      calories: {
        ...dailyData.calories,
        burned: dailyData.calories.burned + Math.round(stepsToAdd * 0.04),
      },
    });
  };

  // State switcher handlers
  const handleSelectMode = (mode: DashboardMode) => {
    setDashboardMode(mode);
    if (mode === 'normal') {
      setDailyData(SAMPLE_DAILY_SUMMARY);
    } else if (mode === 'empty') {
      setDailyData(EMPTY_DAILY_SUMMARY);
    }
  };

  const handleResetData = () => {
    setDashboardMode('normal');
    setDailyData(SAMPLE_DAILY_SUMMARY);
  };

  // Open Add Food modal with target meal
  const openAddFoodForMeal = (mealType: MealType) => {
    setTargetMealType(mealType);
    setAddFoodVisible(true);
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar barStyle="dark-content" backgroundColor={colors.background.main} />

      {/* Screen Container */}
      <View style={styles.mainWrapper}>
        <ScrollView
          showsVerticalScrollIndicator={false}
          contentContainerStyle={styles.scrollContainer}
        >
          {/* Header & Brand Identity */}
          <View style={styles.headerRow}>
            <View>
              <View style={styles.brandRow}>
                <View style={styles.brandBadge}>
                  <Text style={styles.brandBadgeIcon}>🌿</Text>
                </View>
                <Text style={styles.brandName}>NutriScan<Text style={styles.brandAi}>AI</Text></Text>
              </View>
              <Text style={styles.greetingText}>Good morning, {greetingName}</Text>
              <Text style={styles.dateSubtext}>{dailyData.date}</Text>
            </View>

            {/* Quick Profile / Settings Bubble */}
            <Pressable
              onPress={() => setActiveTab('profile')}
              style={({ pressed }) => [
                styles.profileAvatar,
                pressed && styles.profileAvatarPressed,
              ]}
              accessibilityRole="button"
              accessibilityLabel="View profile"
            >
              <Text style={styles.profileAvatarText}>{avatarLetter}</Text>
            </Pressable>
          </View>

          {/* Sample Data Notice & State Switcher */}
          <StateSwitcher
            currentMode={dashboardMode}
            onSelectMode={handleSelectMode}
            onResetData={handleResetData}
          />

          {/* Render Tab Content */}
          {activeTab === 'home' && (
            <>
              {dashboardMode === 'loading' ? (
                /* Loading Skeleton Simulation */
                <View style={styles.loadingContainer}>
                  <ActivityIndicator size="large" color={colors.primary.base} />
                  <Text style={styles.loadingText}>Syncing daily nutrition targets...</Text>
                  <Text style={styles.loadingSubtext}>Fetching macro goals and meal history</Text>
                </View>
              ) : (
                <>
                  {/* Quick Logging & AI Action Grid */}
                  <QuickActions
                    onScanFood={() => {
                      setScannerMode('camera');
                      setScannerPreviewVisible(true);
                    }}
                    onAddFood={() => openAddFoodForMeal('breakfast')}
                    onBarcodeScan={() => {
                      setScannerMode('barcode');
                      setScannerPreviewVisible(true);
                    }}
                    onOpenAssistant={() => {
                      setAiPromptResponse(null);
                      setAiCoachVisible(true);
                    }}
                  />

                  {/* Daily Macro Progress Summary */}
                  <MacroProgress
                    calories={dailyData.calories}
                    protein={dailyData.protein}
                    carbs={dailyData.carbs}
                    fat={dailyData.fat}
                    streakDays={dailyData.streakDays}
                  />

                  {/* Meal Cards Section */}
                  <View style={styles.sectionHeaderRow}>
                    <Text style={styles.sectionTitle}>Today's Meals</Text>
                    <Pressable
                      onPress={() => openAddFoodForMeal('breakfast')}
                      hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
                      accessibilityRole="button"
                      accessibilityLabel="Add food to meal"
                    >
                      <Text style={styles.quickAddText}>＋ Add Food</Text>
                    </Pressable>
                  </View>

                  {dailyData.meals.map((meal) => (
                    <MealCard
                      key={meal.type}
                      meal={meal}
                      onAddFood={openAddFoodForMeal}
                      onRemoveFood={handleRemoveFood}
                    />
                  ))}

                  {/* Hydration Card */}
                  <WaterTracker
                    water={dailyData.water}
                    onAddWater={handleAddWater}
                    onResetWater={handleResetWater}
                  />

                  {/* Daily Activity Card */}
                  <ActivityCard
                    activity={dailyData.activity}
                    onAddSteps={handleAddSteps}
                  />
                </>
              )}
            </>
          )}

          {/* Placeholder for Food Diary tab */}
          {activeTab === 'food' && (
            <View style={styles.tabPlaceholderContainer}>
              <Text style={styles.tabPlaceholderIcon}>🥗</Text>
              <Text style={styles.tabPlaceholderTitle}>Food Diary & History</Text>
              <Text style={styles.tabPlaceholderDesc}>
                Detailed meal-by-meal timeline and micronutrient breakdown.
              </Text>
              <Button
                title="Return to Dashboard"
                variant="primary"
                onPress={() => setActiveTab('home')}
                style={{ marginTop: spacing.lg }}
              />
            </View>
          )}

          {/* Placeholder for Workouts tab */}
          {activeTab === 'workouts' && (
            <View style={styles.tabPlaceholderContainer}>
              <Text style={styles.tabPlaceholderIcon}>⚡</Text>
              <Text style={styles.tabPlaceholderTitle}>Workouts & Movement</Text>
              <Text style={styles.tabPlaceholderDesc}>
                Track strength training, cardio routines, and daily energy expenditure.
              </Text>
              <Button
                title="Return to Dashboard"
                variant="primary"
                onPress={() => setActiveTab('home')}
                style={{ marginTop: spacing.lg }}
              />
            </View>
          )}

          {/* User Profile & Account Management Tab */}
          {activeTab === 'profile' && (
            <View style={styles.profileContainer}>
              {/* Profile Card */}
              <View style={styles.profileCard}>
                <View style={styles.profileAvatarLarge}>
                  <Text style={styles.profileAvatarLargeText}>{avatarLetter}</Text>
                </View>
                <Text style={styles.profileName}>
                  {user?.full_name || (isGuestMode ? 'Guest Explorer' : 'Alex Morgan')}
                </Text>
                <Text style={styles.profileEmail}>
                  {user?.email || (isGuestMode ? 'guest@nutriscan.local' : 'alex.morgan@example.com')}
                </Text>

                <View style={styles.profileBadgeRow}>
                  <View
                    style={[
                      styles.statusBadge,
                      isGuestMode ? styles.statusBadgeGuest : styles.statusBadgeActive,
                    ]}
                  >
                    <Text
                      style={[
                        styles.statusBadgeText,
                        isGuestMode
                          ? styles.statusBadgeGuestText
                          : styles.statusBadgeActiveText,
                      ]}
                    >
                      {isGuestMode
                        ? 'Guest Preview'
                        : user?.is_active
                        ? 'Active Member'
                        : 'Verified Member'}
                    </Text>
                  </View>
                </View>
              </View>

              {/* Account Details */}
              <View style={styles.profileDetailsCard}>
                <Text style={styles.profileDetailsTitle}>Account & Health Profile</Text>

                <View style={styles.profileDetailRow}>
                  <Text style={styles.profileDetailLabel}>Session Status</Text>
                  <Text style={styles.profileDetailValue}>
                    {user
                      ? storageWarning
                        ? 'Temporary (Volatile)'
                        : 'Hardware Secured (Keystore)'
                      : 'Guest Mode'}
                  </Text>
                </View>

                {storageWarning && (
                  <View style={styles.profileWarningBanner}>
                    <Text style={styles.profileWarningText}>
                      ⚠️ {storageWarning}
                    </Text>
                  </View>
                )}

                <View style={styles.profileDetailDivider} />

                <View style={styles.profileDetailRow}>
                  <Text style={styles.profileDetailLabel}>Daily Target</Text>
                  <Text style={styles.profileDetailValue}>
                    {dailyData.calories.target.toLocaleString()} kcal
                  </Text>
                </View>

                <View style={styles.profileDetailDivider} />

                <View style={styles.profileDetailRow}>
                  <Text style={styles.profileDetailLabel}>Streak</Text>
                  <Text style={styles.profileDetailValue}>
                    {dailyData.streakDays} days active 🔥
                  </Text>
                </View>
              </View>

              {/* Action Buttons */}
              <View style={styles.profileActions}>
                <Button
                  title="Return to Dashboard"
                  variant="primary"
                  fullWidth
                  onPress={() => setActiveTab('home')}
                  style={{ marginBottom: spacing.md }}
                />

                {user ? (
                  <Button
                    title="Log Out"
                    variant="danger"
                    fullWidth
                    onPress={async () => {
                      await logout();
                    }}
                    accessibilityLabel="Log out of account"
                  />
                ) : (
                  <Button
                    title="Sign In or Register"
                    variant="outline"
                    fullWidth
                    onPress={() => {
                      setGuestMode(false);
                    }}
                    accessibilityLabel="Sign in or register an account"
                  />
                )}
              </View>
            </View>
          )}
        </ScrollView>

        {/* Bottom Tab Bar */}
        <BottomTabBar
          activeTab={activeTab}
          onTabSelect={(tab) => setActiveTab(tab)}
        />
      </View>

      {/* Add Food Interactive Modal */}
      <AddFoodModal
        visible={addFoodVisible}
        initialMealType={targetMealType}
        onClose={() => setAddFoodVisible(false)}
        onAddFood={handleAddFood}
      />

      {/* Scanner Feature Preview Modal */}
      <Modal
        visible={scannerPreviewVisible}
        animationType="fade"
        transparent={true}
        onRequestClose={() => setScannerPreviewVisible(false)}
      >
        <View style={styles.dialogOverlay}>
          <View style={styles.dialogCard}>
            <Text style={styles.dialogEmoji}>
              {scannerMode === 'camera' ? '📷' : '🏷️'}
            </Text>
            <Text style={styles.dialogTitle}>
              {scannerMode === 'camera' ? 'AI Food Camera Scanner' : 'Barcode Package Scanner'}
            </Text>
            <Text style={styles.dialogDescription}>
              {scannerMode === 'camera'
                ? 'NutriScan AI uses camera vision to automatically recognize dishes, detect ingredients, and estimate nutritional portions.'
                : 'Instantly retrieve certified nutrition facts, serving sizes, and allergy flags from food packaging barcodes.'}
            </Text>
            <View style={styles.dialogStatusBox}>
              <Text style={styles.dialogStatusTitle}>Engine Status</Text>
              <Text style={styles.dialogStatusText}>
                ✓ Camera subsystem ready for Phase 3B integration
              </Text>
            </View>
            <Button
              title="Close Preview"
              variant="primary"
              fullWidth
              onPress={() => setScannerPreviewVisible(false)}
            />
          </View>
        </View>
      </Modal>

      {/* AI Coach Assistant Modal */}
      <Modal
        visible={aiCoachVisible}
        animationType="slide"
        transparent={true}
        onRequestClose={() => setAiCoachVisible(false)}
      >
        <View style={styles.dialogOverlay}>
          <View style={styles.dialogCard}>
            <Text style={styles.dialogEmoji}>✨</Text>
            <Text style={styles.dialogTitle}>NutriScan AI Coach</Text>
            <Text style={styles.dialogDescription}>
              Personalized guidance aligned with your daily macro targets.
            </Text>

            <View style={styles.promptsList}>
              <Pressable
                onPress={() =>
                  setAiPromptResponse(
                    'Based on your remaining 38g protein target, a post-workout Greek yogurt bowl (17g) or 150g grilled chicken breast (45g) would complete your goal.'
                  )
                }
                style={styles.promptItem}
              >
                <Text style={styles.promptText}>💡 "How should I hit my remaining protein?"</Text>
              </Pressable>

              <Pressable
                onPress={() =>
                  setAiPromptResponse(
                    'Great hydration pace! At 1,750 ml you have 750 ml remaining. 3 more glasses before 8 PM keeps your digestion optimal.'
                  )
                }
                style={styles.promptItem}
              >
                <Text style={styles.promptText}>💧 "Is my water intake on track today?"</Text>
              </Pressable>
            </View>

            {aiPromptResponse && (
              <View style={styles.aiResponseBox}>
                <Text style={styles.aiResponseHeader}>NutriScan Coach Answer:</Text>
                <Text style={styles.aiResponseContent}>{aiPromptResponse}</Text>
              </View>
            )}

            <Button
              title="Close"
              variant="outline"
              fullWidth
              style={{ marginTop: spacing.md }}
              onPress={() => setAiCoachVisible(false)}
            />
          </View>
        </View>
      </Modal>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background.main,
    paddingTop: Platform.OS === 'android' ? 28 : 0,
  },
  mainWrapper: {
    flex: 1,
    backgroundColor: colors.background.main,
  },
  scrollContainer: {
    paddingHorizontal: layout.screenPadding,
    paddingTop: spacing.sm,
    paddingBottom: spacing.xxxl,
    maxWidth: layout.maxContentWidth,
    alignSelf: 'center',
    width: '100%',
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: spacing.md,
  },
  brandRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 4,
  },
  brandBadge: {
    width: 26,
    height: 26,
    borderRadius: radii.sm,
    backgroundColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 6,
  },
  brandBadgeIcon: {
    fontSize: 14,
  },
  brandName: {
    ...typography.h3,
    color: colors.primary.base,
    fontWeight: '800',
    letterSpacing: -0.3,
  },
  brandAi: {
    color: colors.macros.protein.main,
  },
  greetingText: {
    ...typography.h1,
    color: colors.text.primary,
  },
  dateSubtext: {
    ...typography.caption,
    color: colors.text.muted,
    marginTop: 2,
  },
  profileAvatar: {
    width: 44,
    height: 44,
    borderRadius: radii.full,
    backgroundColor: colors.primary.soft,
    borderWidth: 2,
    borderColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
  },
  profileAvatarPressed: {
    opacity: 0.8,
  },
  profileAvatarText: {
    ...typography.h3,
    color: colors.primary.base,
    fontWeight: '700',
  },
  sectionHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: spacing.md,
    marginBottom: spacing.sm,
  },
  sectionTitle: {
    ...typography.h2,
    color: colors.text.primary,
  },
  quickAddText: {
    ...typography.bodyMedium,
    color: colors.primary.base,
    fontWeight: '700',
  },
  loadingContainer: {
    paddingVertical: spacing.huge,
    alignItems: 'center',
    justifyContent: 'center',
  },
  loadingText: {
    ...typography.h3,
    color: colors.primary.base,
    marginTop: spacing.md,
  },
  loadingSubtext: {
    ...typography.caption,
    color: colors.text.muted,
    marginTop: 4,
  },
  tabPlaceholderContainer: {
    paddingVertical: spacing.huge,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.background.card,
    borderRadius: radii.lg,
    paddingHorizontal: spacing.lg,
    borderWidth: 1,
    borderColor: colors.background.border,
    marginTop: spacing.md,
  },
  tabPlaceholderIcon: {
    fontSize: 48,
    marginBottom: spacing.md,
  },
  tabPlaceholderTitle: {
    ...typography.h2,
    color: colors.text.primary,
    textAlign: 'center',
  },
  tabPlaceholderDesc: {
    ...typography.body,
    color: colors.text.muted,
    textAlign: 'center',
    marginTop: spacing.xs,
    maxWidth: 280,
  },
  dialogOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.55)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.lg,
  },
  dialogCard: {
    width: '100%',
    maxWidth: 400,
    backgroundColor: colors.background.card,
    borderRadius: radii.xl,
    padding: spacing.xl,
    alignItems: 'center',
    ...shadows.elevated,
  },
  dialogEmoji: {
    fontSize: 36,
    marginBottom: spacing.sm,
  },
  dialogTitle: {
    ...typography.h2,
    color: colors.text.primary,
    textAlign: 'center',
    marginBottom: spacing.xs,
  },
  dialogDescription: {
    ...typography.body,
    color: colors.text.secondary,
    textAlign: 'center',
    marginBottom: spacing.md,
  },
  dialogStatusBox: {
    width: '100%',
    backgroundColor: colors.background.subtle,
    borderRadius: radii.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.background.border,
    marginBottom: spacing.lg,
  },
  dialogStatusTitle: {
    ...typography.caption,
    color: colors.primary.base,
    fontWeight: '700',
    marginBottom: 2,
  },
  dialogStatusText: {
    ...typography.caption,
    color: colors.text.secondary,
  },
  promptsList: {
    width: '100%',
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  promptItem: {
    backgroundColor: colors.background.subtle,
    padding: spacing.md,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.background.border,
  },
  promptText: {
    ...typography.callout,
    color: colors.primary.base,
    fontWeight: '600',
  },
  aiResponseBox: {
    width: '100%',
    backgroundColor: colors.primary.soft,
    borderRadius: radii.md,
    padding: spacing.md,
    borderLeftWidth: 4,
    borderLeftColor: colors.primary.base,
    marginBottom: spacing.sm,
  },
  aiResponseHeader: {
    ...typography.caption,
    color: colors.primary.dark,
    fontWeight: '700',
    marginBottom: 4,
  },
  aiResponseContent: {
    ...typography.callout,
    color: colors.text.primary,
    lineHeight: 20,
  },
  profileContainer: {
    width: '100%',
    marginTop: spacing.md,
    gap: spacing.lg,
  },
  profileCard: {
    backgroundColor: colors.background.card,
    borderRadius: radii.xl,
    padding: spacing.xl,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.background.border,
    ...shadows.subtle,
  },
  profileAvatarLarge: {
    width: 72,
    height: 72,
    borderRadius: radii.full,
    backgroundColor: colors.primary.soft,
    borderWidth: 2.5,
    borderColor: colors.primary.base,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.md,
  },
  profileAvatarLargeText: {
    ...typography.h1,
    color: colors.primary.base,
    fontWeight: '800',
  },
  profileName: {
    ...typography.h2,
    color: colors.text.primary,
    textAlign: 'center',
    marginBottom: 4,
  },
  profileEmail: {
    ...typography.callout,
    color: colors.text.secondary,
    textAlign: 'center',
    marginBottom: spacing.md,
  },
  profileBadgeRow: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  statusBadge: {
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.xs,
    borderRadius: radii.full,
  },
  statusBadgeText: {
    ...typography.caption,
    fontWeight: '700',
  },
  statusBadgeActive: {
    backgroundColor: colors.primary.soft,
  },
  statusBadgeActiveText: {
    color: colors.primary.dark,
  },
  statusBadgeGuest: {
    backgroundColor: colors.background.subtle,
  },
  statusBadgeGuestText: {
    color: colors.text.secondary,
  },
  profileDetailsCard: {
    backgroundColor: colors.background.card,
    borderRadius: radii.xl,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.background.border,
    ...shadows.subtle,
  },
  profileDetailsTitle: {
    ...typography.h3,
    color: colors.text.primary,
    marginBottom: spacing.md,
  },
  profileDetailRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: spacing.xs + 2,
  },
  profileDetailLabel: {
    ...typography.body,
    color: colors.text.secondary,
  },
  profileDetailValue: {
    ...typography.callout,
    color: colors.text.primary,
    fontWeight: '600',
  },
  profileDetailDivider: {
    height: 1,
    backgroundColor: colors.background.border,
    marginVertical: spacing.xs,
  },
  profileActions: {
    width: '100%',
    marginTop: spacing.xs,
    marginBottom: spacing.xl,
  },
  profileWarningBanner: {
    backgroundColor: '#FFFBEB',
    borderWidth: 1,
    borderColor: '#FCD34D',
    borderRadius: radii.md,
    padding: spacing.sm + 2,
    marginVertical: spacing.xs,
  },
  profileWarningText: {
    ...typography.caption,
    color: '#92400E',
    fontWeight: '600',
    lineHeight: 18,
  },
});
