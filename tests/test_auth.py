"""
Tests for authentication flows, email normalization, timing mitigation, and token validation.
Uses an isolated in-memory SQLite database.
"""

import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import login, register
from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import create_access_token
from app.db.base import Base
from app.models.user import User
from app.schemas.auth import UserLoginRequest, UserRegisterRequest


class TestAuthEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create an isolated in-memory SQLite database for testing
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        cls.TestingSessionLocal = sessionmaker(bind=cls.engine, autoflush=False, autocommit=False)
        Base.metadata.create_all(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db: Session = self.TestingSessionLocal()
        limiter.reset()

    def tearDown(self):
        self.db.rollback()
        # Clean users table between tests
        self.db.query(User).delete()
        self.db.commit()
        self.db.close()
        limiter.reset()

    def test_successful_registration(self):
        """Verify valid user registration normalizes email and hashes password."""
        req = UserRegisterRequest(
            email="TestUser@NutriScan.ai",
            password="StrongPassword#2026",
            full_name="Test User",
        )

        user = register(request=req, db=self.db)

        self.assertEqual(user.email, "testuser@nutriscan.ai")
        self.assertEqual(user.full_name, "Test User")
        self.assertTrue(user.password_hash.startswith("$argon2id$"))
        self.assertTrue(user.is_active)

        # Verify persisted in database
        saved = self.db.query(User).filter_by(email="testuser@nutriscan.ai").first()
        self.assertIsNotNone(saved)

    def test_duplicate_email_registration_case_variation(self):
        """Verify registration rejects duplicate emails regardless of casing (HTTP 409)."""
        req1 = UserRegisterRequest(
            email="hardik@nutriscan.ai",
            password="Password1234#",
            full_name="Hardik T",
        )
        register(request=req1, db=self.db)

        # Attempt to register with uppercase email
        req2 = UserRegisterRequest(
            email="HARDIK@NUTRISCAN.AI",
            password="DifferentPassword456#",
            full_name="Hardik Duplicate",
        )

        with self.assertRaises(HTTPException) as ctx:
            register(request=req2, db=self.db)

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("already exists", ctx.exception.detail)

    def test_successful_login(self):
        """Verify login succeeds and returns bearer token."""
        # Setup user
        register(
            request=UserRegisterRequest(
                email="alice@nutriscan.ai",
                password="CorrectPassword#1",
                full_name="Alice",
            ),
            db=self.db,
        )

        login_req = UserLoginRequest(
            email="ALICE@nutriscan.ai",  # Test case-insensitivity on login
            password="CorrectPassword#1",
        )
        response = login(request=login_req, db=self.db)

        self.assertIsNotNone(response.access_token)
        self.assertEqual(response.token_type, "bearer")

    def test_login_incorrect_password(self):
        """Verify incorrect password returns HTTP 401 with generic error."""
        register(
            request=UserRegisterRequest(
                email="bob@nutriscan.ai",
                password="CorrectPassword#2",
                full_name="Bob",
            ),
            db=self.db,
        )

        login_req = UserLoginRequest(
            email="bob@nutriscan.ai",
            password="WrongPassword!",
        )

        with self.assertRaises(HTTPException) as ctx:
            login(request=login_req, db=self.db)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Invalid email or password.")
        self.assertEqual(ctx.exception.headers.get("WWW-Authenticate"), "Bearer")

    def test_login_unknown_email_returns_identical_error(self):
        """Verify unknown email returns identical HTTP 401 and headers as incorrect password."""
        login_req = UserLoginRequest(
            email="nonexistent@nutriscan.ai",
            password="AnyPasswordAttempt!",
        )

        with self.assertRaises(HTTPException) as ctx:
            login(request=login_req, db=self.db)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Invalid email or password.")
        self.assertEqual(ctx.exception.headers.get("WWW-Authenticate"), "Bearer")

    def test_login_inactive_user(self):
        """Verify inactive user login returns HTTP 403."""
        user = register(
            request=UserRegisterRequest(
                email="inactive@nutriscan.ai",
                password="Password123#",
                full_name="Inactive User",
            ),
            db=self.db,
        )
        user.is_active = False
        self.db.commit()

        login_req = UserLoginRequest(
            email="inactive@nutriscan.ai",
            password="Password123#",
        )

        with self.assertRaises(HTTPException) as ctx:
            login(request=login_req, db=self.db)

        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("inactive", ctx.exception.detail.lower())

    def test_get_current_user_valid_token(self):
        """Verify get_current_user resolves active user from valid token."""
        user = register(
            request=UserRegisterRequest(
                email="tokenuser@nutriscan.ai",
                password="Password123#",
                full_name="Token User",
            ),
            db=self.db,
        )

        token = create_access_token(subject=str(user.id))
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        resolved_user = get_current_user(credentials=creds, db=self.db)
        self.assertEqual(resolved_user.id, user.id)
        self.assertEqual(resolved_user.email, "tokenuser@nutriscan.ai")

    def test_get_current_user_invalid_or_tampered_token(self):
        """Verify get_current_user rejects tampered tokens with HTTP 401."""
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid.tampered.token")

        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=creds, db=self.db)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("Invalid or expired token", ctx.exception.detail)

    def test_get_current_user_expired_token(self):
        """Verify get_current_user rejects expired tokens with HTTP 401."""
        past_expire = datetime.now(timezone.utc) - timedelta(minutes=10)
        expired_token = jwt.encode(
            {"sub": "1", "exp": past_expire},
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=expired_token)

        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=creds, db=self.db)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("Invalid or expired token", ctx.exception.detail)


    def test_get_current_user_missing_sub(self):
        """Verify get_current_user rejects token without subject."""
        expire = datetime.now(timezone.utc) + timedelta(minutes=10)
        token = jwt.encode({"exp": expire}, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=creds, db=self.db)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("Invalid token", ctx.exception.detail)

    def test_get_current_user_non_integer_sub(self):
        """Verify get_current_user rejects token with non-integer subject."""
        expire = datetime.now(timezone.utc) + timedelta(minutes=10)
        token = jwt.encode({"sub": "not_an_int", "exp": expire}, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=creds, db=self.db)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("Invalid token subject", ctx.exception.detail)

    def test_get_current_user_user_not_found(self):
        """Verify get_current_user rejects token when user id does not exist in DB."""
        token = create_access_token(subject="999999")
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=creds, db=self.db)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("User not found", ctx.exception.detail)


if __name__ == "__main__":
    unittest.main()
