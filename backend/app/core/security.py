from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from jose import jwt

from app.core.config import settings


password_hasher = PasswordHasher()

# Precomputed dummy hash with identical Argon2 parameters to mitigate email enumeration timing
# without computing a new hash on every invalid login attempt.
DUMMY_PASSWORD_HASH = password_hasher.hash("dummy-nonexistent-password-for-timing-mitigation")


def normalize_email(email: str) -> str:
    """
    Normalize email address by trimming whitespace and converting to lowercase.
    """
    return email.strip().lower()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, Exception):
        return False


def verify_password_or_dummy(password: str, password_hash: str | None) -> bool:
    """
    Verify password against password_hash. If password_hash is None (e.g. user does not exist),
    perform verification against DUMMY_PASSWORD_HASH to mitigate timing-based user enumeration.
    Always returns False when password_hash is None.
    """
    if password_hash is None:
        verify_password(password, DUMMY_PASSWORD_HASH)
        return False
    return verify_password(password, password_hash)


def create_access_token(
    subject: str,
    expires_minutes: int | None = None,
) -> str:
    if expires_minutes is None:
        expires_minutes = settings.access_token_expire_minutes

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes
    )

    payload = {
        "sub": subject,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict:
    return jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )