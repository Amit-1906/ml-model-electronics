"""Dataset loader package.

Each loader is independent and understands its source's native schema. They all
return :class:`pandas.DataFrame` conforming to :data:`ml.datasets.schema.UNIFIED_COLUMNS`
plus a :class:`DataProvenance` record.

Loader registry
---------------
- gpvs       : GPVS-Faults (Mendeley)
- fhc        : FHC Twin-Plant PV Anomaly (Zenodo)
- tecnalia   : TECNALIA PV Failure Benchmark
- nrel_pvdaq : NREL PVDAQ (data.gov)
- synthetic  : labelled synthetic generator for development ONLY
"""

from .base import BaseLoader, LoaderResult
from .gpvs import GPVSLoader
from .fhc import FHCTwinPlantLoader
from .tecnalia import TecnaliaLoader
from .nrel_pvdaq import NrelPvdaqLoader
from .synthetic import SyntheticPVLoader
from .registry import get_loader, list_loaders

__all__ = [
    "BaseLoader",
    "LoaderResult",
    "GPVSLoader",
    "FHCTwinPlantLoader",
    "TecnaliaLoader",
    "NrelPvdaqLoader",
    "SyntheticPVLoader",
    "get_loader",
    "list_loaders",
]
