"""DTO for creating a user."""

from pydantic import BaseModel, Field

from app.database.models import UserRole


class CreateUserDto(BaseModel):
    """Data needed to create a user."""

    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=50)
    role: UserRole = UserRole.user
    branch_id: int | None = None
