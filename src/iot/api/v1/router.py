from fastapi import APIRouter

from iot.api.v1 import health, telemetry

api_v1_router = APIRouter()
api_v1_router.include_router(health.router, tags=["health"])
api_v1_router.include_router(telemetry.router, tags=["telemetry"])
