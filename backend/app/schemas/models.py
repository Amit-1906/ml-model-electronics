"""Pydantic v2 schemas for request/response validation."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserCreate(BaseModel):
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


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    role: str
    is_active: bool

    class Config:
        from_attributes = True


class DeviceRegister(BaseModel):
    device_id: str
    site_id: str
    device_type: str = "esp32"
    firmware_version: Optional[str] = None
    sensor_config: Optional[Dict[str, Any]] = None


class DeviceOut(BaseModel):
    device_id: str
    site_id: str
    device_type: str
    firmware_version: Optional[str]
    is_online: bool
    last_seen: Optional[datetime]

    class Config:
        from_attributes = True


class TelemetryIn(BaseModel):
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


class TelemetryOut(BaseModel):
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

    class Config:
        from_attributes = True


class PredictionRequest(BaseModel):
    device_id: str
    site_id: str
    window: List[TelemetryIn] = Field(..., description="Recent measurements forming one inference window")


class PredictionOut(BaseModel):
    predicted_class: int
    predicted_name: str
    confidence: float
    is_unknown: bool
    probabilities: Dict[str, float]
    inference_latency_ms: float
    model_version: str
    source: str
    notes: str = ""


class FaultOut(BaseModel):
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

    class Config:
        from_attributes = True


class AnalyticsOverview(BaseModel):
    total_sites: int
    connected_devices: int
    current_power: Optional[float]
    current_voltage: Optional[float]
    current_current: Optional[float]
    current_temperature: Optional[float]
    current_irradiance: Optional[float]
    active_fault_events: int
    system_status: str


class DatasetOut(BaseModel):
    dataset_id: str
    name: str
    source_url: Optional[str]
    measurement_source: str
    n_records: int
    quality_report: Optional[Dict[str, Any]]

    class Config:
        from_attributes = True


class TrainingStart(BaseModel):
    dataset_id: str
    path: Optional[str] = None
    models: List[str] = ["random_forest", "xgboost", "gradient_boosting"]
    window_samples: int = 60
    step_samples: int = 30
    sampling_period_s: float = 60.0


class TrainingStatus(BaseModel):
    run_id: str
    status: str
    models: Optional[List[str]]
    report: Optional[Dict[str, Any]]
    error: Optional[str]


class ModelOut(BaseModel):
    model_name: str
    version: str
    kind: str
    training_dataset: str
    status: str
    validation_performance: Optional[Dict[str, Any]]

    class Config:
        from_attributes = True


class ModelPerformance(BaseModel):
    model_name: str
    version: str
    accuracy: float
    f1_macro: float
    precision_macro: float
    recall_macro: float
    false_positive_rate: float
    false_negative_rate: float
    inference_latency_ms: float
    confusion_matrix: Optional[List[List[int]]] = None


class SystemHealth(BaseModel):
    status: str
    database: str
    mqtt: str
    model_registry: str
    version: str
