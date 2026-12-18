"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """CloudLeak runtime configuration."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or "sqlite+pysqlite:///./cloudleak_dev.db"
    )
    fernet_key: str = os.getenv(
        "CLOUDLEAK_FERNET_KEY",
        "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
    )
    sync_max_concurrency: int = 4
    sync_api_budget: int = 250
    sync_missing_threshold: int = 3
    metrics_window_days: int = 14
    graph_max_nodes: int = 200

    anomaly_min_history_days: int = 28
    anomaly_pct_threshold: float = 25.0
    anomaly_abs_threshold_usd: float = 10.0
    anomaly_min_baseline_usd: float = 5.0

    retention_raw_metrics_days: int = 30
    retention_observations_days: int = 90
    retention_cost_records_days: int = 365

    ai_explanation_enabled: bool = False


@lru_cache
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()
