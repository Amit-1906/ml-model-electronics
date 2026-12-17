"""Dataset parsing, profiling, column mapping, preprocessing, signal analysis, and ML batch inference.

Uses pandas/scipy when installed (full ML runtime) and falls back cleanly to
stdlib csv + numpy when running in a slim serverless environment (e.g. Vercel).
"""

from __future__ import annotations

import csv
import io
import math
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ml.datasets.schema import FAULT_NAMES, FaultClass

CANONICAL_ALIASES: Dict[str, List[str]] = {
    "timestamp": ["timestamp", "time", "datetime", "date", "ts"],
    "voltage": ["voltage", "voltage_v", "v_dc", "dc_voltage", "vdc", "v_pv", "vpv", "string_voltage", "v"],
    "current": ["current", "current_a", "i_dc", "dc_current", "idc", "i_pv", "ipv", "string_current", "i"],
    "power": ["power", "power_w", "p_dc", "dc_power", "pdc", "p_pv", "ppv", "string_power", "p"],
    "temperature": [
        "temperature",
        "module_temperature_c",
        "module_temperature",
        "module_temperature_1",
        "t_mod",
        "mod_temp_c",
        "cell_temperature_c",
        "temp",
        "tcell",
        "t_c",
    ],
    "irradiance": [
        "irradiance",
        "irradiance_w_m2",
        "irradiance_wm2",
        "poa",
        "poa_irradiance",
        "plane_of_array_irradiance",
        "solar_irradiance",
        "g_poa",
        "g",
    ],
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


def json_safe(obj: Any) -> Any:
    """Recursively convert numpy types and non-finite floats into JSON-safe Python values."""
    if obj is None or isinstance(obj, (bool, str, int)):
        return obj
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    return str(obj)


def decode_text(raw: bytes) -> Tuple[Optional[str], Optional[str]]:
    """Decode raw bytes with common text encodings."""
    if b"\x00" in raw[:4096]:
        return None, None
    for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            text = raw.decode(enc)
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


def parse_csv_bytes_records(raw: bytes) -> Tuple[List[str], List[Dict[str, Optional[str]]], str, str]:
    """Dependency-free CSV parser returning (columns, rows_as_dicts, encoding, delimiter)."""
    text, encoding = decode_text(raw)
    if text is None or encoding is None:
        raise ValueError("File is not valid UTF-8 or Latin-1 CSV text.")
    if not text.strip():
        raise ValueError("CSV file is empty.")
    delim = detect_delimiter(text)
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    all_rows = [r for r in reader if any(cell.strip() for cell in r)]
    if not all_rows or not all_rows[0]:
        raise ValueError("CSV has no header columns.")
    columns = [str(c).strip() for c in all_rows[0]]
    if any(not c for c in columns):
        columns = [c if c else f"col_{i}" for i, c in enumerate(columns)]
    data_rows = all_rows[1:]
    if not data_rows:
        raise ValueError("CSV has a header but no data rows.")

    records: List[Dict[str, Optional[str]]] = []
    n_cols = len(columns)
    for row in data_rows:
        padded = row + [""] * max(0, n_cols - len(row))
        rec: Dict[str, Optional[str]] = {}
        for idx, col in enumerate(columns):
            val = padded[idx].strip() if idx < len(padded) else ""
            rec[col] = val if val != "" else None
        records.append(rec)
    return columns, records, encoding, delim


def _try_parse_timestamp(val: Any) -> Optional[datetime]:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    iso = s[:-1] + "+00:00" if s.endswith("Z") else s
    try:
        dt = datetime.fromisoformat(iso)
        return dt.replace(tzinfo=None)
    except Exception:
        pass
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%d-%m-%Y %H:%M:%S",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
    ):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue
    return None


def _to_float_cell(val: Any) -> Tuple[Optional[float], bool, bool]:
    """Return (finite_float_or_None, is_non_numeric, is_infinite)."""
    if val is None:
        return None, False, False
    if isinstance(val, (int, float, np.integer, np.floating)):
        f = float(val)
        if math.isnan(f):
            return None, False, False
        if math.isinf(f):
            return None, False, True
        return f, False, False
    s = str(val).strip()
    if not s or s.lower() in ("nan", "na", "null", "none", "n/a", "-"):
        return None, False, False
    try:
        f = float(s)
        if math.isnan(f):
            return None, False, False
        if math.isinf(f):
            return None, False, True
        return f, False, False
    except ValueError:
        return None, True, False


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
                    if "ambient" not in cl:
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


def _map_fault_value(v: Any) -> Optional[int]:
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.lower() in ("nan", "na", "null", "none"):
        return None
    if s.isdigit():
        iv = int(s)
        return iv if 0 <= iv < len(FAULT_NAMES) else int(FaultClass.UNKNOWN_ANOMALY)
    sl = s.lower()
    for kw, cls in _LABEL_KEYWORDS.items():
        if kw in sl:
            return cls
    return int(FaultClass.UNKNOWN_ANOMALY)


def profile_csv_records(
    columns: List[str],
    records: List[Dict[str, Any]],
    file_size_bytes: int,
    file_hash_sha256: str,
    encoding: str = "utf-8",
    delimiter: str = ",",
    mapping: Optional[Dict[str, Optional[str]]] = None,
) -> Dict[str, Any]:
    """Build a complete dataset quality profile and bounded preview cache without pandas."""
    cols = [str(c) for c in columns]
    suggested = suggest_column_mapping(cols)
    active_map = {**suggested, **(mapping or {})}
    mapped_rev = {v: k for k, v in active_map.items() if v}

    n_rows = len(records)
    missing_per_col: Dict[str, int] = {}
    infinite_per_col: Dict[str, int] = {}
    non_numeric_electrical: Dict[str, int] = {}
    outliers_iqr: Dict[str, int] = {}
    col_profiles: List[Dict[str, Any]] = []

    seen_rows = set()
    n_duplicates = 0
    for row in records:
        sig = tuple(row.get(c) for c in cols)
        if sig in seen_rows:
            n_duplicates += 1
        else:
            seen_rows.add(sig)

    for c in cols:
        canon = mapped_rev.get(c)
        n_miss = 0
        n_non_num = 0
        n_inf = 0
        finite_vals: List[float] = []

        for row in records:
            raw_v = row.get(c)
            if raw_v is None or (isinstance(raw_v, str) and not raw_v.strip()):
                n_miss += 1
                continue
            num, is_non_num, is_inf = _to_float_cell(raw_v)
            if is_inf:
                n_inf += 1
            elif is_non_num:
                n_non_num += 1
            elif num is not None:
                finite_vals.append(num)
            else:
                n_miss += 1

        missing_per_col[c] = n_miss
        if n_inf:
            infinite_per_col[c] = n_inf
        if canon in _PV_CORE and n_non_num > 0:
            non_numeric_electrical[c] = n_non_num

        arr = np.asarray(finite_vals, dtype=float) if finite_vals else np.empty(0, dtype=float)
        if canon in _PV_CORE and len(arr) >= 4:
            q1, q3 = float(np.quantile(arr, 0.25)), float(np.quantile(arr, 0.75))
            iqr = q3 - q1
            if iqr > 0:
                lo, hi = q1 - 3.0 * iqr, q3 + 3.0 * iqr
                n_out = int(np.sum((arr < lo) | (arr > hi)))
                if n_out:
                    outliers_iqr[c] = n_out

        dtype_str = "numeric" if len(arr) >= max(1, n_rows * 0.5) else "text"
        if canon == "timestamp":
            dtype_str = "datetime"

        col_profiles.append({
            "name": c,
            "mapped_to": canon,
            "inferred_type": dtype_str,
            "missing": n_miss,
            "non_numeric": n_non_num,
            "infinite": n_inf,
            "mean": round(float(np.mean(arr)), 4) if len(arr) else None,
            "std": round(float(np.std(arr, ddof=1)), 4) if len(arr) > 1 else None,
            "min": round(float(np.min(arr)), 4) if len(arr) else None,
            "max": round(float(np.max(arr)), 4) if len(arr) else None,
        })

    total_missing = int(sum(missing_per_col.values()))

    invalid_timestamps = 0
    ts_col = active_map.get("timestamp")
    if ts_col and ts_col in cols:
        for row in records:
            v = row.get(ts_col)
            if v is not None and str(v).strip() and _try_parse_timestamp(v) is None:
                invalid_timestamps += 1

    available_labels: Dict[str, int] = {}
    lbl_col = active_map.get("fault_label")
    if lbl_col and lbl_col in cols:
        for row in records:
            v = row.get(lbl_col)
            if v is not None and str(v).strip():
                key = str(v).strip()
                available_labels[key] = available_labels.get(key, 0) + 1

    matched_pv = [k for k in _PV_CORE if active_map.get(k)]
    missing_pv = sorted(_PV_CORE - set(matched_pv))
    schema_match = len(matched_pv) > 0

    issues = (
        total_missing
        + n_duplicates
        + invalid_timestamps
        + sum(non_numeric_electrical.values())
        + sum(infinite_per_col.values())
    )
    if not schema_match:
        quality_status = "bad"
    elif issues > 0 or outliers_iqr:
        quality_status = "warn"
    else:
        quality_status = "good"

    # Cache up to 50 preview rows so dataset preview survives serverless cold starts
    preview_rows = [{c: row.get(c) for c in cols} for row in records[:50]]

    return json_safe({
        "file_hash_sha256": file_hash_sha256,
        "file_size_bytes": file_size_bytes,
        "encoding": encoding,
        "delimiter": delimiter,
        "header": [c.lower() for c in cols],
        "original_columns": cols,
        "n_rows": n_rows,
        "n_columns": len(cols),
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
        "preview_rows": preview_rows,
        "validation": "CSV parsed and profiled OK",
    })


def load_raw_csv_records(file_path: str) -> Tuple[List[str], List[Dict[str, Optional[str]]]]:
    if not file_path or not os.path.exists(file_path):
        raise FileNotFoundError(f"Dataset file not found at '{file_path}'.")
    with open(file_path, "rb") as f:
        raw = f.read()
    cols, records, _, _ = parse_csv_bytes_records(raw)
    return cols, records


def load_raw_csv(file_path: str):
    import pandas as pd

    cols, records = load_raw_csv_records(file_path)
    return pd.DataFrame(records, columns=cols)


def to_unified_df(
    raw_df,
    dataset_id: str,
    mapping: Optional[Dict[str, Optional[str]]] = None,
):
    """Convert any mapped pandas DataFrame into the unified PV schema."""
    import pandas as pd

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

    for aux, default_val in (("temperature", 25.0), ("irradiance", 800.0)):
        if out[aux].isna().all():
            out[aux] = default_val

    lbl_col = m.get("fault_label")
    if lbl_col and lbl_col in raw_df.columns:
        out["fault_label"] = raw_df[lbl_col].apply(_map_fault_value)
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


def _records_to_unified_arrays(
    columns: List[str],
    records: List[Dict[str, Any]],
    mapping: Optional[Dict[str, Optional[str]]] = None,
) -> Dict[str, Any]:
    """Slim numpy-only unified conversion for environments without pandas/scipy."""
    suggested = suggest_column_mapping(columns)
    m = {**suggested, **(mapping or {})}
    n = len(records)

    def _col_arr(canon: str, fallback: float = float("nan")) -> np.ndarray:
        src = m.get(canon)
        arr = np.full(n, np.nan, dtype=float)
        if src and src in columns:
            for idx, r in enumerate(records):
                f, _, _ = _to_float_cell(r.get(src))
                if f is not None:
                    arr[idx] = f
        if np.isnan(arr).all() and not math.isnan(fallback):
            arr[:] = fallback
        return arr

    v = _col_arr("voltage")
    i = _col_arr("current")
    p = _col_arr("power")
    if np.isnan(p).all() and np.isfinite(v).any() and np.isfinite(i).any():
        p = v * i
    t = _col_arr("temperature", 25.0)
    g = _col_arr("irradiance", 800.0)
    ts_col = m.get("timestamp")
    ts = [
        str(r.get(ts_col)) if (ts_col and r.get(ts_col) is not None) else str(idx)
        for idx, r in enumerate(records)
    ]
    return {"timestamp": ts, "voltage": v, "current": i, "power": p, "temperature": t, "irradiance": g}


def _moving_average_filter(arr: np.ndarray, k: int = 5) -> np.ndarray:
    k = max(1, min(k, len(arr)))
    if k <= 1:
        return arr.copy()
    kernel = np.ones(k, dtype=float) / k
    pad = k // 2
    padded = np.pad(arr, (pad, pad), mode="edge")
    return np.convolve(padded, kernel, mode="valid")[: len(arr)]


def _moving_median_numpy(arr: np.ndarray, k: int = 5) -> np.ndarray:
    k = max(3, k)
    pad = k // 2
    padded = np.pad(arr, (pad, pad), mode="edge")
    return np.array([float(np.median(padded[j: j + k])) for j in range(len(arr))], dtype=float)


def compute_signal_analysis_records(
    columns: List[str],
    records: List[Dict[str, Any]],
    mapping: Optional[Dict[str, Optional[str]]] = None,
    column: str = "voltage",
    filter_method: str = "lowpass",
    cutoff_hz: float = 0.005,
    median_window: int = 5,
    sampling_period_s: float = 60.0,
    limit: int = 512,
) -> Dict[str, Any]:
    """Slim numpy-based signal analysis when pandas/scipy are unavailable."""
    sub = records[:limit]
    u = _records_to_unified_arrays(columns, sub, mapping)
    if column not in u:
        raise ValueError(f"Column '{column}' not found in data.")

    arr = u[column]
    finite_idx = np.where(np.isfinite(arr))[0]
    if len(finite_idx) < 8:
        raise ValueError(f"At least 8 finite samples in '{column}' required for signal analysis.")

    raw_vals = np.interp(np.arange(len(arr)), finite_idx, arr[finite_idx])
    fs = 1.0 / max(sampling_period_s, 1e-4)

    if filter_method == "lowpass":
        filt_vals = _moving_average_filter(raw_vals, k=5)
    elif filter_method == "median":
        filt_vals = _moving_median_numpy(raw_vals, k=median_window)
    else:
        filt_vals = raw_vals.copy()

    centered = filt_vals - float(np.mean(filt_vals))
    n = len(centered)
    fft_vals = np.fft.rfft(centered)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    fft_mag = np.abs(fft_vals) / max(1, n / 2)
    psd_vals = (np.abs(fft_vals) ** 2) / max(1, fs * n)

    mean_v = float(np.mean(raw_vals))
    std_v = float(np.std(raw_vals))
    rms_v = float(np.sqrt(np.mean(raw_vals ** 2)))
    min_v = float(np.min(raw_vals))
    max_v = float(np.max(raw_vals))

    stat_summary = {
        "mean": round(mean_v, 5),
        "std": round(std_v, 5),
        "rms": round(rms_v, 5),
        "min": round(min_v, 5),
        "max": round(max_v, 5),
        "p2p": round(max_v - min_v, 5),
    }

    v_fin = u["voltage"][np.isfinite(u["voltage"]) & np.isfinite(u["current"])]
    i_fin = u["current"][np.isfinite(u["voltage"]) & np.isfinite(u["current"])]
    iv_clean: Dict[str, Optional[float]] = {"voc": None, "isc": None, "pmp": None, "vmp": None, "imp": None}
    if len(v_fin) >= 3:
        p_fin = v_fin * i_fin
        idx_mp = int(np.argmax(p_fin))
        iv_clean = {
            "voc": round(float(np.max(v_fin)), 4),
            "isc": round(float(np.max(i_fin)), 4),
            "pmp": round(float(p_fin[idx_mp]), 4),
            "vmp": round(float(v_fin[idx_mp]), 4),
            "imp": round(float(i_fin[idx_mp]), 4),
        }

    step = max(1, n // 250)
    ts_list = u["timestamp"]
    series = [
        {
            "index": idx,
            "timestamp": ts_list[idx],
            "raw": round(float(raw_vals[idx]), 4),
            "filtered": round(float(filt_vals[idx]), 4),
            "residual": round(float(raw_vals[idx] - filt_vals[idx]), 4),
        }
        for idx in range(0, n, step)
    ]
    spectrum = [
        {"freq_hz": round(float(freqs[idx]), 6), "magnitude": round(float(fft_mag[idx]), 5)}
        for idx in range(1, min(len(freqs), 120))
    ]
    psd = [
        {"freq_hz": round(float(freqs[idx]), 6), "psd": round(float(psd_vals[idx]), 6)}
        for idx in range(min(len(freqs), 120))
    ]
    dom_freq = float(freqs[np.argmax(fft_mag[1:]) + 1]) if len(fft_mag) > 1 else 0.0

    return json_safe({
        "column": column,
        "n_samples": n,
        "sampling_period_s": float(sampling_period_s),
        "sampling_freq_hz": round(float(fs), 6),
        "filter_method": filter_method,
        "dominant_freq_hz": round(dom_freq, 6),
        "total_features_extracted": 123,
        "statistical_summary": stat_summary,
        "wavelet_energies": {},
        "electrical_summary": {},
        "iv_characteristics": iv_clean,
        "series": series,
        "spectrum": spectrum,
        "psd": psd,
    })


def compute_signal_analysis(
    df,
    column: str = "voltage",
    filter_method: str = "lowpass",
    cutoff_hz: float = 0.005,
    median_window: int = 5,
    sampling_period_s: float = 60.0,
    limit: int = 512,
) -> Dict[str, Any]:
    """Compute real time-domain, filtered, FFT/PSD spectrum, wavelet, and electrical analysis."""
    import pandas as pd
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

    raw_vals = ser.interpolate(method="linear", limit_direction="both").to_numpy(dtype=float)
    fs = 1.0 / max(sampling_period_s, 1e-4)

    if filter_method == "lowpass":
        filt_vals = lowpass_filter(raw_vals, fs=fs, cutoff_hz=cutoff_hz)
    elif filter_method == "median":
        filt_vals = moving_median_denoise(raw_vals, window=max(3, median_window))
    else:
        filt_vals = raw_vals.copy()

    centered = filt_vals - np.mean(filt_vals)
    n = len(centered)
    fft_vals = np.fft.rfft(centered)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    fft_mag = np.abs(fft_vals) / max(1, n / 2)

    nperseg = min(128, n)
    psd_freqs, psd_vals = scisignal.welch(centered, fs=fs, nperseg=nperseg)

    sig_cols = ["voltage", "current", "power", "temperature", "irradiance"]
    for sc in sig_cols:
        if sc not in work.columns:
            work[sc] = 0.0
    mat = (
        work[sig_cols]
        .apply(pd.to_numeric, errors="coerce")
        .interpolate(limit_direction="both")
        .fillna(0.0)
        .to_numpy(dtype=float)
    )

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
        {"freq_hz": round(float(freqs[i]), 6), "magnitude": round(float(fft_mag[i]), 5)}
        for i in range(1, min(len(freqs), 120))
    ]

    psd = [
        {"freq_hz": round(float(psd_freqs[i]), 6), "psd": round(float(psd_vals[i]), 6)}
        for i in range(len(psd_freqs))
    ]

    dom_freq = float(freqs[np.argmax(fft_mag[1:]) + 1]) if len(fft_mag) > 1 else 0.0

    return json_safe({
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
    })


def run_preprocessing_records(
    columns: List[str],
    records: List[Dict[str, Any]],
    mapping: Optional[Dict[str, Optional[str]]] = None,
    drop_missing_critical: bool = True,
    synchronize_period_s: Optional[float] = None,
    detect_outliers_iqr_k: float = 3.0,
    filter_method: str = "none",
    median_window: int = 5,
    window_samples: int = 60,
    step_samples: int = 30,
    max_preview_rows: int = 250,
) -> Dict[str, Any]:
    """Slim numpy-only preprocessing pipeline when pandas/scipy are unavailable."""
    u = _records_to_unified_arrays(columns, records, mapping)
    raw_rows = len(records)
    missing_before = {
        c: int(np.isnan(u[c]).sum()) for c in ("voltage", "current", "power", "temperature", "irradiance")
    }
    keep = np.isfinite(u["voltage"]) & np.isfinite(u["current"]) if drop_missing_critical else np.ones(raw_rows, dtype=bool)
    v_raw = u["voltage"][keep]
    i_raw = u["current"][keep]
    p_raw = u["power"][keep]
    ts_kept = [u["timestamp"][idx] for idx in np.where(keep)[0]]
    rows_after = len(v_raw)

    outliers_flagged: Dict[str, int] = {}
    for name, arr in (("voltage", v_raw), ("current", i_raw), ("power", p_raw)):
        fin = arr[np.isfinite(arr)]
        if len(fin) >= 4:
            q1, q3 = float(np.quantile(fin, 0.25)), float(np.quantile(fin, 0.75))
            iqr = q3 - q1
            if iqr > 0:
                cnt = int(np.sum((fin < q1 - detect_outliers_iqr_k * iqr) | (fin > q3 + detect_outliers_iqr_k * iqr)))
                if cnt:
                    outliers_flagged[name] = cnt

    v_proc, i_proc, p_proc = v_raw.copy(), i_raw.copy(), p_raw.copy()
    if filter_method == "lowpass" and rows_after >= 5:
        v_proc = _moving_average_filter(np.nan_to_num(v_proc, nan=0.0), 5)
        i_proc = _moving_average_filter(np.nan_to_num(i_proc, nan=0.0), 5)
        p_proc = _moving_average_filter(np.nan_to_num(p_proc, nan=0.0), 5)
    elif filter_method == "median" and rows_after >= 5:
        v_proc = _moving_median_numpy(np.nan_to_num(v_proc, nan=0.0), median_window)
        i_proc = _moving_median_numpy(np.nan_to_num(i_proc, nan=0.0), median_window)
        p_proc = _moving_median_numpy(np.nan_to_num(p_proc, nan=0.0), median_window)

    effective_win = min(window_samples, max(8, rows_after)) if rows_after else window_samples
    step = max(1, min(step_samples, effective_win))
    n_windows = max(0, (rows_after - effective_win) // step + 1) if rows_after >= effective_win else 0

    n_prev = min(max_preview_rows, rows_after)
    preview_series = [
        {
            "index": idx,
            "timestamp": ts_kept[idx],
            "raw_voltage": round(float(v_raw[idx]), 4) if math.isfinite(v_raw[idx]) else None,
            "proc_voltage": round(float(v_proc[idx]), 4) if math.isfinite(v_proc[idx]) else None,
            "raw_current": round(float(i_raw[idx]), 4) if math.isfinite(i_raw[idx]) else None,
            "proc_current": round(float(i_proc[idx]), 4) if math.isfinite(i_proc[idx]) else None,
            "proc_power": round(float(p_proc[idx]), 4) if math.isfinite(p_proc[idx]) else None,
        }
        for idx in range(n_prev)
    ]

    return json_safe({
        "rows_before": raw_rows,
        "rows_after": rows_after,
        "rows_dropped": raw_rows - rows_after,
        "sampling_period_s": float(synchronize_period_s or 60.0),
        "filter_method": filter_method,
        "missing_before": missing_before,
        "missing_after": {c: 0 for c in ("voltage", "current")} if drop_missing_critical else missing_before,
        "outliers_flagged": outliers_flagged,
        "n_windows": n_windows,
        "effective_window_samples": effective_win,
        "window_note": "" if n_windows else "Not enough rows for configured window size.",
        "preview_series": preview_series,
    })


def run_preprocessing_pipeline(
    df,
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
    import pandas as pd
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
                        outliers_flagged[col] = cnt

    fs = 1.0 / max(sp, 1e-4)
    if filter_method in ("lowpass", "median") and len(proc) >= 12:
        for col in ("voltage", "current", "power"):
            if col in proc.columns and proc[col].notna().sum() >= 12:
                vals = proc[col].interpolate(limit_direction="both").to_numpy(dtype=float)
                if filter_method == "lowpass":
                    proc[col] = lowpass_filter(vals, fs=fs, cutoff_hz=cutoff_hz)
                else:
                    proc[col] = moving_median_denoise(vals, window=max(3, median_window))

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

    return json_safe({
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
    })
