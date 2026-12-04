from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.security import hash_password
from app.database.models import Branch, User
from app.users.dto.create_user_dto import CreateUserDto


class UserService:
    """Business logic for users."""

    def __init__(self, db: Session):
        """Store the session for all methods."""
        self.db = db

    def create_user(self, data: CreateUserDto) -> User:
        """Create a new user."""
        taken = select(User).where(User.username == data.username)
        if self.db.scalar(taken):
            raise HTTPException(status.HTTP_409_CONFLICT, "Username taken")
        if data.branch_id and not self.db.get(Branch, data.branch_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found")

        user = User(
            username=data.username,
            password_hash=hash_password(data.password),
            role=data.role,
            branch_id=data.branch_id,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def delete_user(self, user_id: int) -> User:
        """Deactivate a user (soft delete) and return it."""
        user = self.db.get(User, user_id)
        if user is None or not user.is_active:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
        user.is_active = False
        self.db.commit()
        self.db.refresh(user)
        return user
