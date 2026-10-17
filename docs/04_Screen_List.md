# NutriScan AI — Screen List

## Document Purpose

This document defines the complete screen architecture for NutriScan AI.

It specifies:
- Screen name
- Purpose
- Entry point
- Main UI elements
- User actions
- Navigation
- Required data
- Loading, empty and error states
- Permissions where applicable
- Security considerations

This document is an architecture document.
No production implementation is defined here.

---

# 1. Application Entry & Authentication

## 1.1 Splash Screen

### Purpose
Display NutriScan AI branding while the application initializes.

### Entry Point
Application launch.

### UI Elements
- NutriScan AI logo
- App name
- Loading indicator

### Actions
No user action required.

### Logic
Check:
- Whether user is logged in
- Whether session is valid
- Whether onboarding is completed

### Navigation
- New user → Welcome Screen
- Existing unauthenticated user → Login Screen
- Existing authenticated user → Home Screen
- Authenticated user with incomplete onboarding → Onboarding

### States
- Loading
- Initialization error

---

# 2. Welcome Screen

## Purpose
Introduce NutriScan AI to a new user.

### Entry Point
Splash Screen.

### UI Elements
- NutriScan AI branding
- Short product description
- Get Started button
- Login button

### Actions
- Get Started → Register
- Login → Login

---

# 3. Authentication Screens

## 3.1 Register Screen

### Purpose
Create a NutriScan AI account.

### UI Elements
- Name
- Email
- Password
- Confirm password
- Register button
- Login link

### Validation
- Required fields
- Valid email
- Password requirements
- Password confirmation
- Duplicate account handling

### Actions
- Register
- Navigate to Login
- Retry after error

### Navigation
Successful registration → Onboarding

### States
- Loading
- Validation error
- Registration error
- Success

---

## 3.2 Login Screen

### Purpose
Allow existing users to access their account.

### UI Elements
- Email
- Password
- Login button
- Forgot Password
- Register link

### Actions
- Login
- Forgot password
- Register

### Navigation
Successful login:
- Completed onboarding → Home
- Incomplete onboarding → Onboarding

### States
- Loading
- Invalid credentials
- Network error
- Session error

---

## 3.3 Forgot Password Screen

### Purpose
Allow the user to request password recovery.

### UI Elements
- Email
- Send reset link/button
- Back to login

### States
- Loading
- Invalid email
- Email sent
- Server error

---

## 3.4 Reset Password Screen

### Purpose
Allow the user to create a new password.

### UI Elements
- New password
- Confirm password
- Reset password button

### Validation
- Password requirements
- Password confirmation

### Navigation
Successful reset → Login

---

# 4. Onboarding Screens

Onboarding collects the information required to personalize NutriScan AI.

---

## 4.1 Basic Profile Screen

### Purpose
Collect basic personal information.

### Data
- Name
- Age
- Country
- Language

### Actions
- Continue
- Back

### Validation
Required information must be valid.

---

## 4.2 Body Information Screen

### Purpose
Collect body information for personalization.

### Data
- Height
- Weight
- Gender

### Actions
- Continue
- Back

### Validation
Values must be valid and within reasonable ranges.

---

## 4.3 Activity Level Screen

### Purpose
Understand the user's normal activity level.

### Options
- Sedentary
- Lightly active
- Moderately active
- Very active
- Extremely active

### Actions
- Select activity level
- Continue
- Back

---

## 4.4 Diet Preference Screen

### Purpose
Understand the user's dietary preference.

### Options
- Vegetarian
- Vegan
- Eggitarian
- Non-vegetarian
- Jain
- Other

### Actions
- Select preference
- Continue
- Back

---

## 4.5 Allergies Screen

### Purpose
Record food allergies and sensitivities provided by the user.

### UI Elements
- Allergy selection
- Add custom allergy
- Continue
- Skip if allowed

### Important
Allergy information must be treated as safety-sensitive personalization data.

The application must not assume that an unlisted allergy does not exist.

---

## 4.6 Health Information Screen

### Purpose
Allow users to provide health conditions relevant to food recommendations.

### UI Elements
- Health condition selection/input
- Continue
- Back

### Important
NutriScan AI should use this information for personalization and safety-oriented recommendations.

It must not claim to diagnose, treat, cure, or replace professional medical advice.

---

## 4.7 Goal Screen

### Purpose
Understand the user's main health/fitness goal.

### Options
- Weight loss
- Muscle gain
- Weight maintenance
- Healthy lifestyle

### Actions
- Select goal
- Continue
- Back

---

## 4.8 Budget Screen

### Purpose
Understand the user's food budget preference.

### Data
- Daily budget
- Weekly budget

### Actions
- Enter budget
- Continue
- Back

### Important
Budget recommendations must not claim exact local prices unless reliable price data is available.

---

## 4.9 Food Preferences Screen

### Purpose
Capture food preferences for better recommendations.

### Data
- Preferred cuisines
- Spice preference
- Meal preferences
- Food likes
- Food dislikes

### Actions
- Select preferences
- Continue
- Back

---

## 4.10 Onboarding Complete Screen

### Purpose
Confirm that personalization setup is complete.

### UI Elements
- Completion message
- Continue to NutriScan AI button

### Navigation
Continue → Home

---

# 5. Home Dashboard

## Purpose
Main application dashboard.

### Entry Point
Successful authentication/onboarding.

### Main UI

#### Nutrition Summary
- Calories
- Protein
- Carbohydrates
- Fat
- Water
- Daily progress

#### Quick Actions
- Scan Food
- AI Assistant
- Add Food
- Barcode Scan
- Recipes
- Meal Planner

#### Additional Navigation
- Grocery
- Pantry
- Restaurant
- Fitness
- Family
- Reports

### Actions
User can navigate to all major product modules.

### Data
Dashboard values must come from the user's actual data/database.

Permanent fake/demo values must not be used in production.

### States
- Loading
- Empty day
- Normal dashboard
- Network error
- Partial data

---

# 6. Food Diary

## 6.1 Food Diary Screen

### Purpose
Display the user's daily food intake.

### Sections
- Breakfast
- Lunch
- Dinner
- Snacks

### UI Elements
- Food entries
- Calories
- Protein
- Carbohydrates
- Fat
- Fiber
- Sugar
- Sodium
- Daily totals

### Actions
- Add food
- Edit food
- Delete food
- View food details

---

## 6.2 Add Food Screen

### Purpose
Add food manually or through supported scanning workflows.

### Options
- Search food
- Scan food
- Barcode scan
- Select meal
- Enter quantity/portion

### Actions
- Add to diary
- Cancel

---

## 6.3 Food Detail Screen

### Purpose
Display nutrition information for a selected food.

### UI Elements
- Food name
- Portion
- Calories
- Protein
- Carbohydrates
- Fat
- Fiber
- Sugar
- Sodium
- Other available nutrition information
- Personal recommendation

### Actions
- Add to diary
- Change portion
- Save/cancel

---

# 7. AI Food Scanner

## 7.1 Food Scanner Camera Screen

### Purpose
Capture a food image.

### UI Elements
- Camera preview
- Capture button
- Gallery button
- Permission message

### Permissions
Camera permission is required.

### Actions
- Capture image
- Select image from gallery
- Cancel

### States
- Camera permission granted
- Camera permission denied
- Camera unavailable
- Loading

---

## 7.2 Image Preview Screen

### Purpose
Allow the user to verify the captured image before scanning.

### UI Elements
- Image preview
- Retake
- Select another image
- Scan button

### Actions
- Scan
- Retake
- Cancel

---

## 7.3 Food Recognition Loading Screen

### Purpose
Show that the food image is being processed.

### UI Elements
- Progress/loading indicator
- Short processing message

### States
- Processing
- Success
- AI unavailable
- Network error
- Invalid image

---

## 7.4 Food Recognition Result Screen

### Purpose
Display the food identified by AI.

### UI Elements
- Food name
- Confidence indicator
- Possible multiple food items
- User correction option

### Important
Food recognition is not guaranteed to be 100% accurate.

The user must be able to correct the recognized food.

### Actions
- Confirm
- Correct food
- Continue to nutrition

---

# 8. Nutrition Result Screen

## Purpose
Display nutrition information for the recognized food.

### UI Elements
- Food name
- Portion/serving
- Calories
- Protein
- Carbohydrates
- Fat
- Fiber
- Sugar
- Sodium
- Available vitamins/minerals
- Nutrition source/status where applicable

### Actions
- Change portion
- Add to diary
- View recommendation

### Important
Nutrition values should come from reliable nutrition data where available.

The AI must not invent nutrition values.

---

# 9. Personalized Food Recommendation

## Purpose
Explain whether the food fits the user's current context.

### Context Used
- User profile
- Diet
- Allergies
- Goal
- Today's intake
- Budget where relevant

### UI Elements
- Personal fit
- Recommendation
- Reason
- Warnings where applicable
- Alternative suggestions

### Actions
- Add to diary
- Choose alternative
- Ask AI

### Safety
No diagnosis or disease-treatment claims.

---

# 10. AI Assistant

## 10.1 AI Chat Screen

### Purpose
Allow users to ask nutrition, food, meal, recipe, grocery, and related questions.

### UI Elements
- Chat history
- Message input
- Send button
- Suggested questions
- Loading indicator

### Actions
- Send message
- Continue conversation
- Start new conversation

### States
- AI responding
- AI unavailable
- Network error
- Empty conversation

---

## 10.2 AI Personal Context

The AI assistant may use relevant user-provided context such as:

- Goal
- Diet
- Allergies
- Profile
- Today's food
- Previous meals
- Food preferences
- Pantry information
- Budget

### Important
Only information necessary for the task should be used.

Sensitive information must be handled securely.

---

# 11. What Can I Eat Now?

## Purpose
Provide context-aware food suggestions.

### Factors
- Current time
- Meals already consumed
- Remaining nutrition targets
- Goal
- Diet
- Allergies
- Pantry
- Budget

### UI Elements
- Recommended foods
- Recommended meals
- Reason
- Nutrition information
- Alternatives

### Explain Why
Every recommendation should be able to explain why it was suggested.

---

# 12. Recipe Module

## 12.1 Recipe Home Screen

### Purpose
Display recipe options.

### Sections
- Recommended recipes
- Quick recipes
- Goal-based recipes
- Pantry recipes
- Saved recipes

### Actions
- Open recipe
- Generate recipe
- Save recipe

---

## 12.2 AI Recipe Generator Screen

### Inputs
- Available ingredients
- Desired meal
- Dietary preference
- Goal
- Preferences

### Output
- Recipe name
- Ingredients
- Steps
- Cooking time
- Difficulty
- Nutrition information

### Actions
- Generate
- Regenerate
- Save
- Add ingredients to grocery list

---

## 12.3 Recipe Detail Screen

### UI Elements
- Recipe name
- Ingredients
- Quantity
- Preparation steps
- Cooking time
- Difficulty
- Nutrition

### Actions
- Save
- Add ingredients to grocery
- Generate another version

---

# 13. Meal Planner

## 13.1 Meal Planner Screen

### Purpose
Create daily and weekly meal plans.

### Views
- Daily
- Weekly

### Data
- Breakfast
- Lunch
- Dinner
- Snacks

### Actions
- Generate plan
- Replace meal
- View recipe
- Add ingredients to grocery

---

## 13.2 Budget Meal Planner

### Purpose
Create meal plans within the user's selected budget.

### Inputs
- Daily/weekly budget
- Diet
- Goal
- Preferences

### Output
- Meals
- Estimated budget information when reliable data exists
- Grocery requirements

### Important
Exact local prices must not be presented unless reliable price data is available.

---

# 14. Grocery Module

## 14.1 Grocery List Screen

### Purpose
Manage the user's grocery requirements.

### Data
- Item
- Quantity
- Category
- Purchased status

### Actions
- Add item
- Edit item
- Delete item
- Mark purchased

---

## 14.2 Smart Grocery Planner

### Flow

Meal Plan
→ Recipes
→ Ingredients
→ Grocery List

### Actions
- Generate grocery list
- Edit quantities
- Add/remove items
- Mark purchased

---

# 15. Pantry Module

## 15.1 Pantry Screen

### Purpose
Track ingredients available at home.

### Data
- Ingredient
- Quantity
- Category
- Expiry date

### Actions
- Add item
- Edit item
- Delete item
- Update quantity

### States
- Empty pantry
- Normal pantry
- Low stock
- Expiring soon

---

## 15.2 Pantry Intelligence Screen

### Features
- Pantry → Recipe
- Expiry → Recipe
- Leftover → Recipe
- Low-stock identification
- Waste reduction suggestions

### Actions
- Generate recipe
- Add missing ingredients to grocery

---

# 16. Barcode Scanner

## 16.1 Barcode Scanner Screen

### Purpose
Scan packaged food products.

### UI Elements
- Camera preview
- Barcode scanning area
- Scan result

### Permission
Camera permission required.

### Flow

Barcode
→ Product Lookup
→ Product Information
→ Nutrition/Ingredients
→ Personalized Recommendation

---

## 16.2 Product Detail Screen

### Information
- Product name
- Brand
- Ingredients
- Nutrition
- Allergens where available
- Additives/preservatives where available
- Health-related information where supported
- Personalized recommendation

### Important
If the product cannot be found:

Display:
"Product not found"

Do not invent product information.

---

# 17. Restaurant Mode

## 17.1 Restaurant Menu Scanner

### Purpose
Analyze a restaurant menu.

### Input
- Camera image
- Gallery/menu upload

### Flow

Menu Image
→ AI Menu Extraction
→ Food/Menu Items
→ Nutrition information where reliable
→ Personalized recommendations

### States
- Processing
- Menu recognized
- Menu partially recognized
- AI unavailable
- Invalid image

---

## 17.2 Restaurant Recommendations Screen

### UI Elements
- Menu items
- Recommended options
- Reason
- Nutrition information/status
- Alternatives

### Important
Estimated nutrition must be clearly distinguished from reliable nutrition data.

---

# 18. Fitness Module

## 18.1 Fitness Dashboard

### Purpose
Display basic fitness/activity information.

### Data
- Steps
- Activity
- Workout
- Water
- Weight
- Calories burned where supported

### Actions
- View activity
- Update weight
- Connect supported health/wearable source

---

## 18.2 Fitness Details Screen

### Purpose
Display historical activity information.

### Sections
- Daily activity
- Weekly activity
- Weight trend
- Workout information

### States
- No connected data
- Permission denied
- Data available
- Sync error

---

# 19. Family Mode

## 19.1 Family Screen

### Purpose
Allow family-related nutrition management.

### Features
- Family members
- Individual profiles
- Individual goals
- Shared grocery
- Shared pantry

### Important
Each family member must have separate profile and goal information.

---

## 19.2 Family Member Profile

### Data
- Name
- Age
- Height
- Weight
- Diet
- Allergies
- Goal

### Actions
- Add member
- Edit member
- Remove member

### Privacy
Family member data must be isolated and access-controlled.

---

# 20. Reports

## 20.1 Reports Dashboard

### Purpose
Show nutrition and lifestyle trends.

### Data
- Calories
- Protein
- Meals
- Water
- Activity
- Weight
- Progress

### Time Periods
- Daily
- Weekly
- Historical trends where available

---

# 21. Weekly AI Coach

## Purpose
Provide a conservative weekly summary and guidance.

### Inputs
- Food diary
- Nutrition trends
- Water
- Activity
- Weight trend
- Goal

### Output
- What went well
- Areas to improve
- Practical suggestions
- Next-week focus

### Safety
The AI must not diagnose medical conditions or provide unsupported medical treatment advice.

---

# 22. Notifications

## Purpose
Provide useful reminders and updates.

### Possible Notifications
- Meal reminders
- Water reminders
- Grocery reminders
- Expiry reminders
- Weekly report
- AI coaching

### Permission
Notification permission may be required depending on Android version and implementation.

### User Control
Users must be able to manage notification preferences.

---

# 23. Settings

## 23.1 Settings Screen

### Sections
- Account
- Profile
- Diet
- Allergies
- Goals
- Budget
- Preferences
- Notifications
- Privacy
- Security
- Language
- Help
- Logout
- Account deletion

---

## 23.2 Profile Settings

### Actions
- Edit profile
- Update height
- Update weight
- Update activity
- Update diet
- Update allergies
- Update goals
- Update preferences

---

## 23.3 Privacy & Security Screen

### Purpose
Allow users to understand and manage privacy-related settings.

### Areas
- Data usage
- Permissions
- AI data handling
- Account data
- Data deletion

---

## 23.4 Account Deletion

### Purpose
Allow the user to request deletion of their account and associated data according to the application's data-retention policy.

### Actions
- Request account deletion
- Confirm deletion

### Security
Sensitive actions should require appropriate authentication/confirmation.

---

# 24. Navigation Architecture

## Primary Navigation

The primary application navigation should provide access to major areas such as:

- Home
- Food Diary
- Scan
- AI Assistant
- More/Modules

Major modules accessible through the application include:

- Recipes
- Meal Planner
- Grocery
- Pantry
- Barcode
- Restaurant
- Fitness
- Family
- Reports
- Settings

---

# 25. Global UI States

Every major screen must account for:

## Loading State
Show appropriate loading indicators.

## Empty State
Clearly explain that no data exists yet and provide a useful next action.

## Error State
Show a readable error message and retry option.

## Offline/Network Failure
Explain that the required service is unavailable and allow retry where appropriate.

## Permission Denied
Explain why the permission is required and provide an appropriate recovery path.

## AI Unavailable
The application must not fabricate AI results.

---

# 26. Global Navigation Rules

1. Back navigation must behave consistently.
2. Users must not lose entered information unnecessarily.
3. Authentication-protected screens require a valid authenticated session.
4. Sensitive screens must not expose another user's information.
5. Failed API calls should provide retry options.
6. Loading states must prevent accidental duplicate submissions.
7. Camera-dependent features must handle permission denial.
8. AI-dependent features must handle AI service failure.
9. Database/API failures must not result in fake successful data.
10. User corrections must be respected and saved where appropriate.

---

# 27. Core End-to-End Screen Flow

The main NutriScan AI flow is:

Splash
→ Welcome
→ Register/Login
→ Onboarding
→ Home
→ Scan Food
→ Food Recognition
→ Nutrition
→ Personalized Recommendation
→ Food Diary
→ Dashboard

Another major flow:

Home
→ AI Assistant
→ Personal Context
→ Recommendation
→ Recipe
→ Meal Plan
→ Grocery
→ Pantry

Product flow:

Home
→ Barcode
→ Product
→ Nutrition/Ingredients
→ Personalized Recommendation

Restaurant flow:

Home
→ Restaurant Mode
→ Menu Scan
→ Menu Items
→ Personalized Recommendation

Fitness flow:

Home
→ Fitness
→ Activity
→ Reports
→ Weekly AI Coach

---

# 28. Screen Completion Criteria

The Screen List is complete when:

- Every planned V1 feature has a defined screen or screen flow.
- Authentication screens are defined.
- Onboarding screens are defined.
- Home dashboard is defined.
- Food scanning flow is defined.
- Nutrition flow is defined.
- Food diary is defined.
- AI assistant is defined.
- Recipe system is defined.
- Meal planner is defined.
- Grocery system is defined.
- Pantry system is defined.
- Barcode system is defined.
- Restaurant mode is defined.
- Fitness system is defined.
- Family mode is defined.
- Reports and AI coach are defined.
- Settings and privacy controls are defined.
- Loading, empty, error and permission states are defined.
- Main navigation is defined.

---

# 29. Day 1 Architecture Rule

This document defines what screens NutriScan AI needs.

It does NOT define the final visual design.

UI colors, animations, typography, component styling and exact layouts will be decided during implementation after the architecture is approved.

No production coding should begin until the Day 1 architecture documents are approved.