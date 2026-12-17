"""Preprocessing: cleaning, synchronization, filtering, outliers, segmentation.

All functions operate on unified-schema dataframes and return new dataframes
(or arrays) without mutating the input unless stated.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import signal as scisignal


def missing_summary(df: pd.DataFrame) -> pd.Series:
    return df.isna().sum()


def drop_rows_missing_critical(df: pd.DataFrame, critical: Tuple[str, ...] = ("voltage", "current")) -> pd.DataFrame:
    return df.dropna(subset=list(critical)).reset_index(drop=True)


def synchronize_timestamps(df: pd.DataFrame, period_s: float) -> pd.DataFrame:
    """Resample to a uniform period using time-weighted mean for monotonic timestamps."""
    if "timestamp" not in df.columns or not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        return df
    df = df.sort_values("timestamp").set_index("timestamp")
    rule = f"{int(period_s)}s" if period_s >= 1 else f"{int(period_s*1000)}ms"
    numeric = df.select_dtypes(include=[np.number]).resample(rule).mean()
    for col in ["fault_label", "experiment_id", "site_id", "device_id", "source", "data_quality", "dataset_id"]:
        if col in df.columns:
            numeric[col] = df[col].resample(rule).ffill()
    return numeric.reset_index()


def remove_outliers_iqr(df: pd.DataFrame, cols: Tuple[str, ...] = ("voltage", "current", "power"),
                        k: float = 3.0) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        q1, q3 = out[c].quantile(0.25), out[c].quantile(0.75)
        iqr = q3 - q1
        lo, hi = q1 - k * iqr, q3 + k * iqr
        mask = (out[c] < lo) | (out[c] > hi)
        out.loc[mask, c] = np.nan
    return out


def lowpass_filter(series: np.ndarray, fs: float, cutoff_hz: float = 1.0, order: int = 4) -> np.ndarray:
    """Butterworth low-pass; no-op if fs is too low or signal too short for filtfilt."""
    nyq = 0.5 * fs
    wn = cutoff_hz / nyq
    if not (0 < wn < 1):
        return series
    b, a = scisignal.butter(order, wn, btype="low")
    padlen = 3 * max(len(a), len(b))
    if len(series) <= padlen:
        return series
    return scisignal.filtfilt(b, a, series)


def moving_median_denoise(series: np.ndarray, window: int = 5) -> np.ndarray:
    if window <= 1:
        return series
    import pandas as pd
    return pd.Series(series).rolling(window, center=True, min_periods=1).median().to_numpy()


@dataclass
class WindowConfig:
    window_samples: int = 60
    step_samples: int = 30
    signal_cols: Tuple[str, ...] = ("voltage", "current", "power", "temperature", "irradiance")


def sliding_windows(df: pd.DataFrame, cfg: WindowConfig) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    """Segment into windows. Group-aware: windows never cross experiment_id boundaries.

    Returns
    -------
    X : ndarray of shape (n_windows, window_samples, n_signals)
    labels : ndarray of shape (n_windows,)
    exp_ids : list of experiment ids (for leakage-safe splits)
    """
    X, labels, exp_ids = [], [], []
    group_col = "experiment_id" if "experiment_id" in df.columns else None
    groups = df.groupby(group_col, sort=False) if group_col else [(None, df)]
    for gid, g in groups:
        g = g.reset_index(drop=True)
        n = len(g)
        if n < cfg.window_samples:
            continue
        for start in range(0, n - cfg.window_samples + 1, cfg.step_samples):
            seg = g.iloc[start:start + cfg.window_samples]
            X.append(seg[list(cfg.signal_cols)].to_numpy(dtype=float))
            if "fault_label" in seg.columns:
                lbl = seg["fault_label"].dropna()
                labels.append(int(lbl.mode().iloc[0]) if not lbl.empty else -1)
            else:
                labels.append(-1)
            exp_ids.append(str(gid))
    if not X:
        raise ValueError("No windows could be extracted; check window/step sizes and data length.")
    return np.asarray(X), np.asarray(labels), exp_ids


def signal_quality_score(window: np.ndarray) -> str:
    """Coarse quality label for a single signal window (n_samples, n_signals)."""
    if window.size == 0:
        return "bad"
    n_nan = np.isnan(window).mean()
    if n_nan > 0.2:
        return "bad"
    stds = window.std(axis=0)
    if np.any(stds < 1e-6):
        return "warn"
    if n_nan > 0.02:
        return "warn"
    return "good"


def minmax_fit(window: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    return window.min(axis=0), window.max(axis=0)


def minmax_apply(window: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    rng = np.where(hi - lo < 1e-12, 1.0, hi - lo)
    return (window - lo) / rng
