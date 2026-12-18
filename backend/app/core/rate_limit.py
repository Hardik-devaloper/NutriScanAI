"""
In-Memory Rate Limiting Module for NutriScan AI.

NOTE ON PRODUCTION SCALING:
This rate limiter is implemented in-memory using thread-safe sliding window tracking.
It protects single-instance backend deployments and local development against rapid
credential stuffing, brute force, and Argon2 CPU exhaustion DoS attacks.

For horizontally scaled or multi-instance production environments behind load balancers,
in-memory rate limiting is node-local and not shared across worker processes or replicas.
In such deployments, this limiter should be complemented by or migrated to a distributed
shared store (e.g. Redis via slowapi/limits) or an API Gateway (e.g. Cloudflare / Nginx).
"""

import threading
import time
from typing import Callable

from fastapi import HTTPException, Request, status

from app.core.config import settings


class InMemoryRateLimiter:
    """
    Thread-safe sliding window rate limiter.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, list[float]] = {}

    def get_client_ip(self, request: Request) -> str:
        """
        Extract the client IP safely.

        Security Note:
        Client-supplied headers such as 'X-Forwarded-For' and 'X-Real-IP' can be trivially
        spoofed by attackers to bypass IP-based rate limiting unless the application is verified
        to be sitting behind an authentic, trusted reverse proxy.

        Unless 'settings.behind_trusted_proxy' is explicitly enabled AND the direct socket
        connection originates from 'settings.trusted_proxies', this function strictly relies
        on the direct socket peer address ('request.client.host').
        """
        direct_ip = request.client.host if request.client else "unknown"

        if settings.behind_trusted_proxy and (
            "*" in settings.trusted_proxies or direct_ip in settings.trusted_proxies
        ):
            forwarded_for = request.headers.get("x-forwarded-for")
            if forwarded_for:
                # First address in X-Forwarded-For is the originating client
                return forwarded_for.split(",")[0].strip()
            real_ip = request.headers.get("x-real-ip")
            if real_ip:
                return real_ip.strip()

        return direct_ip

    def check_rate_limit(
        self,
        key: str,
        max_requests: int,
        window_seconds: int,
    ) -> tuple[bool, int]:
        """
        Check if the action identified by 'key' is within the rate limit.

        Returns:
            (allowed: bool, retry_after_seconds: int)
        """
        now = time.time()
        cutoff = now - window_seconds

        with self._lock:
            timestamps = self._records.get(key, [])
            # Prune timestamps outside the current window
            valid_timestamps = [ts for ts in timestamps if ts > cutoff]

            if len(valid_timestamps) >= max_requests:
                earliest = valid_timestamps[0]
                retry_after = max(1, int(earliest + window_seconds - now))
                self._records[key] = valid_timestamps
                return False, retry_after

            valid_timestamps.append(now)
            self._records[key] = valid_timestamps
            if len(self._records) > 2048:
                stale_keys = [
                    k for k, ts_list in self._records.items()
                    if not ts_list or ts_list[-1] <= cutoff
                ]
                for k in stale_keys:
                    del self._records[k]
            return True, 0

    def reset(self) -> None:
        """Clear all rate limiting records (primarily for testing)."""
        with self._lock:
            self._records.clear()


# Global in-memory rate limiter instance
limiter = InMemoryRateLimiter()


def rate_limit(
    max_requests: int | None = None,
    window_seconds: int | None = None,
    scope: str = "auth",
) -> Callable[[Request], None]:
    """
    FastAPI dependency that enforces rate limiting on an endpoint.
    """

    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return

        effective_max = max_requests if max_requests is not None else settings.rate_limit_auth_requests
        effective_window = window_seconds if window_seconds is not None else settings.rate_limit_auth_window_seconds

        client_ip = limiter.get_client_ip(request)
        rate_key = f"{scope}:{client_ip}"

        allowed, retry_after = limiter.check_rate_limit(
            key=rate_key,
            max_requests=effective_max,
            window_seconds=effective_window,
        )

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency
