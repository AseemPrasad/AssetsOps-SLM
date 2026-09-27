from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.database import get_db
from backend.app.fleet.fleet_manager import FleetManager

router = APIRouter(prefix="/fleet", tags=["Fleet Management"])
fleet_mgr = FleetManager()

class DeviceRegisterRequest(BaseModel):
    device_id: str = Field(..., max_length=64)
    name: str = Field(..., max_length=128)
    firmware_version: str = Field(default="1.0.0", max_length=32)
    model_version: str = Field(default="qwen2.5-coder:1.5b", max_length=64)
    config_hash: str = Field(default="default_hash", max_length=64)

class OTADeployRequest(BaseModel):
    version: str = Field(..., max_length=32)
    target_devices: List[str]
    canary_percentage: int = Field(default=100, ge=1, le=100)

@router.get("/devices")
async def list_fleet_devices(db: AsyncSession = Depends(get_db)):
    devices = await fleet_mgr.list_devices(db)
    return [
        {
            "device_id": d.device_id,
            "name": d.name,
            "status": d.status,
            "last_heartbeat": d.last_heartbeat.isoformat(),
            "firmware_version": d.firmware_version,
            "model_version": d.model_version,
            "config_hash": d.config_hash
        }
        for d in devices
    ]

@router.post("/register")
async def register_device(req: DeviceRegisterRequest, db: AsyncSession = Depends(get_db)):
    dev = await fleet_mgr.register_device(
        db=db,
        device_id=req.device_id,
        name=req.name,
        firmware_version=req.firmware_version,
        model_version=req.model_version,
        config_hash=req.config_hash
    )
    return {"status": "SUCCESS", "device_id": dev.device_id}

@router.post("/ota")
async def create_ota_deployment(req: OTADeployRequest, db: AsyncSession = Depends(get_db)):
    ota = await fleet_mgr.create_ota_deployment(
        db=db,
        version=req.version,
        target_devices=req.target_devices,
        canary_percentage=req.canary_percentage
    )
    return {"status": "SUCCESS", "deployment_id": ota.deployment_id}
