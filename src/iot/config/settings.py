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

    oauth_stub_enabled: bool = True
    oauth_stub_token: str = "dev-admin-token"
    oauth_require_admin_claim: bool = True

    file_storage_path: str = "./data/uploads"
    file_upload_max_bytes: int = 52_428_800

    redis_url: str | None = None
    auth_redis_fail_closed: bool = True

    trust_edge_auth: bool = False
    edge_auth_require_verified_header: bool = True
    trusted_proxy_cidrs: str = ""

    internal_auth_enabled: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
