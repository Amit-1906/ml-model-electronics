"""Electrical engineering features.

All quantities use SI units. Power is computed as P(t) = V(t) * I(t).
Environmental operating-condition features (temperature, irradiance) are
normalised against irradiance so that fault signatures are separable from
irradiance-driven output variation.
"""

from __future__ import annotations

import numpy as np


def electrical_features(window: np.ndarray) -> np.ndarray:
    """Compute electrical features from a window.

    Expected column order: [voltage, current, power, temperature, irradiance]
    (as produced by :data:`WindowConfig.signal_cols`).
    """
    if window.shape[1] < 5:
        pad = np.zeros((window.shape[0], 5 - window.shape[1]))
        window = np.hstack([window, pad])
    v, i, p, t, g = window[:, 0], window[:, 1], window[:, 2], window[:, 3], window[:, 4]

    finite = np.isfinite(v) & np.isfinite(i)
    v_f, i_f = v[finite], i[finite]
    p_f = v_f * i_f if not np.all(np.isfinite(p)) else p[finite]

    if v_f.size == 0:
        return np.full(13, np.nan)

    mean_v, mean_i, mean_p = float(v_f.mean()), float(i_f.mean()), float(p_f.mean())
    v_dev = float(np.mean(np.abs(v_f - np.median(v_f))))
    i_dev = float(np.mean(np.abs(i_f - np.median(i_f))))
    p_dev = float(np.mean(np.abs(p_f - np.median(p_f))))
    i_var = float(i_f.std())
    p_var = float(p_f.std())

    t_f = t[np.isfinite(t)]
    g_f = g[np.isfinite(g)]
    mean_t = float(t_f.mean()) if t_f.size else 25.0
    mean_g = float(g_f.mean()) if g_f.size else 800.0

    temp_norm_power = mean_p / (1.0 + 0.004 * (mean_t - 25.0))
    irrad_norm_power = mean_p / (mean_g + 1e-6)
    yield_ratio = mean_p / (mean_g + 1e-6)
    if t_f.size > 2 and np.std(t_f) > 1e-6:
        therm_coeff = float(np.polyfit(t_f, p_f[: t_f.size] if p_f.size == t_f.size else p_f, 1)[0])
    else:
        therm_coeff = 0.0
    fill_factor_proxy = mean_p / (mean_v * mean_i + 1e-6)

    return np.asarray([
        mean_v, mean_i, mean_p,
        v_dev, i_dev, p_dev,
        i_var, p_var,
        temp_norm_power, irrad_norm_power,
        yield_ratio, therm_coeff, fill_factor_proxy,
    ], dtype=float)


ELECTRICAL_FEATURE_NAMES = [
    "mean_voltage", "mean_current", "mean_power",
    "voltage_dev", "current_dev", "power_dev",
    "current_var", "power_var",
    "temp_norm_power", "irrad_norm_power",
    "yield_ratio", "thermal_coeff", "fill_factor_proxy",
]


def iv_curve_characteristics(v: np.ndarray, i: np.ndarray) -> dict:
    """Estimate I-V curve operating characteristics from a V-I scatter."""
    finite = np.isfinite(v) & np.isfinite(i)
    v, i = v[finite], i[finite]
    if v.size < 3:
        return {"voc": np.nan, "isc": np.nan, "pmp": np.nan, "vmp": np.nan, "imp": np.nan}
    p = v * i
    idx = int(np.argmax(p))
    return {
        "voc": float(np.max(v)),
        "isc": float(np.max(i)),
        "pmp": float(p[idx]),
        "vmp": float(v[idx]),
        "imp": float(i[idx]),
    }
