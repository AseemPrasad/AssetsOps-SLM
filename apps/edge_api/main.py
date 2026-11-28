import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database.connection import AsyncSessionLocal, init_db
from database.seeds.seed import run_seed
from packages.config import settings
from packages.outbox.sync_service import EventOutboxService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("assetops.edge_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting AssetOps-SLM Edge API service...")
    await init_db()
    await run_seed()

    # Non-blocking periodic outbox flusher
    async def outbox_drain_worker():
        outbox = EventOutboxService()
        while True:
            try:
                await asyncio.sleep(60)
                async with AsyncSessionLocal() as session:
                    await outbox.drain_outbox(session)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.debug(f"Outbox sync tick skipped: {e}")

    drain_task = asyncio.create_task(outbox_drain_worker())
    try:
        yield
    finally:
        drain_task.cancel()
        await asyncio.gather(drain_task, return_exceptions=True)


from packages.auth.middleware import RateLimitMiddleware, RequestSizeLimitMiddleware
from packages.observability.logging import setup_structured_logging
from packages.observability.metrics import record_request_metrics

setup_structured_logging("assetops-slm-edge")

app = FastAPI(
    title="AssetOps-SLM Edge API",
    version=settings.VERSION,
    description="Edge API service for Industrial Anomaly Investigation Engine",
    lifespan=lifespan,
)

@app.middleware("http")
async def prometheus_metrics_middleware(request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    latency_sec = time.perf_counter() - start_time
    record_request_metrics(
        method=request.method,
        endpoint=request.url.path,
        status_code=response.status_code,
        duration_sec=latency_sec,
    )
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware, max_requests=50, window_seconds=60)
app.add_middleware(RequestSizeLimitMiddleware, max_bytes=100 * 1024)

from apps.control_plane.router import router as control_plane_router
from apps.edge_api.routers.governance import router as governance_router
from apps.edge_api.routers.health import router as health_router
from apps.edge_api.routers.investigate import router as investigate_router
from apps.edge_api.routers.ops_dispatch import router as ops_dispatch_router
from apps.edge_api.routers.telemetry import router as telemetry_router

app.include_router(health_router, prefix="/api/v1")
app.include_router(telemetry_router, prefix="/api/v1")
app.include_router(investigate_router, prefix="/api/v1")
app.include_router(governance_router, prefix="/api/v1")
app.include_router(ops_dispatch_router, prefix="/api/v1")
app.include_router(control_plane_router)


@app.get("/")
async def root():
    return {"service": "AssetOps-SLM Edge API", "version": settings.VERSION, "status": "ONLINE", "docs_url": "/docs"}
