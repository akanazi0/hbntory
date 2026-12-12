from pydantic import BaseModel, Field

from app.database.models import UserRole
from app.users.dto.password import Password


class CreateUserDto(BaseModel):
    """Data needed to create a user."""

    username: str = Field(min_length=3, max_length=50)
    password: Password = Field(repr=False)
    role: UserRole = UserRole.user
    branch_id: int | None = None
