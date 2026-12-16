import pytest
from sqlalchemy import func, select

from app.core.security import verify_password
from app.database import seed
from app.database.models import Base, Branch, Stock, User, UserRole
from app.database.session import SessionLocal, engine

STOCK_ROWS = sum(q is not None for quantities in seed.STOCK.values() for q in quantities)


@pytest.fixture
def seeded(monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "admin1234")
    monkeypatch.setenv("SEED_STAFF_PASSWORD", "staff1234")
    seed.main()
    db = SessionLocal()
    yield db
    db.close()
    Base.metadata.drop_all(engine)


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_seed_creates_branches(seeded):
    names = seeded.scalars(select(Branch.name)).all()
    assert sorted(names) == ["Dammam Branch", "Jeddah Branch", "Riyadh Branch"]


def test_seed_creates_admin(seeded):
    admin = seeded.scalar(select(User).where(User.username == "admin"))
    assert admin.role == UserRole.admin
    assert admin.branch_id is None
    assert verify_password("admin1234", admin.password_hash)


def test_seed_creates_staff_with_branches(seeded):
    staff = seeded.scalars(select(User).where(User.role == UserRole.user)).all()
    assert sorted(u.username for u in staff) == ["dammam_staff", "jeddah_staff", "riyadh_staff"]
    assert all(u.branch_id is not None for u in staff)
    assert all(verify_password("staff1234", u.password_hash) for u in staff)


def test_seed_creates_stock(seeded):
    assert count(seeded, Stock) == STOCK_ROWS


def test_seed_twice_adds_nothing(seeded):
    seed.main()
    assert count(seeded, Branch) == 3
    assert count(seeded, User) == 4
    assert count(seeded, Stock) == STOCK_ROWS
