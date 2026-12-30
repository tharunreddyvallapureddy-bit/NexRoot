from pathlib import Path
from typing import List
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
    app_version: str = "0.1.0"
    env: str = "development"
    debug: bool = True

    db_path: str = str(Path(__file__).resolve().parents[2] / "data" / "nexroot.db")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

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
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
