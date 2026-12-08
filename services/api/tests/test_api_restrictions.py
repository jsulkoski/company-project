def test_all_five_non_auth_routes_reject_missing_token(client):
    assert client.get("/profiles/me").status_code == 401
    assert client.put("/profiles/me", json={"name": "Unauthenticated"}).status_code == 401
    assert client.get("/health").status_code == 401
    assert client.get("/system/status").status_code == 401
    assert client.get("/system/identity").status_code == 401
    assert client.get("/users").status_code == 401
    assert client.get("/auth/me").status_code == 401
    assert client.post(
        "/auth/change-password",
        json={"current_password": "old-password", "new_password": "new-password-123"},
    ).status_code == 401


def test_system_routes_require_valid_token(client):
    registration = client.post(
        "/users", json={"email": "system@example.com", "password": "safe-password-123"}
    )
    assert registration.status_code == 201
    token_response = client.post(
        "/auth/login", data={"username": "system@example.com", "password": "safe-password-123"}
    )
    token = token_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    status = client.get("/system/status", headers=headers)
    identity = client.get("/system/identity", headers=headers)
    health = client.get("/health", headers=headers)
    profile_read = client.get("/profiles/me", headers=headers)
    profile_update = client.put("/profiles/me", headers=headers, json={"name": "System User"})
    assert status.status_code == 200
    assert identity.status_code == 200
    assert health.status_code == 200
    assert profile_read.status_code == 200
    assert profile_update.status_code == 200
    assert status.json()["user_uuid"] == identity.json()["user_uuid"]
