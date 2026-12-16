"""SQLAlchemy ORM models - 14 tables.

Every measurement preserves: timestamp, site_id, device_id, measurement source,
units, dataset_id (when applicable), data quality.
Every prediction preserves: prediction timestamp, model version, predicted class,
confidence, input measurement reference, source, status.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text, Enum, Index, JSON
)
from sqlalchemy.orm import relationship

from backend.app.database.base import Base


class MeasurementSource(str, enum.Enum):
    live = "live"
    dataset_replay = "dataset_replay"
    synthetic = "synthetic"


class DataQuality(str, enum.Enum):
    good = "good"
    warn = "warn"
    bad = "bad"


class AlertSeverity(str, enum.Enum):
    informational = "informational"
    warning = "warning"
    critical = "critical"
    unknown = "unknown"


class TimestampMixin:
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(128), unique=True, nullable=False)
    hashed_password = Column(String(256), nullable=False)
    role = Column(String(16), default="viewer", nullable=False)
    is_active = Column(Boolean, default=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True)


class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"
    id = Column(Integer, primary_key=True)
    name = Column(String(128), unique=True, nullable=False)
    users = relationship("User", backref="organization")
    sites = relationship("SolarSite", backref="organization")


class SolarSite(TimestampMixin, Base):
    __tablename__ = "solar_sites"
    id = Column(Integer, primary_key=True)
    site_id = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(128), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    capacity_kw = Column(Float, nullable=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True)
    panels = relationship("SolarPanel", backref="site")
    devices = relationship("Device", backref="site")


class SolarPanel(TimestampMixin, Base):
    __tablename__ = "solar_panels"
    id = Column(Integer, primary_key=True)
    panel_id = Column(String(64), nullable=False, index=True)
    site_id = Column(Integer, ForeignKey("solar_sites.id"), nullable=False)
    manufacturer = Column(String(128), nullable=True)
    model = Column(String(128), nullable=True)
    rated_power_w = Column(Float, nullable=True)
    tilt_deg = Column(Float, nullable=True)
    azimuth_deg = Column(Float, nullable=True)


class Device(TimestampMixin, Base):
    __tablename__ = "devices"
    id = Column(Integer, primary_key=True)
    device_id = Column(String(64), unique=True, nullable=False, index=True)
    site_id = Column(Integer, ForeignKey("solar_sites.id"), nullable=False)
    device_type = Column(String(32), default="esp32", nullable=False)
    firmware_version = Column(String(32), nullable=True)
    is_online = Column(Boolean, default=False)
    last_seen = Column(DateTime, nullable=True)
    sensor_config = Column(JSON, nullable=True)
    readings = relationship("SensorReading", backref="device")


class SensorReading(TimestampMixin, Base):
    __tablename__ = "sensor_readings"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    device_id = Column(String(64), ForeignKey("devices.device_id"), nullable=False, index=True)
    site_id = Column(String(64), nullable=False, index=True)
    voltage = Column(Float, nullable=True)
    current = Column(Float, nullable=True)
    power = Column(Float, nullable=True)
    temperature = Column(Float, nullable=True)
    irradiance = Column(Float, nullable=True)
    units = Column(JSON, nullable=True)
    source = Column(Enum(MeasurementSource), nullable=False, default=MeasurementSource.live)
    dataset_id = Column(String(64), nullable=True, index=True)
    data_quality = Column(Enum(DataQuality), nullable=False, default=DataQuality.good)
    __table_args__ = (Index("ix_readings_device_ts", "device_id", "timestamp"),)


class Dataset(TimestampMixin, Base):
    __tablename__ = "datasets"
    id = Column(Integer, primary_key=True)
    dataset_id = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(128), nullable=False)
    source_url = Column(Text, nullable=True)
    citation = Column(Text, nullable=True)
    license = Column(String(64), nullable=True)
    measurement_source = Column(String(32), nullable=False)
    sampling_period_s = Column(Float, nullable=True)
    n_records = Column(Integer, default=0)
    quality_report = Column(JSON, nullable=True)
    file_path = Column(Text, nullable=True)


class DatasetFeature(TimestampMixin, Base):
    __tablename__ = "dataset_features"
    id = Column(Integer, primary_key=True)
    dataset_id = Column(String(64), ForeignKey("datasets.dataset_id"), nullable=False, index=True)
    feature_name = Column(String(128), nullable=False)
    feature_family = Column(String(32), nullable=False)
    description = Column(Text, nullable=True)


class FaultEvent(TimestampMixin, Base):
    __tablename__ = "fault_events"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    site_id = Column(String(64), nullable=False, index=True)
    device_id = Column(String(64), nullable=False)
    fault_class = Column(Integer, nullable=False)
    fault_name = Column(String(64), nullable=False)
    confidence = Column(Float, nullable=True)
    model_version = Column(String(32), nullable=True)
    source = Column(Enum(MeasurementSource), nullable=False, default=MeasurementSource.live)
    supporting_readings = Column(JSON, nullable=True)
    acknowledged = Column(Boolean, default=False)
    resolved = Column(Boolean, default=False)
    resolution_notes = Column(Text, nullable=True)


class Prediction(TimestampMixin, Base):
    __tablename__ = "predictions"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    model_name = Column(String(64), nullable=False)
    model_version = Column(String(32), nullable=False)
    predicted_class = Column(Integer, nullable=False)
    predicted_name = Column(String(64), nullable=False)
    confidence = Column(Float, nullable=False)
    is_unknown = Column(Boolean, default=False)
    input_reading_id = Column(Integer, ForeignKey("sensor_readings.id"), nullable=True)
    source = Column(Enum(MeasurementSource), nullable=False, default=MeasurementSource.live)
    status = Column(String(16), default="ok", nullable=False)
    probabilities = Column(JSON, nullable=True)
    inference_latency_ms = Column(Float, nullable=True)


class ModelRegistryEntry(TimestampMixin, Base):
    __tablename__ = "model_registry"
    id = Column(Integer, primary_key=True)
    model_name = Column(String(64), nullable=False, index=True)
    version = Column(String(32), nullable=False)
    kind = Column(String(16), nullable=False)
    training_dataset = Column(String(64), nullable=False)
    training_timestamp = Column(DateTime, nullable=False)
    hyperparameters = Column(JSON, nullable=True)
    feature_schema = Column(JSON, nullable=True)
    preprocessing_config = Column(JSON, nullable=True)
    validation_performance = Column(JSON, nullable=True)
    independent_test_performance = Column(JSON, nullable=True)
    artifact_path = Column(Text, nullable=True)
    status = Column(String(16), default="validated", nullable=False)
    notes = Column(Text, nullable=True)


class TrainingRun(TimestampMixin, Base):
    __tablename__ = "training_runs"
    id = Column(Integer, primary_key=True)
    run_id = Column(String(64), unique=True, nullable=False, index=True)
    dataset_id = Column(String(64), nullable=False)
    models = Column(JSON, nullable=True)
    status = Column(String(16), default="pending", nullable=False)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    config = Column(JSON, nullable=True)
    report = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)


class Alert(TimestampMixin, Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    site_id = Column(String(64), nullable=False, index=True)
    device_id = Column(String(64), nullable=False)
    severity = Column(Enum(AlertSeverity), nullable=False, default=AlertSeverity.informational)
    fault_type = Column(String(64), nullable=True)
    message = Column(Text, nullable=False)
    confidence = Column(Float, nullable=True)
    model_version = Column(String(32), nullable=True)
    supporting_readings = Column(JSON, nullable=True)
    acknowledged = Column(Boolean, default=False)
    resolved = Column(Boolean, default=False)
    dedup_key = Column(String(128), nullable=True, index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    actor = Column(String(64), nullable=True)
    action = Column(String(64), nullable=False)
    resource = Column(String(128), nullable=True)
    detail = Column(Text, nullable=True)
