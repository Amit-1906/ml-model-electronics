"""Evaluation metrics. All metrics are computed from actual evaluation runs."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


@dataclass
class EvaluationReport:
    model_name: str
    accuracy: float
    precision_macro: float
    precision_weighted: float
    recall_macro: float
    recall_weighted: float
    f1_macro: float
    f1_weighted: float
    confusion_matrix: List[List[int]]
    roc_auc: Optional[float]
    pr_auc: Optional[float]
    false_positive_rate: float
    false_negative_rate: float
    inference_latency_ms: float
    classes: List[int]
    per_class: Dict[int, Dict[str, float]] = field(default_factory=dict)
    feature_importance: Dict[str, float] = field(default_factory=dict)
    roc_curve: List[Dict[str, float]] = field(default_factory=list)
    pr_curve: List[Dict[str, float]] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "model_name": self.model_name,
            "accuracy": self.accuracy,
            "precision_macro": self.precision_macro,
            "precision_weighted": self.precision_weighted,
            "recall_macro": self.recall_macro,
            "recall_weighted": self.recall_weighted,
            "f1_macro": self.f1_macro,
            "f1_weighted": self.f1_weighted,
            "confusion_matrix": self.confusion_matrix,
            "roc_auc": self.roc_auc,
            "pr_auc": self.pr_auc,
            "false_positive_rate": self.false_positive_rate,
            "false_negative_rate": self.false_negative_rate,
            "inference_latency_ms": self.inference_latency_ms,
            "classes": self.classes,
            "per_class": {str(k): v for k, v in self.per_class.items()},
            "feature_importance": self.feature_importance,
            "roc_curve": self.roc_curve,
            "pr_curve": self.pr_curve,
            "notes": self.notes,
        }


def _fpr_fnr(cm: np.ndarray):
    cm = cm.astype(float)
    tp = np.diag(cm)
    fp = cm.sum(axis=0) - tp
    fn = cm.sum(axis=1) - tp
    fpr = fp.sum() / (fp.sum() + tp.sum()) if (fp.sum() + tp.sum()) else 0.0
    fnr = fn.sum() / (fn.sum() + tp.sum()) if (fn.sum() + tp.sum()) else 0.0
    return float(fpr), float(fnr)


def _extract_feature_importance(model, top_k: int = 20) -> Dict[str, float]:
    est = getattr(model, "estimator", None)
    names = getattr(model, "feature_names", []) or []
    if est is None or not names:
        return {}
    imp = None
    if hasattr(est, "feature_importances_"):
        imp = np.asarray(est.feature_importances_, dtype=float)
    elif hasattr(est, "coef_"):
        coef = np.asarray(est.coef_, dtype=float)
        imp = np.abs(coef).mean(axis=0) if coef.ndim > 1 else np.abs(coef)
    if imp is None or len(imp) == 0:
        return {}
    pairs = [(names[i], float(imp[i])) for i in range(min(len(names), len(imp))) if np.isfinite(imp[i])]
    pairs.sort(key=lambda kv: kv[1], reverse=True)
    return dict(pairs[:top_k])


def _downsample_curve(xs: np.ndarray, ys: np.ndarray, max_pts: int = 25, x_key: str = "fpr", y_key: str = "tpr") -> List[Dict[str, float]]:
    if len(xs) == 0:
        return []
    idx = np.linspace(0, len(xs) - 1, min(len(xs), max_pts), dtype=int)
    return [{x_key: round(float(xs[i]), 4), y_key: round(float(ys[i]), 4)} for i in idx]


def evaluate_classification(model, X_tabular, X_window, y_true, model_name):
    n_runs = min(10, max(1, (X_tabular.shape[0] if X_tabular is not None else X_window.shape[0]) // 4))
    t0 = time.perf_counter()
    for _ in range(n_runs):
        _ = model.predict(X_tabular=X_tabular, X_window=X_window)
    latency_ms = (time.perf_counter() - t0) / n_runs * 1000.0

    y_pred = model.predict(X_tabular=X_tabular, X_window=X_window)
    classes = sorted(np.unique(np.concatenate([y_true, y_pred])).tolist())
    cm = confusion_matrix(y_true, y_pred, labels=classes)
    fpr, fnr = _fpr_fnr(cm)

    roc, pr = None, None
    roc_pts: List[Dict[str, float]] = []
    pr_pts: List[Dict[str, float]] = []
    try:
        proba = model.predict_proba(X_tabular=X_tabular, X_window=X_window)
        from sklearn.preprocessing import label_binarize
        y_bin = label_binarize(y_true, classes=classes)
        if y_bin.shape[1] > 1 and proba.shape[1] == y_bin.shape[1]:
            roc = float(roc_auc_score(y_bin, proba, average="macro", multi_class="ovr"))
            pr = float(average_precision_score(y_bin, proba, average="macro"))
            fpr_arr, tpr_arr, _ = roc_curve(y_bin.ravel(), proba.ravel())
            prec_arr, rec_arr, _ = precision_recall_curve(y_bin.ravel(), proba.ravel())
            roc_pts = _downsample_curve(fpr_arr, tpr_arr, x_key="fpr", y_key="tpr")
            pr_pts = _downsample_curve(rec_arr, prec_arr, x_key="recall", y_key="precision")
        elif proba.shape[1] == 2 and len(classes) == 2:
            y_pos = (y_true == classes[1]).astype(int)
            roc = float(roc_auc_score(y_pos, proba[:, 1]))
            pr = float(average_precision_score(y_pos, proba[:, 1]))
            fpr_arr, tpr_arr, _ = roc_curve(y_pos, proba[:, 1])
            prec_arr, rec_arr, _ = precision_recall_curve(y_pos, proba[:, 1])
            roc_pts = _downsample_curve(fpr_arr, tpr_arr, x_key="fpr", y_key="tpr")
            pr_pts = _downsample_curve(rec_arr, prec_arr, x_key="recall", y_key="precision")
    except Exception:
        pass

    per_class = {}
    for idx, cls in enumerate(classes):
        tp = int(cm[idx, idx])
        fp = int(cm[:, idx].sum() - tp)
        fn = int(cm[idx, :].sum() - tp)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_class[int(cls)] = {
            "precision": prec,
            "recall": rec,
            "f1": f1,
            "support": int(cm[idx, :].sum()),
        }

    return EvaluationReport(
        model_name=model_name,
        accuracy=float(accuracy_score(y_true, y_pred)),
        precision_macro=float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        precision_weighted=float(precision_score(y_true, y_pred, average="weighted", zero_division=0)),
        recall_macro=float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        recall_weighted=float(recall_score(y_true, y_pred, average="weighted", zero_division=0)),
        f1_macro=float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        f1_weighted=float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        confusion_matrix=cm.tolist(),
        roc_auc=roc,
        pr_auc=pr,
        false_positive_rate=fpr,
        false_negative_rate=fnr,
        inference_latency_ms=latency_ms,
        classes=[int(c) for c in classes],
        per_class=per_class,
        feature_importance=_extract_feature_importance(model),
        roc_curve=roc_pts,
        pr_curve=pr_pts,
    )


def evaluate_anomaly(model, X_tabular, y_true, model_name):
    y_bin = np.where(y_true == 0, 0, 1)
    t0 = time.perf_counter()
    y_pred = model.predict(X_tabular=X_tabular)
    latency_ms = (time.perf_counter() - t0) / max(1, len(y_bin)) * 1000.0
    y_pred_bin = np.where(y_pred == 0, 0, 1)
    cm = confusion_matrix(y_bin, y_pred_bin, labels=[0, 1])
    fpr, fnr = _fpr_fnr(cm)
    roc = pr = None
    roc_pts: List[Dict[str, float]] = []
    pr_pts: List[Dict[str, float]] = []
    try:
        proba = model.predict_proba(X_tabular=X_tabular)[:, 1]
        roc = float(roc_auc_score(y_bin, proba))
        pr = float(average_precision_score(y_bin, proba))
        fpr_arr, tpr_arr, _ = roc_curve(y_bin, proba)
        prec_arr, rec_arr, _ = precision_recall_curve(y_bin, proba)
        roc_pts = _downsample_curve(fpr_arr, tpr_arr, x_key="fpr", y_key="tpr")
        pr_pts = _downsample_curve(rec_arr, prec_arr, x_key="recall", y_key="precision")
    except Exception:
        pass
    per_class = {}
    for idx, cls in enumerate([0, 1]):
        tp = int(cm[idx, idx])
        fp = int(cm[:, idx].sum() - tp)
        fn = int(cm[idx, :].sum() - tp)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_class[int(cls)] = {"precision": prec, "recall": rec, "f1": f1, "support": int(cm[idx, :].sum())}

    return EvaluationReport(
        model_name=model_name,
        accuracy=float(accuracy_score(y_bin, y_pred_bin)),
        precision_macro=float(precision_score(y_bin, y_pred_bin, zero_division=0)),
        precision_weighted=float(precision_score(y_bin, y_pred_bin, zero_division=0)),
        recall_macro=float(recall_score(y_bin, y_pred_bin, zero_division=0)),
        recall_weighted=float(recall_score(y_bin, y_pred_bin, zero_division=0)),
        f1_macro=float(f1_score(y_bin, y_pred_bin, zero_division=0)),
        f1_weighted=float(f1_score(y_bin, y_pred_bin, zero_division=0)),
        confusion_matrix=cm.tolist(),
        roc_auc=roc,
        pr_auc=pr,
        false_positive_rate=fpr,
        false_negative_rate=fnr,
        inference_latency_ms=latency_ms,
        classes=[0, 1],
        per_class=per_class,
        roc_curve=roc_pts,
        pr_curve=pr_pts,
        notes="Anomaly detector: NORMAL vs any-fault binary evaluation.",
    )
