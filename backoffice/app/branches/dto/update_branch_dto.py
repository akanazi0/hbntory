"""DTO for updating a branch."""

from pydantic import BaseModel, Field


class UpdateBranchDto(BaseModel):
    """Branch fields to change; only the sent ones are updated."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, min_length=1, max_length=255)
