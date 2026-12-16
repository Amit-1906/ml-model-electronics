from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.models.db import SolarSite, Device, SensorReading, FaultEvent
from backend.app.schemas.models import AnalyticsOverview

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
def overview(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    total_sites = db.query(SolarSite).count()
    connected_devices = db.query(Device).filter(Device.is_online == True).count()
    latest_reading = db.query(SensorReading).order_by(SensorReading.timestamp.desc()).first()
    active_faults = db.query(FaultEvent).filter(FaultEvent.resolved == False).count()
    return AnalyticsOverview(
        total_sites=total_sites,
        connected_devices=connected_devices,
        current_power=latest_reading.power if latest_reading else None,
        current_voltage=latest_reading.voltage if latest_reading else None,
        current_current=latest_reading.current if latest_reading else None,
        current_temperature=latest_reading.temperature if latest_reading else None,
        current_irradiance=latest_reading.irradiance if latest_reading else None,
        active_fault_events=active_faults,
        system_status="operational" if latest_reading else "no_data",
    )
