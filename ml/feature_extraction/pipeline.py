"""Reusable feature extraction pipeline.

Combines statistical, frequency, wavelet and electrical features into a single
feature matrix per window, with a stable, named column ordering so trained
models and inference use the identical schema.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np
import pandas as pd

from ml.preprocessing.clean import WindowConfig, sliding_windows
from ml.signal_processing import (
    statistical_features,
    frequency_features,
    wavelet_features,
    electrical_features,
)
from ml.signal_processing.statistical import STAT_FEATURE_NAMES
from ml.signal_processing.frequency import FREQ_FEATURE_NAMES
from ml.signal_processing.wavelet import WAVELET_FEATURE_NAMES
from ml.signal_processing.electrical import ELECTRICAL_FEATURE_NAMES


@dataclass
class FeatureConfig:
    """Controls which feature families are emitted."""

    window: WindowConfig = field(default_factory=WindowConfig)
    sampling_period_s: float = 60.0
    use_statistical: bool = True
    use_frequency: bool = True
    use_wavelet: bool = True
    use_electrical: bool = True
    wavelet: str = "db4"
    wavelet_level: int = 3
    freq_bands: int = 4

    @property
    def fs(self) -> float:
        return 1.0 / self.sampling_period_s


def _column_names(cfg: FeatureConfig, n_signals: int, signal_names: List[str]) -> List[str]:
    names: List[str] = []
    if cfg.use_statistical:
        for s in signal_names:
            for f in STAT_FEATURE_NAMES:
                names.append(f"{s}__{f}")
    if cfg.use_frequency:
        for s in signal_names:
            names.append(f"{s}__dom_freq_hz")
            names.append(f"{s}__spec_energy")
            names.append(f"{s}__spec_entropy")
            for b in range(cfg.freq_bands):
                names.append(f"{s}__band{b}_energy")
    if cfg.use_wavelet:
        for s in signal_names:
            for lvl in range(cfg.wavelet_level + 1):
                names.append(f"{s}__wlet_lvl{lvl}_energy")
    if cfg.use_electrical:
        for f in ELECTRICAL_FEATURE_NAMES:
            names.append(f"elec__{f}")
    return names


def extract_features(df: pd.DataFrame, cfg: FeatureConfig = None,
                     signal_names: List[str] = None) -> Tuple[pd.DataFrame, np.ndarray, List[str]]:
    """Extract a feature dataframe plus raw windows."""
    cfg = cfg or FeatureConfig()
    signal_names = signal_names or list(cfg.window.signal_cols)
    X_raw, labels, exp_ids = sliding_windows(df, cfg.window)
    n_windows, n_samples, n_signals = X_raw.shape

    feat_rows = []
    for w in range(n_windows):
        win = X_raw[w]
        row: List[float] = []
        if cfg.use_statistical:
            row.extend(statistical_features(win).tolist())
        if cfg.use_frequency:
            row.extend(frequency_features(win, cfg.fs, cfg.freq_bands).tolist())
        if cfg.use_wavelet:
            row.extend(wavelet_features(win, cfg.wavelet, cfg.wavelet_level).tolist())
        if cfg.use_electrical:
            row.extend(electrical_features(win).tolist())
        feat_rows.append(row)

    feat_arr = np.asarray(feat_rows, dtype=float)
    cols = _column_names(cfg, n_signals, signal_names)
    if feat_arr.shape[1] != len(cols):
        if feat_arr.shape[1] < len(cols):
            cols = cols[: feat_arr.shape[1]]
        else:
            cols = cols + [f"extra_{i}" for i in range(feat_arr.shape[1] - len(cols))]
    features_df = pd.DataFrame(feat_arr, columns=cols)
    return features_df, labels, exp_ids
