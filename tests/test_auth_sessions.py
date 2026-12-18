"""
Comprehensive security tests for Work Unit 2:
- Refresh tokens, rotation, and reuse detection
- Multiple device sessions and cross-user session isolation
- Logout and logout-all-devices revocation
- Password change, account deletion, password reset anti-enumeration, and email verification
"""

from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import (
    change_password,
    confirm_email_verification,
    confirm_password_reset,
    delete_account,
    list_sessions,
    login,
    logout,
    logout_all_devices,
    refresh_tokens,
    register,
    request_email_verification,
    request_password_reset,
    revoke_session,
)
from app.api.dependencies import get_auth_context, get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import generate_opaque_token, hash_opaque_token, verify_password
from app.db.base import Base
from app.models.auth_session import AuthActionToken, UserSession
from app.models.food import Food, FoodPortion, MealEntry
from app.models.profile import UserProfile
from app.models.saved_recipe import SavedRecipe
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    EmailVerificationConfirmRequest,
    LogoutRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshTokenRequest,
    UserLoginRequest,
    UserRegisterRequest,
)


class TestAuthSessionsAndSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = self.SessionLocal()
        limiter.reset()

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()
        limiter.reset()

    def _register_and_login(
        self,
        email: str = "alice@nutriscan.ai",
        password: str = "StrongPass#2026",
        full_name: str = "Alice Nutri",
        device_name: str = "Pixel 9",
        device_platform: str = "android",
    ):
        user = register(
            request=UserRegisterRequest(email=email, password=password, full_name=full_name),
            db=self.db,
        )
        tokens = login(
            request=UserLoginRequest(
                email=email,
                password=password,
                device_name=device_name,
                device_platform=device_platform,
            ),
            db=self.db,
        )
        return user, tokens

    def test_login_issues_hashed_refresh_token_and_session(self) -> None:
        user, tokens = self._register_and_login()
        self.assertTrue(tokens.access_token)
        self.assertTrue(tokens.refresh_token)
        self.assertTrue(tokens.session_id)
        self.assertGreater(tokens.expires_in, 0)

        session = self.db.scalar(select(UserSession).where(UserSession.id == tokens.session_id))
        self.assertIsNotNone(session)
        self.assertEqual(session.user_id, user.id)
        # Raw refresh token must NEVER be stored in the DB
        self.assertNotEqual(session.token_hash, tokens.refresh_token)
        self.assertEqual(session.token_hash, hash_opaque_token(tokens.refresh_token))
        self.assertEqual(session.device_name, "Pixel 9")
        self.assertEqual(session.device_platform, "android")

        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=tokens.access_token)
        resolved = get_current_user(credentials=creds, db=self.db)
        self.assertEqual(resolved.id, user.id)

    def test_access_token_expiry_rejected(self) -> None:
        user, tokens = self._register_and_login()
        expired = jwt.encode(
            {
                "sub": str(user.id),
                "sid": tokens.session_id,
                "tv": user.token_version,
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            },
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=expired)
        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=creds, db=self.db)
        self.assertEqual(ctx.exception.status_code, 401)

    def test_refresh_token_rotation_and_reuse_detection(self) -> None:
        user, tokens = self._register_and_login()
        old_refresh = tokens.refresh_token

        rotated = refresh_tokens(
            request=RefreshTokenRequest(refresh_token=old_refresh),
            db=self.db,
        )
        self.assertEqual(rotated.session_id, tokens.session_id)
        self.assertNotEqual(rotated.refresh_token, old_refresh)

        # New access & refresh tokens work
        creds_new = HTTPAuthorizationCredentials(scheme="Bearer", credentials=rotated.access_token)
        self.assertEqual(get_current_user(credentials=creds_new, db=self.db).id, user.id)

        # Replaying old_refresh triggers reuse detection and revokes ALL sessions
        with self.assertRaises(HTTPException) as ctx:
            refresh_tokens(request=RefreshTokenRequest(refresh_token=old_refresh), db=self.db)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("reuse", ctx.exception.detail.lower())

        # Rotated refresh token AND current access token must now also be rejected
        with self.assertRaises(HTTPException):
            refresh_tokens(request=RefreshTokenRequest(refresh_token=rotated.refresh_token), db=self.db)
        with self.assertRaises(HTTPException):
            get_current_user(credentials=creds_new, db=self.db)

    def test_expired_and_invalid_refresh_tokens_rejected(self) -> None:
        _, tokens = self._register_and_login()

        with self.assertRaises(HTTPException) as ctx_bad:
            refresh_tokens(request=RefreshTokenRequest(refresh_token="invalid-token-" + "x" * 20), db=self.db)
        self.assertEqual(ctx_bad.exception.status_code, 401)

        sess = self.db.scalar(select(UserSession).where(UserSession.id == tokens.session_id))
        sess.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        self.db.commit()

        with self.assertRaises(HTTPException) as ctx_exp:
            refresh_tokens(request=RefreshTokenRequest(refresh_token=tokens.refresh_token), db=self.db)
        self.assertEqual(ctx_exp.exception.status_code, 401)

    def test_multi_device_sessions_logout_and_cross_user_isolation(self) -> None:
        user_a, dev1 = self._register_and_login(email="a@nutriscan.ai", device_name="Phone 1")
        dev2 = login(
            request=UserLoginRequest(email="a@nutriscan.ai", password="StrongPass#2026", device_name="Tablet 2"),
            db=self.db,
        )
        user_b, user_b_tokens = self._register_and_login(email="b@nutriscan.ai", device_name="Bob Phone")

        creds_a1 = HTTPAuthorizationCredentials(scheme="Bearer", credentials=dev1.access_token)
        creds_a2 = HTTPAuthorizationCredentials(scheme="Bearer", credentials=dev2.access_token)
        creds_b = HTTPAuthorizationCredentials(scheme="Bearer", credentials=user_b_tokens.access_token)

        sessions_a = list_sessions(auth_ctx=get_auth_context(credentials=creds_a1, db=self.db), db=self.db)
        self.assertEqual(len(sessions_a), 2)
        self.assertTrue(any(s.id == dev1.session_id and s.is_current for s in sessions_a))

        # User B cannot revoke User A's session
        with self.assertRaises(HTTPException) as ctx_cross:
            revoke_session(session_id=dev2.session_id, current_user=user_b, db=self.db)
        self.assertEqual(ctx_cross.exception.status_code, 404)

        # User A logs out of dev1 only -> dev1 revoked, dev2 remains active
        logout(
            request=LogoutRequest(refresh_token=dev1.refresh_token),
            credentials=creds_a1,
            db=self.db,
        )
        with self.assertRaises(HTTPException):
            get_current_user(credentials=creds_a1, db=self.db)
        with self.assertRaises(HTTPException):
            refresh_tokens(request=RefreshTokenRequest(refresh_token=dev1.refresh_token), db=self.db)
        self.assertEqual(get_current_user(credentials=creds_a2, db=self.db).id, user_a.id)

        # Logout all devices revokes dev2 as well, while User B stays unaffected
        logout_all_devices(current_user=user_a, db=self.db)
        with self.assertRaises(HTTPException):
            get_current_user(credentials=creds_a2, db=self.db)
        with self.assertRaises(HTTPException):
            refresh_tokens(request=RefreshTokenRequest(refresh_token=dev2.refresh_token), db=self.db)
        self.assertEqual(get_current_user(credentials=creds_b, db=self.db).id, user_b.id)

    def test_change_password_revokes_all_sessions_and_updates_hash(self) -> None:
        user, tokens = self._register_and_login(password="OldPassword#123")
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=tokens.access_token)

        with self.assertRaises(HTTPException) as ctx_wrong:
            change_password(
                request=ChangePasswordRequest(
                    current_password="WrongPassword",
                    new_password="NewPassword#456",
                ),
                current_user=user,
                db=self.db,
            )
        self.assertEqual(ctx_wrong.exception.status_code, 401)

        change_password(
            request=ChangePasswordRequest(
                current_password="OldPassword#123",
                new_password="NewPassword#456",
            ),
            current_user=user,
            db=self.db,
        )
        self.db.refresh(user)
        self.assertTrue(verify_password("NewPassword#456", user.password_hash))

        # Old access & refresh tokens are invalidated
        with self.assertRaises(HTTPException):
            get_current_user(credentials=creds, db=self.db)
        with self.assertRaises(HTTPException):
            refresh_tokens(request=RefreshTokenRequest(refresh_token=tokens.refresh_token), db=self.db)

        # New password works for login
        new_tokens = login(
            request=UserLoginRequest(email="alice@nutriscan.ai", password="NewPassword#456"),
            db=self.db,
        )
        self.assertTrue(new_tokens.access_token)

    def test_account_deletion_requires_confirmation_and_cascades_user_data(self) -> None:
        user, tokens = self._register_and_login(password="DeletePass#999")
        profile = UserProfile(
            user_id=user.id,
            age=25,
            height_cm=172.0,
            weight_kg=68.0,
            dietary_preference="vegetarian",
            activity_level="moderately_active",
            fitness_goal="maintenance",
            allergies=[],
            health_conditions=[],
            health_data_consent=False,
            onboarding_completed=True,
        )
        recipe = SavedRecipe(
            user_id=user.id,
            title="Test Recipe",
            servings=2,
            ingredients_json="[]",
            instructions_json="[]",
            nutrition_json="{}",
            safety_json="{}",
        )
        food = Food(
            name="Idli",
            category="Breakfast",
            dietary_type="vegan",
            data_source="ICMR_NIN_CURATED",
            preparation_type="cooked_recipe",
            data_confidence="verified",
            calories_per_100g=146.0,
            protein_per_100g=4.9,
            carbs_per_100g=29.8,
            fat_per_100g=0.4,
        )
        self.db.add_all([profile, recipe, food])
        self.db.flush()
        self.db.add(
            MealEntry(
                user_id=user.id,
                date=datetime.now(timezone.utc).date(),
                meal_type="breakfast",
                food_id=food.id,
                food_name="Idli",
                portion_unit="g",
                portion_quantity=100.0,
                gram_weight_consumed=100.0,
                calories=146.0,
                protein=4.9,
                carbs=29.8,
                fat=0.4,
            )
        )
        self.db.commit()

        with self.assertRaises(HTTPException) as ctx_conf:
            delete_account(
                request=DeleteAccountRequest(password="DeletePass#999", confirmation="WRONG"),
                current_user=user,
                db=self.db,
            )
        self.assertEqual(ctx_conf.exception.status_code, 400)

        with self.assertRaises(HTTPException) as ctx_pw:
            delete_account(
                request=DeleteAccountRequest(password="BadPass", confirmation="DELETE"),
                current_user=user,
                db=self.db,
            )
        self.assertEqual(ctx_pw.exception.status_code, 401)

        delete_account(
            request=DeleteAccountRequest(password="DeletePass#999", confirmation="DELETE"),
            current_user=user,
            db=self.db,
        )
        self.assertIsNone(self.db.scalar(select(User).where(User.id == user.id)))
        self.assertEqual(len(self.db.scalars(select(UserSession)).all()), 0)
        self.assertEqual(len(self.db.scalars(select(UserProfile)).all()), 0)
        self.assertEqual(len(self.db.scalars(select(SavedRecipe)).all()), 0)
        self.assertEqual(len(self.db.scalars(select(MealEntry)).all()), 0)

    def test_password_reset_and_email_verification_safety(self) -> None:
        user, tokens = self._register_and_login(password="Initial#123")

        # Anti-enumeration: existing and unknown emails return identical generic response
        res_existing = request_password_reset(
            request=PasswordResetRequest(email="alice@nutriscan.ai"),
            db=self.db,
        )
        res_unknown = request_password_reset(
            request=PasswordResetRequest(email="unknown@nutriscan.ai"),
            db=self.db,
        )
        self.assertEqual(res_existing.message, res_unknown.message)

        # Without SMTP configured, email verification request fails honestly with 503
        with patch("app.api.auth.is_email_delivery_configured", return_value=False):
            with self.assertRaises(HTTPException) as ctx_503:
                request_email_verification(current_user=user, db=self.db)
            self.assertEqual(ctx_503.exception.status_code, 503)

        # Valid password reset token updates password & revokes sessions
        raw_reset = generate_opaque_token(32)
        self.db.add(
            AuthActionToken(
                user_id=user.id,
                purpose="password_reset",
                token_hash=hash_opaque_token(raw_reset),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
            )
        )
        self.db.commit()

        confirm_password_reset(
            request=PasswordResetConfirmRequest(token=raw_reset, new_password="ResetDone#789"),
            db=self.db,
        )
        with self.assertRaises(HTTPException):
            refresh_tokens(request=RefreshTokenRequest(refresh_token=tokens.refresh_token), db=self.db)

        # Valid email verification token marks email_verified=True
        raw_verify = generate_opaque_token(32)
        self.db.add(
            AuthActionToken(
                user_id=user.id,
                purpose="email_verify",
                token_hash=hash_opaque_token(raw_verify),
                expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            )
        )
        self.db.commit()
        confirm_email_verification(request=EmailVerificationConfirmRequest(token=raw_verify), db=self.db)
        self.db.refresh(user)
        self.assertTrue(user.email_verified)
        self.assertIsNotNone(user.email_verified_at)


if __name__ == "__main__":
    unittest.main()
