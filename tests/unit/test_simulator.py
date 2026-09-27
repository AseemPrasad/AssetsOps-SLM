from datetime import datetime, timezone

import pytest

from apps.simulator.db_ingester import DirectDBIngester
from apps.simulator.engine import DeterministicPlantSimulator, OperatingState
from apps.simulator.plant_topology import PLANT_ZONES, SIMULATED_ASSETS
from database.connection import AsyncSessionLocal, init_db


def test_plant_topology_zones_and_assets():
    assert len(PLANT_ZONES) >= 3
    assert len(SIMULATED_ASSETS) >= 10

    asset_types = {a.asset_type for a in SIMULATED_ASSETS}
    assert "pump" in asset_types
    assert "compressor" in asset_types
    assert "motor" in asset_types
    assert "fan" in asset_types


def test_seeded_reproducibility():
    sim1 = DeterministicPlantSimulator(seed=999)
    sim2 = DeterministicPlantSimulator(seed=999)

    now = datetime.now(timezone.utc)
    pts1 = sim1.step_entire_plant(timestamp=now)
    pts2 = sim2.step_entire_plant(timestamp=now)

    assert len(pts1) == len(pts2)
    for p1, p2 in zip(pts1, pts2):
        assert p1.metric_name == p2.metric_name
        assert p1.value == p2.value
        assert p1.asset_id == p2.asset_id


def test_operating_state_transitions():
    sim = DeterministicPlantSimulator(seed=42)
    sim.set_operating_state("PUMP-101", OperatingState.HIGH_LOAD)

    now = datetime.now(timezone.utc)
    pts = sim.generate_asset_step("PUMP-101", timestamp=now)
    curr_pt = next(p for p in pts if p.metric_name == "motor_current")

    # High load motor current should be ~1.3x nominal (18.0 * 1.3 = 23.4)
    assert curr_pt.value > 20.0
    assert curr_pt.operating_state == OperatingState.HIGH_LOAD


@pytest.mark.parametrize(
    "scenario",
    [
        "gradual_vibration_degradation",
        "temperature_drift",
        "current_increase",
        "sudden_spike",
        "sensor_dropout",
        "stale_sensor",
        "timestamp_delay",
        "multi_signal_correlated_anomaly",
        "cascading_zone_disturbance",
        "recurring_anomaly",
    ],
)
def test_all_ten_anomaly_scenarios(scenario):
    sim = DeterministicPlantSimulator(seed=123)
    sim.inject_scenario(scenario_type=scenario, target_asset="COMPRESSOR-01", duration_steps=20)

    anom_found = False
    now = datetime.now(timezone.utc)
    for _ in range(16):
        pts = sim.step_entire_plant(timestamp=now)
        c01_pts = [p for p in pts if p.asset_id == "COMPRESSOR-01"]
        if any(p.is_anomaly for p in c01_pts):
            anom_found = True
            break

    assert anom_found is True


@pytest.mark.asyncio
async def test_direct_db_ingestion_mode():
    await init_db()
    sim = DeterministicPlantSimulator(seed=777)
    sim.inject_scenario(scenario_type="gradual_vibration_degradation", target_asset="PUMP-101", duration_steps=10)

    now = datetime.now(timezone.utc)
    pts = sim.generate_asset_step("PUMP-101", timestamp=now)

    async with AsyncSessionLocal() as session:
        ingested = await DirectDBIngester.ingest_points(session, pts)
        assert ingested == len(pts)
