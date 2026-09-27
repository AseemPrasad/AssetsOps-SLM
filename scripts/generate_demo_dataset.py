import asyncio
import logging
from datetime import datetime, timedelta, timezone

from apps.simulator.db_ingester import DirectDBIngester
from apps.simulator.engine import DeterministicPlantSimulator, OperatingState
from database.connection import AsyncSessionLocal, init_db
from database.seeds.seed import run_seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("assetops.demo_generator")

SCENARIO_INJECTIONS = [
    ("gradual_vibration_degradation", "PUMP-101", "vibration_rms", 40),
    ("temperature_drift", "PUMP-102", "bearing_temperature", 35),
    ("current_increase", "MOTOR-01", "motor_current", 30),
    ("sudden_spike", "COMPRESSOR-01", "vibration_rms", 20),
    ("sensor_dropout", "COMPRESSOR-02", "discharge_pressure", 25),
    ("stale_sensor", "COMPRESSOR-03", "rotational_speed", 30),
    ("timestamp_delay", "FAN-01", "vibration_rms", 15),
    ("multi_signal_correlated_anomaly", "PUMP-101", None, 35),
    ("cascading_zone_disturbance", "COMPRESSOR-01", None, 40),
    ("recurring_anomaly", "FAN-02", "vibration_rms", 50),
]


async def generate_demo():
    logger.info("Initializing database schema & canonical seeds...")
    await init_db()
    await run_seed()

    simulator = DeterministicPlantSimulator(seed=123)
    start_time = datetime.now(timezone.utc) - timedelta(hours=12)

    total_ingested = 0

    # 1. Generate 60 steps of normal plant operation
    logger.info("Generating 60 steps of normal baseline operation...")
    async with AsyncSessionLocal() as session:
        for step in range(60):
            ts = start_time + timedelta(minutes=step * 2)
            pts = simulator.step_entire_plant(timestamp=ts)
            total_ingested += await DirectDBIngester.ingest_points(session, pts)

    # 2. Inject operating states
    logger.info("Applying operating state transitions (STARTUP, HIGH_LOAD)...")
    simulator.set_operating_state("PUMP-101", OperatingState.HIGH_LOAD)
    simulator.set_operating_state("COMPRESSOR-01", OperatingState.STARTUP)

    # 3. Inject all 10 anomaly scenarios sequentially
    logger.info("Injecting 10 industrial anomaly scenarios into simulator...")
    for sc_type, asset, metric, duration in SCENARIO_INJECTIONS:
        simulator.inject_scenario(
            scenario_type=sc_type, target_asset=asset, target_metric=metric, duration_steps=duration
        )

    # 4. Generate 60 steps of anomalous operation
    logger.info("Generating 60 steps of anomalous plant telemetry...")
    async with AsyncSessionLocal() as session:
        for step in range(60, 120):
            ts = start_time + timedelta(minutes=step * 2)
            pts = simulator.step_entire_plant(timestamp=ts)
            total_ingested += await DirectDBIngester.ingest_points(session, pts)

    logger.info(f"Complete demonstration dataset created! Ingested {total_ingested} telemetry points & anomalies.")


if __name__ == "__main__":
    asyncio.run(generate_demo())
