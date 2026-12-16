"""Inference service - bridges FastAPI to the ML model registry and inference engine."""

from __future__ import annotations

import os
import sys
from typing import Dict, List, Optional

import pandas as pd

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.schemas.models import PredictionRequest, PredictionOut, ModelOut, ModelPerformance

_settings = get_settings()
_root = str(_settings.project_root)
if _root not in sys.path:
    sys.path.insert(0, _root)

from ml.model_registry import ModelRegistry
from ml.inference import Predictor
from ml.feature_extraction.pipeline import FeatureConfig

_registry: Optional[ModelRegistry] = None
_predictor_cache: Dict[str, Predictor] = {}


def _get_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        os.makedirs(_settings.model_artifact_dir, exist_ok=True)
        _registry = ModelRegistry(_settings.model_artifact_dir)
    return _registry


def _feature_cfg(window_samples=60, step_samples=30, sampling_period_s=60.0) -> FeatureConfig:
    cfg = FeatureConfig(sampling_period_s=sampling_period_s)
    cfg.window.window_samples = window_samples
    cfg.window.step_samples = step_samples
    return cfg


def best_predictor(window_samples=60, step_samples=30, sampling_period_s=60.0) -> Predictor:
    reg = _get_registry()
    rec = reg.best_model(metric="f1_macro")
    if rec is None:
        raise RuntimeError("No validated model in registry. Train a model first via /api/v1/training/start.")
    key = f"{rec.model_name}:{rec.version}"
    if key not in _predictor_cache:
        model = reg.load_model(rec.model_name, rec.version)
        _predictor_cache[key] = Predictor(model, rec.version, _feature_cfg(window_samples, step_samples, sampling_period_s))
    return _predictor_cache[key]


def run_prediction(req: PredictionRequest, db: Session) -> PredictionOut:
    predictor = best_predictor()
    rows = [{
        "timestamp": m.timestamp, "site_id": m.site_id, "device_id": m.device_id,
        "voltage": m.voltage, "current": m.current, "power": m.power,
        "temperature": m.temperature, "irradiance": m.irradiance, "source": m.source,
    } for m in req.window]
    df = pd.DataFrame(rows)
    res = predictor.predict_window(df, source=req.window[0].source if req.window else "live")
    from backend.app.models.db import Prediction, MeasurementSource
    import datetime as _dt
    pred_db = Prediction(
        timestamp=_dt.datetime.utcnow(),
        model_name=predictor.model.name, model_version=res.model_version,
        predicted_class=res.predicted_class, predicted_name=res.predicted_name,
        confidence=res.confidence, is_unknown=res.is_unknown,
        source=MeasurementSource(res.source), status="ok",
        probabilities=res.probabilities, inference_latency_ms=res.inference_latency_ms,
    )
    db.add(pred_db)
    db.commit()
    return PredictionOut(**res.to_dict())


def list_models(db: Session) -> List[ModelOut]:
    reg = _get_registry()
    out = []
    for r in reg.list_models():
        out.append(ModelOut(
            model_name=r.model_name, version=r.version, kind=r.kind,
            training_dataset=r.training_dataset, status=r.status,
            validation_performance=r.validation_performance,
        ))
    return out


def model_performance(db: Session) -> List[ModelPerformance]:
    reg = _get_registry()
    perf = []
    for r in reg.list_models(status="validated"):
        v = r.validation_performance or {}
        perf.append(ModelPerformance(
            model_name=r.model_name, version=r.version,
            accuracy=v.get("accuracy", 0.0), f1_macro=v.get("f1_macro", 0.0),
            precision_macro=v.get("precision_macro", 0.0), recall_macro=v.get("recall_macro", 0.0),
            false_positive_rate=v.get("false_positive_rate", 0.0),
            false_negative_rate=v.get("false_negative_rate", 0.0),
            inference_latency_ms=v.get("inference_latency_ms", 0.0),
            confusion_matrix=v.get("confusion_matrix"),
        ))
    return perf
