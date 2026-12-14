"""DTO for returning user data."""

from datetime import datetime

from pydantic import AliasPath, BaseModel, ConfigDict, Field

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


class ReadCurrentUserDto(ReadUserDto):
    """Profile data for the signed-in user."""

    branch_location: str | None = Field(
        default=None, validation_alias=AliasPath("branch", "location")
    )
