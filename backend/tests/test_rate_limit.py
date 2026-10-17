"""
Tests for in-memory rate limiting and client IP extraction safety.
"""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.core.config import settings
from app.core.rate_limit import InMemoryRateLimiter, limiter, rate_limit


class TestRateLimiter(unittest.TestCase):
    def setUp(self):
        limiter.reset()

    def tearDown(self):
        limiter.reset()

    def test_rate_limiter_allows_under_limit(self):
        """Verify requests under the limit are allowed."""
        test_limiter = InMemoryRateLimiter()
        for _ in range(3):
            allowed, retry_after = test_limiter.check_rate_limit("test_key", max_requests=3, window_seconds=60)
            self.assertTrue(allowed)
            self.assertEqual(retry_after, 0)

    def test_rate_limiter_blocks_exceeding_requests(self):
        """Verify request exceeding max_requests is blocked and returns retry_after."""
        test_limiter = InMemoryRateLimiter()
        # Consume allowed 2 requests
        test_limiter.check_rate_limit("user:127.0.0.1", max_requests=2, window_seconds=60)
        test_limiter.check_rate_limit("user:127.0.0.1", max_requests=2, window_seconds=60)

        # Third request should be blocked
        allowed, retry_after = test_limiter.check_rate_limit("user:127.0.0.1", max_requests=2, window_seconds=60)
        self.assertFalse(allowed)
        self.assertGreater(retry_after, 0)
        self.assertLessEqual(retry_after, 60)

    def test_ip_extraction_ignores_spoofed_headers_by_default(self):
        """Verify X-Forwarded-For is ignored by default to prevent spoofing."""
        test_limiter = InMemoryRateLimiter()

        request = MagicMock()
        request.client.host = "203.0.113.195"
        request.headers = {"x-forwarded-for": "198.51.100.1, 10.0.0.1"}

        with patch.object(settings, "behind_trusted_proxy", False):
            client_ip = test_limiter.get_client_ip(request)
            self.assertEqual(client_ip, "203.0.113.195")

    def test_ip_extraction_honors_proxy_only_when_trusted(self):
        """Verify X-Forwarded-For is only consumed when the peer is in trusted_proxies."""
        test_limiter = InMemoryRateLimiter()

        request = MagicMock()
        request.client.host = "10.0.0.1"  # Reverse proxy address
        request.headers = {"x-forwarded-for": "198.51.100.42"}

        with patch.object(settings, "behind_trusted_proxy", True), \
             patch.object(settings, "trusted_proxies", ["10.0.0.1"]):
            client_ip = test_limiter.get_client_ip(request)
            self.assertEqual(client_ip, "198.51.100.42")

    def test_rate_limit_dependency_raises_http_429(self):
        """Verify the dependency raises HTTP 429 when threshold is reached."""
        request = MagicMock()
        request.client.host = "192.0.2.1"
        request.headers = {}

        dep = rate_limit(max_requests=2, window_seconds=60, scope="test_scope")

        # First 2 should succeed
        dep(request)
        dep(request)

        # 3rd should raise HTTP 429
        with self.assertRaises(HTTPException) as ctx:
            dep(request)

        self.assertEqual(ctx.exception.status_code, 429)
        self.assertIn("Too many requests", ctx.exception.detail)
        self.assertIn("Retry-After", ctx.exception.headers)


if __name__ == "__main__":
    unittest.main()
