from fastapi import APIRouter

from iot.api.v1 import files, health, sessions, telemetry, tenants

api_v1_router = APIRouter()
api_v1_router.include_router(health.router, tags=["health"])
api_v1_router.include_router(telemetry.router, tags=["telemetry"])
api_v1_router.include_router(tenants.router, tags=["tenants"])
api_v1_router.include_router(files.router, tags=["files"])
api_v1_router.include_router(sessions.router, tags=["sessions"])
