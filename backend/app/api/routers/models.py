from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.database.base import get_db
from backend.app.schemas.models import ModelOut, ModelPerformance
from backend.app.services import list_models, model_performance
from backend.app.services.inference_service import _get_registry

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=List[ModelOut])
def models(db: Session = Depends(get_db)):
    return list_models(db)


@router.get("/performance", response_model=List[ModelPerformance])
def performance(db: Session = Depends(get_db)):
    return model_performance(db)


@router.get("/{model_name}/details")
def model_details(model_name: str, version: Optional[str] = None):
    reg = _get_registry(refresh=True)
    try:
        rec = reg.get(model_name, version)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return rec.to_dict()
