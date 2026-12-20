from app.database.models import Branch, Stock, User, UserRole


def new_user(branch_id, username="ali", role="user", password="ali12345"):
    data = {"username": username, "password": password, "role": role}
    if branch_id is not None:
        data["branch_id"] = branch_id
    return data


# ---------- create ----------

def test_admin_creates_user(client, admin, branch, login):
    response = client.post("/users", json=new_user(branch.id), headers=login("admin", "admin123"))
    assert response.status_code == 201
    assert response.json()["username"] == "ali"
    assert response.json()["branch_id"] == branch.id


def test_create_user_with_taken_username(client, admin, user, branch, login):
    response = client.post(
        "/users", json=new_user(branch.id, username="staff"), headers=login("admin", "admin123")
    )
    assert response.status_code == 409


def test_create_user_without_branch(client, admin, login):
    response = client.post("/users", json=new_user(None), headers=login("admin", "admin123"))
    assert response.status_code == 400


def test_create_admin_with_branch(client, admin, branch, login):
    response = client.post(
        "/users", json=new_user(branch.id, role="admin"), headers=login("admin", "admin123")
    )
    assert response.status_code == 422


def test_cannot_create_another_admin(client, db, admin, login):
    response = client.post(
        "/users", json=new_user(None, role="admin"), headers=login("admin", "admin123")
    )
    assert response.status_code == 422
    assert db.query(User).filter_by(role=UserRole.admin).count() == 1


def test_create_user_with_missing_branch(client, admin, login):
    response = client.post("/users", json=new_user(999), headers=login("admin", "admin123"))
    assert response.status_code == 404


def test_create_user_with_short_password(client, admin, branch, login):
    response = client.post(
        "/users", json=new_user(branch.id, password="123"), headers=login("admin", "admin123")
    )
    assert response.status_code == 422


# ---------- list ----------

def test_list_shows_only_active_users(client, db, admin, user, login):
    user.is_active = False
    db.commit()

    response = client.get("/users", headers=login("admin", "admin123"))
    assert response.status_code == 200
    assert [u["username"] for u in response.json()] == ["admin"]


# ---------- update ----------

def test_admin_changes_user_branch(client, db, admin, user, login):
    other = Branch(name="Jeddah Branch", location="Jeddah")
    db.add(other)
    db.commit()

    response = client.patch(
        f"/users/{user.id}", json={"branch_id": other.id}, headers=login("admin", "admin123")
    )
    assert response.status_code == 200
    assert response.json()["branch_id"] == other.id


def test_admin_changes_user_password(client, admin, user, login):
    response = client.patch(
        f"/users/{user.id}", json={"password": "newpass123"}, headers=login("admin", "admin123")
    )
    assert response.status_code == 200

    old = client.post("/auth/login", data={"username": "staff", "password": "staff123"})
    new = client.post("/auth/login", data={"username": "staff", "password": "newpass123"})
    assert old.status_code == 401
    assert new.status_code == 200


def test_update_with_empty_body(client, admin, user, login):
    response = client.patch(f"/users/{user.id}", json={}, headers=login("admin", "admin123"))
    assert response.status_code == 422


def test_update_to_missing_branch(client, admin, user, login):
    response = client.patch(
        f"/users/{user.id}", json={"branch_id": 999}, headers=login("admin", "admin123")
    )
    assert response.status_code == 404


def test_cannot_update_admin(client, admin, login):
    response = client.patch(
        f"/users/{admin.id}", json={"password": "newpass123"}, headers=login("admin", "admin123")
    )
    assert response.status_code == 400


def test_update_missing_user(client, admin, login):
    response = client.patch(
        "/users/999", json={"password": "newpass123"}, headers=login("admin", "admin123")
    )
    assert response.status_code == 404


# ---------- delete ----------

def test_admin_soft_deletes_user(client, db, admin, user, login):
    response = client.delete(f"/users/{user.id}", headers=login("admin", "admin123"))
    assert response.status_code == 200

    db.refresh(user)
    assert db.get(User, user.id) is not None
    assert user.is_active is False


def test_delete_user_keeps_branch_stock(client, db, admin, user, branch, login):
    db.add(Stock(branch_id=branch.id, product_id="HB-LAP-1001", quantity=5))
    db.commit()

    client.delete(f"/users/{user.id}", headers=login("admin", "admin123"))
    assert db.query(Stock).filter_by(branch_id=branch.id).count() == 1


def test_delete_user_twice(client, admin, user, login):
    headers = login("admin", "admin123")
    client.delete(f"/users/{user.id}", headers=headers)

    response = client.delete(f"/users/{user.id}", headers=headers)
    assert response.status_code == 404


# ---------- permissions ----------

def test_staff_cannot_access_users(client, user, login):
    response = client.get("/users", headers=login("staff", "staff123"))
    assert response.status_code == 403


def test_staff_cannot_create_user(client, user, branch, login):
    response = client.post("/users", json=new_user(branch.id), headers=login("staff", "staff123"))
    assert response.status_code == 403


def test_staff_cannot_update_user(client, user, login):
    response = client.patch(
        f"/users/{user.id}", json={"password": "newpass123"}, headers=login("staff", "staff123")
    )
    assert response.status_code == 403


def test_staff_cannot_delete_user(client, user, login):
    response = client.delete(f"/users/{user.id}", headers=login("staff", "staff123"))
    assert response.status_code == 403


def test_users_without_token(client):
    response = client.get("/users")
    assert response.status_code == 401
