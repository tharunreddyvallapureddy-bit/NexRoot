from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.connections import otlp_root_router, router as connections_router
from app.api.health import router as health_router
from app.api.help import router as help_router
from app.api.incidents import router as incidents_router
from app.api.monitoring import router as monitoring_router
from app.api.simulation import router as simulation_router
from app.api.traces import router as traces_router
from app.core.config import settings
from app.database.init_db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite schema on startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Create and configure the NexRoot FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Cross-Service Root-Cause Graph Engine",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router, prefix="/api")
    app.include_router(connections_router, prefix="/api")
    app.include_router(otlp_root_router)
    app.include_router(help_router, prefix="/api")
    app.include_router(traces_router, prefix="/api")
    app.include_router(monitoring_router, prefix="/api")
    app.include_router(incidents_router, prefix="/api")
    app.include_router(simulation_router, prefix="/api")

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
