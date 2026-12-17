from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.models.db import TrainingRun
from backend.app.schemas.models import TrainingStart, TrainingStatus
from backend.app.services import start_training, training_status

router = APIRouter(prefix="/training", tags=["training"])


@router.post("/start", response_model=TrainingStatus)
def start(payload: TrainingStart, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    run_id = start_training(
        db,
        payload.dataset_id,
        payload.path,
        payload.models,
        payload.window_samples,
        payload.step_samples,
        payload.sampling_period_s,
    )
    row = training_status(db, run_id)
    return TrainingStatus(
        run_id=run_id,
        status=row.status if row else "pending",
        models=payload.models,
        report=row.report if row else None,
        error=row.error if row else None,
    )


@router.get("/status", response_model=TrainingStatus)
def status(run_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    row = training_status(db, run_id)
    if not row:
        raise HTTPException(status_code=404, detail="run not found")
    return TrainingStatus(
        run_id=row.run_id,
        status=row.status,
        models=row.models,
        report=row.report,
        error=row.error,
    )


@router.get("/runs", response_model=List[TrainingStatus])
def list_runs(limit: int = 20, db: Session = Depends(get_db)):
    rows = db.query(TrainingRun).order_by(TrainingRun.created_at.desc()).limit(limit).all()
    return [
        TrainingStatus(
            run_id=r.run_id,
            status=r.status,
            models=r.models,
            report=r.report,
            error=r.error,
        )
        for r in rows
    ]
