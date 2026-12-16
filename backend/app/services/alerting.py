"""Fault alert evaluation.

Critically: this NEVER automatically controls or shuts down electrical
equipment based on ML predictions. It only creates alert records.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.db import Alert, AlertSeverity, FaultEvent, MeasurementSource
from backend.app.schemas.models import PredictionOut

_SEVERITY_MAP = {
    3: AlertSeverity.critical, 4: AlertSeverity.critical,
    5: AlertSeverity.warning, 7: AlertSeverity.warning, 8: AlertSeverity.warning,
    9: AlertSeverity.unknown, 1: AlertSeverity.warning,
    2: AlertSeverity.informational, 6: AlertSeverity.informational,
    0: AlertSeverity.informational,
}


def evaluate_and_alert(db: Session, site_id: str, device_id: str, pred: PredictionOut) -> Optional[Alert]:
    if pred.predicted_class == 0:
        return None
    severity = _SEVERITY_MAP.get(pred.predicted_class, AlertSeverity.unknown)
    dedup_key = f"{device_id}:{pred.predicted_class}:{datetime.utcnow().strftime('%Y%m%d%H')}"
    existing = db.query(Alert).filter(Alert.dedup_key == dedup_key, Alert.resolved == False).first()
    if existing:
        return None
    fault = FaultEvent(
        timestamp=datetime.utcnow(), site_id=site_id, device_id=device_id,
        fault_class=pred.predicted_class, fault_name=pred.predicted_name,
        confidence=pred.confidence, model_version=pred.model_version,
        source=MeasurementSource(pred.source), supporting_readings=pred.probabilities,
        acknowledged=False, resolved=False,
    )
    db.add(fault)
    alert = Alert(
        timestamp=datetime.utcnow(), site_id=site_id, device_id=device_id,
        severity=severity, fault_type=pred.predicted_name,
        message=f"{pred.predicted_name} detected on {device_id} (confidence={pred.confidence:.2f})",
        confidence=pred.confidence, model_version=pred.model_version,
        supporting_readings=pred.probabilities, acknowledged=False, resolved=False,
        dedup_key=dedup_key,
    )
    db.add(alert)
    db.commit()
    return alert
