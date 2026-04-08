"""
JWT token service (US-008).

Handles:
  - Access token creation (15 min TTL)
  - Refresh token creation (7 day TTL)
  - Token decoding and validation
  - Token revocation via Redis jti blocklist
  - Token rotation on refresh (old refresh token revoked)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt

from apps.api.config import get_settings
from packages.shared.cache import CacheService
from packages.shared.logging import get_logger

log = get_logger(__name__)

# Redis key category for revoked tokens
_REVOKED_CATEGORY = "revoked_tokens"


def create_access_token(
    user_id: str,
    role: str,
    org_id: str | None = None,
) -> str:
    """Create a short-lived access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    jti = str(uuid.uuid4())

    payload = {
        "sub": user_id,
        "role": role,
        "orgId": org_id,
        "jti": jti,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: str) -> str:
    """Create a long-lived refresh token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    jti = str(uuid.uuid4())

    payload = {
        "sub": user_id,
        "jti": jti,
        "iat": now,
        "exp": now + timedelta(days=settings.refresh_token_expire_days),
        "type": "refresh",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT.
    Raises JWTError on invalid/expired tokens.
    """
    settings = get_settings()
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
    )


async def revoke_token(cache: CacheService, jti: str, ttl: int = 604_800) -> None:
    """
    Add a token's jti to the revocation blocklist.
    TTL defaults to 7 days (max refresh token lifetime).
    """
    await cache.set(_REVOKED_CATEGORY, jti, {"revoked": True}, ttl=ttl)
    log.info("token_revoked", jti=jti)


async def is_token_revoked(cache: CacheService, jti: str) -> bool:
    """Check if a token's jti has been revoked."""
    result = await cache.get(_REVOKED_CATEGORY, jti)
    return result is not None


def create_token_pair(
    user_id: str,
    role: str,
    org_id: str | None = None,
) -> tuple[str, str, int]:
    """
    Create both access and refresh tokens.
    Returns (access_token, refresh_token, expires_in_seconds).
    """
    settings = get_settings()
    access = create_access_token(user_id, role, org_id)
    refresh = create_refresh_token(user_id)
    expires_in = settings.access_token_expire_minutes * 60
    return access, refresh, expires_in
