from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.schemas.models import PredictionOut, PredictionRequest, SignalAnalysisRequest
from backend.app.services import get_history, run_prediction
from backend.app.services.alerting import evaluate_and_alert
from backend.app.services.dataset_service import compute_signal_analysis

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.post("/analyze", response_model=PredictionOut)
def analyze(req: PredictionRequest, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    if len(req.window) < 10:
        raise HTTPException(status_code=400, detail="At least 10 measurements required for a window.")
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
        "id": r.id,
        "timestamp": r.timestamp.isoformat(),
        "model_name": r.model_name,
        "model_version": r.model_version,
        "predicted_name": r.predicted_name,
        "predicted_class": r.predicted_class,
        "confidence": r.confidence,
        "is_unknown": r.is_unknown,
        "source": r.source.value if r.source else None,
        "status": r.status,
        "probabilities": r.probabilities,
        "inference_latency_ms": r.inference_latency_ms,
    } for r in rows]


@router.post("/signal-analysis")
def signal_analysis_from_telemetry(req: SignalAnalysisRequest, db: Session = Depends(get_db)):
    """Run real DSP (FFT/PSD, Butterworth/median filter, wavelet, electrical) on device telemetry or synthetic dev signal."""
    import pandas as pd

    if req.device_id:
        rows = get_history(db, req.device_id, minutes=1440, limit=req.limit)
        if len(rows) < 8:
            raise HTTPException(status_code=404, detail=f"Not enough telemetry readings for device '{req.device_id}' (need >= 8).")
        df = pd.DataFrame([{
            "timestamp": r.timestamp,
            "voltage": r.voltage,
            "current": r.current,
            "power": r.power,
            "temperature": r.temperature,
            "irradiance": r.irradiance,
        } for r in rows])
        source = "live"
    else:
        # Explicitly labelled synthetic development preview when requested with no device/dataset
        from ml.datasets.loaders import SyntheticPVLoader
        loader = SyntheticPVLoader(n_experiments_per_class=1, window_samples=120, seed=42)
        df = loader.load().iloc[:120].copy()
        source = "synthetic"

    sp = req.sampling_period_s or 60.0
    try:
        res = compute_signal_analysis(
            df,
            column=req.column,
            filter_method=req.filter_method,
            cutoff_hz=req.cutoff_hz,
            median_window=req.median_window,
            sampling_period_s=sp,
            limit=req.limit,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"source": source, **res}
