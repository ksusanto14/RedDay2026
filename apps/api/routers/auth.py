"""
Auth router — registration, login, refresh, logout (US-006, US-007, US-008).

Endpoints:
  POST /v1/auth/register  — create a new user
  POST /v1/auth/login     — authenticate with email+password
  POST /v1/auth/refresh   — exchange refresh token for new token pair
  POST /v1/auth/logout    — revoke refresh token
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from apps.api.schemas.auth import (
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from apps.api.services import auth_service, token_service
from packages.db.session import get_db

router = APIRouter(prefix="/v1/auth", tags=["auth"])


def _get_cache(request: Request):
    cache = getattr(request.app.state, "cache", None)
    if cache is None:
        raise HTTPException(status_code=503, detail="Cache service unavailable")
    return cache


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Create a new user account and return a token pair."""
    try:
        user = await auth_service.register_user(
            db=db,
            email=body.email,
            password=body.password,
            display_name=body.display_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    await db.commit()

    org_id = str(user.org_id) if user.org_id else None
    access, refresh, expires_in = token_service.create_token_pair(
        str(user.id), user.role, org_id
    )
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=expires_in,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Log in with email and password",
)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate and return a token pair."""
    cache = _get_cache(request)

    try:
        user = await auth_service.authenticate_user(
            db=db,
            cache=cache,
            email=body.email,
            password=body.password,
        )
    except ValueError as exc:
        detail = str(exc)
        if "locked" in detail.lower():
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=detail)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)

    await db.commit()

    org_id = str(user.org_id) if user.org_id else None
    access, refresh, expires_in = token_service.create_token_pair(
        str(user.id), user.role, org_id
    )
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=expires_in,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh an access token",
)
async def refresh(body: RefreshRequest, request: Request):
    """Exchange a valid refresh token for a new access + refresh pair."""
    cache = _get_cache(request)

    try:
        payload = token_service.decode_token(body.refresh_token)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is not a refresh token",
        )

    # Revoke the old refresh token (rotation)
    old_jti = payload.get("jti", "")
    if old_jti:
        if await token_service.is_token_revoked(cache, old_jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has already been used",
            )
        await token_service.revoke_token(cache, old_jti)

    # Issue new pair
    user_id = payload["sub"]
    # We'd normally look up current role from DB; for now use a default
    access, new_refresh, expires_in = token_service.create_token_pair(user_id, "learner")

    return TokenResponse(
        access_token=access,
        refresh_token=new_refresh,
        expires_in=expires_in,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Log out (revoke refresh token)",
)
async def logout(
    body: RefreshRequest,
    request: Request,
    _user: CurrentUser = Depends(get_current_user),
):
    """Revoke the refresh token to end the session."""
    cache = _get_cache(request)

    try:
        payload = token_service.decode_token(body.refresh_token)
        jti = payload.get("jti", "")
        if jti:
            await token_service.revoke_token(cache, jti)
    except JWTError:
        pass  # Token already expired — still a valid logout

    return MessageResponse(message="Logged out successfully")
