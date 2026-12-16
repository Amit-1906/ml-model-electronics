from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database.base import get_db
from backend.app.schemas.models import ModelOut, ModelPerformance
from backend.app.services import list_models, model_performance

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=List[ModelOut])
def models(db: Session = Depends(get_db)):
    return list_models(db)


@router.get("/performance", response_model=List[ModelPerformance])
def performance(db: Session = Depends(get_db)):
    return model_performance(db)
