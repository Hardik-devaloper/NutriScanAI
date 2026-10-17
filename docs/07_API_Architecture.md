# NutriScan AI — API Architecture

## 1. Document Purpose

This document defines the API architecture for NutriScan AI.

The API is the communication layer between:

Android Mobile App
→ Backend API
→ Database
→ AI Services
→ External Services

The API must support:

- Authentication
- User profile
- Onboarding
- Diet and allergies
- Goals and budget
- Food diary
- Food scanning
- Nutrition
- AI assistant
- Personalized recommendations
- Recipes
- Meal planning
- Grocery
- Pantry
- Barcode
- Restaurant mode
- Fitness
- Family
- Reports
- Notifications
- Settings
- Account deletion

This document defines the planned API structure.
Actual endpoint implementation will happen during the development phase.

---

# 2. API Architecture Principles

The API should follow these principles:

1. Use HTTPS in production.
2. Use authenticated endpoints for private user data.
3. Validate all incoming requests on the backend.
4. Never trust mobile-side validation alone.
5. Never expose database credentials.
6. Never expose private AI API keys to the mobile application.
7. Return consistent response formats.
8. Return meaningful HTTP status codes.
9. Prevent unauthorized access to another user's data.
10. Apply rate limits to sensitive/high-cost endpoints.
11. Log important failures without logging secrets.
12. Keep API responsibilities modular.
13. Avoid unnecessary API calls.
14. Use pagination for potentially large lists.
15. Version production APIs.

---

# 3. API Base Structure

Recommended production structure:

https://<production-api-domain>/api/v1

Example structure:

/api/v1
    /auth
    /users
    /profile
    /onboarding
    /food
    /food-diary
    /scanner
    /nutrition
    /ai
    /recipes
    /meal-plans
    /grocery
    /pantry
    /barcode
    /restaurant
    /fitness
    /family
    /reports
    /notifications
    /settings

---

# 4. HTTP Methods

The API will use standard HTTP methods.

## GET

Used to retrieve data.

Example:

GET /api/v1/profile

## POST

Used to create a new resource or trigger an operation.

Example:

POST /api/v1/auth/login

## PUT / PATCH

Used to update existing information.

Example:

PATCH /api/v1/profile

## DELETE

Used to remove resources where appropriate.

Example:

DELETE /api/v1/pantry/items/{item_id}

---

# 5. Authentication API

## 5.1 Register

Endpoint:

POST /api/v1/auth/register

Purpose:

Create a new user account.

Request:

{
  "name": "User Name",
  "email": "user@example.com",
  "password": "********"
}

Validation:

- Name required
- Valid email
- Password requirements
- Duplicate email handling

The backend must never return the user's password.

---

# 6. Login

Endpoint:

POST /api/v1/auth/login

Purpose:

Authenticate an existing user.

Request:

{
  "email": "user@example.com",
  "password": "********"
}

Response may include:

- Authentication result
- Access/session information
- User identifier
- Basic account information

Sensitive credentials must not be returned unnecessarily.

---

# 7. Logout

Endpoint:

POST /api/v1/auth/logout

Purpose:

Invalidate the user's current authenticated session/token where applicable.

Authentication:

Required.

---

# 8. Forgot Password

Endpoint:

POST /api/v1/auth/forgot-password

Purpose:

Start password recovery.

Request:

{
  "email": "user@example.com"
}

The API should avoid revealing whether an account exists when doing so would create an account-enumeration risk.

---

# 9. Reset Password

Endpoint:

POST /api/v1/auth/reset-password

Purpose:

Set a new password using a valid password-reset mechanism.

Request conceptually includes:

- Reset token
- New password
- Confirmation where required

The exact reset-token mechanism will be finalized during implementation.

---

# 10. Current User

Endpoint:

GET /api/v1/users/me

Purpose:

Return information about the authenticated user.

Authentication:

Required.

---

# 11. Profile API

Get Profile:

GET /api/v1/profile

Update Profile:

PATCH /api/v1/profile

Possible fields:

- Name
- Age
- Height
- Weight
- Gender
- Activity level
- Country
- Language

Authentication:

Required.

---

# 12. Onboarding API

Get Onboarding Status:

GET /api/v1/onboarding/status

Save Onboarding Data:

PUT /api/v1/onboarding

Complete Onboarding:

POST /api/v1/onboarding/complete

Purpose:

Store the user's onboarding information and track whether onboarding has been completed.

---

# 13. Diet API

Get Diet Preference:

GET /api/v1/profile/diet

Update Diet Preference:

PUT /api/v1/profile/diet

Example:

{
  "diet_type": "vegetarian"
}

---

# 14. Allergy API

List Allergies:

GET /api/v1/profile/allergies

Add Allergy:

POST /api/v1/profile/allergies

Update Allergy:

PATCH /api/v1/profile/allergies/{allergy_id}

Delete Allergy:

DELETE /api/v1/profile/allergies/{allergy_id}

Security:

Allergy data must be treated as sensitive user information.

---

# 15. Health Information API

Get Health Information:

GET /api/v1/profile/health

Update Health Information:

PUT /api/v1/profile/health

The API stores health information provided by the user.

The API must not present the system as a diagnostic service.

---

# 16. Goals API

Get Goals:

GET /api/v1/profile/goals

Create/Update Goal:

PUT /api/v1/profile/goals

Example:

{
  "goal_type": "weight_loss"
}

---

# 17. Budget API

Get Budget:

GET /api/v1/profile/budget

Update Budget:

PUT /api/v1/profile/budget

Example:

{
  "daily_budget": 200,
  "weekly_budget": 1500,
  "currency": "INR"
}

Budget values represent user preferences, not guaranteed market prices.

---

# 18. Food API

Search Food:

GET /api/v1/food/search

Query parameters:

- query
- category
- page
- limit

Example:

GET /api/v1/food/search?query=rice

---

# 19. Food Detail

Endpoint:

GET /api/v1/food/{food_id}

Purpose:

Return nutrition information for a known food item.

---

# 20. Food Diary API

Get Daily Diary:

GET /api/v1/food-diary?date=YYYY-MM-DD

Add Diary Entry:

POST /api/v1/food-diary

Get Diary Entry:

GET /api/v1/food-diary/{entry_id}

Update Diary Entry:

PATCH /api/v1/food-diary/{entry_id}

Delete Diary Entry:

DELETE /api/v1/food-diary/{entry_id}

Example:

{
  "food_item_id": 123,
  "meal_type": "breakfast",
  "quantity": 1,
  "serving_unit": "serving"
}

The backend must associate the entry with the authenticated user.

---

# 21. Daily Nutrition Summary

Endpoint:

GET /api/v1/food-diary/summary?date=YYYY-MM-DD

Response may include:

- Calories
- Protein
- Carbohydrates
- Fat
- Fiber
- Sugar
- Sodium
- Water
- Meal count

The summary should be calculated from actual stored data.

---

# 22. Food Scanner API

Endpoint:

POST /api/v1/scanner/food

Purpose:

Send a food image for recognition.

Input:

Multipart image upload or another secure image-upload mechanism.

Flow:

Image
→ Backend
→ Image Validation
→ Vision AI
→ Recognition Result

---

# 23. Food Recognition Result

The API may return structured information such as:

{
  "recognized_food": "Example Food",
  "confidence": 0.87,
  "status": "success"
}

The exact response structure will be finalized during implementation.

The confidence value must not be presented as a guarantee of correctness.

---

# 24. Food Correction API

Endpoint:

POST /api/v1/scanner/food/{scan_id}/correction

Purpose:

Allow the user to correct AI recognition.

Example:

{
  "corrected_food": "Correct Food Name"
}

The corrected result should be used for the next nutrition lookup where appropriate.

---

# 25. Nutrition API

Endpoint:

POST /api/v1/nutrition/analyze

Input may include:

- Food identifier
- Food name
- Portion
- Serving unit

Output may include:

- Calories
- Protein
- Carbohydrates
- Fat
- Fiber
- Sugar
- Sodium
- Available vitamins/minerals
- Nutrition source/status

Nutrition facts should preferably come from reliable nutrition data.

---

# 26. Personalized Recommendation API

Endpoint:

POST /api/v1/recommendations/food

Input context may include:

- Food
- User profile
- Diet
- Allergies
- Goal
- Today's intake
- Preferences
- Budget where relevant

Output may include:

- Recommendation
- Personal fit
- Reason
- Alternatives
- Safety warnings where applicable

---

# 27. AI Assistant API

Create Conversation:

POST /api/v1/ai/conversations

List Conversations:

GET /api/v1/ai/conversations

Get Conversation:

GET /api/v1/ai/conversations/{conversation_id}

Send Message:

POST /api/v1/ai/conversations/{conversation_id}/messages

Example:

{
  "message": "What should I eat for dinner?"
}

Flow:

Mobile
→ Backend
→ Authentication
→ Relevant Context
→ AI Service
→ Response Validation
→ Mobile

---

# 28. What Can I Eat Now API

Endpoint:

POST /api/v1/ai/what-can-i-eat

Backend context may consider:

- Current time
- Today's meals
- Remaining nutrition
- Goal
- Diet
- Allergies
- Pantry
- Budget
- Preferences

Response may include:

- Recommended foods
- Recommended meals
- Nutrition information
- Explanation

---

# 29. Explain Why API

Endpoint:

POST /api/v1/ai/explain-recommendation

Purpose:

Explain why a recommendation was made.

Input:

- Recommendation
- Relevant context

Output:

A concise user-friendly explanation.

---

# 30. Recipe API

List Recipes:

GET /api/v1/recipes

Get Recipe:

GET /api/v1/recipes/{recipe_id}

Generate Recipe:

POST /api/v1/recipes/generate

Save Recipe:

POST /api/v1/recipes/{recipe_id}/save

Delete Saved Recipe:

DELETE /api/v1/recipes/{recipe_id}/save

---

# 31. Recipe Generation Request

Example:

{
  "ingredients": [
    "rice",
    "vegetables"
  ],
  "meal_type": "dinner"
}

The backend may additionally use:

- Diet
- Allergies
- Goal
- Preferences
- Available ingredients

---

# 32. Meal Planner API

Get Meal Plan:

GET /api/v1/meal-plans?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD

Generate Meal Plan:

POST /api/v1/meal-plans/generate

Update Meal Plan:

PATCH /api/v1/meal-plans/{plan_id}

Delete Meal Plan:

DELETE /api/v1/meal-plans/{plan_id}

---

# 33. Budget Meal Planner API

Endpoint:

POST /api/v1/meal-plans/budget

Input:

- Budget
- Date range
- Diet
- Goal
- Preferences

Important:

The API must not claim exact local food prices without reliable price data.

---

# 34. Grocery API

List Grocery Lists:

GET /api/v1/grocery/lists

Create Grocery List:

POST /api/v1/grocery/lists

Get Grocery List:

GET /api/v1/grocery/lists/{list_id}

Add Grocery Item:

POST /api/v1/grocery/lists/{list_id}/items

Update Grocery Item:

PATCH /api/v1/grocery/items/{item_id}

Delete Grocery Item:

DELETE /api/v1/grocery/items/{item_id}

Mark Purchased:

PATCH /api/v1/grocery/items/{item_id}/purchased

---

# 35. Smart Grocery API

Endpoint:

POST /api/v1/grocery/generate

Flow:

Meal Plan
→ Recipes
→ Ingredients
→ Pantry Check
→ Required Ingredients
→ Grocery List

---

# 36. Pantry API

List Pantry:

GET /api/v1/pantry/items

Add Pantry Item:

POST /api/v1/pantry/items

Get Pantry Item:

GET /api/v1/pantry/items/{item_id}

Update Pantry Item:

PATCH /api/v1/pantry/items/{item_id}

Delete Pantry Item:

DELETE /api/v1/pantry/items/{item_id}

---

# 37. Pantry Intelligence API

Pantry Recipe Suggestions:

POST /api/v1/pantry/recipes

Expiry Suggestions:

GET /api/v1/pantry/expiring

Low Stock:

GET /api/v1/pantry/low-stock

The exact rules for low stock and expiry will be finalized during implementation.

---

# 38. Barcode API

Product Lookup:

GET /api/v1/barcode/{barcode}

Flow:

Barcode
→ Backend
→ Product Service
→ Product Data

If unavailable:

{
  "status": "not_found",
  "message": "Product not found"
}

The API must not fabricate product information.

---

# 39. Barcode Scan History

List Scan History:

GET /api/v1/barcode/history

Save Scan:

POST /api/v1/barcode/history

---

# 40. Restaurant API

Upload Menu:

POST /api/v1/restaurant/scan

Input:

Restaurant menu image/file.

Flow:

Image
→ Backend
→ AI Menu Extraction
→ Menu Items
→ Nutrition Data Where Available
→ Personalization

---

# 41. Restaurant Recommendations

Endpoint:

POST /api/v1/restaurant/recommendations

Input:

- Extracted menu items
- User context

Output:

- Recommended items
- Reasons
- Nutrition information/status
- Alternatives

Estimated nutrition must be clearly distinguished from verified information.

---

# 42. Fitness API

Get Fitness Summary:

GET /api/v1/fitness/summary

Get Fitness History:

GET /api/v1/fitness/history

Record Fitness Data:

POST /api/v1/fitness/data

Update Weight:

POST /api/v1/fitness/weight

The exact external health/wearable integration endpoints will depend on supported platforms.

---

# 43. Family API

Get Family:

GET /api/v1/family

Create Family:

POST /api/v1/family

Add Family Member:

POST /api/v1/family/members

Get Family Members:

GET /api/v1/family/members

Update Family Member:

PATCH /api/v1/family/members/{member_id}

Remove Family Member:

DELETE /api/v1/family/members/{member_id}

Family endpoints must enforce access control.

---

# 44. Reports API

Get Reports Summary:

GET /api/v1/reports/summary

Get Weekly Report:

GET /api/v1/reports/weekly

Get Historical Report:

GET /api/v1/reports/history

The reports should use actual stored user data.

---

# 45. Weekly AI Coach API

Endpoint:

POST /api/v1/ai/weekly-coach

Inputs may include:

- Food diary
- Nutrition trends
- Water
- Activity
- Weight trend
- Goal

Output may include:

- What went well
- What could improve
- Practical suggestions
- Next-week focus

The output must remain conservative and must not provide unsupported medical diagnosis or treatment.

---

# 46. Notification API

Get Notification Preferences:

GET /api/v1/notifications/preferences

Update Preferences:

PATCH /api/v1/notifications/preferences

Register Device:

POST /api/v1/notifications/device

The exact push notification provider will be finalized during implementation.

---

# 47. Settings API

Get Settings:

GET /api/v1/settings

Update Settings:

PATCH /api/v1/settings

Possible settings:

- Language
- Notifications
- Privacy preferences
- Application preferences

---

# 48. Account Deletion API

Endpoint:

DELETE /api/v1/users/me

Purpose:

Start or execute account deletion according to the application's deletion workflow.

Security:

The operation must require appropriate authentication and confirmation.

The backend must identify and remove/anonymize user-owned data according to the application's retention policy.

---

# 49. Dashboard API

Endpoint:

GET /api/v1/dashboard

Purpose:

Provide the data required by the Home Dashboard.

Possible response sections:

- Nutrition summary
- Today's meals
- Goal progress
- Water
- Quick statistics
- Recommended actions

The dashboard API should avoid unnecessary duplicate requests when a consolidated response is appropriate.

---

# 50. API Response Structure

The API should use a consistent response format.

Success example:

{
  "success": true,
  "data": {},
  "message": "Request successful"
}

Error example:

{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid request"
  }
}

The exact response schema will be finalized during backend implementation.

---

# 51. HTTP Status Codes

The API should use appropriate HTTP status codes.

200
Successful request.

201
Resource successfully created.

204
Successful request with no response body.

400
Invalid request.

401
Authentication required or invalid authentication.

403
Authenticated but not authorized.

404
Resource not found.

409
Conflict.

Example:
Duplicate account.

422
Validation error where supported by the backend framework.

429
Rate limit exceeded.

500
Unexpected server error.

503
Service temporarily unavailable.

---

# 52. Authentication Requirements

Protected endpoints must verify authentication.

Examples of protected resources:

- Profile
- Food diary
- Goals
- Allergies
- Recipes owned by user
- Meal plans
- Grocery
- Pantry
- Fitness
- Family
- AI conversations
- Reports
- Settings

Public endpoints should be kept minimal.

---

# 53. Authorization Requirements

Authentication answers:

"Who is the user?"

Authorization answers:

"Is this user allowed to access this resource?"

Every private resource must be checked against the authenticated user's permissions.

Example:

User A requests:

GET /api/v1/food-diary/999

The backend must verify that diary entry 999 belongs to User A.

If it belongs to User B:

Return an appropriate authorization response.

---

# 54. Input Validation

Backend validation must cover:

- Required fields
- Data types
- String lengths
- Numeric ranges
- Dates
- IDs
- Enum values
- File types
- File sizes
- Image dimensions where appropriate
- Request body structure

Mobile-side validation is helpful but is not a security boundary.

---

# 55. File Upload Security

For image uploads:

The backend should validate:

- File type
- File size
- Image validity
- Allowed formats

Potentially dangerous or unsupported files must be rejected.

Uploaded files must not automatically become public.

---

# 56. Rate Limiting

Rate limiting should be considered for:

- Login
- Registration
- Password reset
- AI requests
- Food scanning
- Restaurant scanning
- Barcode lookups
- File uploads
- Account deletion
- Other expensive operations

AI endpoints should have appropriate usage controls because AI calls may have significant cost.

---

# 57. AI API Security

The mobile app must never directly contain private AI provider credentials.

Correct:

Android App
→ NutriScan Backend
→ AI Provider

Incorrect:

Android App
→ AI Provider using private API key

AI provider credentials must be stored securely on the backend/infrastructure.

---

# 58. External API Architecture

External services must be accessed through backend service modules.

Example:

Backend
 |
 +-- Nutrition Service
 |
 +-- Barcode Service
 |
 +-- AI Service
 |
 +-- Health Integration Service
 |
 +-- Notification Service

This prevents the rest of the application from becoming tightly coupled to one external provider.

---

# 59. AI Provider Abstraction

The AI service should be designed so that the application can potentially change AI providers later.

Example:

Application
    ↓
AI Service Interface
    ↓
Provider Adapter
    ↓
AI Provider

This allows future provider changes without rewriting the entire application.

---

# 60. Pagination

Large collections should support pagination.

Potential examples:

- Food diary history
- AI conversations
- Recipes
- Grocery lists
- Barcode history
- Fitness history
- Reports

Possible query parameters:

page

limit

or cursor-based pagination where appropriate.

---

# 61. API Versioning

Production APIs should use versioning.

Example:

/api/v1/...

If breaking changes are introduced later:

/api/v2/...

Existing production clients should not unexpectedly break because of backend changes.

---

# 62. API Logging

The backend may log:

- Request method
- Endpoint
- Response status
- Processing duration
- Error category
- Request identifier

The backend must NOT log:

- Passwords
- Authentication secrets
- API keys
- Database passwords
- Sensitive user information unnecessarily

---

# 63. Request ID / Traceability

Production requests should have a request/trace identifier where practical.

Example:

Request ID: abc123

This helps connect:

Mobile error
→ API request
→ Backend logs
→ External service error

without exposing sensitive data.

---

# 64. API Timeout Strategy

External service calls should have controlled timeouts.

Examples:

Mobile
→ Backend timeout
→ Friendly error
→ Retry option

Backend
→ AI timeout
→ Controlled failure

The API must not wait indefinitely for an external provider.

---

# 65. Retry Strategy

Retries should be used carefully.

Appropriate candidates may include:

- Temporary network failures
- Temporary external service failures

Retries should NOT blindly repeat operations that could create duplicates.

For example:

Creating a grocery item should be designed carefully to avoid accidental duplicate creation when a request is retried.

---

# 66. Idempotency

Important create/payment-like operations may require idempotency protection.

This is especially relevant for:

- Repeated submissions
- Expensive AI operations
- Future payment operations
- Notification registration
- Other operations where duplicate requests cause problems

The exact implementation will be finalized when required.

---

# 67. API Testing

Each endpoint should eventually be tested for:

### Normal Request

Valid input.

### Invalid Request

Incorrect input.

### Unauthorized Request

No authentication.

### Forbidden Request

Authenticated but not authorized.

### Not Found

Invalid resource.

### Duplicate Request

Repeated operation.

### Server Failure

Dependency unavailable.

### Large Input

Boundary testing.

### Malicious Input

Security testing.

---

# 68. API Development Workflow

For each API module:

1. Define endpoint.
2. Define request schema.
3. Define response schema.
4. Define authentication.
5. Define authorization.
6. Implement validation.
7. Implement business logic.
8. Connect database.
9. Connect external service if required.
10. Add error handling.
11. Test endpoint.
12. Test unauthorized access.
13. Test invalid input.
14. Test failure scenarios.
15. Document endpoint.
16. Lock module.

---

# 69. Main API Flow

The general NutriScan AI API flow is:

Android App
    ↓
HTTPS Request
    ↓
API Router
    ↓
Authentication
    ↓
Authorization
    ↓
Validation
    ↓
Business Service
    ↓
Database / AI / External Service
    ↓
Response Validation
    ↓
JSON Response
    ↓
Android App

---

# 70. Core API Dependency Flow

## Food Scanner

Scanner API
→ Vision AI
→ Food Recognition
→ Nutrition API
→ Personalization API
→ Food Diary API

## Recipe

Recipe API
→ User Context
→ Pantry
→ AI
→ Nutrition
→ Recipe

## Meal Planner

Meal Planner
→ User Context
→ Goals
→ Diet
→ Budget
→ Recipes
→ Grocery

## Grocery

Meal Plan
→ Ingredients
→ Pantry
→ Grocery

## Restaurant

Restaurant Scan
→ AI Extraction
→ Nutrition
→ Personalization

## Reports

Food Diary
+
Fitness
+
Water
+
Weight
→ Reports
→ AI Weekly Coach

---

# 71. API Completion Criteria

The API Architecture is complete when:

- Authentication endpoints are defined.
- User endpoints are defined.
- Profile endpoints are defined.
- Onboarding endpoints are defined.
- Diet endpoints are defined.
- Allergy endpoints are defined.
- Health endpoints are defined.
- Goal endpoints are defined.
- Budget endpoints are defined.
- Food endpoints are defined.
- Food diary endpoints are defined.
- Scanner endpoints are defined.
- Nutrition endpoints are defined.
- Recommendation endpoints are defined.
- AI assistant endpoints are defined.
- Recipe endpoints are defined.
- Meal planning endpoints are defined.
- Grocery endpoints are defined.
- Pantry endpoints are defined.
- Barcode endpoints are defined.
- Restaurant endpoints are defined.
- Fitness endpoints are defined.
- Family endpoints are defined.
- Reports endpoints are defined.
- Notification endpoints are defined.
- Settings endpoints are defined.
- Account deletion is defined.
- Authentication rules are defined.
- Authorization rules are defined.
- Validation rules are defined.
- Error handling is defined.
- Rate limiting is defined.
- API versioning is defined.
- Testing requirements are defined.

---

# 72. Architecture Approval Rule

This document defines the planned API architecture.

Actual endpoint names, request schemas, response schemas and implementation details may be refined during backend development.

Any major architectural change must be reviewed before implementation continues.

The next architecture document is:

08_AI_Architecture.md