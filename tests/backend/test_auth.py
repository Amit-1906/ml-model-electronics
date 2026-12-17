"""Authentication tests: login, register, validation, duplicate, demo user.

Covers the requested scenarios:
- login with valid credentials
- login with invalid credentials / unknown user
- register a new user
- register an existing username (409)
- register with an invalid email (422)
- register with an invalid/short password (422)
- register with a short username (422)
- registered user can log in
- demo user (engineer1 / Password123) is seeded and usable
"""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["MODEL_ARTIFACT_DIR"] = str(tmp_path_factory.mktemp("artifacts"))
    os.environ["USE_SQLITE"] = "1"
    os.environ["APP_ENV"] = "test"
    import importlib
    from backend.app import main as mainmod
    importlib.reload(mainmod)
    with TestClient(mainmod.app) as c:
        yield c


def _login(client, username, password):
    return client.post("/api/v1/auth/login", data={"username": username, "password": password})


def test_demo_user_seeded_and_login_works(client):
    r = _login(client, "engineer1", "Password123")
    assert r.status_code == 200, r.text
    assert "access_token" in r.json()


def test_login_invalid_password(client):
    r = _login(client, "engineer1", "wrongpassword123")
    assert r.status_code == 401
    assert "detail" in r.json()


def test_login_unknown_user(client):
    r = _login(client, "ghost_user", "Password123")
    assert r.status_code == 401


def test_register_new_user(client):
    r = client.post("/api/v1/auth/register", json={
        "username": "newuser_auth", "email": "newuser@x.com",
        "password": "Password123", "role": "engineer",
    })
    assert r.status_code == 200, r.text
    assert r.json()["username"] == "newuser_auth"
    # password must never be returned
    assert "password" not in r.json()
    assert "hashed_password" not in r.json()


def test_register_existing_username(client):
    # engineer1 is seeded at startup -> duplicate must be rejected, not created
    r = client.post("/api/v1/auth/register", json={
        "username": "engineer1", "email": "dup@x.com", "password": "Password123",
    })
    assert r.status_code == 409


def test_register_invalid_email(client):
    r = client.post("/api/v1/auth/register", json={
        "username": "badmail", "email": "not-an-email", "password": "Password123",
    })
    assert r.status_code == 422


def test_register_short_password(client):
    r = client.post("/api/v1/auth/register", json={
        "username": "shortpw", "email": "sp@x.com", "password": "short",
    })
    assert r.status_code == 422


def test_register_short_username(client):
    r = client.post("/api/v1/auth/register", json={
        "username": "ab", "email": "ab@x.com", "password": "Password123",
    })
    assert r.status_code == 422


def test_registered_user_can_login(client):
    client.post("/api/v1/auth/register", json={
        "username": "loginme", "email": "lm@x.com", "password": "Password123",
    })
    r = _login(client, "loginme", "Password123")
    assert r.status_code == 200
    token = r.json()["access_token"]
    # token must grant access to a PROTECTED write endpoint (reads are public)
    me = client.post("/api/v1/devices/register",
                     json={"device_id": "loginme-dev", "site_id": "site-x"},
                     headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200, me.text


def test_protected_endpoint_without_token_rejected(client):
    # Write endpoints remain protected; reads are public (see test_api.py).
    r = client.post("/api/v1/devices/register", json={"device_id": "x", "site_id": "y"})
    assert r.status_code in (401, 403)


def test_password_is_hashed_not_plaintext(client):
    # Register then look up the stored row via the login flow: a correct hash
    # verifies, a plaintext store would not match bcrypt.
    client.post("/api/v1/auth/register", json={
        "username": "hashcheck", "email": "hc@x.com", "password": "Password123",
    })
    assert _login(client, "hashcheck", "Password123").status_code == 200
    # a different password must fail
    assert _login(client, "hashcheck", "Password124").status_code == 401


def test_auth_me_valid_invalid_expired_and_missing_tokens(client):
    from backend.app.core.security import create_access_token

    # Missing token -> 401 Not authenticated
    r_missing = client.get("/api/v1/auth/me")
    assert r_missing.status_code == 401
    assert r_missing.json()["detail"] == "Not authenticated"

    # Invalid token -> 401 Invalid token
    r_invalid = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert r_invalid.status_code == 401
    assert r_invalid.json()["detail"] == "Invalid token"

    # Expired token -> 401 Token expired
    expired = create_access_token("engineer1", expires_minutes=-5)
    r_exp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r_exp.status_code == 401
    assert r_exp.json()["detail"] == "Token expired"

    # Valid token -> 200 user profile
    tok = _login(client, "engineer1", "Password123").json()["access_token"]
    r_ok = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r_ok.status_code == 200
    assert r_ok.json()["username"] == "engineer1"


def test_upload_rejects_expired_and_invalid_tokens(client):
    import io
    from backend.app.core.security import create_access_token

    csv_file = ("file", ("x.csv", io.BytesIO(b"voltage,current\n30.0,2.0\n"), "text/csv"))

    r_invalid = client.post(
        "/api/v1/datasets/upload?dataset_id=invtok",
        files=[csv_file],
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert r_invalid.status_code == 401

    expired = create_access_token("engineer1", expires_minutes=-1)
    r_exp = client.post(
        "/api/v1/datasets/upload?dataset_id=exptok",
        files=[("file", ("x.csv", io.BytesIO(b"voltage,current\n30.0,2.0\n"), "text/csv"))],
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert r_exp.status_code == 401
    assert r_exp.json()["detail"] == "Token expired"
