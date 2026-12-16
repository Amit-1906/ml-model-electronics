import os
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.database.base import get_db
from backend.app.models.db import Dataset
from backend.app.schemas.models import DatasetOut

router = APIRouter(prefix="/datasets", tags=["datasets"])
_settings = get_settings()


@router.post("/upload", response_model=DatasetOut)
async def upload(file: UploadFile = File(...), dataset_id: str = "uploaded",
                 db: Session = Depends(get_db), _user=Depends(get_current_user)):
    # Reject anything that is not a CSV/MAT/parquet to avoid arbitrary file uploads.
    allowed = {".csv", ".mat", ".parquet", ".xlsx"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"Unsupported file type {ext}. Allowed: {allowed}")
    os.makedirs(_settings.data_raw_dir, exist_ok=True)
    dest = os.path.join(_settings.data_raw_dir, f"{dataset_id}{ext}")
    with open(dest, "wb") as f:
        f.write(await file.read())
    ds = Dataset(dataset_id=dataset_id, name=file.filename, measurement_source="dataset_replay",
                 file_path=dest, n_records=0)
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return DatasetOut(dataset_id=ds.dataset_id, name=ds.name, source_url=None,
                      measurement_source=ds.measurement_source, n_records=ds.n_records,
                      quality_report=ds.quality_report)


@router.get("", response_model=List[DatasetOut])
def list_datasets(db: Session = Depends(get_db)):
    rows = db.query(Dataset).all()
    return [DatasetOut(dataset_id=r.dataset_id, name=r.name, source_url=r.source_url,
                       measurement_source=r.measurement_source, n_records=r.n_records,
                       quality_report=r.quality_report) for r in rows]
