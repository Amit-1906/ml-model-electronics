"""Leakage-safe dataset splitting.

Windows from the same experiment / recording / day are NEVER split across
train and test. We use :class:`sklearn.model_selection.GroupShuffleSplit` on
``experiment_id`` as the grouping key, then apply a secondary normalization
fit on train-only statistics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


@dataclass
class SplitResult:
    X_train: np.ndarray
    X_test: np.ndarray
    y_train: np.ndarray
    y_test: np.ndarray
    groups_train: List[str]
    groups_test: List[str]
    train_mean: np.ndarray
    train_std: np.ndarray

    def normalize(self, X: np.ndarray) -> np.ndarray:
        std = np.where(self.train_std < 1e-12, 1.0, self.train_std)
        return (X - self.train_mean) / std

    @property
    def X_train_norm(self) -> np.ndarray:
        return self.normalize(self.X_train)

    @property
    def X_test_norm(self) -> np.ndarray:
        return self.normalize(self.X_test)


def leakage_safe_split(features_df: pd.DataFrame, labels: np.ndarray, exp_ids: List[str],
                       test_size: float = 0.25, random_state: int = 42,
                       min_classes: int = 2) -> SplitResult:
    """Group-aware split. Raises if train or test would lack ``min_classes``."""
    groups = np.asarray(exp_ids)
    y = np.where(np.isfinite(labels), labels.astype(int), -1)
    known = y >= 0
    if known.sum() == 0:
        raise ValueError("No labelled samples available for supervised split.")

    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    train_idx, test_idx = next(gss.split(features_df.values[known], y[known], groups[known]))

    X = features_df.values[known]
    yk = y[known]
    gk = groups[known]

    X_train, X_test = X[train_idx], X[test_idx]
    y_train, y_test = yk[train_idx], yk[test_idx]
    g_train, g_test = gk[train_idx].tolist(), gk[test_idx].tolist()

    overlap = set(g_train) & set(g_test)
    assert not overlap, f"Leakage detected: groups {overlap} appear in both train and test."

    if len(np.unique(y_train)) < min_classes or len(np.unique(y_test)) < min_classes:
        raise ValueError(
            f"Split produced insufficient class coverage (train={np.unique(y_train)}, "
            f"test={np.unique(y_test)}). Collect more labelled experiments."
        )

    col_mean = np.nanmean(X_train, axis=0)
    col_std = np.nanstd(X_train, axis=0)
    col_mean = np.where(np.isfinite(col_mean), col_mean, 0.0)
    col_std = np.where(np.isfinite(col_std), col_std, 1.0)

    return SplitResult(X_train, X_test, y_train, y_test, g_train, g_test, col_mean, col_std)


def prepare_tabular(split: SplitResult, impute: str = "median") -> Tuple[np.ndarray, np.ndarray]:
    """Impute NaNs using TRAIN statistics and return normalized train/test arrays."""
    Xtr, Xte = split.X_train.copy(), split.X_test.copy()
    for arr in (Xtr, Xte):
        nan_mask = np.isnan(arr)
        if nan_mask.any():
            if impute == "median":
                med = np.nanmedian(Xtr, axis=0)
                med = np.where(np.isfinite(med), med, 0.0)
                arr[nan_mask] = np.take(med, np.where(nan_mask)[1])
            else:
                arr[nan_mask] = 0.0
    return split.normalize(Xtr), split.normalize(Xte)
