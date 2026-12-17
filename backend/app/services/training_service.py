"""Asynchronous training run management.

Training runs execute in a background thread so the API remains responsive.
Supports both built-in loaders (synthetic-pv-dev, gpvs-faults, etc.) and
user-uploaded CSV datasets stored in the `datasets` table.
"""

from __future__ import annotations

import sys
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.models.db import Dataset, TrainingRun

_settings = get_settings()
_root = str(_settings.project_root)
if _root not in sys.path:
    sys.path.insert(0, _root)


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _load_training_dataframe(db: Session, dataset_id: str, path: Optional[str]):
    from ml.datasets.loaders import get_loader, list_loaders

    if dataset_id in list_loaders():
        loader = get_loader(dataset_id, path=path)
        result = loader.load_result()
        return result.data, result.provenance.dataset_id, result.provenance.measurement_source

    ds = db.query(Dataset).filter(Dataset.dataset_id == dataset_id).first()
    if not ds or not ds.file_path:
        raise KeyError(f"Unknown dataset '{dataset_id}'. Upload a labelled CSV or pick a built-in dataset.")

    from backend.app.services.dataset_service import load_raw_csv, to_unified_df
    raw_df = load_raw_csv(ds.file_path)
    mapping = (ds.quality_report or {}).get("column_mapping")
    df = to_unified_df(raw_df, dataset_id=ds.dataset_id, mapping=mapping)
    if df["fault_label"].dropna().nunique() < 2:
        raise ValueError(
            "Uploaded dataset must contain at least 2 distinct fault label classes to train a supervised classifier."
        )
    return df, ds.dataset_id, ds.measurement_source


def _run_training(run_id, dataset_id, path, models, window_samples, step_samples, sampling_period_s):
    from backend.app.database.base import SessionLocal
    from backend.app.models.db import TrainingRun as TR
    from backend.app.services.inference_service import _writable_artifact_dir, clear_predictor_cache

    db = SessionLocal()
    try:
        row = db.query(TR).filter(TR.run_id == run_id).first()
        row.status = "running"
        row.started_at = _utcnow_naive()
        db.commit()

        from ml.evaluation import evaluate_anomaly, evaluate_classification
        from ml.feature_extraction.pipeline import FeatureConfig, extract_features
        from ml.model_registry import ModelRegistry
        from ml.preprocessing.clean import sliding_windows
        from ml.training import TRAINER_REGISTRY, leakage_safe_split, train_model

        df, prov_id, meas_src = _load_training_dataframe(db, dataset_id, path)

        cfg = FeatureConfig(sampling_period_s=sampling_period_s)
        cfg.window.window_samples = window_samples
        cfg.window.step_samples = step_samples
        feats, labels, exp_ids = extract_features(df, cfg)
        X_raw_windows, _, _ = sliding_windows(df, cfg.window)
        split = leakage_safe_split(feats, labels, exp_ids, test_size=0.25)

        registry = ModelRegistry(_writable_artifact_dir())
        reports = []
        for name in models:
            try:
                needs_win = TRAINER_REGISTRY.get(name, (None, None, False))[2]
                model = train_model(
                    name,
                    split,
                    X_raw_windows if needs_win else None,
                    feats.columns.tolist(),
                )
                if model.kind == "anomaly":
                    rep = evaluate_anomaly(model, split.X_test, split.y_test, name)
                else:
                    X_te_win = X_raw_windows[split.test_indices] if (needs_win and split.test_indices is not None) else None
                    rep = evaluate_classification(
                        model,
                        None if needs_win else split.X_test,
                        X_te_win,
                        split.y_test,
                        name,
                    )
                perf_dict = rep.to_dict()
                if model.training_history:
                    perf_dict["training_history"] = model.training_history
                rec = registry.register(
                    model=model,
                    training_dataset=prov_id,
                    cfg=cfg,
                    validation_perf=perf_dict,
                    status="validated",
                    notes=f"Trained on {meas_src} ({prov_id}).",
                )
                reports.append({"model_name": name, "version": rec.version, **perf_dict})
            except Exception as e:
                reports.append({"model_name": name, "error": str(e)})

        clear_predictor_cache()
        row = db.query(TR).filter(TR.run_id == run_id).first()
        row.status = "completed"
        row.finished_at = _utcnow_naive()
        row.report = {
            "dataset": prov_id,
            "n_records": len(df),
            "n_windows": len(exp_ids),
            "reports": reports,
        }
        db.commit()
    except Exception as e:
        row = db.query(TR).filter(TR.run_id == run_id).first()
        if row:
            row.status = "failed"
            row.finished_at = _utcnow_naive()
            row.error = str(e)
            db.commit()
    finally:
        db.close()


def start_training(db: Session, dataset_id, path, models, window_samples, step_samples, sampling_period_s) -> str:
    import os
    run_id = f"run-{uuid.uuid4().hex[:12]}"
    row = TrainingRun(
        run_id=run_id, dataset_id=dataset_id, models=models, status="pending",
        config={
            "window_samples": window_samples,
            "step_samples": step_samples,
            "sampling_period_s": sampling_period_s,
            "path": path,
        },
    )
    db.add(row)
    db.commit()
    if os.environ.get("VERCEL") == "1":
        # Serverless functions terminate background threads once the response returns.
        _run_training(run_id, dataset_id, path, models, window_samples, step_samples, sampling_period_s)
    else:
        thread = threading.Thread(
            target=_run_training,
            args=(run_id, dataset_id, path, models, window_samples, step_samples, sampling_period_s),
            daemon=True,
        )
        thread.start()
    return run_id


def training_status(db: Session, run_id: str) -> Optional[TrainingRun]:
    return db.query(TrainingRun).filter(TrainingRun.run_id == run_id).first()
