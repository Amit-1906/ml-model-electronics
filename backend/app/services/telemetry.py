"""Telemetry ingestion and retrieval."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy.orm import Session

from backend.app.models.db import SensorReading, Device, DataQuality, MeasurementSource
from backend.app.schemas.models import TelemetryIn


def ingest_telemetry(db: Session, payload: TelemetryIn) -> SensorReading:
    dev = db.query(Device).filter(Device.device_id == payload.device_id).first()
    if dev is None:
        dev = Device(device_id=payload.device_id, site_id=0, device_type="esp32", is_online=True,
                     last_seen=datetime.utcnow())
        db.add(dev)
    else:
        dev.is_online = True
        dev.last_seen = datetime.utcnow()

    reading = SensorReading(
        timestamp=payload.timestamp or datetime.utcnow(),
        device_id=payload.device_id,
        site_id=payload.site_id,
        voltage=payload.voltage,
        current=payload.current,
        power=payload.power if payload.power is not None
        else (payload.voltage * payload.current if payload.voltage is not None and payload.current is not None else None),
        temperature=payload.temperature,
        irradiance=payload.irradiance,
        units={"voltage": "V", "current": "A", "power": "W", "temperature": "degC", "irradiance": "W/m^2"},
        source=MeasurementSource(payload.source),
        dataset_id=payload.dataset_id,
        data_quality=DataQuality.good,
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return reading


def get_latest(db: Session, device_id: str) -> Optional[SensorReading]:
    return (db.query(SensorReading)
            .filter(SensorReading.device_id == device_id)
            .order_by(SensorReading.timestamp.desc()).first())


def get_history(db: Session, device_id: str, minutes: int = 60, limit: int = 1000) -> List[SensorReading]:
    since = datetime.utcnow() - timedelta(minutes=minutes)
    return (db.query(SensorReading)
            .filter(SensorReading.device_id == device_id, SensorReading.timestamp >= since)
            .order_by(SensorReading.timestamp.asc()).limit(limit).all())
