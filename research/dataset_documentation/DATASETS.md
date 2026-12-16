# Dataset Documentation

## Unified internal schema
Every loader produces a DataFrame with these columns (see `ml/datasets/schema.py`):

| Column | Type | Description |
|--------|------|-------------|
| timestamp | datetime | UTC measurement timestamp |
| site_id | str | installation identifier |
| device_id | str | data acquisition device |
| voltage | float | V (DC) |
| current | float | A (DC) |
| power | float | W (V×I) |
| temperature | float | °C (module/cell) |
| irradiance | float | W/m² (plane-of-array) |
| fault_label | int | FaultClass (0-9), NaN if unlabelled |
| source | str | live / dataset_replay / synthetic |
| dataset_id | str | dataset identifier |
| data_quality | str | good / warn / bad |
| experiment_id | str | grouping key for leakage-safe splits |

## Fault taxonomy (10 classes)
0 NORMAL · 1 PARTIAL_SHADING · 2 SOILING · 3 OPEN_CIRCUIT · 4 SHORT_CIRCUIT ·
5 ELECTRICAL_CONNECTION_FAULT · 6 MODULE_DEGRADATION · 7 INVERTER_FAULT ·
8 SENSOR_MALFUNCTION · 9 UNKNOWN_ANOMALY

A supervised class is only enabled for training when labelled examples exist.

## Per-dataset notes

### GPVS-Faults (Mendeley, CC BY 4.0)
- Format: MATLAB `.mat`, 7 variables × (N,4) [Irradiance, V, I, P].
- Variable→class map: fNoF→NORMAL, fSch→PARTIAL_SHADING, fSL→SOILING,
  fOC→OPEN_CIRCUIT, fSC→SHORT_CIRCUIT, fPF→ELECTRICAL_CONNECTION_FAULT,
  fUC→INVERTER_FAULT.
- Sampling: ~90 s. Each variable is one experiment group.

### FHC Twin-Plant (Zenodo)
- Physical twin-plant measurements with documented fault experiments.
- Tolerant CSV loader; unlabelled rows preserved (NaN), not discarded.

### TECNALIA PV Failure Benchmark
- Module degradation / physical failure measurements.
- Degradation severity maps to MODULE_DEGRADATION when above threshold.

### NREL PVDAQ (data.gov, public domain)
- Operational time-series for external generalization validation.
- Largely unlabelled (treated as NORMAL) — used for independent testing.

### Synthetic PV (development)
- `source='synthetic'`. Physics-flavoured signatures per class. **Development
  only**; never labelled as live or research data.

## Quality reporting
`ml/datasets/quality.py` reports missing values, duplicates, sampling period,
class distribution, unlabelled count and source attribution for every dataset.
