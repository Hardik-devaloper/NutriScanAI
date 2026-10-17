"""
Unit tests for Profile & Onboarding API endpoints.
Tests profile creation, retrieval, partial updates, full replacement,
validation bounds, consent policy, consent withdrawal/deletion,
and cross-user isolation.
Uses an isolated in-memory SQLite database.
"""

import unittest
from datetime import datetime, timezone
from pydantic import ValidationError
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_current_user
from app.api.profile import (
    create_my_profile,
    get_my_profile,
    patch_my_profile,
    put_my_profile,
)
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.models.profile import UserProfile
from app.models.user import User
from app.schemas.profile import (
    ActivityLevel,
    DietaryPreference,
    FitnessGoal,
    Gender,
    ProfileCreateRequest,
    ProfileReplaceRequest,
    ProfileUpdateRequest,
)
from fastapi.security import HTTPAuthorizationCredentials


class TestProfileEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        cls.TestingSessionLocal = sessionmaker(
            bind=cls.engine, autoflush=False, autocommit=False
        )
        Base.metadata.create_all(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db: Session = self.TestingSessionLocal()

        # Seed two distinct test users for isolation tests
        self.user_a = User(
            email="user_a@nutriscan.ai",
            password_hash=hash_password("PasswordA123#"),
            full_name="User Alpha",
            is_active=True,
        )
        self.user_b = User(
            email="user_b@nutriscan.ai",
            password_hash=hash_password("PasswordB123#"),
            full_name="User Beta",
            is_active=True,
        )
        self.db.add(self.user_a)
        self.db.add(self.user_b)
        self.db.commit()
        self.db.refresh(self.user_a)
        self.db.refresh(self.user_b)

        self.token_a = create_access_token(subject=self.user_a.id)
        self.token_b = create_access_token(subject=self.user_b.id)

    def tearDown(self):
        self.db.rollback()
        self.db.query(UserProfile).delete()
        self.db.query(User).delete()
        self.db.commit()
        self.db.close()

    def test_create_profile_success(self):
        """Verify successful profile creation with valid inputs sets onboarding_completed=True."""
        req = ProfileCreateRequest(
            age=28,
            height_cm=175.0,
            weight_kg=70.0,
            gender=Gender.MALE,
            dietary_preference=DietaryPreference.OMNIVORE,
            activity_level=ActivityLevel.MODERATELY_ACTIVE,
            fitness_goal=FitnessGoal.MUSCLE_GAIN,
            allergies=[],
            health_conditions=[],
            health_data_consent=False,
        )

        res = create_my_profile(request=req, current_user=self.user_a, db=self.db)

        self.assertEqual(res.user_id, self.user_a.id)
        self.assertEqual(res.age, 28)
        self.assertEqual(res.height_cm, 175.0)
        self.assertEqual(res.weight_kg, 70.0)
        self.assertEqual(res.dietary_preference, "omnivore")
        self.assertEqual(res.activity_level, "moderately_active")
        self.assertEqual(res.fitness_goal, "muscle_gain")
        self.assertTrue(res.onboarding_completed)
        self.assertEqual(res.bmi, 22.9)
        self.assertGreater(res.estimated_daily_calories, 2000)

        # Confirm persisted in DB
        persisted = self.db.query(UserProfile).filter_by(user_id=self.user_a.id).first()
        self.assertIsNotNone(persisted)
        self.assertTrue(persisted.onboarding_completed)

    def test_create_profile_duplicate_conflict(self):
        """Verify creating a second profile for the same user returns HTTP 409 Conflict."""
        req = ProfileCreateRequest(
            age=30,
            height_cm=180.0,
            weight_kg=80.0,
            dietary_preference=DietaryPreference.VEGETARIAN,
            activity_level=ActivityLevel.LIGHTLY_ACTIVE,
            fitness_goal=FitnessGoal.WEIGHT_LOSS,
        )
        create_my_profile(request=req, current_user=self.user_a, db=self.db)

        with self.assertRaises(HTTPException) as ctx:
            create_my_profile(request=req, current_user=self.user_a, db=self.db)

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("already exists", ctx.exception.detail)

    def test_create_profile_underage_rejected(self):
        """Verify adults-only policy: age < 18 raises validation error."""
        with self.assertRaises(ValidationError) as ctx:
            ProfileCreateRequest(
                age=17,  # Under 18
                height_cm=170.0,
                weight_kg=65.0,
                dietary_preference=DietaryPreference.OMNIVORE,
                activity_level=ActivityLevel.SEDENTARY,
                fitness_goal=FitnessGoal.HEALTHY_LIFESTYLE,
            )
        self.assertIn("greater than or equal to 18", str(ctx.exception))

    def test_create_profile_invalid_bounds(self):
        """Verify invalid height and weight bounds raise validation errors."""
        with self.assertRaises(ValidationError):
            ProfileCreateRequest(
                age=25,
                height_cm=45.0,  # Below minimum 50 cm
                weight_kg=60.0,
                dietary_preference=DietaryPreference.OMNIVORE,
                activity_level=ActivityLevel.SEDENTARY,
                fitness_goal=FitnessGoal.MAINTENANCE,
            )

        with self.assertRaises(ValidationError):
            ProfileCreateRequest(
                age=25,
                height_cm=170.0,
                weight_kg=15.0,  # Below minimum 20 kg
                dietary_preference=DietaryPreference.OMNIVORE,
                activity_level=ActivityLevel.SEDENTARY,
                fitness_goal=FitnessGoal.MAINTENANCE,
            )

    def test_health_data_requires_consent(self):
        """Verify submitting allergies without explicit consent raises validation error."""
        with self.assertRaises(ValidationError) as ctx:
            ProfileCreateRequest(
                age=30,
                height_cm=175.0,
                weight_kg=72.0,
                dietary_preference=DietaryPreference.VEGAN,
                activity_level=ActivityLevel.MODERATELY_ACTIVE,
                fitness_goal=FitnessGoal.HEALTHY_LIFESTYLE,
                allergies=["peanuts", "shellfish"],
                health_data_consent=False,  # Missing consent
            )
        self.assertIn("Explicit consent is required", str(ctx.exception))

    def test_health_data_with_consent_saved(self):
        """Verify allergies and conditions are saved with consent and timestamp recorded."""
        req = ProfileCreateRequest(
            age=32,
            height_cm=168.0,
            weight_kg=62.0,
            gender=Gender.FEMALE,
            dietary_preference=DietaryPreference.VEGAN,
            activity_level=ActivityLevel.LIGHTLY_ACTIVE,
            fitness_goal=FitnessGoal.MAINTENANCE,
            allergies=["dairy", "gluten"],
            health_conditions=["celiac"],
            health_data_consent=True,
        )

        res = create_my_profile(request=req, current_user=self.user_a, db=self.db)
        self.assertEqual(res.allergies, ["dairy", "gluten"])
        self.assertEqual(res.health_conditions, ["celiac"])
        self.assertTrue(res.health_data_consent)
        self.assertIsNotNone(res.health_data_consent_at)

    def test_get_my_profile_success(self):
        """Verify retrieving existing profile returns 200 with calculated stats."""
        req = ProfileCreateRequest(
            age=26,
            height_cm=172.0,
            weight_kg=68.0,
            dietary_preference=DietaryPreference.PESCATARIAN,
            activity_level=ActivityLevel.VERY_ACTIVE,
            fitness_goal=FitnessGoal.MUSCLE_GAIN,
        )
        create_my_profile(request=req, current_user=self.user_a, db=self.db)

        profile = get_my_profile(current_user=self.user_a, db=self.db)
        self.assertEqual(profile.user_id, self.user_a.id)
        self.assertEqual(profile.dietary_preference, "pescatarian")
        self.assertEqual(profile.bmi, 23.0)

    def test_get_my_profile_not_found(self):
        """Verify retrieving profile before onboarding returns HTTP 404."""
        with self.assertRaises(HTTPException) as ctx:
            get_my_profile(current_user=self.user_b, db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertEqual(ctx.exception.detail, "Profile not found.")

    def test_patch_my_profile_partial_update(self):
        """Verify PATCH only updates provided fields and recalculates BMI/targets."""
        req = ProfileCreateRequest(
            age=25,
            height_cm=180.0,
            weight_kg=80.0,
            dietary_preference=DietaryPreference.OMNIVORE,
            activity_level=ActivityLevel.SEDENTARY,
            fitness_goal=FitnessGoal.MAINTENANCE,
        )
        create_my_profile(request=req, current_user=self.user_a, db=self.db)

        # Update weight and activity level only
        patch_req = ProfileUpdateRequest(
            weight_kg=76.0,
            activity_level=ActivityLevel.VERY_ACTIVE,
        )
        updated = patch_my_profile(
            request=patch_req, current_user=self.user_a, db=self.db
        )

        self.assertEqual(updated.weight_kg, 76.0)
        self.assertEqual(updated.activity_level, "very_active")
        self.assertEqual(updated.height_cm, 180.0)  # Preserved
        self.assertEqual(updated.age, 25)  # Preserved
        self.assertEqual(updated.bmi, 23.5)

    def test_patch_consent_withdrawal_purges_health_data(self):
        """Verify withdrawing consent via PATCH purges allergies, conditions, and consent timestamp."""
        req = ProfileCreateRequest(
            age=35,
            height_cm=170.0,
            weight_kg=70.0,
            dietary_preference=DietaryPreference.VEGETARIAN,
            activity_level=ActivityLevel.LIGHTLY_ACTIVE,
            fitness_goal=FitnessGoal.WEIGHT_LOSS,
            allergies=["tree_nuts", "soy"],
            health_conditions=["mild_asthma"],
            health_data_consent=True,
        )
        create_my_profile(request=req, current_user=self.user_a, db=self.db)

        # Withdraw consent
        patch_req = ProfileUpdateRequest(health_data_consent=False)
        updated = patch_my_profile(
            request=patch_req, current_user=self.user_a, db=self.db
        )

        self.assertFalse(updated.health_data_consent)
        self.assertIsNone(updated.health_data_consent_at)
        self.assertEqual(updated.allergies, [])
        self.assertEqual(updated.health_conditions, [])

        # Confirm persisted in DB
        db_profile = (
            self.db.query(UserProfile).filter_by(user_id=self.user_a.id).first()
        )
        self.assertFalse(db_profile.health_data_consent)
        self.assertIsNone(db_profile.health_data_consent_at)
        self.assertEqual(db_profile.allergies, [])
        self.assertEqual(db_profile.health_conditions, [])

    def test_put_my_profile_full_replacement(self):
        """Verify PUT replaces all profile attributes completely."""
        req = ProfileCreateRequest(
            age=29,
            height_cm=175.0,
            weight_kg=75.0,
            dietary_preference=DietaryPreference.OMNIVORE,
            activity_level=ActivityLevel.MODERATELY_ACTIVE,
            fitness_goal=FitnessGoal.WEIGHT_LOSS,
        )
        create_my_profile(request=req, current_user=self.user_a, db=self.db)

        # Replace profile
        put_req = ProfileReplaceRequest(
            age=30,
            height_cm=176.0,
            weight_kg=72.0,
            gender=Gender.OTHER,
            dietary_preference=DietaryPreference.KETO,
            activity_level=ActivityLevel.VERY_ACTIVE,
            fitness_goal=FitnessGoal.MUSCLE_GAIN,
            allergies=[],
            health_conditions=[],
            health_data_consent=False,
        )
        replaced = put_my_profile(request=put_req, current_user=self.user_a, db=self.db)

        self.assertEqual(replaced.age, 30)
        self.assertEqual(replaced.dietary_preference, "keto")
        self.assertEqual(replaced.fitness_goal, "muscle_gain")
        self.assertEqual(replaced.activity_level, "very_active")

    def test_cross_user_isolation(self):
        """Verify User B cannot access or mutate User A's profile."""
        req_a = ProfileCreateRequest(
            age=40,
            height_cm=185.0,
            weight_kg=90.0,
            dietary_preference=DietaryPreference.OMNIVORE,
            activity_level=ActivityLevel.SEDENTARY,
            fitness_goal=FitnessGoal.WEIGHT_LOSS,
        )
        create_my_profile(request=req_a, current_user=self.user_a, db=self.db)

        # User B queries their profile -> should return 404 (not User A's profile!)
        with self.assertRaises(HTTPException) as ctx:
            get_my_profile(current_user=self.user_b, db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)

        # User B creates their own profile
        req_b = ProfileCreateRequest(
            age=22,
            height_cm=165.0,
            weight_kg=55.0,
            dietary_preference=DietaryPreference.VEGAN,
            activity_level=ActivityLevel.VERY_ACTIVE,
            fitness_goal=FitnessGoal.HEALTHY_LIFESTYLE,
        )
        create_my_profile(request=req_b, current_user=self.user_b, db=self.db)

        profile_a = get_my_profile(current_user=self.user_a, db=self.db)
        profile_b = get_my_profile(current_user=self.user_b, db=self.db)

        self.assertEqual(profile_a.user_id, self.user_a.id)
        self.assertEqual(profile_b.user_id, self.user_b.id)
        self.assertEqual(profile_a.dietary_preference, "omnivore")
        self.assertEqual(profile_b.dietary_preference, "vegan")

        # User B patching their own profile does not alter User A
        patch_b = ProfileUpdateRequest(weight_kg=58.0)
        patch_my_profile(request=patch_b, current_user=self.user_b, db=self.db)

        profile_a_check = get_my_profile(current_user=self.user_a, db=self.db)
        self.assertEqual(profile_a_check.weight_kg, 90.0)

    def test_unauthenticated_access_denied(self):
        """Verify get_current_user dependency rejects requests without valid token."""
        # Test with tampered credentials
        tampered_credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="tampered.token.here"
        )
        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=tampered_credentials, db=self.db)
        self.assertEqual(ctx.exception.status_code, 401)
