"""GPVS-Faults dataset loader.

Source : https://data.mendeley.com/datasets/n76t439f65/1
Format : MATLAB ``.mat`` file (scipy.io.loadmat).
Schema : seven variables, each an (N, 4) array with columns
         [Irradiance (W/m^2), Voltage (V), Current (A), Power (W)].

Variable -> fault class mapping (per dataset documentation):

    fNoF -> NORMAL
    fSch -> PARTIAL_SHADING
    fSL  -> SOILING
    fOC  -> OPEN_CIRCUIT
    fSC  -> SHORT_CIRCUIT
    fPF  -> ELECTRICAL_CONNECTION_FAULT
    fUC  -> INVERTER_FAULT   (unbalanced current / grid-side)
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ml.datasets.loaders.base import BaseLoader
from ml.datasets.schema import DataProvenance, FaultClass

_VAR_MAP = {
    "fNoF": FaultClass.NORMAL,
    "fSch": FaultClass.PARTIAL_SHADING,
    "fSL": FaultClass.SOILING,
    "fOC": FaultClass.OPEN_CIRCUIT,
    "fSC": FaultClass.SHORT_CIRCUIT,
    "fPF": FaultClass.ELECTRICAL_CONNECTION_FAULT,
    "fUC": FaultClass.INVERTER_FAULT,
}


class GPVSLoader(BaseLoader):
    dataset_id = "gpvs-faults"

    def provenance(self) -> DataProvenance:
        return DataProvenance(
            dataset_id=self.dataset_id,
            name="GPVS-Faults",
            source_url="https://data.mendeley.com/datasets/n76t439f65/1",
            citation=(
                "Madadi, E.; Yaghoubi, E.; Jalilian, K.; Zomorodi, A. (2020). "
                "GPVS-Faults: An experimental dataset for photovoltaic fault detection. "
                "Mendeley Data, V1."
            ),
            license="CC BY 4.0",
            measurement_source="research_experiment",
            sampling_period_s=90.0,
            sensor_types=["irradiance", "voltage", "current", "power"],
            available_fault_classes=[int(c) for c in _VAR_MAP.values()],
            loader_notes=(
                "Each row is an independent operating-point snapshot. "
                "experiment_id is the fault variable name so leakage-safe splits "
                "group all snapshots of the same experiment together."
            ),
        )

    def load(self) -> pd.DataFrame:
        if not self.path:
            raise FileNotFoundError(
                "GPVS-Faults .mat file must be downloaded manually from "
                "https://data.mendeley.com/datasets/n76t439f65/1 and passed as `path`."
            )
        from scipy.io import loadmat

        mat = loadmat(self.path)
        frames = []
        for var, fault in _VAR_MAP.items():
            arr = mat.get(var)
            if arr is None:
                continue
            arr = np.asarray(arr)
            if arr.ndim == 1:
                arr = arr.reshape(-1, 4)
            elif arr.shape[0] == 4:  # transposed
                arr = arr.T
            if arr.shape[1] < 4:
                raise ValueError(f"Variable {var} has {arr.shape[1]} cols, expected >=4")
            n = arr.shape[0]
            frames.append(pd.DataFrame({
                "timestamp": pd.date_range("2020-01-01", periods=n, freq=f"{int(self.provenance().sampling_period_s)}s"),
                "site_id": "gpvs-grid",
                "device_id": "gpvs-daq",
                "irradiance": arr[:, 0].astype(float),
                "voltage": arr[:, 1].astype(float),
                "current": arr[:, 2].astype(float),
                "power": arr[:, 3].astype(float),
                "temperature": np.nan,
                "fault_label": int(fault),
                "source": "dataset_replay",
                "experiment_id": var,
                "data_quality": "good",
            }))
        if not frames:
            raise ValueError(f"No recognised GPVS variables found in {self.path}")
        df = pd.concat(frames, ignore_index=True)
        return self._ensure_power(df)
