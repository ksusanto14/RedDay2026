"""
FastAPI dependency injection helpers.
"""
from collections.abc import AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.config import Settings, get_settings
from packages.db.session import get_db
from packages.shared.cache import CacheService

bearer_scheme = HTTPBearer(auto_error=False)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yields an async DB session for the request lifetime."""
    async for session in get_db():
        yield session


def get_cache(settings: Settings = Depends(get_settings)) -> CacheService:
    """Returns the CacheService instance (attached to app.state at startup)."""
    from fastapi import Request

    # This will be properly wired in main.py lifespan
    raise NotImplementedError("Use request.app.state.cache directly")


async def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, object]:
    """
    Validates a Bearer JWT and returns the decoded payload.
    Full implementation in Sprint 2 (US-008).
    Stub: returns a mock payload in development.
    """
    from apps.api.config import get_settings

    settings = get_settings()

    if credentials is None:
        if settings.app_env == "development":
            # Allow unauthenticated requests in development for easy testing
            return {"sub": "dev-user-id", "role": "admin", "orgId": None}
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # TODO Sprint 2 (US-008): Validate JWT signature, expiry, and jti blocklist
    return {"sub": "placeholder", "role": "learner", "orgId": None}
