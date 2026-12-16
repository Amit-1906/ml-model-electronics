from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.database.base import get_db
from backend.app.models.db import Device, SolarSite
from backend.app.schemas.models import DeviceRegister, DeviceOut

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post("/register", response_model=DeviceOut)
def register_device(payload: DeviceRegister, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    site = db.query(SolarSite).filter(SolarSite.site_id == payload.site_id).first()
    if not site:
        site = SolarSite(site_id=payload.site_id, name=payload.site_id)
        db.add(site)
        db.commit()
        db.refresh(site)
    if db.query(Device).filter(Device.device_id == payload.device_id).first():
        raise HTTPException(status_code=409, detail="Device already registered")
    dev = Device(device_id=payload.device_id, site_id=site.id, device_type=payload.device_type,
                 firmware_version=payload.firmware_version, sensor_config=payload.sensor_config,
                 is_online=False)
    db.add(dev)
    db.commit()
    db.refresh(dev)
    return DeviceOut(device_id=dev.device_id, site_id=site.site_id, device_type=dev.device_type,
                     firmware_version=dev.firmware_version, is_online=dev.is_online, last_seen=dev.last_seen)


@router.get("", response_model=List[DeviceOut])
def list_devices(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    devs = db.query(Device).all()
    out = []
    for d in devs:
        site = db.query(SolarSite).filter(SolarSite.id == d.site_id).first()
        out.append(DeviceOut(device_id=d.device_id, site_id=site.site_id if site else "",
                             device_type=d.device_type, firmware_version=d.firmware_version,
                             is_online=d.is_online, last_seen=d.last_seen))
    return out
