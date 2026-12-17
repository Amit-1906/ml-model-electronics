"""Dataset upload tests: valid/invalid/empty/malformed CSV, duplicate ID,
schema detection, hash + provenance, persistence, and auth protection.

Uses TestClient with an in-memory SQLite DB (fresh per module). Multipart files
are sent with a correct boundary (as a browser would), so these exercise the
real backend validation, not axios.
"""
import io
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


def _auth(client):
    r = client.post("/api/v1/auth/login", data={"username": "engineer1", "password": "Password123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _csv(name, text):
    return ("file", (name, io.BytesIO(text), "text/csv"))


VALID_CSV = (
    b"timestamp,voltage,current,power,temperature,irradiance,fault\n"
    b"2024-01-01T00:00:00Z,30.0,2.0,60.0,25.0,700,normal\n"
    b"2024-01-01T00:01:00Z,31.0,2.1,65.1,26.0,710,normal\n"
    b"2024-01-01T00:02:00Z,29.5,1.9,56.0,25.5,690,normal\n"
)


def test_upload_valid_csv(client):
    h = _auth(client)
    r = client.post("/api/v1/datasets/upload?dataset_id=valid1",
                    files=[_csv("valid.csv", VALID_CSV)], headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["dataset_id"] == "valid1"
    assert body["n_records"] == 3
    qr = body["quality_report"]
    assert qr["file_hash_sha256"] and len(qr["file_hash_sha256"]) == 64
    assert qr["schema_match"] is True
    assert qr["header"] == ["timestamp", "voltage", "current", "power", "temperature", "irradiance", "fault"]


def test_upload_invalid_csv(client):
    h = _auth(client)
    # binary garbage, not a CSV
    r = client.post("/api/v1/datasets/upload?dataset_id=bad1",
                    files=[_csv("bad.csv", b"\x00\x01\x02\xff\xfe not csv")], headers=h)
    assert r.status_code == 400


def test_upload_empty_csv(client):
    h = _auth(client)
    r = client.post("/api/v1/datasets/upload?dataset_id=empty1",
                    files=[_csv("empty.csv", b"")], headers=h)
    assert r.status_code == 400


def test_upload_header_only_csv(client):
    h = _auth(client)
    r = client.post("/api/v1/datasets/upload?dataset_id=headeronly",
                    files=[_csv("h.csv", b"voltage,current,power\n")], headers=h)
    assert r.status_code == 400  # header but no data rows


def test_upload_csv_missing_pv_columns(client):
    """A CSV with no PV columns is registered but flagged schema_match=false
    (not silently accepted as valid PV research data)."""
    h = _auth(client)
    r = client.post("/api/v1/datasets/upload?dataset_id=nopv",
                    files=[_csv("nopv.csv", b"name,age,city\nalice,30,delhi\nbob,40,mumbai\n")], headers=h)
    assert r.status_code == 200, r.text
    qr = r.json()["quality_report"]
    assert qr["schema_match"] is False
    assert qr["n_rows"] == 2


def test_upload_duplicate_id(client):
    h = _auth(client)
    client.post("/api/v1/datasets/upload?dataset_id=dup",
                files=[_csv("a.csv", VALID_CSV)], headers=h)
    r = client.post("/api/v1/datasets/upload?dataset_id=dup",
                    files=[_csv("b.csv", VALID_CSV)], headers=h)
    assert r.status_code == 409


def test_upload_requires_auth(client):
    r = client.post("/api/v1/datasets/upload?dataset_id=noauth",
                    files=[_csv("x.csv", VALID_CSV)])
    assert r.status_code in (401, 403)


def test_upload_rejects_bad_extension(client):
    h = _auth(client)
    r = client.post("/api/v1/datasets/upload?dataset_id=badext",
                    files=[("file", ("evil.exe", io.BytesIO(b"MZ"), "application/octet-stream"))],
                    headers=h)
    assert r.status_code == 400


def test_uploaded_dataset_appears_in_list(client):
    h = _auth(client)
    client.post("/api/v1/datasets/upload?dataset_id=listme",
                files=[_csv("listme.csv", VALID_CSV)], headers=h)
    r = client.get("/api/v1/datasets")
    assert r.status_code == 200
    ids = [d["dataset_id"] for d in r.json()]
    assert "listme" in ids
    row = next(d for d in r.json() if d["dataset_id"] == "listme")
    assert row["n_records"] == 3
    assert row["quality_report"]["file_hash_sha256"]


def test_upload_persists_across_requests(client):
    """Within the same DB session the row must survive subsequent queries
    (verifies DB registration + transaction commit)."""
    h = _auth(client)
    client.post("/api/v1/datasets/upload?dataset_id=persist",
                files=[_csv("p.csv", VALID_CSV)], headers=h)
    # query again after an unrelated request
    client.get("/api/v1/system/health")
    r = client.get("/api/v1/datasets")
    assert any(d["dataset_id"] == "persist" for d in r.json())


def test_upload_9col_pv_csv_and_preview_and_preprocess(client):
    h = _auth(client)
    csv_9col = (
        b"timestamp,experiment_id,voltage_v,current_a,power_w,irradiance_w_m2,module_temperature_c,ambient_temperature_c,fault_label\n"
        + b"".join(
            f"2025-01-01T10:{i:02d}:00Z,exp-01,{31.0 + i * 0.05:.2f},{4.5 - i * 0.01:.2f},{140.0 + i * 0.1:.2f},{800 + i},{35.0 + i * 0.05:.2f},24.0,normal\n".encode()
            for i in range(15)
        )
    )
    r = client.post(
        "/api/v1/datasets/upload?dataset_id=pv9col",
        files=[_csv("pv_9col.csv", csv_9col)],
        headers=h,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["n_records"] == 15
    qr = body["quality_report"]
    assert qr["n_columns"] == 9
    assert qr["schema_match"] is True
    assert qr["column_mapping"]["voltage"] == "voltage_v"
    assert qr["column_mapping"]["current"] == "current_a"
    assert qr["column_mapping"]["power"] == "power_w"
    assert qr["column_mapping"]["irradiance"] == "irradiance_w_m2"
    assert qr["column_mapping"]["temperature"] == "module_temperature_c"
    assert qr["column_mapping"]["experiment_id"] == "experiment_id"

    prev = client.get("/api/v1/datasets/pv9col/preview?limit=10")
    assert prev.status_code == 200, prev.text
    assert len(prev.json()["columns"]) == 9
    assert len(prev.json()["rows"]) == 10

    pp = client.post("/api/v1/datasets/pv9col/preprocess", json={"filter_method": "median", "window_samples": 10, "step_samples": 5})
    assert pp.status_code == 200, pp.text
    assert pp.json()["rows_after"] == 15

    sa = client.post("/api/v1/datasets/pv9col/signal-analysis", json={"column": "voltage", "filter_method": "lowpass"})
    assert sa.status_code == 200, sa.text
    assert len(sa.json()["spectrum"]) > 1


def test_upload_missing_values_and_duplicates_profiled(client):
    h = _auth(client)
    csv_data = (
        b"timestamp,voltage_v,current_a,power_w,irradiance_w_m2,module_temperature_c,notes\n"
        b"2025-01-01T10:00:00Z,31.0,4.5,139.5,800,35.0,ok\n"
        b"2025-01-01T10:00:00Z,31.0,4.5,139.5,800,35.0,ok\n"
        b"2025-01-01T10:01:00Z,,4.4,136.4,790,,missing_v_and_t\n"
    )
    r = client.post(
        "/api/v1/datasets/upload?dataset_id=missdup1",
        files=[_csv("missdup.csv", csv_data)],
        headers=h,
    )
    assert r.status_code == 200, r.text
    qr = r.json()["quality_report"]
    assert qr["n_rows"] == 3
    assert qr["n_duplicates"] == 1
    assert qr["missing_values"]["voltage_v"] == 1
    assert qr["missing_values"]["module_temperature_c"] == 1
    assert qr["total_missing"] == 2
    assert qr["quality_status"] == "warn"


def test_upload_exceeding_size_limit_returns_413(client, monkeypatch):
    from backend.app.api.routers import datasets as ds_router
    monkeypatch.setattr(ds_router._settings, "max_upload_mb", 0)
    h = _auth(client)
    r = client.post(
        "/api/v1/datasets/upload?dataset_id=toobig1",
        files=[_csv("big.csv", VALID_CSV)],
        headers=h,
    )
    assert r.status_code == 413
