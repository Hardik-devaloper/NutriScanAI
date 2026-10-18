import os
from pathlib import Path
from typing import Optional

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

# Determine backend base directory deterministically (backend/app/core/config.py -> parents[2] is backend/)
BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"

# Allow explicit environment override via NUTRISCAN_ENV_FILE
ENV_FILE_PATH = Path(os.getenv("NUTRISCAN_ENV_FILE") or DEFAULT_ENV_FILE)


class Settings(BaseSettings):
    database_url: str = Field(..., description="PostgreSQL connection URL")
    jwt_secret_key: str = Field(..., description="Secret key for signing JWT tokens")
    jwt_algorithm: str = Field("HS256", description="JWT algorithm")
    access_token_expire_minutes: int = Field(60, description="Access token expiration in minutes")

    # Rate limiting configuration (Auth endpoints)
    rate_limit_auth_requests: int = Field(5, description="Max auth requests permitted per time window")
    rate_limit_auth_window_seconds: int = Field(60, description="Rate limit window duration in seconds")
    rate_limit_enabled: bool = Field(True, description="Enable or disable endpoint rate limiting")
    behind_trusted_proxy: bool = Field(False, description="Set True only when behind a verified reverse proxy")
    trusted_proxies: list[str] = Field(default_factory=list, description="IP addresses of trusted reverse proxies")

    # AI Recipe Generator Configuration (Checkpoint D)
    ai_provider: str = Field("gemini", description="AI provider to use ('gemini')")
    gemini_api_key: Optional[str] = Field(None, description="API key for Google Gemini")
    ai_model_name: str = Field("gemini-flash-lite-latest", description="Configured Gemini model name")
    ai_timeout_seconds: int = Field(15, description="Timeout in seconds for AI generation")
    ai_max_retries: int = Field(1, description="Max retry attempts for AI provider calls")
    rate_limit_recipe_requests: int = Field(5, description="Max recipe generation requests per user per window")
    rate_limit_recipe_window_seconds: int = Field(60, description="Window duration in seconds for recipe generation")

    # CORS configuration
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8081",
            "http://127.0.0.1:8081",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        description="Allowed CORS origins for local development and clients",
    )

    model_config = SettingsConfigDict(
        env_file_encoding="utf-8",
        extra="ignore",
    )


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