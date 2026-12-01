"""FastAPI application factory (``uvicorn main:app``)."""

from __future__ import annotations

from fastapi import FastAPI
from src.core.config import Settings, get_settings
from src.core.container import Container
from src.core.exception_handlers import ExceptionHandler, register_exception_handlers
from src.core.lifespan import build_lifespan
from src.core.logging import configure_logging
from src.core.middleware import Middleware
from src.core.router_registration import RouterRegistration

OPENAPI_TAGS = [
    {"name": "Health", "description": "Liveness and readiness probes"},
    {"name": "Authentication", "description": "Registration, login, JWT refresh"},
    {"name": "Chat", "description": "Private conversations, messages and streaming"},
    {"name": "Knowledge Bases", "description": "Private RAG knowledge bases"},
    {"name": "Documents", "description": "Document ingestion and re-indexing"},
    {"name": "Agents", "description": "Agent configuration and execution"},
    {"name": "Memory", "description": "Long-term user memory"},
    {"name": "Usage", "description": "Token and latency usage reporting"},
    {"name": "Administration", "description": "Administrator-only operations"},
]


class Application:
    """Build a fully configured FastAPI application."""

    def __init__(self, settings_override: Settings | None = None) -> None:
        self.settings = settings_override or get_settings()
        configure_logging(self.settings)
        self.container = Container(self.settings)
        self.app = FastAPI(
            title=self.settings.app_title or self.settings.app_name,
            description=self.settings.app_description,
            version=self.settings.app_version,
            debug=False,
            lifespan=build_lifespan(self.container),
            docs_url=self.settings.docs_url,
            redoc_url=self.settings.redoc_url,
            openapi_url=self.settings.openapi_url,
            openapi_tags=OPENAPI_TAGS,
        )
        self.app.state.settings = self.settings
        self.app.state.container = self.container

        ExceptionHandler(self.app)
        Middleware(self.app, self.settings, self.container.cache).register_middleware()
        RouterRegistration(self.app, self.settings).register_routes()

    def get_app(self) -> FastAPI:
        return self.app


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Application factory used by tests and alternative entry points."""
    return Application(settings_override).get_app()


application = Application()
app = application.get_app()


__all__ = ["Application", "app", "create_app", "register_exception_handlers"]
