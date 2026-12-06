from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.branches.dto.create_branch_dto import CreateBranchDto
from app.branches.dto.update_branch_dto import UpdateBranchDto
from app.database.models import Branch


class BranchService:
    """Business logic for branches."""

    def __init__(self, db: Session):
        """Store the session for all methods."""
        self.db = db

    def create_branch(self, data: CreateBranchDto) -> Branch:
        """Create a new branch."""
        if self.db.scalar(select(Branch).filter_by(name=data.name)):
            raise HTTPException(409, "Branch name taken")
        branch = Branch(**data.model_dump())
        self.db.add(branch)
        self.db.commit()
        return branch

    def get_branches(self) -> list[Branch]:
        """Return all branches."""
        return list(self.db.scalars(select(Branch)))

    def update_branch(self, branch_id: int, data: UpdateBranchDto) -> Branch:
        """Update the fields that were sent."""
        branch = self.db.get(Branch, branch_id)
        if not branch:
            raise HTTPException(404, "Branch not found")
        if data.name is not None:
            taken = self.db.scalar(select(Branch).filter_by(name=data.name))
            if taken and taken.id != branch_id:
                raise HTTPException(409, "Branch name taken")
        for key, value in data.model_dump(exclude_none=True).items():
            setattr(branch, key, value)
        self.db.commit()
        return branch

    def delete_branch(self, branch_id: int) -> Branch:
        """Delete a branch if it has no users or stock."""
        branch = self.db.get(Branch, branch_id)
        if not branch:
            raise HTTPException(404, "Branch not found")
        if branch.users or branch.stock_items:
            raise HTTPException(409, "Branch has users or stock")
        self.db.delete(branch)
        self.db.commit()
        return branch
