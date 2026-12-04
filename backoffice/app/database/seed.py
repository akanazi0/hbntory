"""Seed the database with default data.

Creates (only if missing):
    - 2 branches
    - 1 admin user   (no branch)
    - 1 normal user  (linked to the first branch)
    - a few stock rows per branch
"""

import os
import bcrypt
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from schema import Base, Branch, Stock, User, UserRole

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./app/hbntory.db",
)

ADMIN_USERNAME = "ADMIN"
ADMIN_PASSWORD = "Admin123"
USER_USERNAME = "USER"
USER_PASSWORD = "User123"

BRANCHES = [
    {"name": "Main Branch", "location": "Riyadh"},
    {"name": "Jeddah Branch", "location": "Jeddah"},
]

STOCK = {
    "Iphone 17 pro": 50,
    "Playstation 5": 20,
    "red T-shirt": 0,
}


def hash_password(password: str) -> str:
    """Hash a password with bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def get_or_create_branch(session: Session, name: str, location: str) -> Branch:
    """Get a branch by name, or create it."""
    branch = session.scalar(select(Branch).where(Branch.name == name))
    if branch is None:
        branch = Branch(name=name, location=location)
        session.add(branch)
        session.flush()
        print(f"+ branch: {name}")
    return branch


def get_or_create_user(
    session: Session,
    username: str,
    password: str,
    role: UserRole,
    branch: Branch | None,
) -> User:
    """Get a user by username, or create it."""
    user = session.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            branch_id=branch.id if branch else None,
        )
        session.add(user)
        print(f"+ user: {username} ({role.value})")
    return user


def get_or_create_stock(
    session: Session, branch: Branch, product_id: str, quantity: int
) -> None:
    """Add a stock row if it does not exist."""
    exists = session.scalar(
        select(Stock).where(
            Stock.branch_id == branch.id, Stock.product_id == product_id
        )
    )
    if exists is None:
        session.add(
            Stock(
                branch_id=branch.id,
                product_id=product_id,
                quantity=quantity,
            )
        )
        print(f"+ stock: {branch.name} / {product_id} = {quantity}")


def seed() -> None:
    """Create the tables and insert the default data."""
    engine = create_engine(DATABASE_URL)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        branches = [get_or_create_branch(session, **b) for b in BRANCHES]

        get_or_create_user(
            session, ADMIN_USERNAME, ADMIN_PASSWORD, UserRole.admin, None
        )
        get_or_create_user(
            session, USER_USERNAME, USER_PASSWORD, UserRole.user, branches[0]
        )

        for branch in branches:
            for product_id, qty in STOCK.items():
                get_or_create_stock(session, branch, product_id, qty)

        session.commit()

    print("Seed done.")
    print(f"  admin -> {ADMIN_USERNAME} / {ADMIN_PASSWORD}")
    print(f"  user  -> {USER_USERNAME} / {USER_PASSWORD}")


if __name__ == "__main__":
    seed()
