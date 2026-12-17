"""Dataset parsing, profiling, column mapping, preprocessing, signal analysis, and ML batch inference."""

from __future__ import annotations

import csv
import io
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from ml.datasets.schema import FAULT_NAMES, FaultClass

CANONICAL_ALIASES: Dict[str, List[str]] = {
    "timestamp": ["timestamp", "time", "datetime", "date", "ts"],
    "voltage": ["voltage", "v_dc", "dc_voltage", "vdc", "v_pv", "vpv", "v"],
    "current": ["current", "i_dc", "dc_current", "idc", "i_pv", "ipv", "i"],
    "power": ["power", "p_dc", "dc_power", "pdc", "p_pv", "ppv", "p"],
    "temperature": ["temperature", "module_temperature", "module_temperature_1", "t_mod", "temp", "tcell", "t_c"],
    "irradiance": ["irradiance", "poa", "poa_irradiance", "plane_of_array_irradiance", "g_poa", "g"],
    "fault_label": ["fault_label", "fault", "fault_type", "label", "class", "fault_class", "status"],
    "site_id": ["site_id", "site"],
    "device_id": ["device_id", "device"],
    "experiment_id": ["experiment_id", "exp_id", "experiment"],
}

_PV_CORE = {"voltage", "current", "power", "temperature", "irradiance"}

_LABEL_KEYWORDS = {
    "normal": int(FaultClass.NORMAL),
    "healthy": int(FaultClass.NORMAL),
    "nofault": int(FaultClass.NORMAL),
    "fnof": int(FaultClass.NORMAL),
    "shad": int(FaultClass.PARTIAL_SHADING),
    "soil": int(FaultClass.SOILING),
    "dust": int(FaultClass.SOILING),
    "open": int(FaultClass.OPEN_CIRCUIT),
    "short": int(FaultClass.SHORT_CIRCUIT),
    "connection": int(FaultClass.ELECTRICAL_CONNECTION_FAULT),
    "resist": int(FaultClass.ELECTRICAL_CONNECTION_FAULT),
    "degrad": int(FaultClass.MODULE_DEGRADATION),
    "inverter": int(FaultClass.INVERTER_FAULT),
    "mppt": int(FaultClass.INVERTER_FAULT),
    "sensor": int(FaultClass.SENSOR_MALFUNCTION),
    "unknown": int(FaultClass.UNKNOWN_ANOMALY),
}


def decode_text(raw: bytes) -> Tuple[Optional[str], Optional[str]]:
    """Decode raw bytes with common text encodings."""
    # Reject binary payloads containing NUL bytes
    if b"\x00" in raw[:4096]:
        return None, None
    for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            text = raw.decode(enc)
            # Check printable ratio
            sample = text[:2048]
            if sample:
                non_print = sum(1 for ch in sample if ord(ch) < 32 and ch not in "\r\n\t")
                if non_print / len(sample) > 0.05:
                    continue
            return text, enc
        except UnicodeDecodeError:
            continue
    return None, None


def detect_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:15])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        first = text.splitlines()[0] if text.splitlines() else ""
        for d in (",", ";", "\t", "|"):
            if d in first:
                return d
        return ","


def parse_csv_bytes(raw: bytes) -> Tuple[pd.DataFrame, str, str]:
    """Safely parse CSV bytes using pandas, detecting encoding and delimiter."""
    text, encoding = decode_text(raw)
    if text is None or encoding is None:
        raise ValueError("File is not valid UTF-8 or Latin-1 CSV text.")
    if not text.strip():
        raise ValueError("CSV file is empty.")
    delim = detect_delimiter(text)
    try:
        df = pd.read_csv(io.StringIO(text), sep=delim, engine="python")
    except Exception as e:
        raise ValueError(f"CSV parse error: {e}") from e
    if df.columns.empty:
        raise ValueError("CSV has no header columns.")
    df.columns = [str(c).strip() for c in df.columns]
    if len(df) == 0:
        raise ValueError("CSV has a header but no data rows.")
    return df, encoding, delim


def suggest_column_mapping(columns: List[str]) -> Dict[str, Optional[str]]:
    lower_map = {c.lower().strip(): c for c in columns}
    mapping: Dict[str, Optional[str]] = {}
    for canonical, aliases in CANONICAL_ALIASES.items():
        found = None
        for a in aliases:
            if a in lower_map:
                found = lower_map[a]
                break
        if found is None:
            # Substring fallback for descriptive headers like "DC Voltage (V)"
            for col in columns:
                cl = col.lower()
                if canonical == "voltage" and ("volt" in cl or cl.startswith("v_")):
                    found = col
                    break
                if canonical == "current" and ("curr" in cl or cl.startswith("i_")):
                    found = col
                    break
                if canonical == "power" and ("power" in cl or cl.startswith("p_")):
                    found = col
                    break
                if canonical == "temperature" and ("temp" in cl or "t_mod" in cl):
                    found = col
                    break
                if canonical == "irradiance" and ("irrad" in cl or "poa" in cl):
                    found = col
                    break
                if canonical == "timestamp" and ("time" in cl or "date" in cl):
                    found = col
                    break
                if canonical == "fault_label" and ("fault" in cl or "label" in cl):
                    found = col
                    break
        mapping[canonical] = found
    return mapping


def map_fault_series(series: pd.Series) -> pd.Series:
    def _conv(v):
        if pd.isna(v):
            return np.nan
        if isinstance(v, (int, float, np.integer, np.floating)):
            iv = int(v)
            return iv if 0 <= iv < len(FAULT_NAMES) else int(FaultClass.UNKNOWN_ANOMALY)
        s = str(v).strip()
        if s.isdigit():
            iv = int(s)
            return iv if 0 <= iv < len(FAULT_NAMES) else int(FaultClass.UNKNOWN_ANOMALY)
        sl = s.lower()
        for kw, cls in _LABEL_KEYWORDS.items():
            if kw in sl:
                return cls
        return int(FaultClass.UNKNOWN_ANOMALY)

    return series.apply(_conv)


def profile_dataframe(
    df: pd.DataFrame,
    file_size_bytes: int,
    file_hash_sha256: str,
    encoding: str = "utf-8",
    delimiter: str = ",",
    mapping: Optional[Dict[str, Optional[str]]] = None,
) -> Dict[str, Any]:
    """Build a thorough scientific profile without mutating or deleting observations."""
    cols = [str(c) for c in df.columns]
    suggested = suggest_column_mapping(cols)
    active_map = {**suggested, **(mapping or {})}

    missing_per_col = {c: int(df[c].isna().sum()) for c in cols}
    total_missing = int(sum(missing_per_col.values()))
    n_duplicates = int(df.duplicated().sum())

    infinite_per_col: Dict[str, int] = {}
    non_numeric_electrical: Dict[str, int] = {}
    outliers_iqr: Dict[str, int] = {}
    col_profiles: List[Dict[str, Any]] = []

    mapped_rev = {v: k for k, v in active_map.items() if v}

    for c in cols:
        s = df[c]
        num = pd.to_numeric(s, errors="coerce")
        n_non_num = int((num.isna() & s.notna()).sum())
        n_inf = int(np.isinf(num.dropna()).sum()) if len(num.dropna()) else 0
        if n_inf:
            infinite_per_col[c] = n_inf
        canon = mapped_rev.get(c)
        if canon in _PV_CORE and n_non_num > 0:
            non_numeric_electrical[c] = n_non_num

        finite_vals = num[np.isfinite(num)]
        if canon in _PV_CORE and len(finite_vals) >= 4:
            q1, q3 = finite_vals.quantile(0.25), finite_vals.quantile(0.75)
            iqr = q3 - q1
            if iqr > 0:
                lo, hi = q1 - 3.0 * iqr, q3 + 3.0 * iqr
                n_out = int(((finite_vals < lo) | (finite_vals > hi)).sum())
                if n_out:
                    outliers_iqr[c] = n_out

        dtype_str = "numeric" if len(finite_vals) >= max(1, len(s) * 0.5) else "text"
        if canon == "timestamp":
            dtype_str = "datetime"
        col_profiles.append({
            "name": c,
            "mapped_to": canon,
            "inferred_type": dtype_str,
            "missing": missing_per_col[c],
            "non_numeric": n_non_num,
            "infinite": n_inf,
            "mean": round(float(finite_vals.mean()), 4) if len(finite_vals) else None,
            "std": round(float(finite_vals.std()), 4) if len(finite_vals) > 1 else None,
            "min": round(float(finite_vals.min()), 4) if len(finite_vals) else None,
            "max": round(float(finite_vals.max()), 4) if len(finite_vals) else None,
        })

    invalid_timestamps = 0
    ts_col = active_map.get("timestamp")
    if ts_col and ts_col in df.columns:
        raw_ts = df[ts_col]
        parsed_ts = pd.to_datetime(raw_ts, errors="coerce", utc=True)
        invalid_timestamps = int((parsed_ts.isna() & raw_ts.notna()).sum())

    available_labels: Dict[str, int] = {}
    lbl_col = active_map.get("fault_label")
    if lbl_col and lbl_col in df.columns:
        vc = df[lbl_col].dropna().astype(str).value_counts()
        available_labels = {str(k): int(v) for k, v in vc.items()}

    matched_pv = [k for k in _PV_CORE if active_map.get(k)]
    missing_pv = sorted(_PV_CORE - set(matched_pv))
    schema_match = len(matched_pv) > 0

    issues = total_missing + n_duplicates + invalid_timestamps + sum(non_numeric_electrical.values()) + sum(infinite_per_col.values())
    if not schema_match:
        quality_status = "bad"
    elif issues > 0 or outliers_iqr:
        quality_status = "warn"
    else:
        quality_status = "good"

    return {
        "file_hash_sha256": file_hash_sha256,
        "file_size_bytes": file_size_bytes,
        "encoding": encoding,
        "delimiter": delimiter,
        "header": [c.lower() for c in cols],
        "original_columns": cols,
        "n_rows": int(len(df)),
        "n_columns": int(len(cols)),
        "schema_match": schema_match,
        "matched_pv_columns": sorted(matched_pv),
        "missing_pv_columns": missing_pv,
        "column_mapping": active_map,
        "missing_values": missing_per_col,
        "total_missing": total_missing,
        "n_duplicates": n_duplicates,
        "invalid_timestamps": invalid_timestamps,
        "non_numeric_electrical": non_numeric_electrical,
        "infinite_values": infinite_per_col,
        "outliers_iqr": outliers_iqr,
        "available_labels": available_labels,
        "column_profiles": col_profiles,
        "quality_status": quality_status,
        "validation": "CSV parsed and profiled OK",
    }


def load_raw_csv(file_path: str) -> pd.DataFrame:
    if not file_path or not os.path.exists(file_path):
        raise FileNotFoundError(f"Dataset file not found at '{file_path}'.")
    with open(file_path, "rb") as f:
        raw = f.read()
    df, _, _ = parse_csv_bytes(raw)
    return df


def to_unified_df(
    raw_df: pd.DataFrame,
    dataset_id: str,
    mapping: Optional[Dict[str, Optional[str]]] = None,
) -> pd.DataFrame:
    """Convert any mapped dataframe into the unified PV schema."""
    suggested = suggest_column_mapping([str(c) for c in raw_df.columns])
    m = {**suggested, **(mapping or {})}

    out = pd.DataFrame(index=range(len(raw_df)))
    ts_col = m.get("timestamp")
    if ts_col and ts_col in raw_df.columns:
        parsed = pd.to_datetime(raw_df[ts_col], errors="coerce", utc=True)
        if parsed.notna().sum() >= max(1, len(raw_df) // 2):
            out["timestamp"] = parsed.dt.tz_localize(None)
        else:
            out["timestamp"] = pd.date_range("2025-01-01", periods=len(raw_df), freq="60s")
    else:
        out["timestamp"] = pd.date_range("2025-01-01", periods=len(raw_df), freq="60s")

    for col in ("voltage", "current", "power", "temperature", "irradiance"):
        src = m.get(col)
        if src and src in raw_df.columns:
            ser = pd.to_numeric(raw_df[src], errors="coerce")
            ser = ser.replace([np.inf, -np.inf], np.nan)
            out[col] = ser
        else:
            out[col] = np.nan

    if out["power"].isna().all() and out["voltage"].notna().any() and out["current"].notna().any():
        out["power"] = out["voltage"] * out["current"]

    # Fill missing auxiliary channels with safe defaults only when needed downstream,
    # keeping missingness flags clear in quality_report.
    for aux, default_val in (("temperature", 25.0), ("irradiance", 800.0)):
        if out[aux].isna().all():
            out[aux] = default_val

    lbl_col = m.get("fault_label")
    if lbl_col and lbl_col in raw_df.columns:
        out["fault_label"] = map_fault_series(raw_df[lbl_col])
    else:
        out["fault_label"] = np.nan

    site_col = m.get("site_id")
    dev_col = m.get("device_id")
    exp_col = m.get("experiment_id")
    out["site_id"] = raw_df[site_col].astype(str) if site_col and site_col in raw_df.columns else "uploaded-site"
    out["device_id"] = raw_df[dev_col].astype(str) if dev_col and dev_col in raw_df.columns else "uploaded-csv"
    out["source"] = "dataset_replay"
    out["dataset_id"] = dataset_id
    out["data_quality"] = "good"
    out["experiment_id"] = raw_df[exp_col].astype(str) if exp_col and exp_col in raw_df.columns else dataset_id
    return out


def compute_signal_analysis(
    df: pd.DataFrame,
    column: str = "voltage",
    filter_method: str = "lowpass",
    cutoff_hz: float = 0.005,
    median_window: int = 5,
    sampling_period_s: float = 60.0,
    limit: int = 512,
) -> Dict[str, Any]:
    """Compute real time-domain, filtered, FFT/PSD spectrum, wavelet, and electrical analysis."""
    from scipy import signal as scisignal
    from ml.preprocessing.clean import lowpass_filter, moving_median_denoise
    from ml.signal_processing import (
        electrical_features,
        frequency_features,
        statistical_features,
        wavelet_features,
    )
    from ml.signal_processing.electrical import ELECTRICAL_FEATURE_NAMES, iv_curve_characteristics
    from ml.signal_processing.statistical import STAT_FEATURE_NAMES

    if column not in df.columns:
        raise ValueError(f"Column '{column}' not found in data.")

    work = df.iloc[:limit].copy()
    ser = pd.to_numeric(work[column], errors="coerce").replace([np.inf, -np.inf], np.nan)
    valid = ser.dropna()
    if len(valid) < 8:
        raise ValueError(f"At least 8 finite samples in '{column}' required for signal analysis.")

    # Interpolate internal gaps for FFT/filtering while preserving raw values for inspection
    raw_vals = ser.interpolate(method="linear", limit_direction="both").to_numpy(dtype=float)
    fs = 1.0 / max(sampling_period_s, 1e-4)

    if filter_method == "lowpass":
        filt_vals = lowpass_filter(raw_vals, fs=fs, cutoff_hz=cutoff_hz)
    elif filter_method == "median":
        filt_vals = moving_median_denoise(raw_vals, window=max(3, median_window))
    else:
        filt_vals = raw_vals.copy()

    # FFT magnitude & Welch PSD
    centered = filt_vals - np.mean(filt_vals)
    n = len(centered)
    fft_vals = np.fft.rfft(centered)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    fft_mag = np.abs(fft_vals) / max(1, n / 2)

    nperseg = min(128, n)
    psd_freqs, psd_vals = scisignal.welch(centered, fs=fs, nperseg=nperseg)

    # Windowed 123-feature summary on the unified signals
    sig_cols = ["voltage", "current", "power", "temperature", "irradiance"]
    for sc in sig_cols:
        if sc not in work.columns:
            work[sc] = 0.0
    mat = work[sig_cols].apply(pd.to_numeric, errors="coerce").interpolate(limit_direction="both").fillna(0.0).to_numpy(dtype=float)

    stat_vec = statistical_features(mat)
    wlet_vec = wavelet_features(mat)
    elec_vec = electrical_features(mat)
    freq_vec = frequency_features(mat, fs=fs)

    col_idx = sig_cols.index(column) if column in sig_cols else 0
    stat_offset = col_idx * len(STAT_FEATURE_NAMES)
    stat_summary = {
        STAT_FEATURE_NAMES[k]: round(float(stat_vec[stat_offset + k]), 5)
        for k in range(len(STAT_FEATURE_NAMES))
        if np.isfinite(stat_vec[stat_offset + k])
    }
    wlet_offset = col_idx * 4
    wavelet_summary = {
        f"level_{k}": round(float(wlet_vec[wlet_offset + k]), 4)
        for k in range(4)
        if wlet_offset + k < len(wlet_vec) and np.isfinite(wlet_vec[wlet_offset + k])
    }
    elec_summary = {
        ELECTRICAL_FEATURE_NAMES[k]: round(float(elec_vec[k]), 5)
        for k in range(len(ELECTRICAL_FEATURE_NAMES))
        if np.isfinite(elec_vec[k])
    }
    iv_stats = iv_curve_characteristics(mat[:, 0], mat[:, 1])
    iv_clean = {k: (round(float(v), 4) if np.isfinite(v) else None) for k, v in iv_stats.items()}

    ts_list = (
        work["timestamp"].astype(str).tolist()
        if "timestamp" in work.columns
        else [str(i) for i in range(n)]
    )

    step = max(1, n // 250)
    series = [
        {
            "index": i,
            "timestamp": ts_list[i],
            "raw": round(float(raw_vals[i]), 4),
            "filtered": round(float(filt_vals[i]), 4),
            "residual": round(float(raw_vals[i] - filt_vals[i]), 4),
        }
        for i in range(0, n, step)
    ]

    spectrum = [
        {
            "freq_hz": round(float(freqs[i]), 6),
            "magnitude": round(float(fft_mag[i]), 5),
        }
        for i in range(1, min(len(freqs), 120))
    ]

    psd = [
        {
            "freq_hz": round(float(psd_freqs[i]), 6),
            "psd": round(float(psd_vals[i]), 6),
        }
        for i in range(len(psd_freqs))
    ]

    dom_freq = float(freqs[np.argmax(fft_mag[1:]) + 1]) if len(fft_mag) > 1 else 0.0

    return {
        "column": column,
        "n_samples": int(n),
        "sampling_period_s": float(sampling_period_s),
        "sampling_freq_hz": round(float(fs), 6),
        "filter_method": filter_method,
        "dominant_freq_hz": round(dom_freq, 6),
        "total_features_extracted": int(len(stat_vec) + len(freq_vec) + len(wlet_vec) + len(elec_vec)),
        "statistical_summary": stat_summary,
        "wavelet_energies": wavelet_summary,
        "electrical_summary": elec_summary,
        "iv_characteristics": iv_clean,
        "series": series,
        "spectrum": spectrum,
        "psd": psd,
    }


def run_preprocessing_pipeline(
    df: pd.DataFrame,
    drop_missing_critical: bool = True,
    synchronize_period_s: Optional[float] = None,
    detect_outliers_iqr_k: float = 3.0,
    filter_method: str = "none",
    cutoff_hz: float = 0.005,
    median_window: int = 5,
    window_samples: int = 60,
    step_samples: int = 30,
    max_preview_rows: int = 250,
) -> Dict[str, Any]:
    from ml.preprocessing.clean import (
        WindowConfig,
        drop_rows_missing_critical,
        lowpass_filter,
        moving_median_denoise,
        sliding_windows,
        synchronize_timestamps,
    )

    raw_rows = int(len(df))
    missing_before = {
        c: int(df[c].isna().sum())
        for c in ("voltage", "current", "power", "temperature", "irradiance")
        if c in df.columns
    }
    raw_snapshot = df.iloc[:max_preview_rows].copy()

    proc = df.copy()
    if drop_missing_critical:
        proc = drop_rows_missing_critical(proc, ("voltage", "current"))

    if synchronize_period_s and synchronize_period_s > 0:
        proc = synchronize_timestamps(proc, synchronize_period_s)
        sp = float(synchronize_period_s)
    else:
        sp = 60.0
        if "timestamp" in proc.columns and pd.api.types.is_datetime64_any_dtype(proc["timestamp"]):
            diffs = proc["timestamp"].sort_values().diff().dt.total_seconds().dropna()
            if len(diffs) and diffs.median() > 0:
                sp = float(diffs.median())

    # Detect outliers via IQR WITHOUT silently deleting valid rows
    outliers_flagged: Dict[str, int] = {}
    for col in ("voltage", "current", "power"):
        if col in proc.columns:
            s = pd.to_numeric(proc[col], errors="coerce").dropna()
            if len(s) >= 4:
                q1, q3 = s.quantile(0.25), s.quantile(0.75)
                iqr = q3 - q1
                if iqr > 0:
                    lo, hi = q1 - detect_outliers_iqr_k * iqr, q3 + detect_outliers_iqr_k * iqr
                    cnt = int(((s < lo) | (s > hi)).sum())
                    if cnt:
                        outliers_iqr_msg = cnt
                        outliers_flagged[col] = outliers_iqr_msg

    # Apply requested digital filter on electrical signals
    fs = 1.0 / max(sp, 1e-4)
    if filter_method in ("lowpass", "median") and len(proc) >= 12:
        for col in ("voltage", "current", "power"):
            if col in proc.columns and proc[col].notna().sum() >= 12:
                vals = proc[col].interpolate(limit_direction="both").to_numpy(dtype=float)
                if filter_method == "lowpass":
                    proc[col] = lowpass_filter(vals, fs=fs, cutoff_hz=cutoff_hz)
                else:
                    proc[col] = moving_median_denoise(vals, window=max(3, median_window))

    # Attempt window segmentation preview
    n_windows = 0
    window_note = ""
    effective_win = min(window_samples, max(8, len(proc)))
    try:
        wcfg = WindowConfig(window_samples=effective_win, step_samples=min(step_samples, effective_win))
        X_w, _, _ = sliding_windows(proc, wcfg)
        n_windows = int(len(X_w))
    except Exception as e:
        window_note = str(e)

    missing_after = {
        c: int(proc[c].isna().sum())
        for c in ("voltage", "current", "power", "temperature", "irradiance")
        if c in proc.columns
    }

    n_prev = min(max_preview_rows, len(proc), len(raw_snapshot))
    preview_series = []
    for idx in range(n_prev):
        preview_series.append({
            "index": idx,
            "timestamp": str(proc.iloc[idx]["timestamp"]) if "timestamp" in proc.columns else str(idx),
            "raw_voltage": None if pd.isna(raw_snapshot.iloc[idx]["voltage"]) else round(float(raw_snapshot.iloc[idx]["voltage"]), 4),
            "proc_voltage": None if pd.isna(proc.iloc[idx]["voltage"]) else round(float(proc.iloc[idx]["voltage"]), 4),
            "raw_current": None if pd.isna(raw_snapshot.iloc[idx]["current"]) else round(float(raw_snapshot.iloc[idx]["current"]), 4),
            "proc_current": None if pd.isna(proc.iloc[idx]["current"]) else round(float(proc.iloc[idx]["current"]), 4),
            "proc_power": None if pd.isna(proc.iloc[idx]["power"]) else round(float(proc.iloc[idx]["power"]), 4),
        })

    return {
        "rows_before": raw_rows,
        "rows_after": int(len(proc)),
        "rows_dropped": raw_rows - int(len(proc)),
        "sampling_period_s": round(sp, 3),
        "filter_method": filter_method,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "outliers_flagged": outliers_flagged,
        "n_windows": n_windows,
        "effective_window_samples": effective_win,
        "window_note": window_note,
        "preview_series": preview_series,
    }
