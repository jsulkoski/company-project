from datetime import UTC, datetime, timedelta

from jose import jwt

from api.config import get_settings


def register(client, email="person@example.com", password="safe-password-123", **extra):
    return client.post("/users", json={"email": email, "password": password, **extra})


def login(client, email="person@example.com", password="safe-password-123"):
    return client.post("/auth/login", data={"username": email, "password": password})


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_registration_hashes_password_and_links_profile(client):
    response = register(client, name="Taylor", phone="+34 600", address="Valencia")
    assert response.status_code == 201
    user = response.json()
    assert user["role"] == "user"
    assert "password" not in user and "hashed_password" not in user

    from api.database import get_database

    stored_user = get_database().users.all()[0]
    assert stored_user["hashed_password"] != "safe-password-123"
    assert stored_user["hashed_password"].startswith("$2")
    profile_response = login(client)
    assert profile_response.status_code == 200
    token = profile_response.json()["access_token"]
    me = client.get("/auth/me", headers=auth(token)).json()
    assert me["profile"]["name"] == "Taylor"
    assert me["profile"]["phone"] == "+34 600"
    assert me["profile"]["address"] == "Valencia"


def test_registration_rejects_role_input_and_duplicate_email(client):
    assert register(client, role="admin").status_code == 422
    assert register(client).status_code == 201
    response = register(client)
    assert response.status_code == 409


def test_login_rejects_wrong_password(client):
    register(client)
    assert login(client, password="wrong-password").status_code == 401


def test_non_admin_cannot_change_role_or_delete_another_user(client):
    first = register(client).json()
    token = login(client).json()["access_token"]
    second = register(client, email="second@example.com").json()
    assert client.put(
        f"/users/{first['id']}", headers=auth(token), json={"role": "admin"}
    ).status_code == 403
    assert client.delete(f"/users/{second['id']}", headers=auth(token)).status_code == 403


def test_protected_routes_reject_missing_malformed_and_expired_tokens(client):
    register(client)
    assert client.get("/profiles/me").status_code == 401
    assert client.get("/profiles/me", headers=auth("not-a-jwt")).status_code == 401
    settings = get_settings()
    expired = jwt.encode(
        {"sub": "some-id", "exp": datetime.now(UTC) - timedelta(minutes=1)},
        settings.secret_key.get_secret_value(),
        algorithm=settings.algorithm,
    )
    assert client.get("/profiles/me", headers=auth(expired)).status_code == 401


def test_user_ownership_and_profile_update(client):
    first = register(client).json()
    token_one = login(client).json()["access_token"]
    second_email = "other@example.com"
    register(client, email=second_email, name="Other")
    token_two = login(client, email=second_email).json()["access_token"]

    assert client.get(f"/users/{first['id']}", headers=auth(token_two)).status_code == 403
    assert client.put(
        "/profiles/me", headers=auth(token_one), json={"name": "Updated", "phone": "123"}
    ).json()["name"] == "Updated"
    assert client.put(
        f"/users/{first['id']}", headers=auth(token_two), json={"email": "changed@example.com"}
    ).status_code == 403


def test_admin_role_change_and_user_crud(client):
    register(client, email="admin@example.com")
    from api.database import get_database

    get_database().users.update({"role": "admin"}, doc_ids=[get_database().users.all()[0].doc_id])
    admin_token = login(client, email="admin@example.com").json()["access_token"]
    assert client.get("/users", headers=auth(admin_token)).status_code == 200

    other = register(client, email="member@example.com", name="Member").json()
    updated = client.put(f"/users/{other['id']}", headers=auth(admin_token), json={"role": "manager"})
    assert updated.status_code == 200
    assert updated.json()["role"] == "manager"
    deleted = client.delete(f"/users/{other['id']}", headers=auth(admin_token))
    assert deleted.status_code == 204
    assert login(client, email="member@example.com").status_code == 401
