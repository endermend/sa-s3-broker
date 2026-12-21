import os

from fastapi import APIRouter, FastAPI

from sa_s3_broker.presentation.api.routers import health, publication, whoami


def setup_routers(app: FastAPI) -> None:
    """Установка роутеров приложения."""
    api_router = APIRouter(prefix="/api")
    api_router.include_router(publication.router)
    app.include_router(api_router)
    app.include_router(health.router)
    app.include_router(whoami.router)
    if os.getenv("LAB_CHAOS") == "1":
        app.include_router(health.chaos_router)
