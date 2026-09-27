import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.db.database import init_db, AsyncSessionLocal
from backend.app.db.models import Equipment, User
from backend.app.core.security import get_password_hash, UserRole
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.telemetry import router as telemetry_router
from backend.app.api.v1.anomalies import router as anomalies_router
from backend.app.api.v1.evidence import router as evidence_router
from backend.app.api.v1.investigation import router as investigation_router
from backend.app.api.v1.audit import router as audit_router
from backend.app.api.v1.feedback import router as feedback_router
from backend.app.api.v1.fleet import router as fleet_router
from backend.app.api.v1.health import router as health_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("assetops.main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing AssetOps-SLM database schema...")
    await init_db()

    # Seed default equipment and admin user if needed
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        res = await session.execute(select(Equipment).where(Equipment.equipment_id == "PUMP-101"))
        if not res.scalar_one_or_none():
            eq = Equipment(
                equipment_id="PUMP-101",
                name="Centrifugal Water Pump P-101",
                asset_type="Centrifugal Pump",
                location="Plant 1 / Bay 4",
                specs={"max_flow_lmin": 200.0, "max_temp_c": 85.0, "power_kw": 45.0},
                status="OPERATIONAL"
            )
            session.add(eq)

        res_user = await session.execute(select(User).where(User.username == "admin"))
        if not res_user.scalar_one_or_none():
            admin = User(
                username="admin",
                hashed_password=get_password_hash("admin123"),
                role=UserRole.ADMIN.value
            )
            operator = User(
                username="operator",
                hashed_password=get_password_hash("operator123"),
                role=UserRole.OPERATOR.value
            )
            engineer = User(
                username="engineer",
                hashed_password=get_password_hash("engineer123"),
                role=UserRole.RELIABILITY_ENGINEER.value
            )
            session.add_all([admin, operator, engineer])

        await session.commit()

    logger.info("AssetOps-SLM system initialized successfully.")
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="AssetOps-SLM Industrial Anomaly Investigation Engine",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(telemetry_router, prefix="/api/v1")
app.include_router(anomalies_router, prefix="/api/v1")
app.include_router(evidence_router, prefix="/api/v1")
app.include_router(investigation_router, prefix="/api/v1")
app.include_router(audit_router, prefix="/api/v1")
app.include_router(feedback_router, prefix="/api/v1")
app.include_router(fleet_router, prefix="/api/v1")
app.include_router(health_router, prefix="/api/v1")

@app.get("/")
async def root():
    return {
        "system": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "ONLINE",
        "slm_provider": settings.SLM_PROVIDER,
        "docs_url": "/docs"
    }
