from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.schemas.models import TelemetryIn, TelemetryOut
from backend.app.services import ingest_telemetry, get_latest, get_history

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/ingest", response_model=TelemetryOut)
def ingest(payload: TelemetryIn, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    reading = ingest_telemetry(db, payload)
    return TelemetryOut.model_validate(reading, from_attributes=True)


@router.get("/latest", response_model=Optional[TelemetryOut])
def latest(device_id: str = Query(...), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    r = get_latest(db, device_id)
    return TelemetryOut.model_validate(r, from_attributes=True) if r else None


@router.get("/history", response_model=List[TelemetryOut])
def history(device_id: str = Query(...), minutes: int = Query(60, ge=1, le=1440),
            limit: int = Query(1000, ge=1, le=10000),
            db: Session = Depends(get_db), _user=Depends(get_current_user)):
    rows = get_history(db, device_id, minutes, limit)
    return [TelemetryOut.model_validate(r, from_attributes=True) for r in rows]
