"""
Authentication and RBAC middleware (US-008, US-009).

Provides:
  - get_current_user: extracts + validates JWT from Authorization header
  - require_role(*roles): dependency that enforces role-based access
"""
from __future__ import annotations

from typing import Any, Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from pydantic import BaseModel

from apps.api.services import token_service
from packages.shared.logging import get_logger

log = get_logger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    """Decoded JWT payload representing the authenticated user."""
    sub: str          # user UUID
    role: str         # learner | instructor | admin
    org_id: str | None = None
    jti: str = ""


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    """
    FastAPI dependency: decode and validate the Bearer JWT.
    Checks token expiry and revocation blocklist.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = token_service.decode_token(credentials.credentials)
    except JWTError as exc:
        log.warning("auth_invalid_token", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check token type
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type — use an access token",
        )

    # Check revocation blocklist
    jti = payload.get("jti", "")
    cache = getattr(request.app.state, "cache", None)
    if cache and jti:
        if await token_service.is_token_revoked(cache, jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
            )

    return CurrentUser(
        sub=payload["sub"],
        role=payload.get("role", "learner"),
        org_id=payload.get("orgId"),
        jti=jti,
    )


def require_role(*allowed_roles: str) -> Callable[..., Any]:
    """
    Factory that returns a FastAPI dependency enforcing role membership.

    Usage:
        @router.get("/admin-only", dependencies=[Depends(require_role("admin"))])
        async def admin_endpoint(): ...

    Or as a parameter:
        async def endpoint(user: CurrentUser = Depends(require_role("admin", "instructor"))):
            ...
    """
    async def _check_role(
        user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if user.role not in allowed_roles:
            log.warning(
                "rbac_denied",
                user_id=user.sub,
                user_role=user.role,
                required_roles=list(allowed_roles),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error": "insufficient_role",
                    "required": list(allowed_roles),
                    "current": user.role,
                },
            )
        return user

    return _check_role
