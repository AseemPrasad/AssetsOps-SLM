import asyncio
import logging

from database.connection import engine
from models.db import Base

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("assetops.migrations")


async def run_migrations():
    """
    Executes schema migrations from an empty database state.
    Creates all canonical tables, unique indices, and check constraints.
    """
    logger.info("Executing database migration 001_canonical_schema...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Migration 001_canonical_schema completed successfully.")


if __name__ == "__main__":
    asyncio.run(run_migrations())
