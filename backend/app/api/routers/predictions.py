from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.schemas.models import PredictionRequest, PredictionOut
from backend.app.services import run_prediction
from backend.app.services.alerting import evaluate_and_alert

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.post("/analyze", response_model=PredictionOut)
def analyze(req: PredictionRequest, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    if len(req.window) < 30:
        raise HTTPException(status_code=400, detail="At least 30 measurements required for a window.")
    try:
        pred = run_prediction(req, db)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    # evaluate alerts (never auto-controls equipment)
    evaluate_and_alert(db, req.site_id, req.device_id, pred)
    return pred


@router.get("/history", response_model=List[dict])
def history(limit: int = 100, db: Session = Depends(get_db)):
    from backend.app.models.db import Prediction
    rows = db.query(Prediction).order_by(Prediction.timestamp.desc()).limit(limit).all()
    return [{
        "timestamp": r.timestamp.isoformat(), "model_name": r.model_name,
        "model_version": r.model_version, "predicted_name": r.predicted_name,
        "predicted_class": r.predicted_class, "confidence": r.confidence,
        "is_unknown": r.is_unknown, "source": r.source.value if r.source else None,
    } for r in rows]
