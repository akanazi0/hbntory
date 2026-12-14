from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.auth.auth_dependencies import get_current_user
from app.auth.auth_service import AuthService
from app.auth.dto.read_token_dto import ReadTokenDto
from app.database.models import User
from app.database.session import get_db
from app.users.dto.read_user_dto import ReadCurrentUserDto

router = APIRouter(prefix="/auth", tags=["auth"])


def get_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(db)


@router.post("/login", response_model=ReadTokenDto)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    service: AuthService = Depends(get_service),
):
    token = service.login(form.username, form.password)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    return ReadTokenDto(access_token=token)


@router.get("/me", response_model=ReadCurrentUserDto)
def me(current_user: User = Depends(get_current_user)):
    return current_user
