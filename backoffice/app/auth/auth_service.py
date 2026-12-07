from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.database.models import User


class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def login(self, username: str, password: str) -> str | None:
        """Return an access token if credentials are valid, otherwise None."""
        user = self.db.scalar(select(User).where(User.username == username))
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.password_hash):
            return None
        return create_access_token(user.id)