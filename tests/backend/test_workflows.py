"""End-to-end tests for CSV profiling, preprocessing, signal analysis, training, evaluation, inference, and deletion."""
import io
import os
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["MODEL_ARTIFACT_DIR"] = str(tmp_path_factory.mktemp("artifacts"))
    os.environ["DATA_RAW_DIR"] = str(tmp_path_factory.mktemp("raw_data"))
    os.environ["USE_SQLITE"] = "1"
    os.environ["APP_ENV"] = "test"
    import importlib
    from backend.app import main as mainmod
    importlib.reload(mainmod)
    with TestClient(mainmod.app) as c:
        yield c


def _auth(client):
    r = client.post("/api/v1/auth/login", data={"username": "engineer1", "password": "Password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _make_pv_csv(n_per_class: int = 45) -> bytes:
    rng = np.random.default_rng(7)
    lines = ["timestamp;v_dc;i_dc;p_dc;temp;poa;fault_type"]
    t0 = 1704067200  # 2024-01-01T00:00:00Z
    idx = 0
    for cls_name, v_base, i_base in [
        ("normal", 31.0, 4.5),
        ("open_circuit", 37.0, 0.01),
        ("short_circuit", 0.3, 6.2),
    ]:
        for _ in range(n_per_class):
            ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0 + idx * 60))
            v = v_base + float(rng.normal(0, 0.25))
            i = max(0.0, i_base + float(rng.normal(0, 0.05)))
            p = v * i
            t = 28.0 + float(rng.normal(0, 0.4))
            g = 750.0 + float(rng.normal(0, 15.0))
            lines.append(f"{ts};{v:.3f};{i:.3f};{p:.3f};{t:.2f};{g:.1f};{cls_name}")
            idx += 1
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_full_csv_upload_profile_preprocess_signal_train_eval_infer_delete(client):
    h = _auth(client)
    csv_bytes = _make_pv_csv(45)

    # 1. Upload semicolon-delimited CSV with alias headers
    up = client.post(
        "/api/v1/datasets/upload?dataset_id=e2e-pv-01",
        files=[("file", ("e2e_pv.csv", io.BytesIO(csv_bytes), "text/csv"))],
        headers=h,
    )
    assert up.status_code == 200, up.text
    body = up.json()
    assert body["n_records"] == 135
    qr = body["quality_report"]
    assert qr["delimiter"] == ";"
    assert qr["schema_match"] is True
    assert qr["n_columns"] == 7
    assert "normal" in qr["available_labels"]

    # 2. Preview rows & download
    prev = client.get("/api/v1/datasets/e2e-pv-01/preview?limit=10&offset=0")
    assert prev.status_code == 200, prev.text
    assert prev.json()["total_rows"] == 135
    assert len(prev.json()["rows"]) == 10

    dl = client.get("/api/v1/datasets/e2e-pv-01/download")
    assert dl.status_code == 200
    assert b"v_dc;i_dc" in dl.content

    # 3. Preprocessing endpoint
    pp = client.post(
        "/api/v1/datasets/e2e-pv-01/preprocess",
        json={"filter_method": "lowpass", "cutoff_hz": 0.005, "window_samples": 20, "step_samples": 10},
    )
    assert pp.status_code == 200, pp.text
    assert pp.json()["rows_after"] == 135
    assert pp.json()["n_windows"] >= 10

    # 4. Signal analysis endpoint (FFT, PSD, wavelet, 123 features)
    sa = client.post(
        "/api/v1/datasets/e2e-pv-01/signal-analysis",
        json={"column": "voltage", "filter_method": "lowpass"},
    )
    assert sa.status_code == 200, sa.text
    sdata = sa.json()
    assert sdata["total_features_extracted"] == 123
    assert len(sdata["spectrum"]) > 10
    assert len(sdata["psd"]) > 5

    # 5. Train models on synthetic-pv-dev synchronously / poll until done
    tr = client.post(
        "/api/v1/training/start",
        json={
            "dataset_id": "synthetic-pv-dev",
            "models": ["random_forest", "xgboost"],
            "window_samples": 30,
            "step_samples": 30,
            "sampling_period_s": 60.0,
        },
        headers=h,
    )
    assert tr.status_code == 200, tr.text
    run_id = tr.json()["run_id"]
    for _ in range(40):
        st = client.get(f"/api/v1/training/status?run_id={run_id}", headers=h)
        assert st.status_code == 200
        if st.json()["status"] in ("completed", "failed"):
            break
        time.sleep(0.25)
    assert st.json()["status"] == "completed", st.json()

    # 6. Model evaluation metrics populated from actual evaluation run
    perf = client.get("/api/v1/models/performance")
    assert perf.status_code == 200
    assert len(perf.json()) >= 2
    rf_perf = next(p for p in perf.json() if p["model_name"] == "random_forest")
    assert 0.0 <= rf_perf["accuracy"] <= 1.0
    assert rf_perf["confusion_matrix"] is not None
    assert rf_perf["feature_importance"] is not None

    # 7. Batch dataset inference
    an = client.post(
        "/api/v1/datasets/e2e-pv-01/analyze",
        json={"model_name": "random_forest", "window_samples": 30, "step_samples": 30, "max_windows": 5},
        headers=h,
    )
    assert an.status_code == 200, an.text
    assert an.json()["n_windows_analyzed"] >= 1
    assert "predicted_name" in an.json()["latest_window"]
    assert len(an.json()["latest_window"]["recommended_actions"]) >= 1

    # 8. Prediction history persisted
    hist = client.get("/api/v1/predictions/history")
    assert hist.status_code == 200
    assert len(hist.json()) >= 1

    # 9. Delete dataset & verify removal
    del_res = client.delete("/api/v1/datasets/e2e-pv-01", headers=h)
    assert del_res.status_code == 200
    assert client.get("/api/v1/datasets/e2e-pv-01").status_code == 404
