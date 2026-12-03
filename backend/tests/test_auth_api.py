from uuid import UUID

from app.models.user import User


def test_registration_and_employee_permissions(api, db, account):
    profile, credentials = account
    assert profile["role"] == "employee"
    assert "password_hash" not in profile
    assert db.get(User, UUID(profile["id"])).password_hash.startswith("$argon2id$")
    assert api.post("/api/v1/auth/register", json={"full_name": "Duplicate", **credentials}).status_code == 409
    assert api.get("/api/v1/assets").status_code == 401
    wrong = api.post("/api/v1/auth/login", json={**credentials, "password": "incorrect"})
    assert wrong.status_code == 401

    token = api.post("/api/v1/auth/login", json=credentials)
    assert token.status_code == 200
    assert token.headers["cache-control"] == "no-store"
    headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
    assert api.get("/api/v1/auth/me", headers=headers).json() == profile
    assert api.get("/api/v1/categories", headers=headers).status_code == 200
    assert api.get("/api/v1/assets", headers=headers).status_code == 403
    assert api.post("/api/v1/categories", headers=headers, json={"name": "Laptops"}).status_code == 403


def test_role_changes_and_disabled_accounts_take_effect(api, db, account, manager_headers):
    profile, _ = account
    user = db.get(User, UUID(profile["id"]))
    assert api.get("/api/v1/assets", headers=manager_headers).status_code == 200

    user.role = "employee"
    db.commit()
    assert api.get("/api/v1/assets", headers=manager_headers).status_code == 403
    user.is_active = False
    db.commit()
    assert api.get("/api/v1/auth/me", headers=manager_headers).status_code == 401


def test_rejects_invalid_token_and_redacts_invalid_password(api, account):
    _, credentials = account
    assert api.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"}).status_code == 401
    result = api.post("/api/v1/auth/register", json={
        **credentials, "full_name": "QA User", "password": "too-short", "role": "admin",
    })
    assert result.status_code == 422
    assert "too-short" not in result.text


def test_enables_totp_and_rejects_replay(api, db, account, monkeypatch):
    from datetime import datetime, timedelta, timezone

    import pyotp
    from cryptography.fernet import Fernet

    from app.core import totp

    profile, credentials = account
    monkeypatch.setenv("MFA_ENCRYPTION_KEY", Fernet.generate_key().decode())
    login = api.post("/api/v1/auth/login", json=credentials)
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    setup = api.post(
        "/api/v1/auth/mfa/setup", headers=headers, json={"password": credentials["password"]}
    )
    assert setup.status_code == 200
    generator = pyotp.parse_uri(setup.json()["provisioning_uri"])
    assert generator.secret not in db.get(User, UUID(profile["id"])).totp_secret

    now = datetime.now(timezone.utc)
    confirmation = api.post(
        "/api/v1/auth/mfa/confirm", headers=headers, json={"otp_code": generator.at(now)}
    )
    assert confirmation.status_code == 204
    assert api.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert api.post("/api/v1/auth/login", json=credentials).status_code == 401
    assert api.post("/api/v1/auth/login", json={**credentials, "otp_code": generator.at(now)}).status_code == 401

    next_step = now + timedelta(seconds=30)

    class NextStep:
        @staticmethod
        def now(_):
            return next_step

    monkeypatch.setattr(totp, "datetime", NextStep)
    mfa_login = {**credentials, "otp_code": generator.at(next_step)}
    assert api.post("/api/v1/auth/login", json=mfa_login).status_code == 200
    assert api.post("/api/v1/auth/login", json=mfa_login).status_code == 401
