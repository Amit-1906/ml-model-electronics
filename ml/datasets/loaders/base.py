"""Base classes for dataset loaders."""

from __future__ import annotations

import abc
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from ml.datasets.schema import DataProvenance, UNIFIED_COLUMNS


@dataclass
class LoaderResult:
    """Container returned by every loader."""

    data: pd.DataFrame
    provenance: DataProvenance

    def validate_schema(self) -> None:
        """Ensure the dataframe exposes the unified schema columns."""
        missing = [c for c in UNIFIED_COLUMNS if c not in self.data.columns]
        if missing:
            raise ValueError(
                f"Loader {self.provenance.dataset_id} is missing unified columns: {missing}"
            )


class BaseLoader(abc.ABC):
    """Abstract loader. Subclasses implement :meth:`load`."""

    #: short identifier used in the registry and dataset_id column
    dataset_id: str = "base"

    def __init__(self, path: Optional[str] = None):
        self.path = path

    @abc.abstractmethod
    def provenance(self) -> DataProvenance:
        """Return provenance metadata for this dataset."""

    @abc.abstractmethod
    def load(self) -> pd.DataFrame:
        """Load and return a unified-schema DataFrame."""

    def load_result(self) -> LoaderResult:
        df = self.load()
        # Guarantee all unified columns exist, even if some are NaN.
        for col in UNIFIED_COLUMNS:
            if col not in df.columns:
                df[col] = pd.NA
        df["dataset_id"] = df["dataset_id"].fillna(self.dataset_id)
        result = LoaderResult(data=df, provenance=self.provenance())
        result.validate_schema()
        return result

    # Shared helpers -------------------------------------------------
    @staticmethod
    def _ensure_power(df: pd.DataFrame) -> pd.DataFrame:
        """Compute power = voltage * current when power is missing."""
        if "power" not in df.columns or df["power"].isna().all():
            df["power"] = df["voltage"] * df["current"]
        return df
