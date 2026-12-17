"""Statistical time-domain features for a signal window."""

from __future__ import annotations

import numpy as np
from scipy.stats import skew, kurtosis


def statistical_features(window: np.ndarray) -> np.ndarray:
    """Compute statistical features per signal channel.

    Parameters
    ----------
    window : ndarray of shape (n_samples, n_signals)

    Returns
    -------
    feats : ndarray of shape (n_signals * 11,)
        [mean, median, var, std, rms, min, max, p2p, skew, kurt, crest]
    """
    n_samples, n_signals = window.shape
    out = np.empty((n_signals, 11), dtype=float)
    for j in range(n_signals):
        x = window[:, j]
        finite = x[np.isfinite(x)]
        if finite.size == 0:
            out[j] = np.nan
            continue
        mean = finite.mean()
        std = finite.std()
        rms = np.sqrt(np.mean(finite ** 2))
        peak = np.max(np.abs(finite))
        out[j] = [
            mean,
            np.median(finite),
            finite.var(),
            std,
            rms,
            finite.min(),
            finite.max(),
            finite.max() - finite.min(),
            skew(finite) if finite.size > 2 and std > 1e-12 else 0.0,
            kurtosis(finite) if finite.size > 3 and std > 1e-12 else 0.0,
            (peak / rms) if rms > 1e-12 else 0.0,
        ]
    return out.reshape(-1)


STAT_FEATURE_NAMES = [
    "mean", "median", "var", "std", "rms", "min", "max", "p2p", "skew", "kurt", "crest"
]
