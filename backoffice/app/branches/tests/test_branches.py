from app.database.models import Stock


def test_admin_creates_branch(client, admin, login):
    response = client.post(
        "/branches",
        json={"name": "Jeddah Branch", "location": "Jeddah"},
        headers=login("admin", "admin123"),
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Jeddah Branch"


def test_create_branch_with_taken_name(client, admin, branch, login):
    response = client.post(
        "/branches",
        json={"name": "Riyadh Branch", "location": "Riyadh"},
        headers=login("admin", "admin123"),
    )
    assert response.status_code == 409


def test_admin_lists_branches(client, admin, branch, login):
    response = client.get("/branches", headers=login("admin", "admin123"))
    assert response.status_code == 200
    assert [b["name"] for b in response.json()] == ["Riyadh Branch"]


def test_admin_updates_branch(client, admin, branch, login):
    response = client.patch(
        f"/branches/{branch.id}",
        json={"location": "Riyadh North"},
        headers=login("admin", "admin123"),
    )
    assert response.status_code == 200
    assert response.json()["location"] == "Riyadh North"


def test_update_missing_branch(client, admin, login):
    response = client.patch(
        "/branches/999", json={"location": "X"}, headers=login("admin", "admin123")
    )
    assert response.status_code == 404


def test_admin_deletes_empty_branch(client, admin, login):
    headers = login("admin", "admin123")
    created = client.post("/branches", json={"name": "Empty", "location": "Dammam"}, headers=headers)

    response = client.delete(f"/branches/{created.json()['id']}", headers=headers)
    assert response.status_code == 200


def test_delete_branch_with_active_user(client, admin, user, branch, login):
    response = client.delete(f"/branches/{branch.id}", headers=login("admin", "admin123"))
    assert response.status_code == 409


def test_delete_branch_with_stock(client, admin, branch, login, db):
    db.add(Stock(branch_id=branch.id, product_id="HB-LAP-1001", quantity=5))
    db.commit()

    response = client.delete(f"/branches/{branch.id}", headers=login("admin", "admin123"))
    assert response.status_code == 409


def test_delete_missing_branch(client, admin, login):
    response = client.delete("/branches/999", headers=login("admin", "admin123"))
    assert response.status_code == 404


def test_user_cannot_access_branches(client, user, login):
    response = client.get("/branches", headers=login("staff", "staff123"))
    assert response.status_code == 403


def test_branches_without_token(client):
    response = client.get("/branches")
    assert response.status_code == 401
