# Machine Learning-Based Solar Photovoltaic Fault Detection and Classification
## Using Electrical Signal Analysis

A full-stack scientific platform for detecting and classifying faults in photovoltaic (PV) systems from electrical time-series measurements. It combines authentic research dataset loaders, digital signal processing (FFT, Welch PSD, Butterworth/median filtering, Daubechies-4 wavelets), a 123-feature extraction pipeline, multiple ML model families, a FastAPI + PostgreSQL/SQLite backend, ESP32 + MQTT integration, and a light-theme React analytics UI.

---

## Architecture

```
ml-model-electronics/
├── backend/                 # FastAPI, SQLAlchemy ORM (14 tables), Alembic, JWT (bcrypt), MQTT, WebSockets
├── frontend/                # React 18 + TypeScript + Vite + Tailwind CSS + Recharts (12 navigation views)
├── ml/                      # Datasets, preprocessing, DSP, 123-feature pipeline, training, evaluation, inference, registry
├── hardware/                # ESP32 Arduino firmware (INA219 + DS18B20) & wiring guide
├── infrastructure/          # Mosquitto MQTT broker configuration
├── research/                # Literature review, dataset docs, experimental design, technical report
├── scripts/                 # CLI training pipeline (scripts/train.py)
├── tests/                   # Backend API, auth, CSV workflow, and ML pipeline tests
├── vercel.json              # Vercel Services deployment (app + frontend)
├── frontend/vercel.json     # Vite SPA fallback rewrite for direct route loads (/datasets, etc.)
└── render.yaml              # Persistent backend deployment blueprint (Render)
```

---

## Local Startup

### 1. Backend + ML

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

# Train baseline models on the labelled synthetic development generator
PYTHONPATH=. python -m scripts.train --dataset synthetic-pv-dev \
  --models random_forest,xgboost,svm,gradient_boosting,isolation_forest,autoencoder \
  --report-out ./ml/training/runs/smoke_report.json

# Start the FastAPI server (uses SQLite fallback when PostgreSQL is not configured)
PYTHONPATH=. APP_ENV=development uvicorn backend.app.main:app --reload --port 8000
```

Interactive OpenAPI docs: `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Demo engineer account (auto-seeded on startup): `engineer1` / `Password123`.

### 3. Docker Compose (Full Stack)

```bash
docker compose up --build
# backend :8000 | frontend :3000 | postgres :5432 | mqtt :1883
```

---

## CSV Upload Format & Workflow

Navigate to **Data Upload** (`/upload`) or **Datasets** (`/datasets`):

1. **Upload**: Drag-and-drop or browse a `.csv` file (up to `MAX_UPLOAD_MB`, default 25 MB).
2. **Backend Parsing & Profiling**:
   - Detects encoding (`utf-8-sig`, `utf-8`, `latin-1`, `cp1252`) and delimiter (`,`, `;`, `\t`, `|`).
   - Validates headers and non-empty data rows; computes SHA-256 hash.
   - Auto-maps common column aliases (`voltage`/`v_dc`, `current`/`i_dc`, `power`/`p_dc`, `temperature`/`t_mod`, `irradiance`/`poa`, `timestamp`, `fault_label`).
   - Profiles missing values, duplicate rows, invalid timestamps, non-numeric electrical entries, infinite values, and IQR outliers (without silently deleting valid rows).
3. **Interactive Actions on `/datasets`**:
   - **Preview** rows, **Map** arbitrary headers to the unified PV schema, **Details** (column stats & quality profile), **Analyze** (windowed ML fault detection), **Download**, and **Delete**.
4. **Pipeline Flow**: `CSV Upload` → `Validation & Profiling` → `Preprocessing (/preprocessing)` → `Signal Analysis (/signal)` → `Fault Detection (/faults)` → `Model Training (/models)` → `Model Evaluation (/evaluation)` → `Model Comparison (/compare)`.

---

## Key API Endpoints (`/api/v1`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/system/health` | Public | API, DB persistence mode, MQTT, and registry status |
| `POST` | `/auth/login` / `/auth/register` | Public | JWT issuance & engineer registration |
| `GET` | `/auth/me` | JWT | Current authenticated user profile |
| `GET` | `/analytics/overview` | Public | Live KPIs, dataset count, model count, fault count |
| `GET` | `/datasets` | Public | List registered datasets and quality profiles |
| `POST` | `/datasets/upload` | JWT | Multipart CSV/MAT/Parquet upload + pandas profiling |
| `GET` | `/datasets/{id}/preview` | Public | Paginated row preview and column metadata |
| `GET` | `/datasets/{id}/download` | Public | Download stored dataset file |
| `POST` | `/datasets/{id}/mapping` | JWT | Save custom column mapping and re-profile |
| `POST` | `/datasets/{id}/preprocess` | Public | Run cleaning, resampling, IQR flagging, filtering |
| `POST` | `/datasets/{id}/signal-analysis` | Public | Compute FFT, Welch PSD, db4 wavelets, 123 features |
| `POST` | `/datasets/{id}/analyze` | JWT | Run windowed ML inference across dataset rows |
| `DELETE` | `/datasets/{id}` | JWT | Delete dataset file and metadata record |
| `POST` | `/predictions/analyze` | JWT | Run single-window ML inference with UNKNOWN threshold |
| `GET` | `/predictions/history` | Public | Persisted prediction audit trail |
| `GET` | `/models` / `/models/performance` | Public | Registered artifacts and computed evaluation metrics |
| `POST` | `/training/start` / `GET /training/status` | JWT | Trigger and poll model training runs |
| `GET` | `/devices` / `POST /devices/register` | Public / JWT | ESP32 device management |
| `POST` | `/telemetry/ingest` / `GET /telemetry/history` | JWT / Public | Electrical telemetry ingestion & time-series query |
| `GET` | `/faults` / `POST /faults/{id}/acknowledge` / `resolve` | Public / JWT | Fault event log & workflow |

---

## Environment Variables

See `.env.example` for all variables. Never commit `.env` files.

- `VITE_API_BASE_URL`: Frontend API base URL (default `/api/v1` for same-origin Vercel rewrites, or `https://<backend-host>/api/v1` if backend is hosted separately).
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg://...` or `postgresql://...`). Required for persistent production storage.
- `JWT_SECRET`: Strong random secret for signing JWTs.
- `APP_ENV`: `development` | `test` | `production`.
- `MQTT_BROKER_HOST`, `MQTT_BROKER_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`: External MQTT broker for ESP32 ingestion.
- `MODEL_ARTIFACT_DIR`: Directory containing `.joblib` model artifacts and `registry_index.json`.

---

## Production Deployment

### Frontend + Serverless API (Vercel)
- `vercel.json` defines two Vercel Services (`app` FastAPI at `.` and `frontend` Vite at `frontend`) with API/WS rewrites before the frontend fallback.
- `frontend/vercel.json` configures the SPA catch-all rewrite (`/(.*) -> /index.html`) so direct visits and browser refreshes on `/datasets`, `/upload`, `/evaluation`, etc. return HTTP 200 instead of 404.
- `requirements.txt` uses `xgboost-cpu` and `bcrypt` directly (avoiding the `passlib` + `bcrypt>=5` crash and keeping the serverless Python package lightweight).

### Persistent Backend Option (Render / External PostgreSQL)
- For long-running model training, persistent local model storage, and persistent MQTT/WebSocket connections, deploy the backend using `render.yaml` and set `DATABASE_URL` to an external PostgreSQL database (Neon, Supabase, or Railway). Point `VITE_API_BASE_URL` on Vercel to `https://<your-backend>.onrender.com/api/v1` if hosting the backend externally.

---

## Testing

```bash
# Backend + ML tests
PYTHONPATH=. APP_ENV=test USE_SQLITE=1 python -m pytest tests/ -v

# Frontend TypeScript check & production build
cd frontend
npm run typecheck
npm run build
```

## Safety

- Alerts and ML fault classifications are informational only; the platform **never** automatically switches relays or shuts down energised PV equipment.
- Use only low-voltage isolated educational setups for ESP32 testing.

## License

MIT — see [LICENSE](LICENSE).
