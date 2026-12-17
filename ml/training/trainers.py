"""Trainers for all model families.

Traditional ML  : RandomForest, XGBoost, SVM, GradientBoosting
Deep learning   : CNN1D, LSTM, CNN-LSTM
Anomaly         : IsolationForest, Autoencoder

Traditional/anomaly models consume the tabular feature matrix; deep-learning
models consume raw normalized windows. Class weighting and reproducible
hyperparameters are applied. Every trainer returns a uniform
:class:`TrainedModel` artifact containing the fitted estimator, its hyperparams,
the feature schema and training provenance, ready for the model registry.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from ml.datasets.schema import FAULT_NAMES
from ml.training.splits import SplitResult, prepare_tabular


@dataclass
class TrainedModel:
    name: str
    kind: str                       # 'traditional' | 'deep' | 'anomaly'
    estimator: Any
    hyperparameters: Dict[str, Any]
    feature_names: List[str]
    classes: List[int]
    needs_raw_windows: bool
    train_mean: Optional[np.ndarray] = None
    train_std: Optional[np.ndarray] = None
    train_median: Optional[np.ndarray] = None
    train_samples: int = 0
    training_seconds: float = 0.0
    training_history: Optional[Dict[str, List[float]]] = None
    notes: str = ""

    def _prepare_tabular(self, X: np.ndarray) -> np.ndarray:
        """Apply the SAME imputation + normalization used at training time."""
        X = np.asarray(X, dtype=float).copy()
        if X.ndim == 1:
            X = X.reshape(1, -1)
        if self.train_median is not None:
            nan_mask = np.isnan(X)
            if nan_mask.any():
                med = self.train_median
                med = np.where(np.isfinite(med), med, 0.0)
                cols = np.where(nan_mask)[1]
                X[nan_mask] = np.take(med, cols)
        if self.train_mean is not None and self.train_std is not None:
            std = np.where(self.train_std < 1e-12, 1.0, self.train_std)
            X = (X - self.train_mean) / std
        return X

    def predict(self, X_tabular: Optional[np.ndarray] = None, X_window: Optional[np.ndarray] = None) -> np.ndarray:
        if self.needs_raw_windows:
            if X_window is None:
                raise ValueError(f"{self.name} requires raw windows for prediction.")
            Xw = self._normalize_window(X_window)
            return np.asarray(self.estimator.predict(Xw)).astype(int)
        if X_tabular is None:
            raise ValueError(f"{self.name} requires a tabular feature matrix.")
        Xp = self._prepare_tabular(X_tabular)
        return np.asarray(self.estimator.predict(Xp)).astype(int)

    def predict_proba(self, X_tabular: Optional[np.ndarray] = None, X_window: Optional[np.ndarray] = None) -> np.ndarray:
        est = self.estimator
        if self.needs_raw_windows:
            Xw = self._normalize_window(X_window)
            if hasattr(est, "predict_proba"):
                return np.asarray(est.predict_proba(Xw))
            logits = est.predict(Xw, verbose=0)
            e = np.exp(logits - logits.max(axis=1, keepdims=True))
            return e / e.sum(axis=1, keepdims=True)
        Xp = self._prepare_tabular(X_tabular)
        if hasattr(est, "predict_proba"):
            return np.asarray(est.predict_proba(Xp))
        if hasattr(est, "decision_function"):
            d = np.asarray(est.decision_function(Xp))
            if d.ndim == 1:
                d = np.vstack([-d, d]).T
            e = np.exp(d - d.max(axis=1, keepdims=True))
            return e / e.sum(axis=1, keepdims=True)
        raise AttributeError(f"{self.name} cannot produce probabilities.")

    def _normalize_window(self, X_window: np.ndarray) -> np.ndarray:
        if self.train_mean is None or self.train_std is None:
            return X_window
        std = np.where(self.train_std < 1e-12, 1.0, self.train_std)
        return (X_window - self.train_mean) / std


# Traditional trainers -------------------------------------------------------
def _train_random_forest(split, Xtr_n, Xte_n, params):
    from sklearn.ensemble import RandomForestClassifier
    weights = _class_weights(split.y_train)
    p = {"n_estimators": 300, "max_depth": None, "n_jobs": -1, "random_state": 42, "class_weight": weights}
    p.update(params)
    est = RandomForestClassifier(**p)
    est.fit(Xtr_n, split.y_train)
    return est


class _XGBLabelWrapper:
    """Maps arbitrary non-contiguous integer fault classes to 0..K-1 for XGBoost."""

    def __init__(self, est, classes: List[int]):
        self.est = est
        self.classes_ = np.asarray(classes, dtype=int)
        self._to_orig = {i: int(c) for i, c in enumerate(classes)}

    @property
    def feature_importances_(self):
        return self.est.feature_importances_

    def predict(self, X):
        preds = np.asarray(self.est.predict(X), dtype=int)
        return np.array([self._to_orig.get(int(p), int(p)) for p in preds], dtype=int)

    def predict_proba(self, X):
        return np.asarray(self.est.predict_proba(X))


def _train_xgboost(split, Xtr_n, Xte_n, params):
    from xgboost import XGBClassifier
    classes = sorted(np.unique(split.y_train).tolist())
    to_idx = {int(c): i for i, c in enumerate(classes)}
    y_idx = np.array([to_idx[int(c)] for c in split.y_train], dtype=int)
    w = _sample_weights(y_idx)
    p = {"n_estimators": 300, "max_depth": 6, "learning_rate": 0.1, "subsample": 0.9,
         "colsample_bytree": 0.9, "objective": "multi:softprob", "num_class": len(classes),
         "random_state": 42, "eval_metric": "mlogloss", "tree_method": "hist"}
    p.update(params)
    est = XGBClassifier(**p)
    est.fit(Xtr_n, y_idx, sample_weight=w)
    if classes == list(range(len(classes))):
        return est
    return _XGBLabelWrapper(est, classes)


def _train_svm(split, Xtr_n, Xte_n, params):
    from sklearn.svm import SVC
    weights = _class_weights(split.y_train)
    p = {"C": 1.0, "kernel": "rbf", "gamma": "scale", "probability": True,
         "class_weight": weights, "random_state": 42, "decision_function_shape": "ovr"}
    p.update(params)
    est = SVC(**p)
    est.fit(Xtr_n, split.y_train)
    return est


def _train_gradient_boosting(split, Xtr_n, Xte_n, params):
    from sklearn.ensemble import GradientBoostingClassifier
    p = {"n_estimators": 200, "max_depth": 3, "learning_rate": 0.1, "random_state": 42}
    p.update(params)
    est = GradientBoostingClassifier(**p)
    est.fit(Xtr_n, split.y_train)
    return est


# Anomaly trainers -----------------------------------------------------------
class _IsolationForestWrapper:
    """Normalizes sklearn IsolationForest outputs to FaultClass 0 (NORMAL) vs 9 (UNKNOWN_ANOMALY)."""

    def __init__(self, est):
        self.est = est
        self.classes_ = np.array([0, 9], dtype=int)

    def predict(self, X):
        raw = self.est.predict(X)  # 1 = inlier, -1 = outlier
        return np.where(raw == 1, 0, 9)

    def predict_proba(self, X):
        # decision_function > 0 means inlier (normal), < 0 means anomaly
        scores = self.est.decision_function(X)
        p_anom = 1.0 / (1.0 + np.exp(scores * 4.0))
        return np.vstack([1.0 - p_anom, p_anom]).T


def _train_isolation_forest(split, Xtr_n, Xte_n, params):
    from sklearn.ensemble import IsolationForest
    p = {"n_estimators": 200, "contamination": 0.1, "random_state": 42, "n_jobs": -1}
    p.update(params)
    est = IsolationForest(**p)
    normal_mask = split.y_train == 0
    fit_X = Xtr_n[normal_mask] if normal_mask.sum() > 10 else Xtr_n
    est.fit(fit_X)
    return _IsolationForestWrapper(est)


def _train_autoencoder(split, Xtr_n, Xte_n, params):
    """Small dense autoencoder returning reconstruction-error-based anomaly scores."""
    try:
        import tensorflow as tf
        from tensorflow import keras
    except Exception:
        tf = None
    normal_mask = split.y_train == 0
    fit_X = Xtr_n[normal_mask] if normal_mask.sum() > 10 else Xtr_n
    input_dim = fit_X.shape[1]
    encoding_dim = max(2, input_dim // 4)
    if tf is not None:
        model = keras.Sequential([
            keras.layers.Input(shape=(input_dim,)),
            keras.layers.Dense(encoding_dim, activation="relu"),
            keras.layers.Dense(encoding_dim // 2, activation="relu"),
            keras.layers.Dense(encoding_dim, activation="relu"),
            keras.layers.Dense(input_dim),
        ])
        model.compile(optimizer="adam", loss="mse")
        model.fit(fit_X, fit_X, epochs=int(params.get("epochs", 30)), batch_size=32, verbose=0)
        return _AutoencoderWrapper(model, fit_X)
    from sklearn.decomposition import PCA
    pca = PCA(n_components=encoding_dim)
    pca.fit(fit_X)
    return _AutoencoderWrapper(pca, fit_X)


class _AutoencoderWrapper:
    def __init__(self, model, ref_X):
        self.model = model
        self.ref_X = ref_X
        recon = self._reconstruct(ref_X)
        self.threshold = float(np.percentile(self._recon_error(ref_X, recon), 95))

    def _reconstruct(self, X):
        if hasattr(self.model, "predict"):
            try:
                return self.model.predict(X, verbose=0)
            except TypeError:
                return self.model.predict(X)
        return self.model.inverse_transform(self.model.transform(X))

    def _recon_error(self, X, recon):
        return np.mean((X - recon) ** 2, axis=1)

    def predict(self, X):
        err = self._recon_error(X, self._reconstruct(X))
        return np.where(err > self.threshold, 9, 0)

    def predict_proba(self, X):
        err = self._recon_error(X, self._reconstruct(X))
        p_anom = 1.0 / (1.0 + np.exp(-(err - self.threshold)))
        return np.vstack([1 - p_anom, p_anom]).T


# Deep learning builders -----------------------------------------------------
def _build_cnn1d(input_shape, n_classes):
    import keras
    from keras import layers
    model = keras.Sequential([
        layers.Input(shape=input_shape),
        layers.Conv1D(32, 3, activation="relu", padding="same"),
        layers.MaxPooling1D(2),
        layers.Conv1D(64, 3, activation="relu", padding="same"),
        layers.GlobalAveragePooling1D(),
        layers.Dense(64, activation="relu"),
        layers.Dense(n_classes, activation="softmax"),
    ])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def _build_lstm(input_shape, n_classes):
    import keras
    from keras import layers
    model = keras.Sequential([
        layers.Input(shape=input_shape),
        layers.LSTM(64),
        layers.Dense(64, activation="relu"),
        layers.Dense(n_classes, activation="softmax"),
    ])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def _build_cnn_lstm(input_shape, n_classes):
    import keras
    from keras import layers
    model = keras.Sequential([
        layers.Input(shape=input_shape),
        layers.Conv1D(32, 3, activation="relu", padding="same"),
        layers.MaxPooling1D(2),
        layers.LSTM(64),
        layers.Dense(64, activation="relu"),
        layers.Dense(n_classes, activation="softmax"),
    ])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def _train_deep(split, X_train_win, X_test_win, builder, params):
    import numpy as np
    try:
        import keras
    except Exception:
        from sklearn.neighbors import NearestCentroid
        flat = X_train_win.reshape(X_train_win.shape[0], -1)
        est = NearestCentroid()
        est.fit(flat, split.y_train)
        est.input_shape_ = X_train_win.shape[1:]
        return _DeepFallbackWrapper(est), None
    classes = np.unique(split.y_train)
    class_to_idx = {int(c): idx for idx, c in enumerate(classes)}
    y_tr_idx = np.array([class_to_idx[int(c)] for c in split.y_train])
    y_te_idx = np.array([class_to_idx.get(int(c), 0) for c in split.y_test])
    model = builder(X_train_win.shape[1:], len(classes))
    val_data = (X_test_win, y_te_idx) if len(X_test_win) > 0 and set(split.y_test).issubset(set(classes)) else None
    hist = model.fit(
        X_train_win,
        y_tr_idx,
        validation_data=val_data,
        epochs=int(params.get("epochs", 15)),
        batch_size=int(params.get("batch_size", 32)),
        verbose=0,
    )
    history_dict = {k: [float(v) for v in vals] for k, vals in hist.history.items()}
    return _KerasClassifierWrapper(model, classes.tolist()), history_dict


class _KerasClassifierWrapper:
    def __init__(self, model, classes):
        self.model = model
        self.classes_ = np.asarray(classes)

    def predict_proba(self, X):
        return np.asarray(self.model.predict(X, verbose=0))

    def predict(self, X):
        proba = self.predict_proba(X)
        return self.classes_[np.argmax(proba, axis=1)]


class _DeepFallbackWrapper:
    def __init__(self, est):
        self.est = est
        self.classes_ = est.classes_

    def predict(self, X):
        return self.est.predict(X.reshape(X.shape[0], -1))

    def predict_proba(self, X):
        import numpy as np
        flat = X.reshape(X.shape[0], -1)
        # Distance-based softmax over class centroids
        centroids = self.est.centroids_
        dists = np.linalg.norm(flat[:, None, :] - centroids[None, :, :], axis=2)
        logits = -dists / (np.mean(dists, axis=1, keepdims=True) + 1e-6)
        e = np.exp(logits - logits.max(axis=1, keepdims=True))
        return e / e.sum(axis=1, keepdims=True)


# Helpers --------------------------------------------------------------------
def _class_weights(y):
    from sklearn.utils.class_weight import compute_class_weight
    classes = np.unique(y)
    cw = compute_class_weight("balanced", classes=classes, y=y)
    return {int(c): float(w) for c, w in zip(classes, cw)}


def _sample_weights(y):
    from sklearn.utils.class_weight import compute_sample_weight
    return compute_sample_weight("balanced", y)


# Public API -----------------------------------------------------------------
TRAINER_REGISTRY = {
    "random_forest": ("traditional", _train_random_forest, False),
    "xgboost": ("traditional", _train_xgboost, False),
    "svm": ("traditional", _train_svm, False),
    "gradient_boosting": ("traditional", _train_gradient_boosting, False),
    "isolation_forest": ("anomaly", _train_isolation_forest, False),
    "autoencoder": ("anomaly", _train_autoencoder, False),
    "cnn1d": ("deep", _build_cnn1d, True),
    "lstm": ("deep", _build_lstm, True),
    "cnn_lstm": ("deep", _build_cnn_lstm, True),
}

SUPPORTED_MODELS = list(TRAINER_REGISTRY.keys())


def train_model(name, split, X_raw_windows, feature_names, params=None):
    """Train one model. ``X_raw_windows`` is required for deep models."""
    if name not in TRAINER_REGISTRY:
        raise KeyError(f"Unknown model '{name}'. Supported: {SUPPORTED_MODELS}")
    kind, fn_or_builder, needs_windows = TRAINER_REGISTRY[name]
    params = params or {}

    t0 = time.time()
    if needs_windows:
        if X_raw_windows is None:
            raise ValueError(f"{name} requires raw windows (X_raw_windows).")
        if split.train_indices is not None and split.test_indices is not None:
            win_train = X_raw_windows[split.train_indices]
            win_test = X_raw_windows[split.test_indices]
        else:
            win_train = X_raw_windows[: len(split.y_train)]
            win_test = X_raw_windows[len(split.y_train):]
        # Train-only per-channel normalization (leakage-safe)
        w_mean = np.nanmean(win_train, axis=(0, 1), keepdims=True)
        w_std = np.nanstd(win_train, axis=(0, 1), keepdims=True)
        w_mean = np.where(np.isfinite(w_mean), w_mean, 0.0)
        w_std = np.where(np.isfinite(w_std) & (w_std > 1e-12), w_std, 1.0)
        win_train_n = np.nan_to_num((win_train - w_mean) / w_std, nan=0.0)
        win_test_n = np.nan_to_num((win_test - w_mean) / w_std, nan=0.0)
        est, history_dict = _train_deep(split, win_train_n, win_test_n, fn_or_builder, params)
        model = TrainedModel(
            name=name, kind=kind, estimator=est, hyperparameters=params,
            feature_names=feature_names, classes=sorted(np.unique(split.y_train).tolist()),
            needs_raw_windows=True, train_mean=w_mean, train_std=w_std,
            train_samples=len(split.y_train), training_seconds=time.time() - t0,
            training_history=history_dict,
            notes="Deep model trained on normalized raw windows." if history_dict else "Deep model trained via sklearn NearestCentroid fallback (Keras absent).",
        )
    else:
        Xtr_n, Xte_n = prepare_tabular(split)
        est = fn_or_builder(split, Xtr_n, Xte_n, params)
        train_median = np.nanmedian(split.X_train, axis=0)
        train_median = np.where(np.isfinite(train_median), train_median, 0.0)
        model = TrainedModel(
            name=name, kind=kind, estimator=est, hyperparameters=params,
            feature_names=feature_names,
            classes=[0, 9] if kind == "anomaly" else sorted(np.unique(split.y_train).tolist()),
            needs_raw_windows=False, train_mean=split.train_mean, train_std=split.train_std,
            train_median=train_median,
            train_samples=len(split.y_train), training_seconds=time.time() - t0,
        )
    return model
