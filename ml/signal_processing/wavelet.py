"""Time-frequency (wavelet) features via PyWavelets."""

from __future__ import annotations

import numpy as np
import pywt


def wavelet_features(window: np.ndarray, wavelet: str = "db4", level: int = 3) -> np.ndarray:
    """Per-channel discrete wavelet transform energy features.

    Returns
    -------
    feats : ndarray of shape (n_signals * (level + 1),)
        Approximation energy + per-level detail energies.
    """
    n_samples, n_signals = window.shape
    out = []
    for j in range(n_signals):
        x = window[:, j]
        finite_mask = np.isfinite(x)
        if finite_mask.sum() < 8:
            out.extend([np.nan] * (level + 1))
            continue
        x = np.interp(np.arange(n_samples), np.where(finite_mask)[0], x[finite_mask])
        max_level = pywt.dwt_max_level(x.size, wavelet)
        lvl = min(level, max_level)
        if lvl < 1:
            out.extend([float(np.sum(x ** 2))] + [0.0] * level)
            continue
        coeffs = pywt.wavedec(x, wavelet, level=lvl)
        energies = [float(np.sum(c ** 2)) for c in coeffs]
        if len(energies) < level + 1:
            energies += [0.0] * (level + 1 - len(energies))
        out.extend(energies[: level + 1])
    return np.asarray(out, dtype=float)


def transient_detection(x: np.ndarray, threshold: float = 3.0) -> int:
    """Count transient samples using a robust z-score on the differenced signal."""
    finite_mask = np.isfinite(x)
    if finite_mask.sum() < 4:
        return 0
    d = np.diff(x[finite_mask])
    med, mad = np.median(d), np.median(np.abs(d - np.median(d))) + 1e-12
    z = 0.6745 * (d - med) / mad
    return int(np.sum(np.abs(z) > threshold))


WAVELET_FEATURE_NAMES = ["approx_energy", "detail_energy"]
