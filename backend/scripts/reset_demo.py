"""Reset local SQLite demo data and re-seed Firebase Emulator accounts."""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.database.db import db_session
from app.database.init_db import init_db
from scripts.seed_demo import _guard_emulator_only, seed_demo


def reset_demo() -> None:
    _guard_emulator_only()
    init_db()
    with db_session() as conn:
        for tbl in [
            "root_cause_results",
            "anomalies",
            "incidents",
            "historical_baselines",
            "service_metrics",
            "service_dependencies",
            "spans",
            "traces",
            "services",
            "fault_injection_scenarios",
            "connection_dependencies",
            "connection_services",
            "connections",
        ]:
            conn.execute(f"DELETE FROM {tbl};")
    seed_demo()
    print("Demo environment reset complete.")


if __name__ == "__main__":
    reset_demo()
