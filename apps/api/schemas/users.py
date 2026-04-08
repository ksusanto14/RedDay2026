"""
User profile request / response schemas (US-011).
"""
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    role: str
    org_id: Optional[uuid.UUID] = None
    created_at: datetime
    last_active_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class UserUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=255)
