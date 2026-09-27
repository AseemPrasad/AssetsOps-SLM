import uuid
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.models import FleetDevice, OTADeployment, utc_now

class FleetManager:
    """Fleet control plane foundations for managing edge gateway instances and OTA deployments."""

    async def register_device(
        self,
        db: AsyncSession,
        device_id: str,
        name: str,
        firmware_version: str,
        model_version: str,
        config_hash: str
    ) -> FleetDevice:
        stmt = select(FleetDevice).where(FleetDevice.device_id == device_id)
        res = await db.execute(stmt)
        device = res.scalar_one_or_none()

        if device:
            device.name = name
            device.firmware_version = firmware_version
            device.model_version = model_version
            device.config_hash = config_hash
            device.last_heartbeat = utc_now()
            device.status = "ONLINE"
        else:
            device = FleetDevice(
                device_id=device_id,
                name=name,
                firmware_version=firmware_version,
                model_version=model_version,
                config_hash=config_hash,
                last_heartbeat=utc_now(),
                status="ONLINE"
            )
            db.add(device)

        await db.commit()
        await db.refresh(device)
        return device

    async def heartbeat(self, db: AsyncSession, device_id: str) -> Optional[FleetDevice]:
        stmt = select(FleetDevice).where(FleetDevice.device_id == device_id)
        res = await db.execute(stmt)
        device = res.scalar_one_or_none()
        if device:
            device.last_heartbeat = utc_now()
            device.status = "ONLINE"
            await db.commit()
            await db.refresh(device)
        return device

    async def list_devices(self, db: AsyncSession) -> List[FleetDevice]:
        stmt = select(FleetDevice).order_by(FleetDevice.last_heartbeat.desc())
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def create_ota_deployment(
        self,
        db: AsyncSession,
        version: str,
        target_devices: List[str],
        canary_percentage: int = 100
    ) -> OTADeployment:
        deployment = OTADeployment(
            deployment_id=f"OTA-{uuid.uuid4().hex[:8].upper()}",
            version=version,
            target_devices={
                "device_ids": target_devices,
                "canary_percentage": canary_percentage
            },
            status="IN_PROGRESS"
        )
        db.add(deployment)
        await db.commit()
        await db.refresh(deployment)
        return deployment
