from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.database.base import get_db
from backend.app.schemas.models import SystemHealth

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health", response_model=SystemHealth)
def health(db: Session = Depends(get_db)):
    db_status = "up"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "down"
    mqtt_status = "disabled"
    try:
        from backend.app.mqtt import _client
        mqtt_status = "connected" if _client is not None else "disabled"
    except Exception:
        mqtt_status = "disabled"
    reg_status = "empty"
    try:
        from backend.app.services.inference_service import _get_registry
        reg = _get_registry()
        reg_status = f"{len(reg.list_models())} models"
    except Exception:
        reg_status = "error"
    return SystemHealth(status="operational" if db_status == "up" else "degraded",
                        database=db_status, mqtt=mqtt_status,
                        model_registry=reg_status, version="0.1.0")
