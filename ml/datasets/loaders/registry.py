"""Loader registry."""

from __future__ import annotations

from typing import Dict, Type

from ml.datasets.loaders.base import BaseLoader
from ml.datasets.loaders.gpvs import GPVSLoader
from ml.datasets.loaders.fhc import FHCTwinPlantLoader
from ml.datasets.loaders.tecnalia import TecnaliaLoader
from ml.datasets.loaders.nrel_pvdaq import NrelPvdaqLoader
from ml.datasets.loaders.synthetic import SyntheticPVLoader

_REGISTRY: Dict[str, Type[BaseLoader]] = {
    GPVSLoader.dataset_id: GPVSLoader,
    FHCTwinPlantLoader.dataset_id: FHCTwinPlantLoader,
    TecnaliaLoader.dataset_id: TecnaliaLoader,
    NrelPvdaqLoader.dataset_id: NrelPvdaqLoader,
    SyntheticPVLoader.dataset_id: SyntheticPVLoader,
}


def list_loaders() -> Dict[str, Type[BaseLoader]]:
    return dict(_REGISTRY)


def get_loader(dataset_id: str, **kwargs) -> BaseLoader:
    if dataset_id not in _REGISTRY:
        raise KeyError(f"Unknown dataset_id '{dataset_id}'. Known: {list(_REGISTRY)}")
    return _REGISTRY[dataset_id](**kwargs)
