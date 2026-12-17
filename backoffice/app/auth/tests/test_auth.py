def test_login_success(client, user):
    response = client.post("/auth/login", data={"username": "staff", "password": "staff123"})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_wrong_password(client, user):
    response = client.post("/auth/login", data={"username": "staff", "password": "wrong123"})
    assert response.status_code == 401


def test_login_unknown_user(client):
    response = client.post("/auth/login", data={"username": "nobody", "password": "staff123"})
    assert response.status_code == 401


def test_deleted_user_cannot_login(client, db, user):
    user.is_active = False
    db.commit()

    response = client.post("/auth/login", data={"username": "staff", "password": "staff123"})
    assert response.status_code == 401


def test_deleted_user_old_token_rejected(client, db, user, login):
    headers = login("staff", "staff123")
    user.is_active = False
    db.commit()

    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 401


def test_me_returns_current_user(client, user, login):
    response = client.get("/auth/me", headers=login("staff", "staff123"))
    assert response.status_code == 200
    assert response.json()["username"] == "staff"


def test_me_without_token(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_me_with_invalid_token(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401
