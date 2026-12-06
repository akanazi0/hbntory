"""DTO for creating a branch."""

from pydantic import BaseModel, Field


class CreateBranchDto(BaseModel):
    """Data needed to create a branch."""

    name: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=255)
