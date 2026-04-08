"""
Auth service — registration, login, lockout (US-006).

Business rules:
  - Passwords hashed with bcrypt (cost 12)
  - Account lockout after 5 failed attempts within 15 minutes
  - Email normalization (lowercase, trimmed)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import bcrypt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.config import get_settings
from packages.db.models.user import User
from packages.shared.cache import CacheService
from packages.shared.logging import get_logger

log = get_logger(__name__)

_LOCKOUT_CATEGORY = "login_attempts"
_MAX_ATTEMPTS = 5
_LOCKOUT_WINDOW_SECONDS = 900  # 15 minutes


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


async def check_lockout(cache: CacheService, email: str) -> bool:
    """Returns True if the account is currently locked out."""
    data = await cache.get(_LOCKOUT_CATEGORY, email)
    if data and data.get("attempts", 0) >= _MAX_ATTEMPTS:
        return True
    return False


async def record_failed_attempt(cache: CacheService, email: str) -> int:
    """Increment failed login counter. Returns new attempt count."""
    data = await cache.get(_LOCKOUT_CATEGORY, email)
    attempts = (data.get("attempts", 0) if data else 0) + 1
    await cache.set(_LOCKOUT_CATEGORY, email, {"attempts": attempts}, ttl=_LOCKOUT_WINDOW_SECONDS)
    return attempts


async def clear_failed_attempts(cache: CacheService, email: str) -> None:
    """Reset the login attempt counter on successful login."""
    await cache.delete(_LOCKOUT_CATEGORY, email)


async def register_user(
    db: AsyncSession,
    email: str,
    password: str,
    display_name: str,
) -> User:
    """
    Create a new user with a hashed password.
    Raises ValueError if email already exists.
    """
    email = email.strip().lower()

    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise ValueError("A user with this email already exists")

    user = User(
        id=uuid.uuid4(),
        email=email,
        display_name=display_name,
        role="learner",
        hashed_password=hash_password(password),
        email_verified=False,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    log.info("user_registered", user_id=str(user.id), email=email)
    return user


async def authenticate_user(
    db: AsyncSession,
    cache: CacheService,
    email: str,
    password: str,
) -> User:
    """
    Validate credentials and return the User.
    Raises ValueError on invalid credentials or locked accounts.
    """
    email = email.strip().lower()

    # Check lockout
    if await check_lockout(cache, email):
        raise ValueError("Account temporarily locked due to too many failed attempts")

    # Find user
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None or not user.hashed_password:
        await record_failed_attempt(cache, email)
        raise ValueError("Invalid email or password")

    if not verify_password(password, user.hashed_password):
        attempts = await record_failed_attempt(cache, email)
        remaining = _MAX_ATTEMPTS - attempts
        if remaining <= 0:
            raise ValueError("Account temporarily locked due to too many failed attempts")
        raise ValueError("Invalid email or password")

    if not user.is_active:
        raise ValueError("Account is deactivated")

    # Success — clear lockout counter
    await clear_failed_attempts(cache, email)

    # Update last active
    user.last_active_at = datetime.now(timezone.utc)
    await db.flush()

    log.info("user_authenticated", user_id=str(user.id))
    return user


async def get_user_by_id(db: AsyncSession, user_id: str) -> User | None:
    """Retrieve a user by their UUID."""
    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    return result.scalar_one_or_none()
