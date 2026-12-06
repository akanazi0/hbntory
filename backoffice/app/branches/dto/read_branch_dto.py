"""DTO for returning branch data."""

from datetime import datetime

from pydantic import ConfigDict

from app.branches.dto.create_branch_dto import CreateBranchDto


class ReadBranchDto(CreateBranchDto):
    """Branch data sent in responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
