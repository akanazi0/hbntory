"""DTO for changing a user's branch."""

from pydantic import BaseModel


class UpdateUserDto(BaseModel):
    """New branch for the user."""

    branch_id: int
