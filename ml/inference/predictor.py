"""Inference engine.

Wraps a registered :class:`TrainedModel` and turns raw measurements into a
fault prediction with confidence, supporting electrical features and a
distinct UNKNOWN state when confidence falls below a threshold.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
import pandas as pd

from ml.datasets.schema import FAULT_NAMES, FaultClass
from ml.feature_extraction.pipeline import FeatureConfig, extract_features
from ml.training.trainers import TrainedModel


@dataclass
class PredictionResult:
    predicted_class: int
    predicted_name: str
    confidence: float
    is_unknown: bool
    probabilities: dict
    inference_latency_ms: float
    model_version: str
    source: str
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "predicted_class": self.predicted_class, "predicted_name": self.predicted_name,
            "confidence": self.confidence, "is_unknown": self.is_unknown,
            "probabilities": self.probabilities, "inference_latency_ms": self.inference_latency_ms,
            "model_version": self.model_version, "source": self.source, "notes": self.notes,
        }


class Predictor:
    def __init__(self, model: TrainedModel, version: str, cfg: FeatureConfig,
                 confidence_threshold: float = 0.55, unknown_class: int = int(FaultClass.UNKNOWN_ANOMALY)):
        self.model = model
        self.version = version
        self.cfg = cfg
        self.confidence_threshold = confidence_threshold
        self.unknown_class = unknown_class

    def predict_window(self, window_df: pd.DataFrame, source: str = "live") -> PredictionResult:
        t0 = time.perf_counter()
        feats_df, _, _ = extract_features(window_df, self.cfg)
        if self.model.needs_raw_windows:
            X_win = window_df[list(self.cfg.window.signal_cols)].to_numpy(dtype=float)[None, :, :]
            proba = self.model.predict_proba(X_window=X_win)[0]
        else:
            X_tab = feats_df.to_numpy(dtype=float)[0:1]
            proba = self.model.predict_proba(X_tabular=X_tab)[0]
        conf = float(np.max(proba))
        pred = int(np.argmax(proba))
        is_unknown = conf < self.confidence_threshold
        if is_unknown:
            pred = self.unknown_class
        classes = self.model.classes if self.model.classes else list(range(len(proba)))
        probs = {}
        for c, p in zip(classes, proba):
            ci = int(c)
            name = FAULT_NAMES[ci] if 0 <= ci < len(FAULT_NAMES) else f"CLASS_{ci}"
            probs[name] = float(p)
        latency = (time.perf_counter() - t0) * 1000.0
        pred_name = FAULT_NAMES[pred] if 0 <= pred < len(FAULT_NAMES) else "UNKNOWN_ANOMALY"
        return PredictionResult(
            predicted_class=pred, predicted_name=pred_name, confidence=conf,
            is_unknown=is_unknown, probabilities=probs, inference_latency_ms=latency,
            model_version=self.version, source=source,
            notes="Low-confidence prediction routed to UNKNOWN_ANOMALY." if is_unknown else "",
        )
