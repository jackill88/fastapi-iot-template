from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "iot-backend"
    app_env: str = "development"
    debug: bool = False

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    telemetry_topic: str = "telemetry.ingest"

    auth_pepper: str = "change-me-in-production"
    device_auth_cache_enabled: bool = True
    device_auth_cache_ttl_seconds: int = 300
    device_auth_required: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
