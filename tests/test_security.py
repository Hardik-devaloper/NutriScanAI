"""
Tests for security utilities, Argon2 hashing, dummy verification, and JWT operations.
"""

import unittest
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt

from app.core.config import settings
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    decode_access_token,
    hash_password,
    normalize_email,
    verify_password,
    verify_password_or_dummy,
)


class TestSecurityUtilities(unittest.TestCase):
    def test_normalize_email(self):
        """Verify email normalization trims leading/trailing whitespace and converts to lowercase."""
        self.assertEqual(normalize_email("  User@Example.COM "), "user@example.com")
        self.assertEqual(normalize_email("Hardik.Thotakura@Gmail.COM"), "hardik.thotakura@gmail.com")
        self.assertEqual(normalize_email("test+nutri@domain.org"), "test+nutri@domain.org")

    def test_password_hashing_and_verification(self):
        """Verify Argon2 password hashing produces valid verification."""
        password = "CorrectSuperSecurePassword#2026"
        hashed = hash_password(password)

        self.assertTrue(hashed.startswith("$argon2id$"))
        self.assertTrue(verify_password(password, hashed))
        self.assertFalse(verify_password("WrongPassword123", hashed))

    def test_verify_password_or_dummy_with_valid_hash(self):
        """Verify verify_password_or_dummy behaves normally when a real hash is supplied."""
        password = "UserSecretPassword99"
        hashed = hash_password(password)

        self.assertTrue(verify_password_or_dummy(password, hashed))
        self.assertFalse(verify_password_or_dummy("WrongGuess", hashed))

    def test_verify_password_or_dummy_with_none_hash(self):
        """Verify verify_password_or_dummy executes dummy check and always returns False for unknown user."""
        # When hash is None, it runs verification against DUMMY_PASSWORD_HASH
        result = verify_password_or_dummy("AnyPasswordAttempt", None)
        self.assertFalse(result)

    def test_precomputed_dummy_hash_format(self):
        """Verify precomputed dummy hash is valid Argon2id."""
        self.assertTrue(DUMMY_PASSWORD_HASH.startswith("$argon2id$"))

    def test_create_and_decode_valid_access_token(self):
        """Verify valid JWT token encoding and decoding."""
        user_id_str = "42"
        token = create_access_token(subject=user_id_str, expires_minutes=15)
        payload = decode_access_token(token)

        self.assertEqual(payload.get("sub"), user_id_str)
        self.assertIn("exp", payload)

    def test_decode_expired_access_token(self):
        """Verify expired JWT tokens raise JWTError."""
        # Create expired token
        past_expire = datetime.now(timezone.utc) - timedelta(minutes=5)
        expired_token = jwt.encode(
            {"sub": "42", "exp": past_expire},
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )

        with self.assertRaises(JWTError):
            decode_access_token(expired_token)

    def test_decode_tampered_access_token(self):
        """Verify tampered JWT tokens raise JWTError."""
        token = create_access_token(subject="42", expires_minutes=15)
        tampered = token[:-4] + "abcd"

        with self.assertRaises(JWTError):
            decode_access_token(tampered)


if __name__ == "__main__":
    unittest.main()
