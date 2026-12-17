"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import ConfigDict
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=(),
    )

    app_name: str = "pv-fault-platform"
    app_env: str = "development"
    app_port: int = 8000
    app_log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://pv:changeme@localhost:5432/pv_faults"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    jwt_secret: str = "change-this-to-a-long-random-string"
    jwt_algorithm: str = "HS256"
    jwt_access_ttl_minutes: int = 60

    mqtt_broker_host: str = "localhost"
    mqtt_broker_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_site_id: str = "site-001"
    mqtt_device_id: str = "esp32-001"

    data_raw_dir: str = "./data/raw"
    data_processed_dir: str = "./data/processed"
    model_artifact_dir: str = "./ml/model_registry/artifacts"
    default_model_version: str = "v1"
    max_upload_mb: int = 25

    project_root: Path = Path(__file__).resolve().parents[3]

    @property
    def is_dev(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
