import csv as _csv
import hashlib
import io
import os
import tempfile
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.database.base import get_db
from backend.app.models.db import Dataset
from backend.app.schemas.models import DatasetOut

router = APIRouter(prefix="/datasets", tags=["datasets"])
_settings = get_settings()

_ALLOWED = {".csv", ".mat", ".parquet", ".xlsx"}
# Columns that indicate the CSV matches the unified PV schema (or a mappable subset).
_PV_COLUMNS = {"voltage", "current", "power", "temperature", "irradiance"}


def _writable_dir() -> str:
    """Pick a writable directory for uploaded files.

    On serverless platforms (Vercel/Lambda) the deployment CWD is read-only, so
    writing to ./data/raw raises PermissionError. Fall back to /tmp (writable).
    """
    primary = _settings.data_raw_dir
    try:
        os.makedirs(primary, exist_ok=True)
        probe = os.path.join(primary, ".wtest")
        with open(probe, "w") as f:
            f.write("x")
        os.remove(probe)
        return primary
    except Exception:
        fallback = os.path.join(tempfile.gettempdir(), "pv_data_raw")
        os.makedirs(fallback, exist_ok=True)
        return fallback


def _validate_csv(raw: bytes) -> Dict[str, Any]:
    """Validate CSV encoding, headers and rows; detect PV-schema compatibility.

    Returns a dict with ok/error and, on success, header, n_rows, schema_match
    and missing_pv_columns. schema_match is True when at least one PV column is
    present (the loader can map aliases). Does NOT fabricate research labels.
    """
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("latin-1")
        except Exception:
            return {"ok": False, "error": "CSV is not valid UTF-8 or Latin-1 text"}
    try:
        rows = list(_csv.reader(io.StringIO(text)))
    except Exception as e:
        return {"ok": False, "error": f"CSV parse error: {e}"}
    if not rows or not rows[0]:
        return {"ok": False, "error": "CSV is empty"}
    header = [h.strip().lower() for h in rows[0]]
    if len(rows) < 2:
        return {"ok": False, "error": "CSV has a header but no data rows",
                "header": header, "n_rows": 0}
    n_rows = len(rows) - 1
    schema_match = any(c in _PV_COLUMNS for c in header)
    missing = sorted(_PV_COLUMNS - set(header))
    return {"ok": True, "header": header, "n_rows": n_rows,
            "schema_match": schema_match, "missing_pv_columns": missing}


@router.post("/upload", response_model=DatasetOut)
async def upload(file: UploadFile = File(...), dataset_id: str = "uploaded",
                 db: Session = Depends(get_db), _user=Depends(get_current_user)):
    """Upload a dataset file (CSV/MAT/parquet/xlsx).

    - Validates the dataset ID and file extension.
    - Reads the file, computes a SHA-256 hash.
    - For CSVs: validates encoding/headers/rows and detects PV-schema match.
    - Rejects duplicate dataset IDs (409), empty/invalid files (400).
    - Stores the file in a writable directory (serverless-safe).
    - Records provenance as a user upload (never fabricated as a curated
      research dataset).
    """
    if not dataset_id or not all(c.isalnum() or c in "-_" for c in dataset_id):
        raise HTTPException(status_code=400,
                            detail="Invalid dataset ID. Use letters, numbers, '-' or '_'.")
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in _ALLOWED:
        raise HTTPException(status_code=400,
                            detail=f"Unsupported file type '{ext or '(none)'}'. Allowed: {sorted(_ALLOWED)}")

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    file_hash = hashlib.sha256(raw).hexdigest()

    if db.query(Dataset).filter(Dataset.dataset_id == dataset_id).first():
        raise HTTPException(status_code=409, detail=f"Dataset ID '{dataset_id}' already exists.")

    quality: Dict[str, Any] = {"file_hash_sha256": file_hash, "file_size_bytes": len(raw)}
    if ext == ".csv":
        v = _validate_csv(raw)
        if not v.get("ok"):
            raise HTTPException(status_code=400, detail=v.get("error", "Invalid CSV."))
        quality["header"] = v["header"]
        quality["n_rows"] = v["n_rows"]
        quality["schema_match"] = v["schema_match"]
        quality["missing_pv_columns"] = v.get("missing_pv_columns", [])
        quality["validation"] = "CSV parsed OK"
        n_records = v["n_rows"]
    else:
        quality["validation"] = "Non-CSV file; row validation skipped."
        n_records = 0

    dest_dir = _writable_dir()
    dest = os.path.join(dest_dir, f"{dataset_id}{ext}")
    try:
        with open(dest, "wb") as f:
            f.write(raw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not store uploaded file: {e}")

    ds = Dataset(
        dataset_id=dataset_id,
        name=file.filename or f"{dataset_id}{ext}",
        source_url=None,
        citation="User upload (not a curated research dataset)",
        license="User-provided",
        measurement_source="dataset_replay",
        file_path=dest,
        n_records=n_records,
        quality_report=quality,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return DatasetOut(dataset_id=ds.dataset_id, name=ds.name, source_url=ds.source_url,
                      measurement_source=ds.measurement_source, n_records=ds.n_records,
                      quality_report=ds.quality_report)


@router.get("", response_model=List[DatasetOut])
def list_datasets(db: Session = Depends(get_db)):
    rows = db.query(Dataset).all()
    return [DatasetOut(dataset_id=r.dataset_id, name=r.name, source_url=r.source_url,
                       measurement_source=r.measurement_source, n_records=r.n_records,
                       quality_report=r.quality_report) for r in rows]
