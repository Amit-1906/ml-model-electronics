"""Evaluation metrics. All metrics are computed from actual evaluation runs."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, roc_auc_score, average_precision_score,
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
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "model_name": self.model_name, "accuracy": self.accuracy,
            "precision_macro": self.precision_macro, "precision_weighted": self.precision_weighted,
            "recall_macro": self.recall_macro, "recall_weighted": self.recall_weighted,
            "f1_macro": self.f1_macro, "f1_weighted": self.f1_weighted,
            "confusion_matrix": self.confusion_matrix, "roc_auc": self.roc_auc, "pr_auc": self.pr_auc,
            "false_positive_rate": self.false_positive_rate, "false_negative_rate": self.false_negative_rate,
            "inference_latency_ms": self.inference_latency_ms, "classes": self.classes,
            "per_class": {str(k): v for k, v in self.per_class.items()}, "notes": self.notes,
        }


def _fpr_fnr(cm: np.ndarray):
    cm = cm.astype(float)
    tp = np.diag(cm)
    fp = cm.sum(axis=0) - tp
    fn = cm.sum(axis=1) - tp
    fpr = fp.sum() / (fp.sum() + tp.sum()) if (fp.sum() + tp.sum()) else 0.0
    fnr = fn.sum() / (fn.sum() + tp.sum()) if (fn.sum() + tp.sum()) else 0.0
    return float(fpr), float(fnr)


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
    try:
        proba = model.predict_proba(X_tabular=X_tabular, X_window=X_window)
        from sklearn.preprocessing import label_binarize
        y_bin = label_binarize(y_true, classes=classes)
        if y_bin.shape[1] > 1 and proba.shape[1] == y_bin.shape[1]:
            roc = float(roc_auc_score(y_bin, proba, average="macro", multi_class="ovr"))
            pr = float(average_precision_score(y_bin, proba, average="macro"))
    except Exception:
        pass

    per_class = {}
    for idx, cls in enumerate(classes):
        tp = int(cm[idx, idx]); fp = int(cm[:, idx].sum() - tp); fn = int(cm[idx, :].sum() - tp)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_class[int(cls)] = {"precision": prec, "recall": rec, "f1": f1, "support": int(cm[idx, :].sum())}

    return EvaluationReport(
        model_name=model_name, accuracy=float(accuracy_score(y_true, y_pred)),
        precision_macro=float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        precision_weighted=float(precision_score(y_true, y_pred, average="weighted", zero_division=0)),
        recall_macro=float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        recall_weighted=float(recall_score(y_true, y_pred, average="weighted", zero_division=0)),
        f1_macro=float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        f1_weighted=float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        confusion_matrix=cm.tolist(), roc_auc=roc, pr_auc=pr,
        false_positive_rate=fpr, false_negative_rate=fnr,
        inference_latency_ms=latency_ms, classes=[int(c) for c in classes], per_class=per_class,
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
    try:
        proba = model.predict_proba(X_tabular=X_tabular)[:, 1]
        roc = float(roc_auc_score(y_bin, proba))
        pr = float(average_precision_score(y_bin, proba))
    except Exception:
        pass
    return EvaluationReport(
        model_name=model_name, accuracy=float(accuracy_score(y_bin, y_pred_bin)),
        precision_macro=float(precision_score(y_bin, y_pred_bin, zero_division=0)),
        precision_weighted=float(precision_score(y_bin, y_pred_bin, zero_division=0)),
        recall_macro=float(recall_score(y_bin, y_pred_bin, zero_division=0)),
        recall_weighted=float(recall_score(y_bin, y_pred_bin, zero_division=0)),
        f1_macro=float(f1_score(y_bin, y_pred_bin, zero_division=0)),
        f1_weighted=float(f1_score(y_bin, y_pred_bin, zero_division=0)),
        confusion_matrix=cm.tolist(), roc_auc=roc, pr_auc=pr,
        false_positive_rate=fpr, false_negative_rate=fnr,
        inference_latency_ms=latency_ms, classes=[0, 1],
        notes="Anomaly detector: NORMAL vs any-fault binary evaluation.",
    )
