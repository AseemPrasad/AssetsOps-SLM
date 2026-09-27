from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from apps.simulator.db_ingester import DirectDBIngester
from apps.simulator.engine import DeterministicPlantSimulator, OperatingState
from database.connection import get_db

router = APIRouter(prefix="/telemetry", tags=["Telemetry"])
simulator = DeterministicPlantSimulator(seed=42)


class InjectScenarioRequest(BaseModel):
    asset_id: str = Field(..., max_length=64)
    scenario_type: str = Field(..., max_length=64)
    target_metric: Optional[str] = Field(default=None, max_length=64)
    duration_steps: int = Field(default=50, ge=1, le=500)
    intensity: float = Field(default=1.0, ge=0.1, le=10.0)


class SetStateRequest(BaseModel):
    asset_id: str = Field(..., max_length=64)
    state: str = Field(..., pattern=r"^(NORMAL|STARTUP|SHUTDOWN|HIGH_LOAD|IDLE|DEGRADED)$")


@router.get("/assets")
async def list_simulated_assets():
    return [
        {
            "asset_id": a.asset_id,
            "name": a.name,
            "asset_type": a.asset_type,
            "zone_id": a.zone_id,
            "metrics": a.metrics,
            "operating_state": simulator.operating_states.get(a.asset_id, "NORMAL"),
        }
        for a in simulator.assets.values()
    ]


@router.post("/simulator/step")
async def step_simulator(asset_id: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    if asset_id:
        pts = simulator.generate_asset_step(asset_id, timestamp=now)
    else:
        pts = simulator.step_entire_plant(timestamp=now)

    ingested_count = await DirectDBIngester.ingest_points(db, pts)
    return {"status": "SUCCESS", "points_generated": len(pts), "db_records_ingested": ingested_count}


@router.post("/simulator/inject")
async def inject_anomaly_scenario(req: InjectScenarioRequest):
    if req.asset_id not in simulator.assets:
        raise HTTPException(status_code=404, detail=f"Asset '{req.asset_id}' not found in simulator topology.")

    simulator.inject_scenario(
        scenario_type=req.scenario_type,
        target_asset=req.asset_id,
        target_metric=req.target_metric,
        duration_steps=req.duration_steps,
        intensity=req.intensity,
    )
    return {
        "status": "SUCCESS",
        "message": f"Injected scenario '{req.scenario_type}' into asset '{req.asset_id}' for {req.duration_steps} steps.",
    }


@router.post("/simulator/state")
async def set_asset_operating_state(req: SetStateRequest):
    if req.asset_id not in simulator.assets:
        raise HTTPException(status_code=404, detail=f"Asset '{req.asset_id}' not found in simulator topology.")

    simulator.set_operating_state(req.asset_id, OperatingState(req.state))
    return {"status": "SUCCESS", "asset_id": req.asset_id, "operating_state": req.state}
