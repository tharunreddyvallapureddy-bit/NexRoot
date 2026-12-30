from datetime import datetime, timezone
from fastapi import APIRouter

from app.core.config import settings
from app.database.db import db_session
from app.database.init_db import list_tables
from app.schemas.common import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Return service health, database connectivity, and initialized tables."""
    db_ok = False
    tables: list[str] = []
    try:
        with db_session() as conn:
            conn.execute("SELECT 1;").fetchone()
        tables = list_tables()
        db_ok = True
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.env,
        database_connected=db_ok,
        tables=tables,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
