from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.security import hash_password
from app.database.models import Branch, User, UserRole
from app.users.dto.create_user_dto import CreateUserDto
from app.users.dto.update_user_dto import UpdateUserDto


class UserService:
    """Business logic for users."""

    def __init__(self, db: Session):
        """Store the session for all methods."""
        self.db = db

    def create_user(self, data: CreateUserDto) -> User:
        """Create a new user."""
        if data.role == UserRole.admin:
            raise HTTPException(422, "Cannot create another admin")
        taken = select(User).where(User.username == data.username)
        if self.db.scalar(taken):
            raise HTTPException(409, "Username taken")
        has_branch = data.branch_id is not None
        if data.role == UserRole.admin and has_branch:
            raise HTTPException(400, "Admin must not have a branch")
        if data.role == UserRole.user and not has_branch:
            raise HTTPException(400, "User must have a branch")
        if has_branch and not self.db.get(Branch, data.branch_id):
            raise HTTPException(404, "Branch not found")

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

    def get_users(self) -> list[User]:
        """Return all active users."""
        query = select(User).where(User.is_active.is_(True))
        return list(self.db.scalars(query))

    def update_user(self, user_id: int, data: UpdateUserDto) -> User:
        """Update a staff user's branch or password."""
        user = self.db.get(User, user_id)
        if user is None or not user.is_active:
            raise HTTPException(404, "User not found")
        if user.role == UserRole.admin:
            if data.branch_id is not None:
                raise HTTPException(400, "Admin cannot have a branch")
            raise HTTPException(400, "Admin password is protected")

        if data.branch_id is not None:
            if not self.db.get(Branch, data.branch_id):
                raise HTTPException(404, "Branch not found")
            user.branch_id = data.branch_id

        if data.password is not None:
            user.password_hash = hash_password(data.password)

        self.db.commit()
        self.db.refresh(user)
        return user

    def delete_user(self, user_id: int) -> User:
        """Deactivate a user (soft delete) and return it."""
        user = self.db.get(User, user_id)
        if user is None or not user.is_active:
            raise HTTPException(404, "User not found")
        user.is_active = False
        self.db.commit()
        self.db.refresh(user)
        return user
