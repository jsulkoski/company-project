import base64
import sys
from types import SimpleNamespace

from pydantic import SecretStr

from api.routers import applications


def test_application_email_includes_submission_and_cv(monkeypatch, client):
    sent = {}

    def fake_send(payload):
        sent.update(payload)
        return SimpleNamespace(error=None)

    fake_resend = SimpleNamespace(
        api_key=None,
        Emails=SimpleNamespace(send=fake_send),
    )
    monkeypatch.setitem(sys.modules, "resend", fake_resend)
    monkeypatch.setattr(
        applications,
        "get_settings",
        lambda: SimpleNamespace(
            resend_api_key=SecretStr("test-resend-key"),
            resend_from_email="onboarding@resend.dev",
            resend_to_email="recruiting@example.com",
        ),
    )

    response = client.post(
        "/applications",
        data={
            "first_name": "Ana",
            "last_name": "Garcia",
            "email": "ana@example.com",
            "phone": "+34612345678",
            "current_position": "Sales Manager",
            "years_experience": "8",
            "industry": "technology",
            "position_type": "executive",
            "english_level": "fluent",
            "referral_source": "linkedin",
            "comments": "Interested in leadership roles",
        },
        files={"cv_upload": ("ana-cv.pdf", b"sample cv", "application/pdf")},
    )

    assert response.status_code == 202
    assert response.json() == {"status": "accepted"}
    assert sent["to"] == ["recruiting@example.com"]
    assert sent["reply_to"] == "ana@example.com"
    assert sent["attachments"][0]["filename"] == "ana-cv.pdf"
    assert base64.b64decode(sent["attachments"][0]["content"]) == b"sample cv"
    assert "Sales Manager" in sent["html"]


def test_application_email_requires_resend_configuration(monkeypatch, client):
    monkeypatch.setattr(
        applications,
        "get_settings",
        lambda: SimpleNamespace(resend_api_key=None),
    )
    response = client.post(
        "/applications",
        data={
            "first_name": "Ana",
            "last_name": "Garcia",
            "email": "ana@example.com",
            "phone": "+34612345678",
            "current_position": "Sales Manager",
            "years_experience": "8",
            "industry": "technology",
            "position_type": "executive",
            "english_level": "fluent",
            "referral_source": "linkedin",
        },
        files={"cv_upload": ("ana-cv.pdf", b"sample cv", "application/pdf")},
    )
    assert response.status_code == 503
