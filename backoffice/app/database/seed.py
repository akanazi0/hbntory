import os
import secrets
import sys

from sqlalchemy import delete, func, select

from app.core.security import hash_password
from app.database.models import Base, Branch, Stock, User, UserRole
from app.database.session import SessionLocal, engine

CITIES = ["Riyadh", "Jeddah", "Dammam"]

STAFF = {"riyadh_staff": "Riyadh", "jeddah_staff": "Jeddah", "dammam_staff": "Dammam"}

STOCK = {
    "HB-LAP-1001": (12, 5, 0),
    "HB-LAP-1002": (3, None, 8),
    "HB-MON-2101": (6, 1, 4),
    "HB-MON-2102": (None, 7, 2),
    "HB-DCK-3001": (9, 9, 9),
    "HB-KBD-4101": (25, 14, 18),
    "HB-KBD-4102": (4, None, None),
    "HB-MSE-4201": (40, 22, 31),
    "HB-CAM-5101": (None, 6, None),
    "HB-MIC-5201": (None, None, 5),
    "HB-HDS-5301": (10, 0, 3),
    "HB-RTR-6101": (2, 4, None),
    "HB-SWT-6201": (None, 3, 3),
    "HB-CBL-6301": (120, 80, 95),
    "HB-SSD-7101": (15, 10, 0),
    "HB-SSD-7102": (5, 2, 7),
    "HB-USB-7201": (60, 45, 50),
    "HB-USB-7202": (0, 12, None),
    "HB-PWR-8101": (8, None, 6),
    "HB-PWR-8102": (3, 3, 0),
    "HB-PWR-8201": (None, 2, 1),
    "HB-CHR-9101": (14, 6, 9),
    "HB-DSK-9201": (2, 1, None),
    "HB-WHT-9301": (None, None, 1),
    "HB-BAG-1011": (18, 11, 7),
    "HB-BAG-1012": (0, 4, None),
    "HB-DEV-1111": (7, None, None),
    "HB-DEV-1112": (None, 5, None),
    "HB-DEV-1113": (3, 3, 3),
    "HB-ACC-1211": (35, 20, 28),
    "HB-ACC-1212": (None, 9, 12),
    "HB-OLD-1301": (None, None, None),
    "HB-SEC-1401": (6, 2, 4),
    "HB-SEC-1402": (None, None, 2),
    "HB-PRN-1501": (1, 2, None),
    "HB-LBL-1502": (30, 0, 15),
    "HB-SCN-1601": (None, 3, None),
    "HB-TAB-1701": (5, 4, 6),
    "HB-TAB-1702": (None, None, None),
    "HB-LGT-1801": (None, None, None),
}


def get_password(name):
    password = os.getenv(name)
    if password is None:
        return secrets.token_urlsafe(12)
    if not 8 <= len(password) <= 50:
        sys.exit(f"{name} must be 8-50 characters.")
    return password


def main():
    admin_password = get_password("SEED_ADMIN_PASSWORD")
    staff_password = get_password("SEED_STAFF_PASSWORD")
    Base.metadata.create_all(engine)

    with SessionLocal.begin() as db:
        branches = {}
        for city in CITIES:
            branch = db.scalar(
                select(Branch).where(func.lower(Branch.location) == city.lower()).order_by(Branch.id)
            )
            if branch is None:
                branch = Branch(name=f"{city} Branch", location=city)
                db.add(branch)
                db.flush()
            branches[city] = branch

        created = []
        if not db.scalar(select(User).where(User.role == UserRole.admin, User.is_active)):
            db.add(User(username="admin", password_hash=hash_password(admin_password), role=UserRole.admin))
            created.append(("admin", admin_password))

        for username, city in STAFF.items():
            if not db.scalar(select(User).where(User.username == username)):
                db.add(User(
                    username=username,
                    password_hash=hash_password(staff_password),
                    role=UserRole.user,
                    branch_id=branches[city].id,
                ))
                created.append((username, staff_password))

        removed = 0
        if "--remove-unknown" in sys.argv:
            removed = db.execute(delete(Stock).where(Stock.product_id.not_in(STOCK))).rowcount

        existing = set(db.execute(select(Stock.branch_id, Stock.product_id)).all())
        inserted = 0
        for sku, quantities in STOCK.items():
            for city, quantity in zip(CITIES, quantities):
                branch_id = branches[city].id
                if quantity is not None and (branch_id, sku) not in existing:
                    db.add(Stock(branch_id=branch_id, product_id=sku, quantity=quantity))
                    inserted += 1

    print(f"Stock: {inserted} inserted, {removed} removed")
    for username, password in created:
        print(f"Created {username} / {password}")


if __name__ == "__main__":
    main()
