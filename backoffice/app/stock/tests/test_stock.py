import httpx
import pytest

from app.database.models import Branch, Stock


@pytest.fixture
def other_branch(db):
    branch = Branch(name="Jeddah Branch", location="Jeddah")
    db.add(branch)
    db.commit()
    return branch


def api_down(*args, **kwargs):
    raise httpx.ConnectError("down")


def add_stock(db, branch_id, product_id="HB-LAP-1001", quantity=10):
    stock = Stock(branch_id=branch_id, product_id=product_id, quantity=quantity)
    db.add(stock)
    db.commit()
    return stock


# ---------- user: list ----------


def test_user_lists_products(client, user, login):
    response = client.get("/products", headers=login("staff", "staff123"))
    assert response.status_code == 200
    assert response.json() == [
        {"sku": "HB-LAP-1001", "name": "Laptop", "unit_price": 799.0}
    ]


def test_products_require_staff(client, admin, login):
    assert client.get("/products").status_code == 401
    assert client.get("/products", headers=login("admin", "admin123")).status_code == 403


def test_products_unavailable(client, user, login, monkeypatch):
    monkeypatch.setattr("app.stock.external_api.httpx.get", api_down)
    response = client.get("/products", headers=login("staff", "staff123"))
    assert response.status_code == 503
    assert response.json() == {"detail": "Product service unavailable"}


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


def test_stock_includes_product_name(client, db, user, branch, login):
    add_stock(db, branch.id)

    response = client.get("/stock", headers=login("staff", "staff123"))
    assert response.json()[0]["product"]["name"] == "Laptop"


def test_stock_works_when_product_api_down(client, db, user, branch, login, monkeypatch):
    add_stock(db, branch.id)
    monkeypatch.setattr("app.stock.external_api.httpx.get", api_down)

    response = client.get("/stock", headers=login("staff", "staff123"))
    assert response.status_code == 200
    assert response.json()[0]["product"] is None


# ---------- user: create ----------


def test_user_adds_product_to_own_branch(client, user, branch, login):
    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "HB-LAP-1001", "quantity": 5},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 201
    assert response.json()["quantity"] == 5


def test_user_cannot_add_unknown_product(client, db, user, branch, login):
    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "NOPE-999", "quantity": 5},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 422
    assert db.query(Stock).count() == 0


def test_product_id_must_match_exactly(client, db, user, branch, login):
    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "hb-lap-1001", "quantity": 5},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 422
    assert db.query(Stock).count() == 0


def test_add_stock_when_product_api_down(client, db, user, branch, login, monkeypatch):
    monkeypatch.setattr("app.stock.external_api.httpx.get", api_down)
    response = client.post(
        "/stock",
        json={"branch_id": branch.id, "product_id": "HB-LAP-1001", "quantity": 5},
        headers=login("staff", "staff123"),
    )
    assert response.status_code == 503
    assert db.query(Stock).count() == 0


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


def test_zero_change_is_rejected(client, db, user, branch, login):
    stock = add_stock(db, branch.id, quantity=10)

    response = client.patch(
        f"/stock/{stock.id}", json={"change": 0}, headers=login("staff", "staff123")
    )
    assert response.status_code == 422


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
