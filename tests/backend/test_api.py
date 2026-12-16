"""Backend API integration tests using FastAPI TestClient (SQLite backend)."""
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


def _register_and_login(client, username="engineer1", password="Password123"):
    client.post("/api/v1/auth/register", json={"username": username, "email": f"{username}@x.com", "password": password, "role": "engineer"})
    r = client.post("/api/v1/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health(client):
    r = client.get("/api/v1/system/health")
    assert r.status_code == 200
    assert r.json()["status"] in ("operational", "degraded")


def test_auth_and_device_register(client):
    h = _register_and_login(client)
    r = client.post("/api/v1/devices/register", json={"device_id": "esp-001", "site_id": "site-A"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["device_id"] == "esp-001"
    r2 = client.get("/api/v1/devices", headers=h)
    assert r2.status_code == 200
    assert any(d["device_id"] == "esp-001" for d in r2.json())


def test_telemetry_ingest_and_history(client):
    h = _register_and_login(client, "engineer2")
    client.post("/api/v1/devices/register", json={"device_id": "esp-002", "site_id": "site-B"}, headers=h)
    payload = {"device_id": "esp-002", "site_id": "site-B", "voltage": 30.0, "current": 2.0, "temperature": 28.0, "irradiance": 700.0, "source": "synthetic"}
    r = client.post("/api/v1/telemetry/ingest", json=payload, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["voltage"] == 30.0
    assert r.json()["power"] == 60.0
    r2 = client.get("/api/v1/telemetry/latest?device_id=esp-002", headers=h)
    assert r2.status_code == 200
    r3 = client.get("/api/v1/telemetry/history?device_id=esp-002&minutes=120", headers=h)
    assert r3.status_code == 200
    assert len(r3.json()) >= 1


def test_unauthorized_blocked(client):
    r = client.get("/api/v1/devices")
    assert r.status_code in (401, 403)
