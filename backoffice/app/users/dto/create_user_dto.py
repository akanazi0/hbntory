from pydantic import BaseModel, Field, field_validator

from app.database.models import UserRole


class CreateUserDto(BaseModel):
    """Data needed to create a user."""

    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=50)
    role: UserRole = UserRole.user
    branch_id: int | None = None

    @field_validator("password")
    @classmethod
    def password_max_bytes(cls, value: str) -> str:
        """Reject passwords longer than bcrypt's 72-byte limit."""
        if len(value.encode()) > 72:
            raise ValueError("Password is too long")
        return value
