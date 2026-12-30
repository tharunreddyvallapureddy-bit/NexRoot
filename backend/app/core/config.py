from pathlib import Path
from typing import List, Literal, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_prefix="NEXROOT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "NexRoot"
    app_version: str = "0.2.0"
    env: str = "development"
    debug: bool = True

    # Runtime Mode: "demo" (Firebase Emulators) or "live" (Firebase Spark)
    mode: Literal["demo", "live"] = "demo"
    firebase_project_id: str = "demo-nexroot"
    firebase_credentials_path: Optional[str] = None
    firebase_auth_emulator_host: str = "127.0.0.1:9099"
    firestore_emulator_host: str = "127.0.0.1:8080"

    db_path: str = str(Path(__file__).resolve().parents[2] / "data" / "nexroot.db")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    telemetry_retention_hours: int = 24

    # Anomaly detection parameters
    min_baseline_samples: int = 10
    zscore_threshold: float = 2.5

    # Root-cause ranking weights
    weight_local_anomaly: float = 0.30
    weight_temporal_precedence: float = 0.25
    weight_dependency: float = 0.20
    weight_waiting_propagation: float = 0.15
    weight_error_correlation: float = 0.10

    @property
    def is_demo_mode(self) -> bool:
        return self.mode == "demo"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
