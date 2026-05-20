from contextlib import asynccontextmanager

from fastapi import FastAPI

from iot.api.v1.router import api_v1_router
from iot.config.settings import Settings, get_settings
from iot.core.bootstrap import build_container
from iot.core.container import AppContainer


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


def create_app(
    settings: Settings | None = None,
    container: AppContainer | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    container = container or build_container(settings)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.container = container

    app.include_router(api_v1_router, prefix="/api/v1")

    return app
