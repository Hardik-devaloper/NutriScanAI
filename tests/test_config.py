"""
Tests for configuration loading and validation safety.
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from app.core.config import Settings, load_settings


class TestConfiguration(unittest.TestCase):
    def test_default_settings_loaded(self):
        """Verify settings load deterministically with required fields."""
        settings = load_settings()
        self.assertIsNotNone(settings.database_url)
        self.assertIsNotNone(settings.jwt_secret_key)
        self.assertEqual(settings.jwt_algorithm, "HS256")
        self.assertEqual(settings.rate_limit_auth_requests, 5)
        self.assertEqual(settings.rate_limit_auth_window_seconds, 60)
        self.assertTrue(settings.rate_limit_enabled)
        self.assertFalse(settings.behind_trusted_proxy)
        self.assertIsInstance(settings.cors_origins, list)
        self.assertIn("http://localhost:8081", settings.cors_origins)

    def test_missing_required_configuration_raises_safe_error(self):
        """Verify missing configuration raises understandable error without leaking credentials."""
        with patch.dict(os.environ, {}, clear=True):
            # Point to a non-existent file so no values are loaded
            with tempfile.TemporaryDirectory() as tmp_dir:
                fake_env = Path(tmp_dir) / "empty.env"
                fake_env.write_text("")
                with self.assertRaises(RuntimeError) as ctx:
                    load_settings(env_file_path=fake_env)
                error_msg = str(ctx.exception)
                self.assertIn("Missing required environment variables", error_msg)
                # Verify it specifies the missing field names safely
                self.assertIn("database_url", error_msg)
                self.assertIn("jwt_secret_key", error_msg)

    def test_explicit_env_file_override(self):
        """Verify custom env file path override via NUTRISCAN_ENV_FILE."""
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".env") as tmp:
            tmp.write(
                "DATABASE_URL=postgresql://test:test@127.0.0.1:5432/test_db\n"
                "JWT_SECRET_KEY=custom-test-secret-key-32-bytes-long!\n"
                "RATE_LIMIT_AUTH_REQUESTS=12\n"
            )
            tmp_path = tmp.name

        try:
            with patch.dict(os.environ, {"NUTRISCAN_ENV_FILE": tmp_path}):
                settings = Settings(
                    _env_file=tmp_path,
                    _env_file_encoding="utf-8",
                )
                self.assertEqual(settings.rate_limit_auth_requests, 12)
                self.assertEqual(settings.database_url, "postgresql://test:test@127.0.0.1:5432/test_db")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
