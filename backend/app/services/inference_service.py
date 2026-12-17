"""Inference service - bridges FastAPI to the ML model registry and inference engine."""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.schemas.models import (
    ModelOut,
    ModelPerformance,
    PredictionOut,
    PredictionRequest,
)

_settings = get_settings()
_root = str(_settings.project_root)
if _root not in sys.path:
    sys.path.insert(0, _root)

_registry: Optional[Any] = None
_predictor_cache: Dict[str, Any] = {}


def _writable_artifact_dir() -> str:
    primary = _settings.model_artifact_dir
    if os.path.exists(os.path.join(primary, "registry_index.json")):
        return primary
    try:
        os.makedirs(primary, exist_ok=True)
        probe = os.path.join(primary, ".wtest")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("x")
        os.remove(probe)
        return primary
    except Exception:
        fallback = os.path.join(tempfile.gettempdir(), "pv_model_artifacts")
        os.makedirs(fallback, exist_ok=True)
        return fallback


def _get_registry(refresh: bool = False):
    global _registry
    if _registry is None or refresh:
        from ml.model_registry import ModelRegistry

        _registry = ModelRegistry(_writable_artifact_dir())
    return _registry


def clear_predictor_cache() -> None:
    global _registry, _predictor_cache
    _registry = None
    _predictor_cache.clear()


def _feature_cfg(window_samples=60, step_samples=30, sampling_period_s=60.0):
    from ml.feature_extraction.pipeline import FeatureConfig

    cfg = FeatureConfig(sampling_period_s=sampling_period_s)
    cfg.window.window_samples = window_samples
    cfg.window.step_samples = step_samples
    return cfg


def get_predictor(
    model_name: Optional[str] = None,
    version: Optional[str] = None,
    window_samples: int = 60,
    step_samples: int = 30,
    sampling_period_s: float = 60.0,
):
    from ml.inference import Predictor

    reg = _get_registry(refresh=True)
    if model_name:
        rec = reg.get(model_name, version)
    else:
        rec = reg.best_model(metric="f1_macro")
        if rec is None:
            raise RuntimeError("No validated model in registry. Train a model first via /api/v1/training/start.")
    key = f"{rec.model_name}:{rec.version}"
    if key not in _predictor_cache:
        model = reg.load_model(rec.model_name, rec.version)
        pp = rec.preprocessing_config or {}
        cfg = _feature_cfg(
            window_samples=int(pp.get("window_samples", window_samples)),
            step_samples=int(pp.get("step_samples", step_samples)),
            sampling_period_s=float(pp.get("sampling_period_s", sampling_period_s)),
        )
        _predictor_cache[key] = Predictor(model, rec.version, cfg)
    return _predictor_cache[key]


def best_predictor(window_samples=60, step_samples=30, sampling_period_s=60.0):
    return get_predictor(None, None, window_samples, step_samples, sampling_period_s)


def run_prediction(req: PredictionRequest, db: Session) -> PredictionOut:
    try:
        import pandas as pd
        import scipy  # noqa: F401
    except ImportError as e:
        raise RuntimeError(
            "ML inference dependencies (pandas/scipy/scikit-learn) are not installed in this runtime."
        ) from e

    try:
        predictor = get_predictor(req.model_name, req.model_version)
    except KeyError as e:
        raise RuntimeError(str(e)) from e

    rows = [{
        "timestamp": m.timestamp,
        "site_id": m.site_id,
        "device_id": m.device_id,
        "voltage": m.voltage,
        "current": m.current,
        "power": m.power if m.power is not None else ((m.voltage or 0.0) * (m.current or 0.0)),
        "temperature": m.temperature if m.temperature is not None else 25.0,
        "irradiance": m.irradiance if m.irradiance is not None else 800.0,
        "source": m.source,
    } for m in req.window]
    df = pd.DataFrame(rows)
    res = predictor.predict_window(df, source=req.window[0].source if req.window else "live")

    from backend.app.models.db import MeasurementSource, Prediction

    pred_db = Prediction(
        timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
        model_name=predictor.model.name,
        model_version=res.model_version,
        predicted_class=res.predicted_class,
        predicted_name=res.predicted_name,
        confidence=res.confidence,
        is_unknown=res.is_unknown,
        source=MeasurementSource(res.source),
        status="ok",
        probabilities=res.probabilities,
        inference_latency_ms=res.inference_latency_ms,
    )
    db.add(pred_db)
    db.commit()
    return PredictionOut(**res.to_dict())


def list_models(db: Session) -> List[ModelOut]:
    reg = _get_registry(refresh=True)
    out = []
    for r in reg.list_models():
        out.append(ModelOut(
            model_name=r.model_name,
            version=r.version,
            kind=r.kind,
            training_dataset=r.training_dataset,
            status=r.status,
            validation_performance=r.validation_performance,
        ))
    return out


def model_performance(db: Session) -> List[ModelPerformance]:
    reg = _get_registry(refresh=True)
    perf = []
    for r in reg.list_models(status="validated"):
        v = r.validation_performance or {}
        perf.append(ModelPerformance(
            model_name=r.model_name,
            version=r.version,
            kind=r.kind,
            training_dataset=r.training_dataset,
            training_timestamp=r.training_timestamp,
            accuracy=v.get("accuracy", 0.0),
            f1_macro=v.get("f1_macro", 0.0),
            f1_weighted=v.get("f1_weighted", 0.0),
            precision_macro=v.get("precision_macro", 0.0),
            precision_weighted=v.get("precision_weighted", 0.0),
            recall_macro=v.get("recall_macro", 0.0),
            recall_weighted=v.get("recall_weighted", 0.0),
            roc_auc=v.get("roc_auc"),
            pr_auc=v.get("pr_auc"),
            false_positive_rate=v.get("false_positive_rate", 0.0),
            false_negative_rate=v.get("false_negative_rate", 0.0),
            inference_latency_ms=v.get("inference_latency_ms", 0.0),
            confusion_matrix=v.get("confusion_matrix"),
            classes=v.get("classes"),
            per_class=v.get("per_class"),
            feature_importance=v.get("feature_importance"),
            roc_curve=v.get("roc_curve"),
            pr_curve=v.get("pr_curve"),
            training_history=v.get("training_history"),
        ))
    return perf
