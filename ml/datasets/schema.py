"""Unified internal schema and fault taxonomy.

Every dataset loader, no matter its original format, must return a
``pandas.DataFrame`` that conforms to :data:`UNIFIED_COLUMNS`. This guarantees
that downstream signal-processing, training and inference code can operate on
any source uniformly while the original provenance is preserved.

Fault taxonomy
--------------
The platform supports ten operating states. A supervised class is only enabled
during training when labelled examples exist for it; otherwise the class is
documented as "not trained" and observations fall back to the Unknown anomaly
state at inference time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Dict, List


class FaultClass(IntEnum):
    """Enumerated photovoltaic operating states."""

    NORMAL = 0
    PARTIAL_SHADING = 1
    SOILING = 2
    OPEN_CIRCUIT = 3
    SHORT_CIRCUIT = 4
    ELECTRICAL_CONNECTION_FAULT = 5
    MODULE_DEGRADATION = 6
    INVERTER_FAULT = 7
    SENSOR_MALFUNCTION = 8
    UNKNOWN_ANOMALY = 9


FAULT_CLASSES: Dict[int, str] = {int(c): c.name for c in FaultClass}

FAULT_NAMES: List[str] = [FAULT_CLASSES[i] for i in range(len(FAULT_CLASSES))]

# Human-readable descriptions used by the fault documentation system.
FAULT_DESCRIPTIONS: Dict[int, str] = {
    0: "Normal operation within expected electrical and environmental envelope.",
    1: "Partial shading from nearby objects, clouds or row-to-row shading causing multi-modal I-V behaviour.",
    2: "Soiling / dust accumulation reducing optical transmission and steady-state output.",
    3: "Open-circuit fault: disconnected string or module, voltage present, current ~0.",
    4: "Short-circuit fault: bypass diode or cell-level short, current high, voltage collapsed.",
    5: "Electrical connection fault: high-resistance joint / connector causing abnormal drops.",
    6: "PV module degradation: long-term loss of rated power (PID, encapsulant browning).",
    7: "Inverter fault: MPPT tracking anomaly or grid-side protection event.",
    8: "Sensor malfunction: implausible, frozen or out-of-range readings.",
    9: "Unknown anomaly: statistically abnormal but not matching any trained class.",
}

# Unified column set every loader must produce.
UNIFIED_COLUMNS: List[str] = [
    "timestamp",          # ISO-8601 UTC string or pandas datetime
    "site_id",            # installation identifier
    "device_id",          # data acquisition device identifier
    "voltage",            # V (DC string/module voltage)
    "current",            # A (DC current)
    "power",              # W  (V*I; computed if absent)
    "temperature",        # degC (module / cell temperature)
    "irradiance",         # W/m^2 (plane-of-array)
    "fault_label",        # int FaultClass; NaN if unlabelled
    "source",             # 'live' | 'dataset_replay' | 'synthetic'
    "dataset_id",         # dataset identifier or NaN for live/synthetic
    "data_quality",       # 'good' | 'warn' | 'bad'
    "experiment_id",      # grouping key for leakage-safe splits
]

# SI measurement units, documented for every measurement record.
MEASUREMENT_UNITS: Dict[str, str] = {
    "voltage": "V",
    "current": "A",
    "power": "W",
    "temperature": "degC",
    "irradiance": "W/m^2",
}


@dataclass
class DataProvenance:
    """Provenance record attached to every loaded dataset."""

    dataset_id: str
    name: str
    source_url: str
    citation: str
    license: str
    measurement_source: str           # 'physical_plant' | 'research_experiment' | 'operational' | 'synthetic'
    sampling_period_s: float
    sensor_types: List[str] = field(default_factory=list)
    available_fault_classes: List[int] = field(default_factory=list)
    n_records: int = 0
    loader_notes: str = ""
