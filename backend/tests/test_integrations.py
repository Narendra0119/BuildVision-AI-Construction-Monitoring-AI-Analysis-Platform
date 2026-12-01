import json

from cryptography.fernet import Fernet
from sqlalchemy import select

from app.core.config import settings
from app.db.models import ApiIntegration, Role, User
from app.routers import integrations


def register_and_login(client, email):
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "Integration Admin",
            "password": "correct-horse-42",
        },
    )
    assert response.status_code == 201
    token = client.post(
        "/auth/login",
        json={"email": email, "password": "correct-horse-42"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_admin(db_session, email):
    user = db_session.scalar(select(User).where(User.email == email))
    admin_role = db_session.scalar(select(Role).where(Role.name == "admin"))
    user.roles.append(admin_role)
    db_session.commit()


def test_integration_access_is_admin_only(client, db_session):
    preflight = client.options(
        "/admin/integrations/ai-vision",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert preflight.status_code == 200
    assert "PUT" in preflight.headers["access-control-allow-methods"]

    member_headers = register_and_login(client, "integration-member@example.com")
    assert client.get(
        "/admin/integrations", headers=member_headers
    ).status_code == 403
    make_admin(db_session, "integration-member@example.com")

    assert client.get("/admin/integrations").status_code == 401
    assert client.get("/admin/integrations", headers=member_headers).status_code == 200


def test_integrations_are_validated_encrypted_and_disconnected(
    client, db_session, monkeypatch
):
    headers = register_and_login(client, "integration-admin@example.com")
    make_admin(db_session, "integration-admin@example.com")
    monkeypatch.setattr(
        settings,
        "integration_encryption_key",
        Fernet.generate_key().decode("ascii"),
    )
    checks = iter(
        [
            (True, "The API connection was validated successfully."),
            (False, "The API returned HTTP 401."),
            (True, "The API connection was validated successfully."),
        ]
    )
    monkeypatch.setattr(integrations, "check_connection", lambda *args: next(checks))
    payload = {
        "api_url": "https://api.example.com/v1/health",
        "api_key": "do-not-return-this-key",
        "settings": {"api_key_header": "Authorization", "api_key_scheme": "Bearer"},
    }

    tested = client.post(
        "/admin/integrations/ai-vision/test", headers=headers, json=payload
    )
    assert tested.status_code == 200
    assert tested.json()["status"] == "connected"
    assert client.get("/admin/integrations", headers=headers).json()[0]["status"] == "not_connected"

    failed = client.put(
        "/admin/integrations/ai-vision", headers=headers, json=payload
    )
    assert failed.status_code == 200
    assert failed.json()["status"] == "failed"
    failed_record = db_session.get(ApiIntegration, "ai-vision")
    assert failed_record is not None
    assert failed_record.encrypted_credentials is None

    connected = client.put(
        "/admin/integrations/ai-vision", headers=headers, json=payload
    )
    assert connected.status_code == 200
    assert connected.json()["status"] == "connected"
    assert "do-not-return-this-key" not in connected.text
    record = db_session.get(ApiIntegration, "ai-vision")
    assert record is not None and record.encrypted_credentials is not None
    assert "do-not-return-this-key" not in record.encrypted_credentials
    decrypted = integrations.decrypt_credentials(record)
    assert json.loads(json.dumps(decrypted))["api_key"] == payload["api_key"]

    disconnected = client.post(
        "/admin/integrations/ai-vision/disconnect", headers=headers
    )
    assert disconnected.status_code == 200
    assert disconnected.json()["status"] == "not_connected"
    assert db_session.get(ApiIntegration, "ai-vision").encrypted_credentials is None


def test_failed_validation_never_marks_connected(client, db_session, monkeypatch):
    headers = register_and_login(client, "integration-failure@example.com")
    make_admin(db_session, "integration-failure@example.com")
    monkeypatch.setattr(
        settings,
        "integration_encryption_key",
        Fernet.generate_key().decode("ascii"),
    )
    monkeypatch.setattr(
        integrations,
        "check_connection",
        lambda *args: (False, "The API returned HTTP 403."),
    )
    response = client.put(
        "/admin/integrations/email",
        headers=headers,
        json={
            "api_url": "https://api.example.com/health",
            "api_key": "secret-value",
            "settings": {},
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["last_error"] == "The API returned HTTP 403."
    assert "secret-value" not in response.text


def test_integration_configuration_rejects_non_https_and_secret_settings(
    client, db_session
):
    member_headers = register_and_login(client, "integration-validation@example.com")
    make_admin(db_session, "integration-validation@example.com")
    invalid_url = client.post(
        "/admin/integrations/drone/test",
        headers=member_headers,
        json={"api_url": "http://example.com", "api_key": "secret", "settings": {}},
    )
    assert invalid_url.status_code == 422
    secret_setting = client.post(
        "/admin/integrations/drone/test",
        headers=member_headers,
        json={
            "api_url": "https://example.com",
            "api_key": "secret",
            "settings": {"api_secret": "not-allowed"},
        },
    )
    assert secret_setting.status_code == 422
    missing_cloud_name = client.post(
        "/admin/integrations/cloudinary/test",
        headers=member_headers,
        json={
            "api_url": "https://api.example.com",
            "api_key": "secret",
            "api_secret": "secret",
            "settings": {},
        },
    )
    assert missing_cloud_name.status_code == 422
