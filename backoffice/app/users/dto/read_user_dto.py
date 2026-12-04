"""DTO for returning user data."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.database.models import UserRole


class ReadUserDto(BaseModel):
    """User data sent in responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: UserRole
    branch_id: int | None
    is_active: bool
    created_at: datetime
