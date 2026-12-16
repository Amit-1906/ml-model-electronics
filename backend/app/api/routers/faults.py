from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.models.db import FaultEvent

router = APIRouter(prefix="/faults", tags=["faults"])


@router.get("", response_model=List[dict])
def list_faults(limit: int = Query(100, ge=1, le=1000),
                db: Session = Depends(get_db), _user=Depends(get_current_user)):
    rows = db.query(FaultEvent).order_by(FaultEvent.timestamp.desc()).limit(limit).all()
    return [{
        "id": r.id, "timestamp": r.timestamp.isoformat(), "site_id": r.site_id,
        "device_id": r.device_id, "fault_name": r.fault_name, "fault_class": r.fault_class,
        "confidence": r.confidence, "model_version": r.model_version,
        "acknowledged": r.acknowledged, "resolved": r.resolved,
    } for r in rows]


@router.post("/{fault_id}/acknowledge")
def acknowledge(fault_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    fault = db.query(FaultEvent).filter(FaultEvent.id == fault_id).first()
    if not fault:
        return {"ok": False, "error": "not found"}
    fault.acknowledged = True
    db.commit()
    return {"ok": True}
