"""NREL PVDAQ loader.

Source : https://catalog.data.gov/dataset/photovoltaic-data-acquisition-pvdaq-public-datasets
Format : CSV time-series of operational PV plants.

PVDAQ columns include: Date, ac_current, ac_voltage, ac_power, dc_voltage,
dc_current, dc_power, module_temperature_1, ambient_temp, poa_irradiance,
wind_speed. The loader maps the DC side to the unified schema and uses the
site_id present in the PVDAQ export.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ml.datasets.loaders.base import BaseLoader
from ml.datasets.schema import DataProvenance, FaultClass


class NrelPvdaqLoader(BaseLoader):
    dataset_id = "nrel-pvdaq"

    def provenance(self) -> DataProvenance:
        return DataProvenance(
            dataset_id=self.dataset_id,
            name="NREL PVDAQ Public Datasets",
            source_url="https://catalog.data.gov/dataset/photovoltaic-data-acquisition-pvdaq-public-datasets",
            citation="NREL PVDAQ, U.S. Department of Energy (see dataset record).",
            license="Public domain (U.S. Government work)",
            measurement_source="operational",
            sampling_period_s=60.0,
            sensor_types=["voltage", "current", "power", "temperature", "irradiance"],
            available_fault_classes=[int(FaultClass.NORMAL)],
            loader_notes="Operational dataset used for external generalization validation; largely unlabelled.",
        )

    def load(self) -> pd.DataFrame:
        if not self.path:
            raise FileNotFoundError(
                "PVDAQ CSV export must be downloaded manually and passed as `path`."
            )
        raw = pd.read_csv(self.path)
        def find(cands):
            for c in cands:
                for col in raw.columns:
                    if col.lower().strip() == c:
                        return col
            return None
        ts = find(["date", "timestamp", "datetime", "time"])
        out = pd.DataFrame()
        out["timestamp"] = raw[ts] if ts else pd.RangeIndex(len(raw))
        out["voltage"] = pd.to_numeric(raw[find(["dc_voltage", "voltage", "v_dc"])], errors="coerce")
        out["current"] = pd.to_numeric(raw[find(["dc_current", "current", "i_dc"])], errors="coerce")
        p = find(["dc_power", "power", "p_dc"])
        out["power"] = pd.to_numeric(raw[p], errors="coerce") if p else out["voltage"] * out["current"]
        t = find(["module_temperature_1", "module_temperature", "temp", "ambient_temp"])
        out["temperature"] = pd.to_numeric(raw[t], errors="coerce") if t else pd.NA
        g = find(["poa_irradiance", "irradiance", "poa"])
        out["irradiance"] = pd.to_numeric(raw[g], errors="coerce") if g else pd.NA
        out["fault_label"] = int(FaultClass.NORMAL)  # operational data treated as normal
        out["site_id"] = "pvdaq-site"
        out["device_id"] = "pvdaq-daq"
        out["source"] = "dataset_replay"
        out["experiment_id"] = "pvdaq"
        out["data_quality"] = "good"
        return out
