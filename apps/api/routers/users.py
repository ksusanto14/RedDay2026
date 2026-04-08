"""
User profile router (US-011).

Endpoints:
  GET   /v1/users/me   — view current user profile
  PATCH /v1/users/me   — update display name
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user, require_role
from apps.api.schemas.users import UserResponse, UserUpdateRequest
from apps.api.services.auth_service import get_user_by_id
from packages.db.session import get_db

router = APIRouter(prefix="/v1/users", tags=["users"])


@router.get("/me", response_model=UserResponse, summary="Get current user profile")
async def get_me(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the authenticated user's profile."""
    db_user = await get_user_by_id(db, user.sub)
    if db_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return db_user


@router.patch("/me", response_model=UserResponse, summary="Update current user profile")
async def update_me(
    body: UserUpdateRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the authenticated user's display name."""
    db_user = await get_user_by_id(db, user.sub)
    if db_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if body.display_name is not None:
        db_user.display_name = body.display_name

    db_user.last_active_at = datetime.now(timezone.utc)
    await db.flush()
    await db.commit()
    return db_user
