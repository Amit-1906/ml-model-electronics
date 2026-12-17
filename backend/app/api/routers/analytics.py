from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database.base import get_db
from backend.app.models.db import Dataset, Device, FaultEvent, Prediction, SensorReading, SolarSite
from backend.app.schemas.models import AnalyticsOverview
from backend.app.services.inference_service import _get_registry

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
def overview(db: Session = Depends(get_db)):
    total_sites = db.query(SolarSite).count()
    connected_devices = db.query(Device).filter(Device.is_online == True).count()
    latest_reading = db.query(SensorReading).order_by(SensorReading.timestamp.desc()).first()
    active_faults = db.query(FaultEvent).filter(FaultEvent.resolved == False).count()
    total_datasets = db.query(Dataset).count()
    total_predictions = db.query(Prediction).count()
    try:
        trained_models = len(_get_registry(refresh=True).list_models(status="validated"))
    except Exception:
        trained_models = 0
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
        total_datasets=total_datasets,
        total_predictions=total_predictions,
        trained_models=trained_models,
    )
