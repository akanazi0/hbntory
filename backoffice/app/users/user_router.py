from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.users.dto.create_user_dto import CreateUserDto
from app.users.dto.update_user_dto import UpdateUserDto
from app.users.user_service import UserService
from app.users.dto.read_user_dto import ReadUserDto
from app.auth.auth_dependencies import require_admin

router = APIRouter(
    prefix="/users", tags=["users"], dependencies=[Depends(require_admin)]
)


def get_service(db: Session = Depends(get_db)) -> UserService:
    """Create a UserService for each request."""
    return UserService(db)


@router.post(
    "",
    response_model=ReadUserDto,
    status_code=201,
)
def create_user(data: CreateUserDto, service=Depends(get_service)):
    """Create a new user."""
    return service.create_user(data)


@router.get("", response_model=list[ReadUserDto])
def get_users(service=Depends(get_service)):
    """List active users."""
    return service.get_users()


@router.patch(
    "/{user_id}",
    response_model=ReadUserDto,
)
def update_user(
    user_id: int, data: UpdateUserDto, service=Depends(get_service)
):
    """Update a staff user's branch or password."""
    return service.update_user(user_id, data)


@router.delete(
    "/{user_id}",
    response_model=ReadUserDto,
)
def delete_user(user_id: int, service=Depends(get_service)):
    """Deactivate a user."""
    return service.delete_user(user_id)
