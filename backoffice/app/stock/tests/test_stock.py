import pytest

from app.database.models import Branch, Stock


@pytest.fixture
def other_branch(db):
    branch = Branch(name="Jeddah Branch", location="Jeddah")
    db.add(branch)
    db.commit()
    return branch


def add_stock(db, branch_id, product_id="HB-LAP-1001", quantity=10):
    stock = Stock(branch_id=branch_id, product_id=product_id, quantity=quantity)
    db.add(stock)
    db.commit()
    return stock


# ---------- user: list ----------


def test_user_sees_only_own_branch_stock(client, db, user, branch, other_branch, login):
    add_stock(db, branch.id)
    add_stock(db, other_branch.id)

    response = client.get("/stock", headers=login("staff", "staff123"))
    assert response.status_code == 200
    assert [s["branch_id"] for s in response.json()] == [branch.id]


def test_user_cannot_list_other_branch_by_changing_branch_id(
    client, db, user, branch, other_branch, login
):
    add_stock(db, other_branch.id)

    response = client.get(
        f"/stock?branch_id={other_branch.id}", headers=login("staff", "staff123")
    )
    assert response.json() == []


# ---------- user: create ----------


def test_user_adds_product_to_own_branch(client, user, branch, login):
    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "HB-LAP-1001", "quantity": 5},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 201
    assert response.json()["quantity"] == 5


def test_user_cannot_add_to_other_branch(client, user, other_branch, login):
    response = client.post(
        "/stock",
        json={"branch_id": other_branch.id, "product_id": "HB-LAP-1001", "quantity": 5},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 404


def test_user_cannot_add_same_product_twice(client, db, user, branch, login):
    add_stock(db, branch.id)

    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "HB-LAP-1001", "quantity": 5},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 409


def test_user_cannot_add_negative_quantity(client, user, branch, login):
    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "HB-LAP-1001", "quantity": -1},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 422


# ---------- user: update quantity ----------


def test_user_increases_quantity(client, db, user, branch, login):
    stock = add_stock(db, branch.id, quantity=10)

    response = client.patch(
        f"/stock/{stock.id}", json={"change": 3}, headers=login("staff", "staff123")
    )
    assert response.status_code == 200
    assert response.json()["quantity"] == 13


def test_user_decreases_quantity(client, db, user, branch, login):
    stock = add_stock(db, branch.id, quantity=10)

    response = client.patch(
        f"/stock/{stock.id}", json={"change": -4}, headers=login("staff", "staff123")
    )
    assert response.status_code == 200
    assert response.json()["quantity"] == 6


def test_user_cannot_remove_more_than_available(client, db, user, branch, login):
    stock = add_stock(db, branch.id, quantity=10)

    response = client.patch(
        f"/stock/{stock.id}", json={"change": -11}, headers=login("staff", "staff123")
    )
    assert response.status_code == 400

    db.refresh(stock)
    assert stock.quantity == 10


def test_user_cannot_update_other_branch_stock(client, db, user, other_branch, login):
    stock = add_stock(db, other_branch.id, quantity=10)

    response = client.patch(
        f"/stock/{stock.id}", json={"change": 1}, headers=login("staff", "staff123")
    )
    assert response.status_code == 404


def test_user_update_missing_stock(client, user, login):
    response = client.patch(
        "/stock/999", json={"change": 1}, headers=login("staff", "staff123")
    )
    assert response.status_code == 404


# ---------- user: delete ----------


def test_user_deletes_own_stock(client, db, user, branch, login):
    stock = add_stock(db, branch.id)

    response = client.delete(f"/stock/{stock.id}", headers=login("staff", "staff123"))
    assert response.status_code == 200
    assert db.get(Stock, stock.id) is None


def test_user_cannot_delete_other_branch_stock(client, db, user, other_branch, login):
    stock = add_stock(db, other_branch.id)

    response = client.delete(f"/stock/{stock.id}", headers=login("staff", "staff123"))
    assert response.status_code == 404


# ---------- admin: no stock access ----------


def test_admin_cannot_list_stock(client, admin, login):
    response = client.get("/stock", headers=login("admin", "admin123"))
    assert response.status_code == 403


def test_admin_cannot_add_stock(client, admin, branch, login):
    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "HB-LAP-1001", "quantity": 5},
        headers=login("admin", "admin123"),
    )
    assert response.status_code == 403


def test_admin_cannot_update_stock(client, db, admin, branch, login):
    stock = add_stock(db, branch.id)

    response = client.patch(
        f"/stock/{stock.id}", json={"change": 1}, headers=login("admin", "admin123")
    )
    assert response.status_code == 403


def test_admin_cannot_delete_stock(client, db, admin, branch, login):
    stock = add_stock(db, branch.id)

    response = client.delete(f"/stock/{stock.id}", headers=login("admin", "admin123"))
    assert response.status_code == 403


# ---------- no token ----------


def test_stock_without_token(client):
    response = client.get("/stock")
    assert response.status_code == 401
