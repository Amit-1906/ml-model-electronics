"""Asynchronous training run management.

Training runs execute in a background thread so the API remains responsive.
Status is persisted to the training_runs table.
"""

from __future__ import annotations

import os
import sys
import threading
import time
import uuid
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.models.db import TrainingRun

_settings = get_settings()
_root = str(_settings.project_root)
if _root not in sys.path:
    sys.path.insert(0, _root)


def _run_training(run_id, dataset_id, path, models, window_samples, step_samples, sampling_period_s):
    from backend.app.database.base import SessionLocal
    from backend.app.models.db import TrainingRun as TR
    db = SessionLocal()
    try:
        row = db.query(TR).filter(TR.run_id == run_id).first()
        row.status = "running"
        row.started_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        db.commit()

        from ml.datasets.loaders import get_loader
        from ml.feature_extraction.pipeline import FeatureConfig, extract_features
        from ml.training import leakage_safe_split, train_model
        from ml.evaluation import evaluate_classification, evaluate_anomaly
        from ml.model_registry import ModelRegistry

        loader = get_loader(dataset_id, path=path)
        result = loader.load_result()
        df = result.data
        prov = result.provenance

        cfg = FeatureConfig(sampling_period_s=sampling_period_s)
        cfg.window.window_samples = window_samples
        cfg.window.step_samples = step_samples
        feats, labels, exp_ids = extract_features(df, cfg)
        split = leakage_safe_split(feats, labels, exp_ids, test_size=0.25)

        registry = ModelRegistry(_settings.model_artifact_dir)
        reports = []
        for name in models:
            try:
                model = train_model(name, split, None, feats.columns.tolist())
                if model.kind == "anomaly":
                    rep = evaluate_anomaly(model, split.X_test, split.y_test, name)
                else:
                    rep = evaluate_classification(model, split.X_test, None, split.y_test, name)
                rec = registry.register(model=model, training_dataset=prov.dataset_id, cfg=cfg,
                                        validation_perf=rep.to_dict(), status="validated")
                reports.append({"model_name": name, "version": rec.version, **rep.to_dict()})
            except Exception as e:
                reports.append({"model_name": name, "error": str(e)})

        row = db.query(TR).filter(TR.run_id == run_id).first()
        row.status = "completed"
        row.finished_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        row.report = {"dataset": prov.dataset_id, "n_records": len(df), "n_windows": len(exp_ids), "reports": reports}
        db.commit()
    except Exception as e:
        row = db.query(TR).filter(TR.run_id == run_id).first()
        if row:
            row.status = "failed"
            row.error = str(e)
            db.commit()
    finally:
        db.close()


def start_training(db: Session, dataset_id, path, models, window_samples, step_samples, sampling_period_s) -> str:
    run_id = f"run-{uuid.uuid4().hex[:12]}"
    row = TrainingRun(
        run_id=run_id, dataset_id=dataset_id, models=models, status="pending",
        config={"window_samples": window_samples, "step_samples": step_samples,
                "sampling_period_s": sampling_period_s, "path": path},
    )
    db.add(row)
    db.commit()
    thread = threading.Thread(target=_run_training, args=(run_id, dataset_id, path, models,
                                                           window_samples, step_samples, sampling_period_s),
                              daemon=True)
    thread.start()
    return run_id


def training_status(db: Session, run_id: str) -> Optional[TrainingRun]:
    return db.query(TrainingRun).filter(TrainingRun.run_id == run_id).first()
