"""Centralized router registration."""

from __future__ import annotations

from fastapi import FastAPI

from src.api.health import register_root_route
from src.api.health import router as health_router
from src.api.v1 import api_router
from src.core.config import Settings
from src.core.logging import get_logger

logger = get_logger(__name__)


class RouterRegistration:
    def __init__(self, app: FastAPI, settings: Settings | None = None) -> None:
        self.app = app
        self.settings = settings or app.state.settings

    def register_routes(self) -> None:
        self.app.include_router(health_router)
        self.app.include_router(api_router, prefix=self.settings.api_v1_prefix)
        register_root_route(self.app, self.settings)
        logger.info(
            "Routes registered (%s API prefix)", self.settings.api_v1_prefix
        )


def register_routes(app: FastAPI, settings: Settings | None = None) -> None:
    RouterRegistration(app, settings).register_routes()
