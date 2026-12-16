"""Dataset quality and class-distribution reporting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from ml.datasets.schema import FAULT_NAMES


@dataclass
class DatasetQualityReport:
    dataset_id: str
    n_records: int
    n_missing_per_column: Dict[str, int]
    n_duplicates: int
    sampling_period_s: float
    class_distribution: Dict[str, int]
    n_unlabelled: int
    measurement_source: str
    notes: List[str]

    def to_dict(self) -> dict:
        return {
            "dataset_id": self.dataset_id,
            "n_records": self.n_records,
            "n_missing_per_column": self.n_missing_per_column,
            "n_duplicates": self.n_duplicates,
            "sampling_period_s": self.sampling_period_s,
            "class_distribution": self.class_distribution,
            "n_unlabelled": self.n_unlabelled,
            "measurement_source": self.measurement_source,
            "notes": self.notes,
        }


def assess_quality(df: pd.DataFrame, provenance) -> DatasetQualityReport:
    """Generate a quality report for a unified-schema dataframe."""
    required = ["voltage", "current", "power", "temperature", "irradiance", "fault_label"]
    missing = {c: int(df[c].isna().sum()) for c in required if c in df.columns}
    dupes = int(df.duplicated(subset=["timestamp", "site_id", "device_id"]).sum()) if "timestamp" in df.columns else 0

    if "fault_label" in df.columns:
        lbl = df["fault_label"].dropna().astype(int)
        dist = {FAULT_NAMES[k]: int(v) for k, v in lbl.value_counts().sort_index().items()}
        n_unlabelled = int(df["fault_label"].isna().sum())
    else:
        dist, n_unlabelled = {}, int(len(df))

    sp = provenance.sampling_period_s
    if "timestamp" in df.columns and pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        diffs = df["timestamp"].sort_values().diff().dt.total_seconds().dropna()
        if len(diffs):
            sp = float(diffs.median())

    notes: List[str] = []
    if any(v > 0 for v in missing.values()):
        notes.append(f"Missing values present: { {k:v for k,v in missing.items() if v} }")
    if dupes:
        notes.append(f"{dupes} duplicate (timestamp,site,device) rows detected")
    if n_unlabelled:
        notes.append(f"{n_unlabelled} unlabelled rows preserved (not discarded)")
    if provenance.measurement_source == "synthetic":
        notes.append("Synthetic data: development only, not authentic measurements")

    return DatasetQualityReport(
        dataset_id=provenance.dataset_id,
        n_records=int(len(df)),
        n_missing_per_column=missing,
        n_duplicates=dupes,
        sampling_period_s=sp,
        class_distribution=dist,
        n_unlabelled=n_unlabelled,
        measurement_source=provenance.measurement_source,
        notes=notes,
    )
