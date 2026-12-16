from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.schemas.models import ModelOut, ModelPerformance
from backend.app.services import list_models, model_performance

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=List[ModelOut])
def models(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return list_models(db)


@router.get("/performance", response_model=List[ModelPerformance])
def performance(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return model_performance(db)
