"""Dataset upload, validation, profiling, preview, mapping, preprocessing, signal analysis, ML inference, download & deletion."""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.database.base import get_db
from backend.app.models.db import Dataset
from backend.app.schemas.models import (
    ColumnMappingUpdate,
    DatasetAnalyzeRequest,
    DatasetOut,
    PreprocessRequest,
    SignalAnalysisRequest,
)
from backend.app.services.dataset_service import (
    compute_signal_analysis,
    compute_signal_analysis_records,
    json_safe,
    load_raw_csv,
    load_raw_csv_records,
    parse_csv_bytes_records,
    profile_csv_records,
    run_preprocessing_pipeline,
    run_preprocessing_records,
    to_unified_df,
)
from backend.app.services.inference_service import get_predictor

logger = logging.getLogger("pv-platform.datasets")
router = APIRouter(prefix="/datasets", tags=["datasets"])
_settings = get_settings()

_ALLOWED = {".csv", ".mat", ".parquet"}


def _has_pandas_scipy() -> bool:
    try:
        import pandas  # noqa: F401
        import scipy  # noqa: F401
        return True
    except ImportError:
        return False


def _writable_dir() -> str:
    """Pick a writable directory for uploaded files (serverless-safe fallback)."""
    primary = _settings.data_raw_dir
    try:
        os.makedirs(primary, exist_ok=True)
        probe = os.path.join(primary, ".wtest")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("x")
        os.remove(probe)
        return primary
    except Exception:
        fallback = os.path.join(tempfile.gettempdir(), "pv_data_raw")
        os.makedirs(fallback, exist_ok=True)
        return fallback


def _get_dataset_or_404(db: Session, dataset_id: str) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.dataset_id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")
    return ds


def _load_records_or_404(ds: Dataset):
    if not ds.file_path or not os.path.exists(ds.file_path):
        raise HTTPException(
            status_code=404,
            detail="Dataset file is no longer present on ephemeral storage. Re-upload the CSV to inspect rows.",
        )
    if not ds.file_path.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Row preview and interactive analysis are supported for CSV datasets.")
    try:
        return load_raw_csv_records(ds.file_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read dataset CSV: {e}")


@router.post("/upload", response_model=DatasetOut)
async def upload(
    file: UploadFile = File(...),
    dataset_id: str = "uploaded",
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    if not dataset_id or not all(c.isalnum() or c in "-_" for c in dataset_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid dataset ID. Use letters, numbers, '-' or '_'.",
        )
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in _ALLOWED:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or '(none)'}'. Allowed: {sorted(_ALLOWED)}",
        )

    max_bytes = _settings.max_upload_mb * 1024 * 1024
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {_settings.max_upload_mb} MB upload limit.",
        )

    if db.query(Dataset).filter(Dataset.dataset_id == dataset_id).first():
        raise HTTPException(status_code=409, detail=f"Dataset ID '{dataset_id}' already exists.")

    file_hash = hashlib.sha256(raw).hexdigest()
    quality: Dict[str, Any] = {
        "file_hash_sha256": file_hash,
        "file_size_bytes": len(raw),
        "uploaded_by": user.username,
        "processing_status": "profiled",
    }

    if ext == ".csv":
        try:
            cols, records, enc, delim = parse_csv_bytes_records(raw)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        profile = profile_csv_records(cols, records, len(raw), file_hash, encoding=enc, delimiter=delim)
        quality.update(profile)
        n_records = profile["n_rows"]
    else:
        quality["validation"] = "Non-CSV file; row validation skipped."
        quality["processing_status"] = "stored"
        n_records = 0

    dest_dir = _writable_dir()
    dest = os.path.join(dest_dir, f"{dataset_id}{ext}")
    try:
        with open(dest, "wb") as f:
            f.write(raw)
    except Exception as e:
        logger.exception("Failed to write dataset file %s", dest)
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
        quality_report=json_safe(quality),
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return DatasetOut(
        dataset_id=ds.dataset_id,
        name=ds.name,
        source_url=ds.source_url,
        measurement_source=ds.measurement_source,
        n_records=ds.n_records,
        quality_report=ds.quality_report,
        created_at=ds.created_at,
    )


@router.get("", response_model=List[DatasetOut])
def list_datasets(db: Session = Depends(get_db)):
    rows = db.query(Dataset).order_by(Dataset.created_at.desc()).all()
    return [
        DatasetOut(
            dataset_id=r.dataset_id,
            name=r.name,
            source_url=r.source_url,
            measurement_source=r.measurement_source,
            n_records=r.n_records,
            quality_report=r.quality_report,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    ds = _get_dataset_or_404(db, dataset_id)
    return DatasetOut(
        dataset_id=ds.dataset_id,
        name=ds.name,
        source_url=ds.source_url,
        measurement_source=ds.measurement_source,
        n_records=ds.n_records,
        quality_report=ds.quality_report,
        created_at=ds.created_at,
    )


@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: str,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    ds = _get_dataset_or_404(db, dataset_id)
    if ds.file_path and os.path.exists(ds.file_path) and ds.file_path.lower().endswith(".csv"):
        cols, records = _load_records_or_404(ds)
        total = len(records)
        sliced = records[offset: offset + limit]
        return {
            "dataset_id": ds.dataset_id,
            "name": ds.name,
            "total_rows": total,
            "offset": offset,
            "limit": limit,
            "columns": cols,
            "rows": sliced,
            "quality_report": ds.quality_report,
        }

    # Serverless cold-start fallback: serve cached preview rows from quality_report
    qr = ds.quality_report or {}
    cached_rows = qr.get("preview_rows")
    if isinstance(cached_rows, list) and cached_rows:
        cols = qr.get("original_columns") or list(cached_rows[0].keys())
        return {
            "dataset_id": ds.dataset_id,
            "name": ds.name,
            "total_rows": ds.n_records,
            "offset": offset,
            "limit": limit,
            "columns": cols,
            "rows": cached_rows[offset: offset + limit],
            "quality_report": ds.quality_report,
        }

    raise HTTPException(
        status_code=404,
        detail="Dataset file is no longer present on ephemeral storage. Re-upload the CSV to inspect rows.",
    )


@router.get("/{dataset_id}/download")
def download_dataset(dataset_id: str, db: Session = Depends(get_db)):
    ds = _get_dataset_or_404(db, dataset_id)
    if not ds.file_path or not os.path.exists(ds.file_path):
        raise HTTPException(status_code=404, detail="Dataset file not found on server storage.")
    return FileResponse(
        path=ds.file_path,
        filename=ds.name or f"{ds.dataset_id}.csv",
        media_type="text/csv" if ds.file_path.lower().endswith(".csv") else "application/octet-stream",
    )


@router.post("/{dataset_id}/mapping", response_model=DatasetOut)
def update_mapping(
    dataset_id: str,
    payload: ColumnMappingUpdate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    ds = _get_dataset_or_404(db, dataset_id)
    cols, records = _load_records_or_404(ds)
    qr = dict(ds.quality_report or {})
    profile = profile_csv_records(
        cols,
        records,
        int(qr.get("file_size_bytes", 0)),
        str(qr.get("file_hash_sha256", "")),
        encoding=str(qr.get("encoding", "utf-8")),
        delimiter=str(qr.get("delimiter", ",")),
        mapping=payload.mapping,
    )
    qr.update(profile)
    qr["processing_status"] = "mapped"
    ds.quality_report = json_safe(qr)
    db.commit()
    db.refresh(ds)
    return DatasetOut(
        dataset_id=ds.dataset_id,
        name=ds.name,
        source_url=ds.source_url,
        measurement_source=ds.measurement_source,
        n_records=ds.n_records,
        quality_report=ds.quality_report,
        created_at=ds.created_at,
    )


@router.post("/{dataset_id}/preprocess")
def preprocess_dataset_endpoint(
    dataset_id: str,
    req: PreprocessRequest,
    db: Session = Depends(get_db),
):
    ds = _get_dataset_or_404(db, dataset_id)
    cols, records = _load_records_or_404(ds)
    mapping = (ds.quality_report or {}).get("column_mapping")

    if _has_pandas_scipy():
        raw_df = load_raw_csv(ds.file_path)
        unified = to_unified_df(raw_df, dataset_id=ds.dataset_id, mapping=mapping)
        result = run_preprocessing_pipeline(
            unified,
            drop_missing_critical=req.drop_missing_critical,
            synchronize_period_s=req.synchronize_period_s,
            detect_outliers_iqr_k=req.detect_outliers_iqr_k,
            filter_method=req.filter_method,
            cutoff_hz=req.cutoff_hz,
            median_window=req.median_window,
            window_samples=req.window_samples,
            step_samples=req.step_samples,
            max_preview_rows=req.max_preview_rows,
        )
    else:
        result = run_preprocessing_records(
            cols,
            records,
            mapping=mapping,
            drop_missing_critical=req.drop_missing_critical,
            synchronize_period_s=req.synchronize_period_s,
            detect_outliers_iqr_k=req.detect_outliers_iqr_k,
            filter_method=req.filter_method,
            median_window=req.median_window,
            window_samples=req.window_samples,
            step_samples=req.step_samples,
            max_preview_rows=req.max_preview_rows,
        )
    return {"dataset_id": ds.dataset_id, **result}


@router.post("/{dataset_id}/signal-analysis")
def signal_analysis_endpoint(
    dataset_id: str,
    req: SignalAnalysisRequest,
    db: Session = Depends(get_db),
):
    ds = _get_dataset_or_404(db, dataset_id)
    cols, records = _load_records_or_404(ds)
    mapping = (ds.quality_report or {}).get("column_mapping")
    sp = req.sampling_period_s or 60.0

    try:
        if _has_pandas_scipy():
            raw_df = load_raw_csv(ds.file_path)
            unified = to_unified_df(raw_df, dataset_id=ds.dataset_id, mapping=mapping)
            if req.sampling_period_s is None:
                diffs = unified["timestamp"].sort_values().diff().dt.total_seconds().dropna()
                if len(diffs) and diffs.median() > 0:
                    sp = float(diffs.median())
            analysis = compute_signal_analysis(
                unified,
                column=req.column,
                filter_method=req.filter_method,
                cutoff_hz=req.cutoff_hz,
                median_window=req.median_window,
                sampling_period_s=sp,
                limit=req.limit,
            )
        else:
            analysis = compute_signal_analysis_records(
                cols,
                records,
                mapping=mapping,
                column=req.column,
                filter_method=req.filter_method,
                cutoff_hz=req.cutoff_hz,
                median_window=req.median_window,
                sampling_period_s=sp,
                limit=req.limit,
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"dataset_id": ds.dataset_id, **analysis}


@router.post("/{dataset_id}/analyze")
def analyze_dataset_endpoint(
    dataset_id: str,
    req: DatasetAnalyzeRequest,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    if not _has_pandas_scipy():
        raise HTTPException(
            status_code=503,
            detail="Full ML inference requires pandas/scipy/scikit-learn (deploy backend with requirements-ml.txt).",
        )
    ds = _get_dataset_or_404(db, dataset_id)
    raw_df = load_raw_csv(ds.file_path)
    mapping = (ds.quality_report or {}).get("column_mapping")
    unified = to_unified_df(raw_df, dataset_id=ds.dataset_id, mapping=mapping)
    if len(unified) < 10:
        raise HTTPException(status_code=400, detail="Dataset must have at least 10 rows for windowed inference.")

    try:
        predictor = get_predictor(
            req.model_name,
            req.model_version,
            window_samples=req.window_samples,
            step_samples=req.step_samples,
            sampling_period_s=req.sampling_period_s,
        )
    except (RuntimeError, KeyError, ImportError) as e:
        raise HTTPException(status_code=503, detail=str(e))

    win_size = min(req.window_samples, len(unified))
    step = max(1, min(req.step_samples, win_size))
    windows = []
    for start in range(0, len(unified) - win_size + 1, step):
        windows.append((start, unified.iloc[start: start + win_size]))
        if len(windows) >= req.max_windows:
            break
    if not windows:
        windows.append((0, unified))

    window_results = []
    fault_counts: Dict[str, int] = {}
    for idx, (start_row, wdf) in enumerate(windows):
        res = predictor.predict_window(wdf, source="dataset_replay")
        fault_counts[res.predicted_name] = fault_counts.get(res.predicted_name, 0) + 1
        window_results.append({
            "window_index": idx,
            "start_row": start_row,
            "end_row": start_row + len(wdf) - 1,
            **res.to_dict(),
        })

    from datetime import datetime, timezone
    from backend.app.models.db import MeasurementSource, Prediction

    last = window_results[-1]
    db.add(Prediction(
        timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
        model_name=predictor.model.name,
        model_version=predictor.version,
        predicted_class=last["predicted_class"],
        predicted_name=last["predicted_name"],
        confidence=last["confidence"],
        is_unknown=last["is_unknown"],
        source=MeasurementSource.dataset_replay,
        status="ok",
        probabilities=last["probabilities"],
        inference_latency_ms=last["inference_latency_ms"],
    ))
    qr = dict(ds.quality_report or {})
    qr["processing_status"] = "analyzed"
    ds.quality_report = json_safe(qr)
    db.commit()

    return {
        "dataset_id": ds.dataset_id,
        "model_name": predictor.model.name,
        "model_version": predictor.version,
        "n_windows_analyzed": len(window_results),
        "fault_distribution": fault_counts,
        "latest_window": last,
        "windows": window_results,
    }


@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    ds = _get_dataset_or_404(db, dataset_id)
    if ds.file_path and os.path.exists(ds.file_path):
        try:
            os.remove(ds.file_path)
        except Exception:
            pass
    db.delete(ds)
    db.commit()
    return {"ok": True, "deleted": dataset_id}
