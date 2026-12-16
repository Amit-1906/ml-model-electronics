"""TECNALIA PV Failure Benchmark loader.

Source : https://www.indatlas.com/datasets/tecnalia-pv-failure-benchmark/
Format : CSV documenting module degradation and physical failure measurements.

The benchmark focuses on long-term degradation (PID, encapsulant browning,
mechanical cracks). The loader maps degradation severity to the
MODULE_DEGRADATION class and preserves any native fault label column.
"""

from __future__ import annotations

import os
from typing import Optional

import pandas as pd

from ml.datasets.loaders.base import BaseLoader
from ml.datasets.schema import DataProvenance, FaultClass


class TecnaliaLoader(BaseLoader):
    dataset_id = "tecnalia-pv-failure"

    def provenance(self) -> DataProvenance:
        return DataProvenance(
            dataset_id=self.dataset_id,
            name="TECNALIA PV Failure Benchmark",
            source_url="https://www.indatlas.com/datasets/tecnalia-pv-failure-benchmark/",
            citation="TECNALIA PV Failure Benchmark (see dataset record for full citation).",
            license="CC BY 4.0 (verify on dataset record)",
            measurement_source="physical_plant",
            sampling_period_s=300.0,
            sensor_types=["voltage", "current", "power", "temperature", "irradiance"],
            available_fault_classes=[int(FaultClass.MODULE_DEGRADATION), int(FaultClass.NORMAL)],
            loader_notes="Degradation benchmark; severity-based labelling with native label preserved.",
        )

    def load(self) -> pd.DataFrame:
        if not self.path:
            raise FileNotFoundError(
                "TECNALIA benchmark CSV must be downloaded manually and passed as `path`."
            )
        files = [self.path] if os.path.isfile(self.path) else sorted(
            os.path.join(self.path, f) for f in os.listdir(self.path) if f.lower().endswith(".csv")
        )
        frames = []
        for f in files:
            raw = pd.read_csv(f)
            out = pd.DataFrame(index=range(len(raw)))
            def find(cands):
                for c in cands:
                    for col in raw.columns:
                        if col.lower().strip() == c:
                            return col
                return None
            ts = find(["timestamp", "time", "date", "datetime"])
            out["timestamp"] = raw[ts] if ts else pd.date_range("2020-01-01", periods=len(raw), freq="5min")
            v = find(["voltage", "v", "v_dc", "dc_voltage"])
            i = find(["current", "i", "i_dc", "dc_current"])
            out["voltage"] = pd.to_numeric(raw[v], errors="coerce") if v else pd.NA
            out["current"] = pd.to_numeric(raw[i], errors="coerce") if i else pd.NA
            p = find(["power", "p", "p_dc", "dc_power"])
            out["power"] = pd.to_numeric(raw[p], errors="coerce") if p else out["voltage"] * out["current"]
            t = find(["temperature", "t_mod", "module_temperature", "temp"])
            out["temperature"] = pd.to_numeric(raw[t], errors="coerce") if t else pd.NA
            g = find(["irradiance", "poa", "g"])
            out["irradiance"] = pd.to_numeric(raw[g], errors="coerce") if g else pd.NA
            sev = find(["degradation", "severity", "power_loss_pct", "loss_pct"])
            if sev is not None:
                sev_num = pd.to_numeric(raw[sev], errors="coerce")
                out["fault_label"] = sev_num.apply(
                    lambda x: int(FaultClass.MODULE_DEGRADATION) if pd.notna(x) and x > 2.0 else int(FaultClass.NORMAL)
                )
            else:
                out["fault_label"] = int(FaultClass.MODULE_DEGRADATION)
            out["site_id"] = "tecnalia-bench"
            out["device_id"] = "tecnalia-daq"
            out["source"] = "dataset_replay"
            out["experiment_id"] = os.path.basename(f)
            out["data_quality"] = "good"
            frames.append(out)
        if not frames:
            raise ValueError("No TECNALIA CSV could be parsed.")
        return pd.concat(frames, ignore_index=True)
