import asyncio
import logging

from sqlalchemy import select

from database.connection import AsyncSessionLocal, init_db
from models.db import Equipment, User
from packages.auth.security import UserRole, get_password_hash

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("assetops.seed")


async def run_seed():
    logger.info("Initializing database tables...")
    await init_db()

    async with AsyncSessionLocal() as session:
        # Seed default equipment
        res = await session.execute(select(Equipment).where(Equipment.equipment_id == "PUMP-101"))
        if not res.scalar_one_or_none():
            eq = Equipment(
                equipment_id="PUMP-101",
                name="Centrifugal Water Pump P-101",
                asset_type="Centrifugal Pump",
                location="Plant 1 / Bay 4",
                specs={"max_flow_lmin": 200.0, "max_temp_c": 85.0, "power_kw": 45.0},
                status="OPERATIONAL",
            )
            session.add(eq)
            logger.info("Seeded PUMP-101 equipment.")

        # Seed default users
        res_user = await session.execute(select(User).where(User.username == "admin"))
        if not res_user.scalar_one_or_none():
            admin = User(username="admin", hashed_password=get_password_hash("admin123"), role=UserRole.ADMIN.value)
            operator = User(
                username="operator", hashed_password=get_password_hash("operator123"), role=UserRole.OPERATOR.value
            )
            engineer = User(
                username="engineer",
                hashed_password=get_password_hash("engineer123"),
                role=UserRole.RELIABILITY_ENGINEER.value,
            )
            session.add_all([admin, operator, engineer])
            logger.info("Seeded admin, operator, engineer users.")

        await session.commit()
    logger.info("Database seed completed successfully.")


if __name__ == "__main__":
    asyncio.run(run_seed())
