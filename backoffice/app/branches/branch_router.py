"""Branch endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.branches.branch_service import BranchService
from app.branches.dto.create_branch_dto import CreateBranchDto
from app.branches.dto.read_branch_dto import ReadBranchDto
from app.branches.dto.update_branch_dto import UpdateBranchDto
from app.database.session import get_db
from app.auth.auth_dependencies import require_admin

router = APIRouter(prefix="/branches", tags=["branches"])


def get_service(db: Session = Depends(get_db)) -> BranchService:
    """Create a BranchService for each request."""
    return BranchService(db)


@router.post(
    "",
    response_model=ReadBranchDto,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_branch(data: CreateBranchDto, service=Depends(get_service)):
    """Create a new branch."""
    return service.create_branch(data)


@router.get(
    "", response_model=list[ReadBranchDto], dependencies=[Depends(require_admin)]
)
def get_branches(service=Depends(get_service)):
    """List all branches."""
    return service.get_branches()


@router.patch(
    "/{branch_id}", response_model=ReadBranchDto, dependencies=[Depends(require_admin)]
)
def update_branch(branch_id: int, data: UpdateBranchDto, service=Depends(get_service)):
    """Update a branch."""
    return service.update_branch(branch_id, data)


@router.delete(
    "/{branch_id}", response_model=ReadBranchDto, dependencies=[Depends(require_admin)]
)
def delete_branch(branch_id: int, service=Depends(get_service)):
    """Delete a branch."""
    return service.delete_branch(branch_id)
