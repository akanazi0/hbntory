"""DTO for updating a staff user's branch or password."""

from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.users.dto.password import Password


class UpdateUserDto(BaseModel):
    """Accept a branch assignment, a new password, or both."""

    branch_id: int | None = None
    password: Password | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def require_update(self) -> Self:
        if self.branch_id is None and self.password is None:
            raise ValueError("Provide a branch or a new password")
        return self
