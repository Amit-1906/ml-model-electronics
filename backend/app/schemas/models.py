"""Pydantic v2 schemas for request/response validation."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class Token(_BaseSchema):
    access_token: str
    token_type: str = "bearer"


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserCreate(_BaseSchema):
    username: str = Field(min_length=3, max_length=64)
    email: str
    password: str = Field(min_length=8)
    role: str = "viewer"

    @field_validator("email")
    @classmethod
    def _valid_email(cls, v: str) -> str:
        if not v or not _EMAIL_RE.match(v):
            raise ValueError("invalid email format")
        return v


class UserOut(_BaseSchema):
    id: int
    username: str
    email: str
    role: str
    is_active: bool


class DeviceRegister(_BaseSchema):
    device_id: str
    site_id: str
    device_type: str = "esp32"
    firmware_version: Optional[str] = None
    sensor_config: Optional[Dict[str, Any]] = None


class DeviceOut(_BaseSchema):
    device_id: str
    site_id: str
    device_type: str
    firmware_version: Optional[str]
    is_online: bool
    last_seen: Optional[datetime]


class TelemetryIn(_BaseSchema):
    timestamp: Optional[datetime] = None
    device_id: str
    site_id: str
    voltage: Optional[float] = None
    current: Optional[float] = None
    power: Optional[float] = None
    temperature: Optional[float] = None
    irradiance: Optional[float] = None
    source: str = "live"            # live | dataset_replay | synthetic
    dataset_id: Optional[str] = None


class TelemetryOut(_BaseSchema):
    id: int
    timestamp: datetime
    device_id: str
    site_id: str
    voltage: Optional[float]
    current: Optional[float]
    power: Optional[float]
    temperature: Optional[float]
    irradiance: Optional[float]
    source: str
    data_quality: str


class PredictionRequest(_BaseSchema):
    device_id: str = "esp32-001"
    site_id: str = "site-001"
    window: List[TelemetryIn] = Field(..., description="Recent measurements forming one inference window")
    model_name: Optional[str] = None
    model_version: Optional[str] = None


class PredictionOut(_BaseSchema):
    predicted_class: int
    predicted_name: str
    confidence: float
    is_unknown: bool
    probabilities: Dict[str, float]
    inference_latency_ms: float
    model_name: str = ""
    model_version: str
    source: str
    notes: str = ""
    severity: str = "informational"
    electrical_summary: Dict[str, Any] = Field(default_factory=dict)
    anomaly_indicators: List[str] = Field(default_factory=list)
    feature_contributions: Dict[str, float] = Field(default_factory=dict)
    recommended_actions: List[str] = Field(default_factory=list)


class FaultOut(_BaseSchema):
    id: int
    timestamp: datetime
    site_id: str
    device_id: str
    fault_name: str
    fault_class: int
    confidence: Optional[float]
    model_version: Optional[str]
    acknowledged: bool
    resolved: bool
    resolution_notes: Optional[str] = None


class FaultResolveRequest(_BaseSchema):
    resolution_notes: str = ""


class AnalyticsOverview(_BaseSchema):
    total_sites: int
    connected_devices: int
    current_power: Optional[float]
    current_voltage: Optional[float]
    current_current: Optional[float]
    current_temperature: Optional[float]
    current_irradiance: Optional[float]
    active_fault_events: int
    system_status: str
    total_datasets: int = 0
    total_predictions: int = 0
    trained_models: int = 0


class DatasetOut(_BaseSchema):
    dataset_id: str
    name: str
    source_url: Optional[str]
    measurement_source: str
    n_records: int
    quality_report: Optional[Dict[str, Any]]
    created_at: Optional[datetime] = None


class ColumnMappingUpdate(_BaseSchema):
    mapping: Dict[str, Optional[str]]


class PreprocessRequest(_BaseSchema):
    drop_missing_critical: bool = True
    synchronize_period_s: Optional[float] = None
    detect_outliers_iqr_k: float = 3.0
    filter_method: str = "none"  # none | lowpass | median
    cutoff_hz: float = 0.005
    median_window: int = 5
    window_samples: int = 60
    step_samples: int = 30
    max_preview_rows: int = 250


class SignalAnalysisRequest(_BaseSchema):
    dataset_id: Optional[str] = None
    device_id: Optional[str] = None
    column: str = "voltage"
    filter_method: str = "lowpass"  # none | lowpass | median
    cutoff_hz: float = 0.005
    median_window: int = 5
    sampling_period_s: Optional[float] = None
    limit: int = 512


class DatasetAnalyzeRequest(_BaseSchema):
    model_name: Optional[str] = None
    model_version: Optional[str] = None
    window_samples: int = 60
    step_samples: int = 30
    sampling_period_s: float = 60.0
    max_windows: int = 40


class TrainingStart(_BaseSchema):
    dataset_id: str
    path: Optional[str] = None
    models: List[str] = ["random_forest", "xgboost", "gradient_boosting"]
    window_samples: int = 60
    step_samples: int = 30
    sampling_period_s: float = 60.0


class TrainingStatus(_BaseSchema):
    run_id: str
    status: str
    models: Optional[List[str]]
    report: Optional[Dict[str, Any]]
    error: Optional[str]


class ModelOut(_BaseSchema):
    model_name: str
    version: str
    kind: str
    training_dataset: str
    status: str
    validation_performance: Optional[Dict[str, Any]]


class ModelPerformance(_BaseSchema):
    model_name: str
    version: str
    kind: str = "traditional"
    training_dataset: str = ""
    training_timestamp: str = ""
    accuracy: float
    f1_macro: float
    f1_weighted: float = 0.0
    precision_macro: float
    precision_weighted: float = 0.0
    recall_macro: float
    recall_weighted: float = 0.0
    roc_auc: Optional[float] = None
    pr_auc: Optional[float] = None
    false_positive_rate: float
    false_negative_rate: float
    inference_latency_ms: float
    confusion_matrix: Optional[List[List[int]]] = None
    classes: Optional[List[int]] = None
    per_class: Optional[Dict[str, Any]] = None
    feature_importance: Optional[Dict[str, float]] = None
    roc_curve: Optional[List[Dict[str, float]]] = None
    pr_curve: Optional[List[Dict[str, float]]] = None
    training_history: Optional[Dict[str, List[float]]] = None


class SystemHealth(_BaseSchema):
    status: str
    database: str
    database_persistent: bool = False
    mqtt: str
    model_registry: str
    version: str
    max_upload_mb: int = 25
