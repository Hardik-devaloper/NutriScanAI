# NutriScan AI — Database Architecture

## 1. Document Purpose

This document defines the database architecture for NutriScan AI.

The database must support:

- Authentication
- User profiles
- Diet preferences
- Allergies
- Health information provided by users
- Goals
- Budgets
- Food diary
- Nutrition information
- Food scan history
- AI conversations
- Recipes
- Meal plans
- Grocery lists
- Pantry
- Barcode products
- Restaurant information
- Fitness/activity data
- Family members
- Reports
- Notification preferences

Primary database:

PostgreSQL

---

# 2. Database Architecture Principles

The database must follow these principles:

1. User data must be isolated.
2. Sensitive information must be protected.
3. Tables should have clear relationships.
4. Duplicate data should be minimized.
5. Important records should have timestamps.
6. Foreign keys should be used where appropriate.
7. Database migrations must be used for schema changes.
8. Production database changes must not be made manually without migration tracking.
9. Deleted users must not retain unintended personal data.
10. The database must support future scalability.

---

# 3. High-Level Database Structure

The database is organized into these logical areas:

Authentication
    ↓
Users
    ↓
Profile
    ↓
Preferences
    ↓
Nutrition Data
    ↓
Food Diary
    ↓
Recipes
    ↓
Meal Plans
    ↓
Grocery
    ↓
Pantry
    ↓
Scans / Products
    ↓
Fitness
    ↓
Family
    ↓
Reports

AI-related information is connected to the user where required.

---

# 4. Users Table

## Purpose

Stores the primary account information.

### Suggested Fields

- id
- name
- email
- password_hash
- country
- language
- is_active
- created_at
- updated_at
- last_login_at

### Rules

- `id` is the primary key.
- Email should be unique.
- Password must never be stored in plain text.
- Store only a secure password hash.
- Account status must be tracked.

---

# 5. Authentication / Session Data

Authentication/session information should be stored separately from general profile information when appropriate.

Possible data:

- id
- user_id
- session/token identifier
- created_at
- expires_at
- revoked_at

### Security

- Never store raw authentication secrets unnecessarily.
- Expired sessions must not remain valid.
- Logout must invalidate the appropriate session/token.
- Session access must be associated with the correct user.

---

# 6. User Profile Table

## Purpose

Stores personal information used for personalization.

### Fields

- id
- user_id
- age
- height
- weight
- gender
- activity_level
- created_at
- updated_at

### Relationship

One user
→ One primary profile

---

# 7. Diet Preferences Table

## Purpose

Stores dietary preferences.

### Examples

- Vegetarian
- Vegan
- Eggitarian
- Non-vegetarian
- Jain
- Other

### Fields

- id
- user_id
- diet_type
- created_at
- updated_at

A user should be able to update their dietary preference.

---

# 8. Allergies Table

## Purpose

Stores allergies/sensitivities provided by the user.

### Fields

- id
- user_id
- allergy_name
- severity if provided
- notes if provided
- created_at
- updated_at

### Important

Allergy information is safety-sensitive.

The recommendation system must consider this information where relevant.

The absence of an allergy record must not be interpreted as proof that the user has no allergies.

---

# 9. Health Information Table

## Purpose

Stores health conditions or information voluntarily provided by the user.

### Fields

- id
- user_id
- condition_name
- notes
- created_at
- updated_at

### Safety

This information must be handled as sensitive user data.

NutriScan AI must not use this information to claim diagnosis or treatment.

---

# 10. Goals Table

## Purpose

Stores the user's current health/fitness goal.

### Possible Goals

- Weight loss
- Muscle gain
- Weight maintenance
- Healthy lifestyle

### Fields

- id
- user_id
- goal_type
- target_value if applicable
- target_date if applicable
- created_at
- updated_at

A user may update their goal over time.

---

# 11. Budget Table

## Purpose

Stores food budget preferences.

### Fields

- id
- user_id
- daily_budget
- weekly_budget
- currency
- created_at
- updated_at

### Important

Budget information represents user preferences.

It should not be treated as real-time market pricing.

---

# 12. Food Preferences Table

## Purpose

Stores user food preferences.

### Possible Data

- preferred cuisines
- spice preference
- liked foods
- disliked foods
- meal preferences

### Fields

- id
- user_id
- preference_type
- preference_value
- created_at
- updated_at

---

# 13. Food Items Table

## Purpose

Stores normalized food information used by the application.

### Fields

- id
- name
- category
- serving_size
- serving_unit
- calories
- protein
- carbohydrates
- fat
- fiber
- sugar
- sodium
- nutrition_source
- source_reference
- created_at
- updated_at

### Important

Nutrition values should come from reliable nutrition data where possible.

AI-generated nutrition values must not automatically become trusted database facts.

---

# 14. Food Scan Table

## Purpose

Stores food-scanning events.

### Fields

- id
- user_id
- image_reference if retained
- recognized_food
- confidence
- corrected_food if user corrected it
- scan_status
- created_at

### Flow

Image
→ AI Recognition
→ Recognition Result
→ User Correction
→ Confirmed Food

### Important

Recognition confidence must not be interpreted as guaranteed correctness.

---

# 15. Food Diary Table

## Purpose

Stores food consumed by the user.

### Fields

- id
- user_id
- food_item_id
- meal_type
- quantity
- serving_unit
- calories
- protein
- carbohydrates
- fat
- fiber
- sugar
- sodium
- consumed_at
- created_at
- updated_at

### Meal Types

- Breakfast
- Lunch
- Dinner
- Snack

---

# 16. Food Diary Relationship

One user
→ Many diary entries

Example:

User
|
+-- Breakfast
|     +-- Food
|     +-- Food
|
+-- Lunch
|     +-- Food
|
+-- Dinner
|     +-- Food
|
+-- Snacks
      +-- Food

---

# 17. Recipes Table

## Purpose

Stores generated or saved recipes.

### Fields

- id
- user_id if personalized/private
- name
- description
- cooking_time
- difficulty
- instructions
- source_type
- created_at
- updated_at

### Source Types

Possible values:

- AI Generated
- User Saved
- System Recipe
- External Source

---

# 18. Recipe Ingredients Table

## Purpose

Stores ingredients belonging to recipes.

### Fields

- id
- recipe_id
- ingredient_name
- quantity
- unit
- optional flag
- created_at

### Relationship

Recipe
→ Many Ingredients

---

# 19. Recipe Nutrition Table

## Purpose

Stores nutrition information associated with a recipe.

### Fields

- id
- recipe_id
- calories
- protein
- carbohydrates
- fat
- fiber
- sugar
- sodium
- nutrition_source
- created_at
- updated_at

Nutrition information must indicate whether it is calculated, sourced, or estimated where appropriate.

---

# 20. Meal Plans Table

## Purpose

Stores daily and weekly meal plans.

### Fields

- id
- user_id
- plan_date
- meal_type
- recipe_id
- status
- created_at
- updated_at

### Meal Types

- Breakfast
- Lunch
- Dinner
- Snack

---

# 21. Grocery Lists Table

## Purpose

Stores grocery lists belonging to users.

### Fields

- id
- user_id
- name
- created_at
- updated_at

---

# 22. Grocery Items Table

## Purpose

Stores items inside grocery lists.

### Fields

- id
- grocery_list_id
- item_name
- quantity
- unit
- category
- purchased
- created_at
- updated_at

### Categories

Examples:

- Vegetables
- Fruits
- Grains
- Dairy
- Protein
- Spices
- Snacks
- Other

---

# 23. Pantry Items Table

## Purpose

Stores ingredients currently available to the user.

### Fields

- id
- user_id
- item_name
- quantity
- unit
- category
- expiry_date
- created_at
- updated_at

### Status

The application can derive:

- Normal
- Low Stock
- Expiring Soon
- Expired

---

# 24. Pantry Intelligence

Pantry data can be used by application logic for:

### Pantry → Recipe

Available ingredients
→ Recipe suggestions

### Expiry → Recipe

Items nearing expiry
→ Priority recipe suggestions

### Leftovers → Recipe

Remaining ingredients
→ Recipe suggestions

### Pantry → Grocery

Existing pantry items
→ Avoid unnecessary grocery additions where appropriate

---

# 25. Barcode Products Table

## Purpose

Stores product information obtained from supported product databases/services.

### Fields

- id
- barcode
- product_name
- brand
- ingredients
- allergens
- nutrition_data
- source
- last_verified_at
- created_at
- updated_at

### Important

If a barcode cannot be resolved, the application must return:

Product not found

It must not invent product information.

---

# 26. Product Scan History

## Purpose

Store user's barcode scanning history where required.

### Fields

- id
- user_id
- barcode
- product_id if found
- scan_status
- created_at

---

# 27. Restaurant Scan Table

## Purpose

Stores restaurant menu scanning events where retention is required.

### Fields

- id
- user_id
- image_reference if retained
- restaurant_name if known
- scan_status
- created_at

---

# 28. Restaurant Menu Items Table

## Purpose

Stores extracted menu items where appropriate.

### Fields

- id
- restaurant_scan_id
- item_name
- description
- estimated_nutrition if available
- nutrition_status
- created_at

### Important

Estimated nutrition must not be represented as verified nutrition.

---

# 29. Fitness Data Table

## Purpose

Stores supported activity/fitness data.

### Possible Data

- steps
- activity
- workout
- calories_burned where supported
- weight
- recorded_at

### Fields

- id
- user_id
- data_type
- value
- unit
- source
- recorded_at
- created_at

---

# 30. Family Table

## Purpose

Represents a family group.

### Fields

- id
- owner_user_id
- family_name
- created_at
- updated_at

---

# 31. Family Members Table

## Purpose

Connects users or member profiles to a family.

### Fields

- id
- family_id
- user_id where applicable
- member_name
- relationship
- created_at
- updated_at

### Important

Family data must have explicit access control.

One family member must not automatically receive unrestricted access to another member's sensitive information.

---

# 32. AI Conversations Table

## Purpose

Stores AI conversation metadata and messages where required.

### Conversation Fields

- id
- user_id
- title
- created_at
- updated_at

### Message Fields

- id
- conversation_id
- role
- message
- created_at

### Roles

- User
- Assistant
- System where required internally

### Privacy

AI conversation data must be handled carefully because it may contain sensitive user information.

---

# 33. AI Recommendation History

## Purpose

Stores recommendations where historical tracking is useful.

### Fields

- id
- user_id
- recommendation_type
- recommendation
- context_reference
- created_at

Examples:

- Food recommendation
- Recipe recommendation
- Meal recommendation
- Weekly coaching recommendation

---

# 34. Reports Table

## Purpose

Stores generated report metadata where needed.

### Fields

- id
- user_id
- report_type
- period_start
- period_end
- generated_at

Detailed report metrics may be calculated from underlying records instead of duplicating all data.

---

# 35. Notification Preferences Table

## Purpose

Stores user notification settings.

### Fields

- id
- user_id
- meal_reminders
- water_reminders
- grocery_reminders
- expiry_reminders
- weekly_reports
- ai_coaching
- updated_at

---

# 36. Audit / Security Events

## Purpose

Track important security events.

Possible events:

- Login
- Logout
- Failed login
- Password reset
- Account deletion request
- Session revocation
- Important profile changes

### Fields

- id
- user_id where applicable
- event_type
- metadata where safe
- created_at

Sensitive secrets must never be stored in event metadata.

---

# 37. Database Relationships

High-level relationships:

User
 |
 +-- Profile
 |
 +-- Diet Preferences
 |
 +-- Allergies
 |
 +-- Health Information
 |
 +-- Goals
 |
 +-- Budget
 |
 +-- Food Preferences
 |
 +-- Food Scans
 |
 +-- Food Diary
 |
 +-- Recipes
 |
 +-- Meal Plans
 |
 +-- Grocery Lists
 |
 +-- Pantry Items
 |
 +-- Barcode Scan History
 |
 +-- Restaurant Scans
 |
 +-- Fitness Data
 |
 +-- AI Conversations
 |
 +-- AI Recommendations
 |
 +-- Reports
 |
 +-- Notification Preferences
 |
 +-- Security Events

---

# 38. Foreign Key Rules

Where appropriate:

- Profile.user_id → Users.id
- Diet.user_id → Users.id
- Allergy.user_id → Users.id
- Health.user_id → Users.id
- Goal.user_id → Users.id
- Budget.user_id → Users.id
- FoodScan.user_id → Users.id
- FoodDiary.user_id → Users.id
- FoodDiary.food_item_id → FoodItems.id
- Recipe.user_id → Users.id
- RecipeIngredient.recipe_id → Recipes.id
- RecipeNutrition.recipe_id → Recipes.id
- MealPlan.user_id → Users.id
- MealPlan.recipe_id → Recipes.id
- GroceryList.user_id → Users.id
- GroceryItem.grocery_list_id → GroceryLists.id
- PantryItem.user_id → Users.id
- ProductScan.user_id → Users.id
- RestaurantScan.user_id → Users.id
- RestaurantMenuItem.restaurant_scan_id → RestaurantScans.id
- FitnessData.user_id → Users.id
- Family.owner_user_id → Users.id
- FamilyMember.family_id → Families.id
- AIConversation.user_id → Users.id
- AIMessage.conversation_id → AIConversations.id
- AIRecommendation.user_id → Users.id
- Report.user_id → Users.id
- NotificationPreferences.user_id → Users.id
- SecurityEvent.user_id → Users.id

Exact foreign-key behavior will be finalized during implementation.

---

# 39. Timestamps

Important tables should contain:

- created_at
- updated_at

Historical/event tables may additionally use:

- consumed_at
- recorded_at
- generated_at
- expires_at
- revoked_at

Timestamps should use a consistent storage strategy.

---

# 40. Indexing Strategy

Indexes should be created for frequently queried fields.

Potential indexes:

- Users.email
- FoodDiary.user_id
- FoodDiary.consumed_at
- FoodScans.user_id
- PantryItems.user_id
- PantryItems.expiry_date
- MealPlans.user_id
- MealPlans.plan_date
- GroceryLists.user_id
- BarcodeProducts.barcode
- AIConversations.user_id
- FitnessData.user_id
- FitnessData.recorded_at

Indexes should be added based on actual query patterns and measured requirements.

---

# 41. Data Deletion

When a user requests account deletion:

The system must identify all user-owned data that should be deleted or anonymized according to the application's data-retention policy.

Potential data includes:

- Account
- Profile
- Diet
- Allergies
- Health information
- Goals
- Budget
- Food diary
- Food scans
- Recipes owned by the user
- Meal plans
- Grocery lists
- Pantry
- Scan history
- Fitness data
- Family relationships where applicable
- AI conversations
- AI recommendations
- Reports
- Notification preferences
- Security records where legally/operationally required

Deletion must be implemented carefully to avoid leaving unintended personal data behind.

---

# 42. Database Security

The database must:

- Use strong credentials.
- Never expose database credentials to the mobile application.
- Restrict database network access.
- Use encrypted connections where appropriate.
- Separate development and production databases.
- Perform backups.
- Use migrations.
- Apply least-privilege access.
- Protect sensitive data.
- Prevent unauthorized cross-user access.

---

# 43. Database Environment Separation

Development:

Developer
→ Development Backend
→ Development Database

Production:

Android App
→ Production Backend
→ Production Database

Development data must not accidentally be mixed with production data.

Production credentials must never be committed to GitHub.

---

# 44. Database Migrations

All schema changes should be tracked through migrations.

Example:

Migration 001
→ Users

Migration 002
→ Profiles

Migration 003
→ Food Diary

Migration 004
→ Recipes

etc.

The exact migration tool will be selected during backend implementation.

---

# 45. Data Validation

Database-level and backend-level validation should both be considered.

Examples:

- Email format
- Required user ID
- Valid quantity
- Valid dates
- Valid goal
- Valid diet type
- Valid meal type
- Valid foreign key
- Non-negative quantities where appropriate

The backend must not rely only on mobile-side validation.

---

# 46. Database Backup and Recovery

Production database backups must be configured.

The system should support:

- Scheduled backups
- Backup retention
- Recovery testing
- Migration recovery planning

A backup that has never been tested for restoration should not be considered a complete disaster-recovery strategy.

---

# 47. Performance Considerations

Initial implementation should prioritize correctness and maintainability.

Future optimization may include:

- Index optimization
- Query optimization
- Caching
- Pagination
- Background processing
- Database connection pooling

Do not prematurely introduce complex database architecture.

---

# 48. Database Completion Criteria

The Database Architecture is complete when:

- Core entities are identified.
- User relationships are defined.
- Authentication data is defined.
- Profile data is defined.
- Nutrition data is defined.
- Food diary is defined.
- Food scanner history is defined.
- Recipes are defined.
- Meal plans are defined.
- Grocery is defined.
- Pantry is defined.
- Barcode products are defined.
- Restaurant data is defined.
- Fitness data is defined.
- Family data is defined.
- AI data is defined.
- Reports are defined.
- Notification preferences are defined.
- Security events are defined.
- Relationships are defined.
- Foreign-key strategy is defined.
- Indexing strategy is defined.
- Deletion strategy is defined.
- Backup strategy is defined.
- Migration strategy is defined.

---

# 49. Architecture Rule

This document defines the planned database architecture.

The final physical schema may be adjusted during implementation if required by:

- Security
- Performance
- Framework constraints
- External API requirements
- Actual application behavior

Any major change must be documented before implementation continues.
