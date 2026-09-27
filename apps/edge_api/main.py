import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.edge_api.routers.health import router as health_router
from apps.edge_api.routers.investigate import router as investigate_router
from apps.edge_api.routers.telemetry import router as telemetry_router
from database.connection import init_db
from database.seeds.seed import run_seed
from packages.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("assetops.edge_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting AssetOps-SLM Edge API service...")
    await init_db()
    await run_seed()
    yield


from packages.auth.middleware import RateLimitMiddleware, RequestSizeLimitMiddleware

app = FastAPI(
    title="AssetOps-SLM Edge API",
    version=settings.VERSION,
    description="Edge API service for Industrial Anomaly Investigation Engine",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware, max_requests=50, window_seconds=60)
app.add_middleware(RequestSizeLimitMiddleware, max_bytes=100 * 1024)

from apps.edge_api.routers.governance import router as governance_router
from apps.edge_api.routers.health import router as health_router
from apps.edge_api.routers.investigate import router as investigate_router
from apps.edge_api.routers.telemetry import router as telemetry_router

app.include_router(health_router, prefix="/api/v1")
app.include_router(telemetry_router, prefix="/api/v1")
app.include_router(investigate_router, prefix="/api/v1")
app.include_router(governance_router, prefix="/api/v1")


@app.get("/")
async def root():
    return {"service": "AssetOps-SLM Edge API", "version": settings.VERSION, "status": "ONLINE", "docs_url": "/docs"}
