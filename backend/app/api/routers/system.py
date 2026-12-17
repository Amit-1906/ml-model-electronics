from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.base import get_db, get_db_backend_info
from backend.app.schemas.models import SystemHealth

router = APIRouter(prefix="/system", tags=["system"])
_settings = get_settings()


@router.get("/health", response_model=SystemHealth)
def health(db: Session = Depends(get_db)):
    db_status = "up"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "down"
    db_info = get_db_backend_info()
    mqtt_status = "disabled"
    try:
        from backend.app.mqtt import _client
        mqtt_status = "connected" if _client is not None else "disabled"
    except Exception:
        mqtt_status = "disabled"
    reg_status = "empty"
    try:
        from backend.app.services.inference_service import _get_registry
        reg = _get_registry(refresh=True)
        reg_status = f"{len(reg.list_models())} models"
    except Exception:
        reg_status = "error"
    return SystemHealth(
        status="operational" if db_status == "up" else "degraded",
        database=f"{db_status} ({db_info['backend']})",
        database_persistent=db_info["persistent"],
        mqtt=mqtt_status,
        model_registry=reg_status,
        version="0.2.0",
        max_upload_mb=_settings.max_upload_mb,
    )
