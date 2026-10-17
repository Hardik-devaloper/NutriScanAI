# NutriScan AI — System Architecture

## 1. Document Purpose

This document defines the high-level technical architecture of NutriScan AI.

It explains how the major parts of the system communicate:

Android Mobile App
→ Backend API
→ Business Logic
→ Database
→ AI Services
→ External Services

The architecture is designed for:
- Android-first development
- Secure user data handling
- Modular development
- AI-powered nutrition features
- Future scalability
- Reliable API communication
- Production deployment

This document defines architecture only.
Detailed implementation will be handled during the development phases.

---

# 2. Architecture Overview

NutriScan AI follows a client-server architecture.

The major components are:

1. Android Mobile Application
2. Backend API Server
3. Authentication System
4. Business Logic Layer
5. PostgreSQL Database
6. AI Service Layer
7. Nutrition/Data Services
8. Barcode/Product Services
9. Health/Fitness Integration Layer
10. Notification System
11. Cloud Storage
12. Monitoring and Logging

High-level architecture:

Android App
        |
        | HTTPS / REST API
        v
Backend API
        |
        +--------------------+
        |                    |
        v                    v
Business Logic         Authentication
        |
        +-------------------+
        |                   |
        v                   v
PostgreSQL Database     AI Service Layer
                            |
                            +---- Vision AI
                            |
                            +---- Language AI
                            |
                            +---- Recommendation Engine
        |
        +-------------------+
        |
        v
External Data/Services

---

# 3. Android Mobile Application

## Purpose

The Android application is the primary user interface for NutriScan AI.

The user interacts with the application for all major features.

## Main Responsibilities

The mobile application handles:

- User interface
- Navigation
- Authentication screens
- Onboarding
- User profile
- Food diary
- Camera access
- Food image capture
- Barcode scanning
- AI chat interface
- Recipe interface
- Meal planning interface
- Grocery management
- Pantry management
- Restaurant mode
- Fitness interface
- Family mode
- Reports
- Notifications
- Local caching where appropriate
- Secure session/token storage

## Important Rule

The mobile application must NOT contain:

- Database passwords
- AI provider secret keys
- Backend secret keys
- Payment provider secret keys
- Private API credentials

Sensitive secrets belong on the backend.

---

# 4. Mobile Application Architecture

The mobile application should be organized into logical layers/modules.

Recommended structure:

Mobile App
|
+-- Presentation
|     |
|     +-- Screens
|     +-- Components
|     +-- Navigation
|     +-- UI State
|
+-- Application Logic
|     |
|     +-- Feature Logic
|     +-- State Management
|
+-- Data Layer
|     |
|     +-- API Client
|     +-- Local Storage
|     +-- Cache
|
+-- Device Services
      |
      +-- Camera
      +-- Barcode Scanner
      +-- Notifications
      +-- Health/Fitness Integration

The exact implementation framework will be finalized during the development foundation stage.

---

# 5. Backend API Server

## Purpose

The backend is the central server responsible for secure application logic and communication with external services.

## Main Responsibilities

The backend handles:

- Authentication
- User management
- Profile management
- Diet information
- Allergy information
- Goals
- Budget
- Food diary
- Nutrition calculations
- AI requests
- AI context preparation
- Recipe generation
- Meal planning
- Grocery lists
- Pantry data
- Barcode/product lookup
- Restaurant menu processing
- Fitness data processing
- Family data
- Reports
- Notifications
- Authorization
- Validation
- Rate limiting
- Logging
- Error handling

---

# 6. Backend Layer Architecture

The backend should follow a modular structure.

Recommended logical layers:

API Routes
    ↓
Request Validation
    ↓
Authentication / Authorization
    ↓
Business Logic
    ↓
Data Access Layer
    ↓
PostgreSQL

External services are accessed through dedicated service modules.

Example:

API Route
    ↓
Service Layer
    ↓
External Service Adapter
    ↓
External API

This prevents external service details from being mixed directly into application logic.

---

# 7. Authentication Architecture

Authentication is handled by the backend.

Flow:

Mobile App
    ↓
Login/Register Request
    ↓
Backend
    ↓
Validate Input
    ↓
Verify/Create User
    ↓
Create Secure Session/Token
    ↓
Return Authentication Result
    ↓
Mobile App

Protected requests:

Mobile App
    ↓
Authenticated API Request
    ↓
Backend Authentication Check
    ↓
Authorization Check
    ↓
Business Logic
    ↓
Database

## Security Rules

- Passwords must never be stored as plain text.
- Passwords must be securely hashed.
- Authentication tokens must be handled securely.
- Protected APIs must verify authentication.
- User A must never access User B's data.
- Sensitive actions require appropriate authorization.

---

# 8. PostgreSQL Database

## Purpose

PostgreSQL is the primary persistent database.

It stores structured application data.

## Major Data Areas

The database will eventually contain data related to:

- Users
- Authentication/session information
- User profiles
- Diet preferences
- Allergies
- Health information provided by users
- Goals
- Budgets
- Food diary entries
- Nutrition information
- Recipes
- Meal plans
- Grocery lists
- Pantry items
- Barcode/product information
- Restaurant information/results where applicable
- Fitness/activity records
- Family members
- Reports
- AI conversation metadata where required
- Notification preferences

Detailed tables and relationships will be defined in:

`06_Database_Architecture.md`

---

# 9. Database Isolation

User data must be isolated.

Example:

User A
    ↓
Only User A's authorized data

User B
    ↓
Only User B's authorized data

Backend authorization must be applied before returning private user information.

Family mode must also enforce appropriate member-level access.

---

# 10. AI Service Layer

## Purpose

The AI Service Layer connects NutriScan AI with AI models.

AI functionality includes:

- Food image recognition
- Nutrition-related reasoning
- AI assistant
- Personalized recommendations
- "What can I eat now?"
- Explain Why
- Recipe generation
- Meal planning
- Pantry intelligence
- Restaurant menu understanding
- Weekly AI coaching

The backend should communicate with AI providers rather than exposing AI API keys to the mobile application.

---

# 11. AI Architecture

Basic flow:

Mobile App
    ↓
Backend
    ↓
AI Service Layer
    ↓
AI Model
    ↓
Structured AI Response
    ↓
Backend Validation
    ↓
Mobile App

The AI response should be validated before being shown to the user.

---

# 12. Food Scanner Architecture

Food scanning follows this flow:

Camera/Gallery
    ↓
Mobile App
    ↓
Image Validation
    ↓
Backend
    ↓
Vision AI
    ↓
Recognized Food
    ↓
Nutrition Data Service
    ↓
Nutrition Information
    ↓
Personalization Engine
    ↓
Recommendation
    ↓
Mobile App
    ↓
User Confirmation
    ↓
Food Diary

## Important

The system must allow the user to correct food recognition.

Food recognition must never be presented as 100% accurate.

---

# 13. Nutrition Data Architecture

Nutrition information should preferably come from reliable nutrition data sources.

The AI should not be treated as the sole source of numerical nutrition facts.

Architecture:

Recognized Food
    ↓
Food/Nutrition Lookup
    ↓
Reliable Nutrition Data
    ↓
Portion Adjustment
    ↓
Nutrition Result
    ↓
Personalization

Where reliable data is unavailable, the application should clearly communicate uncertainty rather than inventing precise values.

---

# 14. Personalized Recommendation Engine

The recommendation engine combines multiple inputs.

Inputs:

User Profile
+
Diet
+
Allergies
+
Goal
+
Today's Food Intake
+
Budget
+
Preferences
+
Available Pantry Items
+
Current Context

        ↓

Personalization Engine

        ↓

Recommendation

        ↓

Explain Why

The recommendation system should distinguish between:

- Nutrition facts
- User-specific recommendations
- AI-generated reasoning

---

# 15. AI Assistant Architecture

The AI assistant follows:

User Message
    ↓
Mobile App
    ↓
Backend
    ↓
Authentication
    ↓
Relevant User Context
    ↓
AI Service
    ↓
Response Validation
    ↓
Mobile App

Relevant context may include:

- User goal
- Diet
- Allergies
- Profile
- Today's food
- Previous meals
- Preferences
- Pantry
- Budget

Only context relevant to the request should be passed to the AI service.

---

# 16. Recipe Architecture

Basic flow:

User Request
    ↓
Backend
    ↓
User Context
    ↓
Available Ingredients
    ↓
AI Recipe Service
    ↓
Recipe Validation
    ↓
Recipe Result
    ↓
Mobile App

Recipe output may contain:

- Recipe name
- Ingredients
- Quantities
- Preparation steps
- Cooking time
- Difficulty
- Nutrition information

---

# 17. Meal Planner Architecture

Flow:

User Profile
+
Goal
+
Diet
+
Allergies
+
Preferences
+
Budget
+
Nutrition Targets

        ↓

Meal Planning Engine

        ↓

Daily/Weekly Meal Plan

        ↓

Recipes

        ↓

Grocery Requirements

The meal planner should connect directly with the grocery system.

---

# 18. Grocery Architecture

Flow:

Meal Plan
    ↓
Recipes
    ↓
Ingredient Extraction
    ↓
Quantity Calculation
    ↓
Existing Pantry Check
    ↓
Required Items
    ↓
Grocery List

The system should avoid unnecessarily adding ingredients already available in the pantry when appropriate.

---

# 19. Pantry Architecture

Pantry information is stored per user.

Example:

User
    ↓
Pantry
    ↓
Ingredient
    ↓
Quantity
    ↓
Expiry Date

The pantry intelligence system can use this data for:

- Recipe generation
- Expiry recommendations
- Low-stock detection
- Leftover recipes
- Grocery planning

---

# 20. Barcode Architecture

Flow:

Mobile Camera
    ↓
Barcode Scanner
    ↓
Barcode Number
    ↓
Backend
    ↓
Product Lookup Service
    ↓
Product Data
    ↓
Nutrition/Ingredients
    ↓
Personalization
    ↓
Mobile App

If the product cannot be found:

Return:
"Product not found"

The system must not invent product details.

---

# 21. Restaurant Mode Architecture

Flow:

Restaurant Menu Image
    ↓
Mobile App
    ↓
Backend
    ↓
AI Menu Extraction
    ↓
Menu Items
    ↓
Nutrition Data Where Available
    ↓
Personalization Engine
    ↓
Recommended Options
    ↓
Mobile App

Estimated nutrition must be clearly distinguished from reliable nutrition information.

---

# 22. Fitness Architecture

Fitness information may come from supported device/health integrations.

Flow:

Health/Fitness Source
    ↓
Integration Layer
    ↓
Backend
    ↓
User Fitness Data
    ↓
Reports / Recommendations
    ↓
Mobile App

The application should request only required permissions.

If permission is denied, the application must continue functioning where possible without that data source.

---

# 23. Family Architecture

Family mode requires separate member profiles.

Structure:

Family Account
    |
    +-- Member 1
    |
    +-- Member 2
    |
    +-- Member 3

Each member can have:

- Profile
- Diet
- Allergies
- Goal
- Nutrition data

Shared features may include:

- Grocery
- Pantry

Access must be authorized.

---

# 24. Notification Architecture

Notification flow:

Backend/Event
    ↓
Notification Service
    ↓
Push Notification Provider
    ↓
Android Device

Possible notifications:

- Meal reminders
- Water reminders
- Grocery reminders
- Pantry expiry reminders
- Weekly report
- AI coaching

Users must be able to control notification preferences.

---

# 25. Cloud Storage Architecture

Images and other appropriate files should not be stored unnecessarily inside the PostgreSQL database.

Potential storage areas include:

- Food scan images where required
- Restaurant menu images where required
- Profile images if implemented
- Other application assets

The backend should control access to private files.

Sensitive files must not be publicly accessible by default.

---

# 26. API Communication

The Android app communicates with the backend using secure HTTPS requests.

Example:

Android App
    |
    | HTTPS
    v
Backend API
    |
    | Database Query
    v
PostgreSQL

For external services:

Backend
    |
    | Secure Server-to-Server Request
    v
External Service

The mobile application should not directly expose private third-party API credentials.

---

# 27. Error Handling Architecture

Every major service must support failure handling.

Examples:

## Mobile Network Failure

Mobile App
→ Network Error
→ User-Friendly Message
→ Retry

## Backend Failure

Mobile App
→ API Error
→ Error Message
→ Retry

## AI Failure

Backend
→ AI Service Failure
→ Controlled Error
→ Mobile App

The application must not generate fake successful results when a service fails.

---

# 28. Logging and Monitoring

The production system should maintain appropriate logs for:

- API errors
- Authentication failures
- Server failures
- AI service failures
- Database failures
- Important application events

Logs must not unnecessarily contain sensitive personal information, passwords, authentication tokens, or private secrets.

Monitoring will be added during the production-readiness phase.

---

# 29. Security Architecture

Security is applied across all layers.

## Mobile

- Secure token storage
- Permission management
- No private API keys
- Secure network communication

## Backend

- Authentication
- Authorization
- Input validation
- Rate limiting
- Secure headers where appropriate
- Error handling
- Secret management

## Database

- Access control
- User data isolation
- Secure credentials
- Backups
- Migrations

## AI

- Prompt/input validation
- Sensitive data protection
- Output validation
- Hallucination controls
- Prompt-injection awareness

Detailed security requirements will be defined in:

`09_Security_Privacy.md`

---

# 30. Scalability Architecture

The architecture should allow individual components to scale independently when required.

Initial structure:

Android App
    ↓
Backend API
    ↓
PostgreSQL
    ↓
AI/External Services

Future scaling may introduce:

- Caching
- Background jobs
- Queue systems
- Separate AI workers
- Object storage
- Read replicas
- Load balancing
- Additional backend services

These should only be introduced when required.

Do not over-engineer the first production version.

---

# 31. Development Architecture

Development environments:

Developer Machine
    |
    +-- Android App
    |
    +-- Backend
    |
    +-- Database
    |
    +-- AI integrations

Production:

Android App
    |
    | HTTPS
    v
Production Backend
    |
    +-- Production Database
    |
    +-- AI Services
    |
    +-- External Services
    |
    +-- Storage
    |
    +-- Notifications

Development secrets and production secrets must be separated.

---

# 32. GitHub Architecture

Source code should be maintained using Git/GitHub.

Logical repository areas:

mobile/
backend/
ai/
database/
infrastructure/
docs/

Architecture and product documents remain under:

docs/

Important development milestones should be committed to Git.

---

# 33. ChatGPT and Antigravity Development Roles

NutriScan AI development will use ChatGPT and Antigravity as development assistants.

## ChatGPT Responsibilities

ChatGPT should primarily help with:

- Architecture planning
- Technical decisions
- Code review
- Debugging
- Error analysis
- Security review
- Test planning
- API design review
- Database design review
- AI safety review
- Documentation
- Release checklist
- Regression analysis

## Antigravity Responsibilities

Antigravity should primarily help with:

- Creating project files
- Implementing approved architecture
- Writing code
- Modifying code
- Refactoring
- Running tests
- Running builds
- Fixing implementation errors
- Connecting modules
- Preparing implementation changes

## User Responsibilities

The founder/product owner should:

- Approve architecture
- Test the application
- Verify features
- Provide product decisions
- Confirm expected behavior
- Approve releases

---

# 34. Development Workflow

Every module follows:

PLAN
    ↓
BUILD
    ↓
CONNECT DATABASE
    ↓
CONNECT API
    ↓
CONNECT AI/External Service
    ↓
TEST
    ↓
FIX
    ↓
SECURITY CHECK
    ↓
LOCK FEATURE
    ↓
MOVE TO NEXT MODULE

A new feature must not be considered complete merely because the UI works.

---

# 35. Regression Rule

Whenever a new feature is added:

1. Test the new feature.
2. Test related existing features.
3. Test the main user journey.
4. Fix regressions before continuing.

If a new module breaks an existing module:

STOP
→ FIX
→ RETEST
→ CONTINUE

---

# 36. Core Product Architecture Flow

The central NutriScan AI ecosystem is:

User
 ↓
Android App
 ↓
Authentication
 ↓
Personal Profile
 ↓
Food Scanner / Diary
 ↓
Nutrition Engine
 ↓
AI Personalization
 ↓
Recipes
 ↓
Meal Planner
 ↓
Grocery
 ↓
Pantry
 ↓
Restaurant
 ↓
Fitness
 ↓
Reports
 ↓
Weekly AI Coach

The system continuously uses relevant user context to provide personalized experiences.

---

# 37. Main Product Loop

NutriScan AI's core loop is:

Food
 ↓
Understand
 ↓
Decide
 ↓
Plan
 ↓
Buy
 ↓
Cook
 ↓
Eat
 ↓
Track
 ↓
Learn
 ↓
Improve

This loop connects the major NutriScan AI modules.

---

# 38. Architecture Completion Criteria

The System Architecture is complete when:

- Android application architecture is defined.
- Backend architecture is defined.
- Authentication flow is defined.
- Database connection is defined.
- AI service architecture is defined.
- Nutrition data flow is defined.
- Food scanner flow is defined.
- AI assistant flow is defined.
- Recipe flow is defined.
- Meal planner flow is defined.
- Grocery flow is defined.
- Pantry flow is defined.
- Barcode flow is defined.
- Restaurant flow is defined.
- Fitness flow is defined.
- Family flow is defined.
- Notification flow is defined.
- Storage architecture is defined.
- API communication is defined.
- Error handling is defined.
- Security boundaries are defined.
- ChatGPT and Antigravity responsibilities are defined.
- Development and regression workflow is defined.

---

# 39. Architecture Approval Rule

No major production implementation should begin until the Day 1 architecture documents are reviewed and approved.

The next architecture document after this is:

`06_Database_Architecture.md`