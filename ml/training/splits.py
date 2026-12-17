"""Leakage-safe dataset splitting.

Windows from the same experiment / recording / day are NEVER split across
train and test. We use :class:`sklearn.model_selection.GroupShuffleSplit` on
``experiment_id`` as the grouping key, then apply a secondary normalization
fit on train-only statistics. When only one experiment group is present (e.g.
a single continuous uploaded CSV), we fall back to a chronological block split
with an embargo window between train and test so overlapping windows never leak.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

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
    train_indices: Optional[np.ndarray] = None
    test_indices: Optional[np.ndarray] = None

    def normalize(self, X: np.ndarray) -> np.ndarray:
        std = np.where(self.train_std < 1e-12, 1.0, self.train_std)
        return (X - self.train_mean) / std

    @property
    def X_train_norm(self) -> np.ndarray:
        return self.normalize(self.X_train)

    @property
    def X_test_norm(self) -> np.ndarray:
        return self.normalize(self.X_test)


from typing import Optional  # noqa: E402


def leakage_safe_split(
    features_df: pd.DataFrame,
    labels: np.ndarray,
    exp_ids: List[str],
    test_size: float = 0.25,
    random_state: int = 42,
    min_classes: int = 2,
) -> SplitResult:
    """Group-aware split. Raises if train or test would lack ``min_classes``."""
    groups = np.asarray(exp_ids)
    y = np.where(np.isfinite(labels), labels.astype(int), -1)
    known = y >= 0
    if known.sum() == 0:
        raise ValueError("No labelled samples available for supervised split.")

    X = features_df.values[known]
    yk = y[known]
    gk = groups[known]
    known_indices = np.where(known)[0]
    unique_groups = np.unique(gk)

    if len(unique_groups) >= 2:
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
        train_idx, test_idx = next(gss.split(X, yk, gk))
        g_train = gk[train_idx].tolist()
        g_test = gk[test_idx].tolist()
        overlap = set(g_train) & set(g_test)
        assert not overlap, f"Leakage detected: groups {overlap} appear in both train and test."
    else:
        # Single continuous recording: chronological split with a 1-window embargo gap.
        n = len(yk)
        if n < 4:
            raise ValueError("Need at least 4 labelled windows to form train and test splits.")
        split_at = max(2, int(round(n * (1.0 - test_size))))
        embargo = 1 if n >= 6 else 0
        train_idx = np.arange(0, split_at - embargo)
        test_idx = np.arange(split_at, n)
        if len(train_idx) == 0 or len(test_idx) == 0:
            raise ValueError("Dataset too short for chronological train/test split.")
        g_train = [f"{gk[i]}_train_block" for i in train_idx]
        g_test = [f"{gk[i]}_test_block" for i in test_idx]

    X_train, X_test = X[train_idx], X[test_idx]
    y_train, y_test = yk[train_idx], yk[test_idx]

    if len(np.unique(y_train)) < min_classes or len(np.unique(y_test)) < min_classes:
        raise ValueError(
            f"Split produced insufficient class coverage (train={np.unique(y_train).tolist()}, "
            f"test={np.unique(y_test).tolist()}). Collect more labelled experiments or classes."
        )

    col_mean = np.nanmean(X_train, axis=0)
    col_std = np.nanstd(X_train, axis=0)
    col_mean = np.where(np.isfinite(col_mean), col_mean, 0.0)
    col_std = np.where(np.isfinite(col_std), col_std, 1.0)

    return SplitResult(
        X_train,
        X_test,
        y_train,
        y_test,
        g_train,
        g_test,
        col_mean,
        col_std,
        train_indices=known_indices[train_idx],
        test_indices=known_indices[test_idx],
    )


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
