"""Application lifespan management."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.core.config import settings
from src.core.container import Container
from src.core.logging import get_logger

logger = get_logger(__name__)


def build_lifespan(container: Container):  # type: ignore[no-untyped-def]
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        logger.info("Application starting (environment=%s)", container.settings.app_env)
        try:
            await container.startup()
            yield
        except Exception:
            logger.exception("Application startup/runtime error")
            raise
        finally:
            await container.shutdown()
            logger.info("Application shutdown completed")

    return lifespan


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Generic lifespan used when a container is attached to ``app.state``."""
    container: Container | None = getattr(app.state, "container", None)
    if container is None:  # pragma: no cover - defensive fallback
        logger.warning("No container configured; running without lifespan resources")
        yield
        return
    async with build_lifespan(container)(app):  # type: ignore[misc]
        yield


__all__ = ["build_lifespan", "lifespan", "settings"]
