import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.auth import router as auth_router
from app.api.connections import otlp_root_router, router as connections_router
from app.api.health import router as health_router
from app.api.help import router as help_router
from app.api.incidents import router as incidents_router
from app.api.monitoring import router as monitoring_router
from app.api.simulation import router as simulation_router
from app.api.team import router as team_router
from app.api.traces import router as traces_router
from app.core.config import settings
from app.core.live_events import live_broker
from app.database.init_db import init_db


DEMO_ORG_IDS = {"ORG-1001", "ORG-1002", "ORG-1003"}


async def _demo_live_ticker() -> None:
    """Emit continuous live traces every 4s for demo orgs that have active dashboard viewers."""
    from app.telemetry.live_tracker import process_live_telemetry_update
    from app.telemetry.synthetic import seed_synthetic_traces

    while True:
        await asyncio.sleep(4)
        try:
            active_orgs = [
                oid for oid in live_broker.active_organization_ids() if oid in DEMO_ORG_IDS
            ]
            for oid in active_orgs:
                res = await asyncio.to_thread(
                    seed_synthetic_traces,
                    count=1,
                    include_error_trace=False,
                    organization_id=oid,
                )
                if res.ingested_spans > 0:
                    await asyncio.to_thread(
                        process_live_telemetry_update,
                        organization_id=oid,
                        telemetry_source="synthetic",
                        ingested_traces=res.ingested_traces,
                        ingested_spans=res.ingested_spans,
                    )
        except asyncio.CancelledError:
            break
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite schema and live event broker loop on startup."""
    init_db()
    live_broker.set_loop(asyncio.get_running_loop())
    ticker_task = asyncio.create_task(_demo_live_ticker())
    try:
        yield
    finally:
        ticker_task.cancel()


def create_app() -> FastAPI:
    """Create and configure the NexRoot FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Cross-Service Root-Cause Graph Engine",
        lifespan=lifespan,
    )

    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router, prefix="/api")
    app.include_router(auth_router, prefix="/api")
    app.include_router(connections_router, prefix="/api")
    app.include_router(otlp_root_router)
    app.include_router(help_router, prefix="/api")
    app.include_router(traces_router, prefix="/api")
    app.include_router(monitoring_router, prefix="/api")
    app.include_router(incidents_router, prefix="/api")
    app.include_router(simulation_router, prefix="/api")
    app.include_router(team_router, prefix="/api")

    @app.get("/", include_in_schema=False)
    def root():
        return {
            "app": settings.app_name,
            "status": "running",
            "docs": "/docs",
            "health": "/api/health",
            "frontend_dev_url": "http://localhost:5173",
        }

    return app


app = create_app()
