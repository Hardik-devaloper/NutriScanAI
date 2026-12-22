import json
import os
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Determine backend base directory deterministically (backend/app/core/config.py -> parents[2] is backend/)
BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"

# Allow explicit environment override via NUTRISCAN_ENV_FILE
ENV_FILE_PATH = Path(os.getenv("NUTRISCAN_ENV_FILE") or DEFAULT_ENV_FILE)

_PLACEHOLDER_JWT_PREFIXES = (
    "your_generate_secure_random",
    "changeme",
    "replace-with",
)

_WEAK_JWT_TOKENS = {
    "secret",
    "password",
    "nutriscan",
    "changeme",
    "development",
    "test-secret",
    "super-secret",
}

_LOCAL_DEV_CORS_ORIGINS = [
    "http://localhost:8081",
    "http://127.0.0.1:8081",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def safe_database_summary(url: str) -> dict[str, Any]:
    """Return non-sensitive DB metadata for safe startup/readiness logs (never logs credentials)."""
    normalized = normalize_database_url(url)
    parsed = urlparse(normalized)
    scheme = (parsed.scheme or "unknown").split("+", 1)[0]
    if scheme == "sqlite":
        return {"scheme": "sqlite", "host": "local-file", "port": None, "pooler": False, "local": True}
    return {
        "scheme": scheme,
        "host": parsed.hostname or "unknown",
        "port": parsed.port,
        "pooler": is_supabase_pooler_url(normalized),
        "local": is_local_database_host(normalized),
    }


def _parse_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        return [item.strip() for item in stripped.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(x).strip() for x in value if str(x).strip()]
    return [str(value).strip()]


def normalize_database_url(url: str) -> str:
    """
    Normalize PostgreSQL URLs for SQLAlchemy 2.x + psycopg v3.

    - Converts legacy `postgres://...` (common on Heroku/Render/Supabase) to `postgresql+psycopg://...`.
    - Converts `postgresql://...` to `postgresql+psycopg://...` so psycopg v3 is used explicitly.
    - Leaves `postgresql+psycopg://...`, `sqlite://...`, etc. unchanged.
    """
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def is_local_database_host(url: str) -> bool:
    """Return True when the database URL points to localhost / loopback."""
    parsed = urlparse(normalize_database_url(url))
    host = (parsed.hostname or "").lower()
    return host in {"", "localhost", "127.0.0.1", "::1"}


def is_supabase_pooler_url(url: str) -> bool:
    """Detect Supabase PgBouncer transaction pooler connections (port 6543 or *.pooler.supabase.com)."""
    parsed = urlparse(normalize_database_url(url))
    host = (parsed.hostname or "").lower()
    return parsed.port == 6543 or "pooler.supabase.com" in host


class Settings(BaseSettings):
    environment: str = Field("development", description="Runtime environment: development, staging, production")
    database_url: str = Field(..., description="PostgreSQL connection URL")
    alembic_database_url: Optional[str] = Field(
        None,
        description="Optional direct/session PostgreSQL URL for Alembic migrations (falls back to DATABASE_URL)",
    )
    jwt_secret_key: str = Field(..., description="Secret key for signing JWT tokens")
    jwt_algorithm: str = Field("HS256", description="JWT algorithm")
    access_token_expire_minutes: int = Field(60, description="Access token expiration in minutes")
    refresh_token_expire_days: int = Field(30, description="Refresh token expiration in days")
    email_verification_expire_hours: int = Field(24, description="Email verification token lifetime in hours")
    password_reset_expire_minutes: int = Field(30, description="Password reset token lifetime in minutes")

    # Optional SMTP Email Delivery (Disabled safely until external provider configured)
    smtp_host: Optional[str] = Field(None, description="SMTP server hostname")
    smtp_port: int = Field(587, description="SMTP server port")
    smtp_username: Optional[str] = Field(None, description="SMTP username")
    smtp_password: Optional[str] = Field(None, description="SMTP password")
    smtp_from_email: Optional[str] = Field(None, description="Sender email address")
    smtp_use_tls: bool = Field(True, description="Use STARTTLS for SMTP")

    # PostgreSQL Pool & SSL Configuration (Supabase / Render compatible)
    db_pool_size: int = Field(5, ge=1, le=50, description="SQLAlchemy connection pool size")
    db_max_overflow: int = Field(10, ge=0, le=50, description="SQLAlchemy pool max overflow connections")
    db_pool_recycle_seconds: int = Field(300, ge=30, description="Recycle DB connections after N seconds")
    db_connect_timeout_seconds: int = Field(10, ge=1, le=60, description="PostgreSQL TCP connect timeout")
    db_ssl_require: Optional[bool] = Field(
        None,
        description="Force sslmode=require for PostgreSQL; auto-enabled for remote/production hosts if unset",
    )
    db_disable_prepared_statements: bool = Field(
        False,
        description="Disable psycopg prepared statements (required for PgBouncer/Supabase transaction pooler)",
    )

    # Rate limiting configuration (Auth & AI endpoints)
    rate_limit_auth_requests: int = Field(5, description="Max auth requests permitted per time window")
    rate_limit_auth_window_seconds: int = Field(60, description="Rate limit window duration in seconds")
    rate_limit_enabled: bool = Field(True, description="Enable or disable endpoint rate limiting")
    behind_trusted_proxy: bool = Field(False, description="Set True only when behind a verified reverse proxy")
    trusted_proxies: list[str] = Field(default_factory=list, description="IP addresses of trusted reverse proxies")

    # AI Recipe Generator, Coach & Scanner Configuration
    ai_provider: str = Field("gemini", description="AI provider to use ('gemini')")
    gemini_api_key: Optional[str] = Field(None, description="API key for Google Gemini")
    ai_model_name: str = Field("gemini-3.1-flash-lite", description="Configured Gemini model name")
    ai_fallback_models: list[str] = Field(
        default_factory=lambda: ["gemini-3.1-flash-lite", "gemini-3-flash-preview"],
        description="Fallback Gemini models tried if primary model returns 404 or 503",
    )
    ai_timeout_seconds: int = Field(15, description="Timeout in seconds for AI generation")
    ai_max_retries: int = Field(1, description="Max retry attempts for AI provider calls")
    rate_limit_recipe_requests: int = Field(5, description="Max recipe generation requests per user per window")
    rate_limit_recipe_window_seconds: int = Field(60, description="Window duration in seconds for recipe generation")
    rate_limit_coach_requests: int = Field(20, description="Max AI coach requests per user per window")
    rate_limit_coach_window_seconds: int = Field(60, description="Window duration in seconds for AI coach")
    rate_limit_scanner_requests: int = Field(10, description="Max AI scanner requests per user per window")
    rate_limit_scanner_window_seconds: int = Field(60, description="Window duration in seconds for AI scanner")

    # SmartMeal Marketplace Configuration
    smartmeal_demo_mode: bool = Field(
        False,
        description="Enable fictional SmartMeal Marketplace demo mode (never active in production)",
    )
    marketplace_commission_rate_bps: int = Field(
        1000,
        ge=0,
        le=5000,
        description="Platform commission rate in basis points (1000 = 10%, max 50%)",
    )

    # CORS configuration
    cors_origins: list[str] = Field(
        default_factory=lambda: list(_LOCAL_DEV_CORS_ORIGINS),
        description="Allowed CORS origins (comma-separated or JSON array; empty in production unless set)",
    )
    enable_api_docs: Optional[bool] = Field(
        None,
        description="Enable OpenAPI /docs and /redoc (defaults to True in dev/staging, False in production)",
    )

    model_config = SettingsConfigDict(
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("cors_origins", "trusted_proxies", mode="before")
    @classmethod
    def _coerce_string_lists(cls, value: Any) -> list[str]:
        return _parse_str_list(value)

    @property
    def normalized_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def normalized_alembic_database_url(self) -> str:
        return normalize_database_url(self.alembic_database_url or self.database_url)

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def docs_enabled(self) -> bool:
        if self.enable_api_docs is not None:
            return self.enable_api_docs
        return not self.is_production

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if self.is_production:
            secret = self.jwt_secret_key.strip()
            lower_secret = secret.lower()
            if (
                len(secret) < 32
                or lower_secret in _WEAK_JWT_TOKENS
                or any(lower_secret.startswith(p) for p in _PLACEHOLDER_JWT_PREFIXES)
            ):
                raise ValueError("JWT_SECRET_KEY must be a strong random secret (>= 32 chars) in production.")
            if self.normalized_database_url.startswith("sqlite"):
                raise ValueError("SQLite is not permitted in production; configure PostgreSQL DATABASE_URL.")
            if "cors_origins" not in self.model_fields_set:
                self.cors_origins = []
            if "*" in self.cors_origins:
                raise ValueError("Wildcard '*' is not permitted in CORS_ORIGINS in production.")
        return self


def get_env_file_path() -> Path:
    override = os.getenv("NUTRISCAN_ENV_FILE")
    if override:
        return Path(override)
    return DEFAULT_ENV_FILE


def load_settings(env_file_path: Path | str | None = None) -> Settings:
    """
    Load settings with deterministic .env discovery and safe error handling.
    Fails with an understandable, non-secret-leaking message if required fields are missing.
    """
    target_path = Path(env_file_path) if env_file_path is not None else get_env_file_path()
    try:
        if target_path.exists():
            return Settings(_env_file=str(target_path), _env_file_encoding="utf-8")
        return Settings(_env_file=None)
    except ValidationError as err:
        missing_fields = [
            str(error["loc"][0]) for error in err.errors() if error.get("type") == "missing"
        ]
        if missing_fields:
            raise RuntimeError(
                f"Configuration Error: Missing required environment variables: {', '.join(missing_fields)}. "
                f"Ensure a valid .env file exists at '{target_path}' or set them in the environment."
            ) from None
        raise RuntimeError(
            "Configuration Error: Failed to validate application settings. Check environment variables."
        ) from None


settings = load_settings()