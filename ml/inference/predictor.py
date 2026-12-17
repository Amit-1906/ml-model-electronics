"""Inference engine.

Wraps a registered :class:`TrainedModel` and turns raw measurements into a
fault prediction with confidence, electrical context, anomaly indicators,
feature contributions, severity, recommended actions, and a distinct UNKNOWN
state when confidence falls below a threshold.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from ml.datasets.schema import FAULT_DESCRIPTIONS, FAULT_NAMES, FaultClass
from ml.feature_extraction.pipeline import FeatureConfig, extract_features
from ml.training.trainers import TrainedModel

_SEVERITY_BY_CLASS: Dict[int, str] = {
    int(FaultClass.NORMAL): "normal",
    int(FaultClass.PARTIAL_SHADING): "warning",
    int(FaultClass.SOILING): "informational",
    int(FaultClass.OPEN_CIRCUIT): "critical",
    int(FaultClass.SHORT_CIRCUIT): "critical",
    int(FaultClass.ELECTRICAL_CONNECTION_FAULT): "warning",
    int(FaultClass.MODULE_DEGRADATION): "informational",
    int(FaultClass.INVERTER_FAULT): "warning",
    int(FaultClass.SENSOR_MALFUNCTION): "warning",
    int(FaultClass.UNKNOWN_ANOMALY): "unknown",
}

_ACTIONS_BY_CLASS: Dict[int, List[str]] = {
    int(FaultClass.NORMAL): [
        "Continue standard monitoring; no physical intervention required.",
    ],
    int(FaultClass.PARTIAL_SHADING): [
        "Inspect array for transient cloud edges, nearby vegetation, or structure shadows.",
        "Verify bypass diode activation temperatures during peak irradiance.",
    ],
    int(FaultClass.SOILING): [
        "Check module glass surface for dust, bird droppings, or pollen accumulation.",
        "Compare irradiance-normalized yield against clean reference strings before scheduling wash.",
    ],
    int(FaultClass.OPEN_CIRCUIT): [
        "Inspect DC string fuses, MC4 connectors, and isolator continuity safely with rated PPE.",
        "Verify string current transducers and junction box terminals after de-energizing.",
    ],
    int(FaultClass.SHORT_CIRCUIT): [
        "Perform thermal/IR inspection for hotspot cells or shorted bypass diodes.",
        "Check DC cabling insulation resistance and combiner box protection devices.",
    ],
    int(FaultClass.ELECTRICAL_CONNECTION_FAULT): [
        "Inspect combiner terminals and MC4 connectors for loose crimps or elevated contact resistance.",
        "Run thermographic scan under load to localize high-resistance joints.",
    ],
    int(FaultClass.MODULE_DEGRADATION): [
        "Schedule I-V curve trace to evaluate fill factor and series resistance drift.",
        "Check modules for encapsulant discoloration, delamination, or PID symptoms.",
    ],
    int(FaultClass.INVERTER_FAULT): [
        "Review inverter MPPT tracking logs, DC-link voltage ripple, and grid-tie fault codes.",
        "Verify AC/DC protection relays and inverter cooling airflow.",
    ],
    int(FaultClass.SENSOR_MALFUNCTION): [
        "Inspect INA219/DS18B20/pyranometer wiring, calibration offsets, and frozen ADC channels.",
        "Cross-check irradiance and temperature readings against co-located reference sensors.",
    ],
    int(FaultClass.UNKNOWN_ANOMALY): [
        "Confidence below threshold or out-of-distribution signature; perform manual engineering review.",
        "Inspect raw V/I/P waveforms and FFT spectrum before taking maintenance action.",
    ],
}


@dataclass
class PredictionResult:
    predicted_class: int
    predicted_name: str
    confidence: float
    is_unknown: bool
    probabilities: dict
    inference_latency_ms: float
    model_name: str
    model_version: str
    source: str
    notes: str = ""
    severity: str = "informational"
    electrical_summary: Dict[str, Any] = field(default_factory=dict)
    anomaly_indicators: List[str] = field(default_factory=list)
    feature_contributions: Dict[str, float] = field(default_factory=dict)
    recommended_actions: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "predicted_class": self.predicted_class,
            "predicted_name": self.predicted_name,
            "confidence": self.confidence,
            "is_unknown": self.is_unknown,
            "probabilities": self.probabilities,
            "inference_latency_ms": self.inference_latency_ms,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "source": self.source,
            "notes": self.notes,
            "severity": self.severity,
            "electrical_summary": self.electrical_summary,
            "anomaly_indicators": self.anomaly_indicators,
            "feature_contributions": self.feature_contributions,
            "recommended_actions": self.recommended_actions,
        }


def _compute_electrical_summary(df: pd.DataFrame) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    for col in ("voltage", "current", "power", "temperature", "irradiance"):
        if col in df.columns:
            vals = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(vals):
                summary[f"mean_{col}"] = round(float(vals.mean()), 4)
                summary[f"min_{col}"] = round(float(vals.min()), 4)
                summary[f"max_{col}"] = round(float(vals.max()), 4)
    if "mean_power" in summary and "mean_irradiance" in summary:
        summary["irrad_norm_power"] = round(
            summary["mean_power"] / max(summary["mean_irradiance"], 1e-3), 4
        )
    return summary


def _compute_anomaly_indicators(df: pd.DataFrame, conf: float, threshold: float) -> List[str]:
    indicators: List[str] = []
    if conf < threshold:
        indicators.append(f"Confidence {conf:.1%} below {threshold:.0%} threshold (routed to UNKNOWN_ANOMALY)")
    v = pd.to_numeric(df.get("voltage"), errors="coerce").dropna() if "voltage" in df.columns else pd.Series(dtype=float)
    i = pd.to_numeric(df.get("current"), errors="coerce").dropna() if "current" in df.columns else pd.Series(dtype=float)
    g = pd.to_numeric(df.get("irradiance"), errors="coerce").dropna() if "irradiance" in df.columns else pd.Series(dtype=float)
    if len(v) and len(i):
        if i.abs().mean() < 0.08 and v.mean() > 5.0:
            indicators.append("Near-zero string current with open-circuit voltage present")
        if v.abs().mean() < 2.0 and i.abs().mean() > 1.0:
            indicators.append("Voltage collapse with elevated current")
        if v.std() < 1e-4 and i.std() < 1e-4:
            indicators.append("Zero variance across electrical channels (possible frozen sensor)")
    if len(g) and g.mean() > 300 and len(i) and i.mean() < 0.2:
        indicators.append("High irradiance (>300 W/m^2) with unusually low current")
    return indicators


def _compute_feature_contributions(model: TrainedModel, X_tab: np.ndarray, top_k: int = 8) -> Dict[str, float]:
    names = model.feature_names or []
    if X_tab is None or not len(names):
        return {}
    # Standardized deviation weighted by model-native feature importance when available
    est = model.estimator
    imp = None
    if hasattr(est, "feature_importances_"):
        imp = np.asarray(est.feature_importances_, dtype=float)
    elif hasattr(est, "coef_"):
        coef = np.asarray(est.coef_, dtype=float)
        imp = np.abs(coef).mean(axis=0) if coef.ndim > 1 else np.abs(coef)

    row = X_tab[0]
    if model.train_mean is not None and model.train_std is not None:
        std = np.where(model.train_std < 1e-12, 1.0, model.train_std)
        z = np.nan_to_num((row - model.train_mean) / std, nan=0.0)
    else:
        z = np.nan_to_num(row, nan=0.0)

    scores = []
    for idx in range(min(len(names), len(z))):
        w = float(imp[idx]) if (imp is not None and idx < len(imp) and np.isfinite(imp[idx])) else 1.0
        val = float(z[idx] * w)
        if np.isfinite(val):
            scores.append((names[idx], val))
    scores.sort(key=lambda kv: abs(kv[1]), reverse=True)
    return {k: round(v, 5) for k, v in scores[:top_k]}


class Predictor:
    def __init__(
        self,
        model: TrainedModel,
        version: str,
        cfg: FeatureConfig,
        confidence_threshold: float = 0.55,
        unknown_class: int = int(FaultClass.UNKNOWN_ANOMALY),
    ):
        self.model = model
        self.version = version
        self.cfg = cfg
        self.confidence_threshold = confidence_threshold
        self.unknown_class = unknown_class

    def predict_window(self, window_df: pd.DataFrame, source: str = "live") -> PredictionResult:
        t0 = time.perf_counter()
        # Ensure predictor window config fits the provided window length
        win_len = len(window_df)
        cfg = self.cfg
        if win_len < cfg.window.window_samples:
            cfg = FeatureConfig(
                sampling_period_s=self.cfg.sampling_period_s,
                use_statistical=self.cfg.use_statistical,
                use_frequency=self.cfg.use_frequency,
                use_wavelet=self.cfg.use_wavelet,
                use_electrical=self.cfg.use_electrical,
                wavelet=self.cfg.wavelet,
                wavelet_level=self.cfg.wavelet_level,
                freq_bands=self.cfg.freq_bands,
            )
            cfg.window.window_samples = win_len
            cfg.window.step_samples = win_len
            cfg.window.signal_cols = self.cfg.window.signal_cols

        feats_df, _, _ = extract_features(window_df, cfg)
        X_tab = feats_df.to_numpy(dtype=float)[0:1]
        if self.model.needs_raw_windows:
            X_win = window_df[list(cfg.window.signal_cols)].to_numpy(dtype=float)[None, :, :]
            proba = self.model.predict_proba(X_window=X_win)[0]
        else:
            proba = self.model.predict_proba(X_tabular=X_tab)[0]

        classes = self.model.classes if self.model.classes else list(range(len(proba)))
        conf = float(np.max(proba))
        pred_idx = int(np.argmax(proba))
        pred = int(classes[pred_idx]) if pred_idx < len(classes) else pred_idx

        is_unknown = conf < self.confidence_threshold
        if is_unknown:
            pred = self.unknown_class

        probs = {}
        for c, p in zip(classes, proba):
            ci = int(c)
            name = FAULT_NAMES[ci] if 0 <= ci < len(FAULT_NAMES) else f"CLASS_{ci}"
            probs[name] = float(p)
        latency = (time.perf_counter() - t0) * 1000.0
        pred_name = FAULT_NAMES[pred] if 0 <= pred < len(FAULT_NAMES) else "UNKNOWN_ANOMALY"

        desc = FAULT_DESCRIPTIONS.get(pred, "")
        note = (
            f"Low-confidence prediction ({conf:.1%} < {self.confidence_threshold:.0%}) routed to UNKNOWN_ANOMALY."
            if is_unknown
            else desc
        )

        return PredictionResult(
            predicted_class=pred,
            predicted_name=pred_name,
            confidence=conf,
            is_unknown=is_unknown,
            probabilities=probs,
            inference_latency_ms=latency,
            model_name=self.model.name,
            model_version=self.version,
            source=source,
            notes=note,
            severity=_SEVERITY_BY_CLASS.get(pred, "unknown"),
            electrical_summary=_compute_electrical_summary(window_df),
            anomaly_indicators=_compute_anomaly_indicators(window_df, conf, self.confidence_threshold),
            feature_contributions=_compute_feature_contributions(self.model, X_tab),
            recommended_actions=_ACTIONS_BY_CLASS.get(pred, _ACTIONS_BY_CLASS[int(FaultClass.UNKNOWN_ANOMALY)]),
        )
