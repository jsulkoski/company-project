import hashlib
import re
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from jose import jwt
from pydantic import SecretStr

from api.config import get_settings
from api.database import get_database
from api.routers import auth as auth_router
from api.services import get_user_by_email


def register(client, email="person@example.com", password="safe-password-123"):
    return client.post("/users", json={"email": email, "password": password})


def login(client, email="person@example.com", password="safe-password-123"):
    return client.post("/auth/login", data={"username": email, "password": password})


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def fake_resend(monkeypatch, *, error=None):
    import sys

    sent = {}

    def send(payload):
        sent.update(payload)
        return SimpleNamespace(error=error)

    monkeypatch.setitem(
        sys.modules,
        "resend",
        SimpleNamespace(api_key=None, Emails=SimpleNamespace(send=send)),
    )
    return sent


def test_forgot_password_is_generic_for_registered_and_unknown_email(monkeypatch, client):
    register(client)
    sent = fake_resend(monkeypatch)
    monkeypatch.setattr(
        auth_router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={
                "resend_api_key": SecretStr("test-key"),
                "reset_password_url": "https://example.test/reset-password/",
            }
        ),
    )

    known = client.post("/auth/forgot-password", json={"email": "person@example.com"})
    unknown = client.post("/auth/forgot-password", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert sent["to"] == ["person@example.com"]
    assert "https://example.test/reset-password/?token=" in sent["html"]
    assert "30 minutes" in sent["text"]


def test_forgot_password_limits_each_normalized_email_per_hour(monkeypatch, client):
    register(client)
    sends = []

    def send(payload):
        sends.append(payload)
        return SimpleNamespace(error=None)

    import sys

    monkeypatch.setitem(
        sys.modules,
        "resend",
        SimpleNamespace(api_key=None, Emails=SimpleNamespace(send=send)),
    )
    monkeypatch.setattr(
        auth_router,
        "get_settings",
        lambda: get_settings().model_copy(update={"resend_api_key": SecretStr("test-key")}),
    )

    responses = [
        client.post("/auth/forgot-password", json={"email": email})
        for email in ["person@example.com", "PERSON@example.com", "Person@example.com", "person@example.com"]
    ]
    assert all(response.status_code == 200 for response in responses)
    assert all(response.json() == responses[0].json() for response in responses)
    assert len(sends) == auth_router.RESET_REQUEST_LIMIT
    records = get_database().password_reset_requests.all()
    assert len(records) == auth_router.RESET_REQUEST_LIMIT
    assert "person@example.com" not in records[0]["email_hash"]


def test_reset_token_is_single_use_and_updates_password(monkeypatch, client):
    register(client)
    sent = fake_resend(monkeypatch)
    monkeypatch.setattr(
        auth_router,
        "get_settings",
        lambda: get_settings().model_copy(update={"resend_api_key": SecretStr("test-key")}),
    )
    client.post("/auth/forgot-password", json={"email": "person@example.com"})

    url = re.search(r"https?://[^\s<]+", sent["text"]).group(0)
    token = parse_qs(urlparse(url).query)["token"][0]
    record = get_database().password_reset_tokens.all()[0]
    assert record["token_hash"] == hashlib.sha256(token.encode()).hexdigest()
    assert client.post(
        "/auth/reset-password", json={"token": token, "new_password": "new-safe-password-234"}
    ).status_code == 200
    audit = get_database().password_reset_audit.all()
    assert len(audit) == 1
    assert audit[0]["event"] == "password_reset"
    assert audit[0]["outcome"] == "succeeded"
    assert audit[0]["ip_address"] == "testclient"
    datetime.fromisoformat(audit[0]["timestamp"])
    assert login(client, password="new-safe-password-234").status_code == 200
    assert client.post(
        "/auth/reset-password", json={"token": token, "new_password": "another-safe-password-345"}
    ).status_code == 400
    assert get_database().password_reset_tokens.all()[0]["used"] is True
    assert [entry["outcome"] for entry in get_database().password_reset_audit.all()] == [
        "succeeded",
        "rejected",
    ]


def test_reset_rejects_expired_and_tampered_tokens(client):
    register(client)
    settings = get_settings()
    user = get_user_by_email(get_database(), "person@example.com")
    expired = jwt.encode(
        {
            "sub": user["id"],
            "purpose": "password_reset",
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
            "jti": "expired",
        },
        settings.secret_key.get_secret_value(),
        algorithm=settings.algorithm,
    )
    assert client.post(
        "/auth/reset-password", json={"token": expired, "new_password": "new-safe-password-234"}
    ).status_code == 400
    assert client.post(
        "/auth/reset-password", json={"token": "not-a-token", "new_password": "new-safe-password-234"}
    ).status_code == 400


def test_change_password_requires_auth_and_checks_current_password(client):
    register(client)
    assert client.post(
        "/auth/change-password",
        json={"current_password": "safe-password-123", "new_password": "new-safe-password-234"},
    ).status_code == 401
    token = login(client).json()["access_token"]
    bad = client.post(
        "/auth/change-password",
        headers=auth(token),
        json={"current_password": "wrong-password", "new_password": "new-safe-password-234"},
    )
    assert bad.status_code == 400
    changed = client.post(
        "/auth/change-password",
        headers=auth(token),
        json={"current_password": "safe-password-123", "new_password": "new-safe-password-234"},
    )
    assert changed.status_code == 200
    assert login(client, password="new-safe-password-234").status_code == 200
