import asyncio
import logging

from datetime import timedelta

from sqlalchemy import select

from database.connection import AsyncSessionLocal, init_db
from models.db import Asset, AssetBaseline, EdgeGateway, MaintenanceRecord, ModelManifest, Plant, PlantZone, Sensor, User, utc_now
from packages.auth.security import UserRole, get_password_hash

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("assetops.seed")


async def run_seed():
    logger.info("Initializing database schema...")
    await init_db()

    async with AsyncSessionLocal() as session:
        # 1. Seed Plant
        res_plant = await session.execute(select(Plant).where(Plant.plant_id == "PLANT-MAIN"))
        if not res_plant.scalar_one_or_none():
            plant = Plant(plant_id="PLANT-MAIN", name="Main Industrial Facility", location="Sector 7 Industrial Zone")
            session.add(plant)
            logger.info("Seeded Plant: PLANT-MAIN")

        # 2. Seed PlantZone
        res_zone = await session.execute(select(PlantZone).where(PlantZone.zone_id == "ZONE-BAY4"))
        if not res_zone.scalar_one_or_none():
            zone = PlantZone(
                zone_id="ZONE-BAY4",
                plant_id="PLANT-MAIN",
                name="Pump Bay 4",
                description="High-pressure fluid pumping bay",
            )
            session.add(zone)
            logger.info("Seeded PlantZone: ZONE-BAY4")

        # 3. Seed Asset
        res_asset = await session.execute(select(Asset).where(Asset.asset_id == "PUMP-101"))
        if not res_asset.scalar_one_or_none():
            asset = Asset(
                asset_id="PUMP-101",
                zone_id="ZONE-BAY4",
                name="Centrifugal Water Pump P-101",
                asset_type="Centrifugal Pump",
                manufacturer="FlowServe Industrial",
                specs={"max_flow_lmin": 200.0, "max_temp_c": 85.0, "power_kw": 45.0},
                status="OPERATIONAL",
            )
            session.add(asset)
            logger.info("Seeded Asset: PUMP-101")

        # 4. Seed Sensors
        res_sensor = await session.execute(select(Sensor).where(Sensor.sensor_id == "SENS-VIB-101"))
        if not res_sensor.scalar_one_or_none():
            s1 = Sensor(
                sensor_id="SENS-VIB-101",
                asset_id="PUMP-101",
                metric_name="vibration_rms",
                unit="mm/s",
                sampling_rate_hz=1.0,
            )
            s2 = Sensor(
                sensor_id="SENS-TMP-101",
                asset_id="PUMP-101",
                metric_name="bearing_temperature",
                unit="°C",
                sampling_rate_hz=1.0,
            )
            session.add_all([s1, s2])
            logger.info("Seeded Sensors for PUMP-101.")

        # 5. Seed Asset Baseline
        res_base = await session.execute(select(AssetBaseline).where(AssetBaseline.baseline_id == "BASE-VIB-101"))
        if not res_base.scalar_one_or_none():
            base = AssetBaseline(
                baseline_id="BASE-VIB-101",
                asset_id="PUMP-101",
                metric_name="vibration_rms",
                baseline_mean=1.85,
                baseline_std=0.08,
                min_expected=1.0,
                max_expected=4.5,
                sample_count=500,
            )
            session.add(base)
            logger.info("Seeded AssetBaseline: BASE-VIB-101")

        # 6. Seed Users
        res_user = await session.execute(select(User).where(User.username == "admin"))
        if not res_user.scalar_one_or_none():
            admin = User(
                user_id="USR-ADM-01",
                username="admin",
                hashed_password=get_password_hash("admin123"),
                role=UserRole.ADMIN.value,
            )
            operator = User(
                user_id="USR-OPR-01",
                username="operator",
                hashed_password=get_password_hash("operator123"),
                role=UserRole.TECHNICIAN.value,
            )
            engineer = User(
                user_id="USR-ENG-01",
                username="engineer",
                hashed_password=get_password_hash("engineer123"),
                role=UserRole.ENGINEER.value,
            )
            session.add_all([admin, operator, engineer])
            logger.info("Seeded Admin, Operator, Engineer users.")

        # 7. Seed CMMS Maintenance Records
        res_maint = await session.execute(select(MaintenanceRecord).where(MaintenanceRecord.equipment_id == "PUMP-101"))
        if not res_maint.scalars().first():
            m1 = MaintenanceRecord(
                equipment_id="PUMP-101",
                timestamp=utc_now() - timedelta(days=15),
                action_taken="Replaced mechanical seal and bearing lubrication",
                technician="Tech_J_Doe",
                notes="Normal scheduled maintenance completed during turn-around.",
            )
            m2 = MaintenanceRecord(
                equipment_id="PUMP-101",
                timestamp=utc_now() - timedelta(days=45),
                action_taken="Vibration alignment calibration",
                technician="Tech_A_Smith",
                notes="Adjusted coupling alignment following minor vibration warning.",
            )
            m3 = MaintenanceRecord(
                equipment_id="COMPRESSOR-01",
                timestamp=utc_now() - timedelta(days=7),
                action_taken="Filter element cleaning and oil flush",
                technician="Tech_M_Vance",
                notes="Cleaned intake filter and checked discharge valves.",
            )
            session.add_all([m1, m2, m3])
            logger.info("Seeded CMMS Maintenance Records.")

        # 8. Seed Edge Gateway & Model Manifest
        res_gw = await session.execute(select(EdgeGateway).where(EdgeGateway.gateway_id == "GW-EDGE-01"))
        if not res_gw.scalar_one_or_none():
            gw = EdgeGateway(
                gateway_id="GW-EDGE-01", plant_zone="ZONE-BAY4", hostname="edge-gateway-01.local", status="ONLINE"
            )
            mm = ModelManifest(
                model_id="MOD-QWEN-1.5B",
                name="qwen2.5-coder:1.5b",
                version="1.0.0",
                provider="mock",
                checksum="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                config_hash="hash_v1_qwen",
            )
            session.add_all([gw, mm])
            logger.info("Seeded EdgeGateway and ModelManifest.")

        await session.commit()
    logger.info("All canonical seed data applied successfully.")


if __name__ == "__main__":
    asyncio.run(run_seed())
