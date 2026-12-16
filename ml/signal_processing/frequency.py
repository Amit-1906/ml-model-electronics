"""Frequency-domain features.

Only applied when the sampling frequency supports meaningful spectral
analysis. For slow monitoring data (e.g. 60 s sampling -> fs ~0.017 Hz) the
FFT is still computed but the result is interpreted as low-frequency content
only; transient / high-frequency analysis is explicitly skipped.
"""

from __future__ import annotations

import numpy as np
from scipy import signal as scisignal


def frequency_features(window: np.ndarray, fs: float, max_freq_bands: int = 4) -> np.ndarray:
    """Per-channel frequency features.

    Returns
    -------
    feats : ndarray of shape (n_signals * (3 + max_freq_bands),)
        [dominant_freq_hz, spectral_energy, spectral_entropy, *band_energies]
    """
    n_samples, n_signals = window.shape
    out = []
    for j in range(n_signals):
        x = window[:, j]
        finite_mask = np.isfinite(x)
        if finite_mask.sum() < 4:
            out.extend([np.nan] * (3 + max_freq_bands))
            continue
        x = np.interp(np.arange(n_samples), np.where(finite_mask)[0], x[finite_mask])
        x = x - x.mean()
        fft = np.fft.rfft(x)
        mag = np.abs(fft) ** 2
        freqs = np.fft.rfftfreq(n_samples, d=1.0 / fs)
        if mag.size > 1:
            dom_freq = float(freqs[np.argmax(mag[1:]) + 1])
        else:
            dom_freq = 0.0
        spec_energy = float(mag.sum())
        p = mag[1:] / (mag[1:].sum() + 1e-12)
        spec_entropy = float(-np.sum(p * np.log2(p + 1e-12)))
        nyq = 0.5 * fs
        band_edges = np.linspace(0, nyq, max_freq_bands + 1)
        band_energies = []
        for b in range(max_freq_bands):
            lo, hi = band_edges[b], band_edges[b + 1]
            mask = (freqs >= lo) & (freqs <= hi)
            band_energies.append(float(mag[mask].sum()))
        out.extend([dom_freq, spec_energy, spec_entropy, *band_energies])
    return np.asarray(out, dtype=float)


FREQ_FEATURE_NAMES = ["dom_freq_hz", "spec_energy", "spec_entropy", "band_energy"]
