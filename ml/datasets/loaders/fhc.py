"""FHC Twin-Plant PV Anomaly dataset loader.

Source : https://data.niaid.nih.gov/resources?id=zenodo_18979876 (Zenodo)
Format : CSV (the dataset ships several CSV exports; this loader accepts one or
         a directory of CSVs and maps common column names heuristically).

Because the exact export schema varies, the loader performs tolerant column
matching and records which columns were mapped. Rows without a recognised
fault label are kept with ``fault_label = NaN`` (unlabelled) rather than
discarded.
"""

from __future__ import annotations

import os
from typing import Optional

import pandas as pd

from ml.datasets.loaders.base import BaseLoader
from ml.datasets.schema import DataProvenance, FaultClass

# Heuristic label keyword -> fault class mapping for the text label column.
_LABEL_KEYWORDS = {
    "normal": FaultClass.NORMAL,
    "shad": FaultClass.PARTIAL_SHADING,
    "soil": FaultClass.SOILING,
    "open": FaultClass.OPEN_CIRCUIT,
    "short": FaultClass.SHORT_CIRCUIT,
    "connection": FaultClass.ELECTRICAL_CONNECTION_FAULT,
    "degrad": FaultClass.MODULE_DEGRADATION,
    "inverter": FaultClass.INVERTER_FAULT,
    "sensor": FaultClass.SENSOR_MALFUNCTION,
}

_COL_ALIASES = {
    "timestamp": ["timestamp", "time", "datetime", "date"],
    "voltage": ["voltage", "v_dc", "dc_voltage", "v"],
    "current": ["current", "i_dc", "dc_current", "i"],
    "power": ["power", "p_dc", "dc_power", "p"],
    "temperature": ["temperature", "module_temperature", "t_mod", "temp", "tcell"],
    "irradiance": ["irradiance", "poa", "plane_of_array_irradiance", "g"],
    "label": ["fault", "fault_type", "label", "class", "status"],
}


class FHCTwinPlantLoader(BaseLoader):
    dataset_id = "fhc-twin-plant"

    def provenance(self) -> DataProvenance:
        return DataProvenance(
            dataset_id=self.dataset_id,
            name="FHC Twin-Plant PV Anomaly",
            source_url="https://data.niaid.nih.gov/resources?id=zenodo_18979876",
            citation="FHC Twin-Plant PV Anomaly dataset, Zenodo (see dataset record for full citation).",
            license="CC BY 4.0 (verify on dataset record)",
            measurement_source="physical_plant",
            sampling_period_s=60.0,
            sensor_types=["voltage", "current", "power", "temperature", "irradiance"],
            available_fault_classes=[int(c) for c in _LABEL_KEYWORDS.values()],
            loader_notes="Tolerant CSV loader; unlabelled rows preserved as NaN.",
        )

    def _resolve_columns(self, df: pd.DataFrame) -> dict:
        lower = {c.lower().strip(): c for c in df.columns}
        resolved = {}
        for canonical, aliases in _COL_ALIASES.items():
            for a in aliases:
                if a in lower:
                    resolved[canonical] = lower[a]
                    break
        return resolved

    def _map_label(self, series: pd.Series) -> pd.Series:
        def _map(v):
            if pd.isna(v):
                return pd.NA
            s = str(v).lower()
            for kw, cls in _LABEL_KEYWORDS.items():
                if kw in s:
                    return int(cls)
            return pd.NA
        return series.apply(_map)

    def load(self) -> pd.DataFrame:
        if not self.path:
            raise FileNotFoundError(
                "FHC Twin-Plant CSV(s) must be downloaded from Zenodo and passed as `path`."
            )
        files = [self.path] if os.path.isfile(self.path) else sorted(
            os.path.join(self.path, f) for f in os.listdir(self.path) if f.lower().endswith(".csv")
        )
        if not files:
            raise FileNotFoundError(f"No CSV files found under {self.path}")
        frames = []
        for f in files:
            raw = pd.read_csv(f)
            cols = self._resolve_columns(raw)
            if not {"voltage", "current"}.issubset(cols):
                continue
            out = pd.DataFrame()
            out["timestamp"] = raw[cols["timestamp"]] if "timestamp" in cols else pd.RangeIndex(len(raw))
            out["voltage"] = pd.to_numeric(raw[cols["voltage"]], errors="coerce")
            out["current"] = pd.to_numeric(raw[cols["current"]], errors="coerce")
            if "power" in cols:
                out["power"] = pd.to_numeric(raw[cols["power"]], errors="coerce")
            else:
                out["power"] = out["voltage"] * out["current"]
            out["temperature"] = pd.to_numeric(raw[cols["temperature"]], errors="coerce") if "temperature" in cols else pd.NA
            out["irradiance"] = pd.to_numeric(raw[cols["irradiance"]], errors="coerce") if "irradiance" in cols else pd.NA
            out["fault_label"] = self._map_label(raw[cols["label"]]) if "label" in cols else pd.NA
            out["site_id"] = "fhc-twin"
            out["device_id"] = "fhc-daq"
            out["source"] = "dataset_replay"
            out["experiment_id"] = os.path.basename(f)
            out["data_quality"] = "good"
            frames.append(out)
        if not frames:
            raise ValueError("No FHC CSV with required voltage/current columns found.")
        return pd.concat(frames, ignore_index=True)
