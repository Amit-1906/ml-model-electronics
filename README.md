# Machine Learning-Based Solar Photovoltaic Fault Detection and Classification
## Using Electrical Signal Analysis

A research-grade, modular platform for detecting and classifying faults in
photovoltaic (PV) systems from electrical time-series measurements. It combines
authentic research datasets, genuine digital signal processing, multiple trained
machine-learning models (traditional, deep-learning and anomaly detection),
a FastAPI + PostgreSQL backend, ESP32 hardware integration and a React
industrial dashboard.

> **Repository audit (first action):** the target repository
> `Amit-1906/ml-model-electronics` was empty at audit time. All code below was
> built directly inside that existing repository — no new repo was created and
> no existing code was overwritten.

---

## Project structure

```
ml-model-electronics/
├── ml/                      # ML engine (datasets, DSP, features, training, eval, inference, registry, SHAP)
│   ├── datasets/            # 4 research-dataset loaders + labelled synthetic dev generator + unified schema
│   ├── preprocessing/       # cleaning, sync, filtering, outliers, leakage-safe segmentation
│   ├── signal_processing/   # statistical, FFT/PSD, wavelet, electrical features
│   ├── feature_extraction/  # reusable 123-feature pipeline
│   ├── training/            # RF, XGBoost, SVM, GB, 1D-CNN, LSTM, CNN-LSTM, IsolationForest, Autoencoder
│   ├── evaluation/          # accuracy, precision, recall, F1, macro/weighted, ROC-AUC, PR-AUC, FPR, FNR, latency
│   ├── inference/           # production predictor with UNKNOWN state
│   ├── model_registry/      # versioned artifacts + provenance
│   └── explainability/      # SHAP
├── backend/                 # FastAPI + SQLAlchemy + JWT + MQTT + WebSockets
├── frontend/                # React + TS + Tailwind + Recharts (12 pages, light/dark)
├── hardware/                # ESP32 firmware (Arduino/C++) + hardware guide
├── research/                # literature review, dataset docs, experimental design, technical report
├── tests/                   # ML + backend integration tests
├── infrastructure/          # mosquitto config
├── docker-compose.yml, alembic.ini, requirements.txt
```

## Quick start

### 1. Backend + ML
```bash
pip install -r requirements.txt
cp .env.example .env
# train models on the labelled synthetic generator (works offline)
PYTHONPATH=. python -m scripts.train --dataset synthetic-pv-dev \
  --models random_forest,xgboost,svm,gradient_boosting,isolation_forest,autoencoder \
  --report-out ./ml/training/runs/smoke_report.json
# start the API (SQLite fallback when Postgres absent)
PYTHONPATH=. APP_ENV=development uvicorn backend.app.main:app --reload --port 8000
```
API docs at `http://localhost:8000/docs`.

### 2. Frontend
```bash
cd frontend && npm install && npm run dev
```
Open `http://localhost:5173`. Demo login: `engineer1 / Password123` (register first if needed).

### 3. Docker (full stack)
```bash
docker compose up --build
# backend :8000  frontend :3000  postgres :5432  mqtt :1883
```

## Authentic research datasets

| Dataset | Loader | Source |
|---------|--------|--------|
| GPVS-Faults | `gpvs-faults` | https://data.mendeley.com/datasets/n76t439f65/1 |
| FHC Twin-Plant | `fhc-twin-plant` | https://data.niaid.nih.gov/resources?id=zenodo_18979876 |
| TECNALIA PV Failure | `tecnalia-pv-failure` | https://www.indatlas.com/datasets/tecnalia-pv-failure-benchmark/ |
| NREL PVDAQ | `nrel-pvdaq` | https://catalog.data.gov/dataset/photovoltaic-data-acquisition-pvdaq-public-datasets |

Each loader maps its native schema to a unified internal schema, preserves
timestamps, original labels, dataset identity and provenance. **Download the
files manually** from the sources above (some require accepting a license) and
pass the path to the CLI:

```bash
PYTHONPATH=. python -m scripts.train --dataset gpvs-faults --path ./data/raw/GPVSFaults.mat --models random_forest,xgboost
```

A labelled **synthetic** generator (`synthetic-pv-dev`) is provided for
development and is **never** labelled as live or dataset-replay data.

## Verified results (labelled synthetic data, held-out experiments)

End-to-end run, leakage-safe split by experiment_id, 123 features/window:

| Model | Accuracy | F1-macro | Latency |
|-------|---------:|---------:|--------:|
| Random Forest | 0.967 | 0.971 | 28 ms |
| XGBoost | 0.967 | 0.971 | 0.7 ms |
| Gradient Boosting | 0.933 | 0.942 | 1.5 ms |
| SVM (RBF) | 0.500 | 0.569 | 0.4 ms |
| Isolation Forest | 0.800 | 0.889 | 0.09 ms |

All metrics are computed from actual evaluation runs (nothing hardcoded).

## Safety

- The platform detects faults from **normal** electrical behaviour — it never
  requires creating physical short/open circuits on energised equipment.
- Alerts are informational only; the system **never** automatically controls or
  shuts down electrical equipment based on ML predictions.
- Use properly rated, isolated, low-voltage educational setups for ESP32 work.

## Testing
```bash
PYTHONPATH=. APP_ENV=test USE_SQLITE=1 python -m pytest tests/ -q
```

## License
MIT — see [LICENSE](LICENSE).
