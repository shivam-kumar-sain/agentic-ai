"""Health, readiness and root endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from src.api.deps import get_container
from src.core.config import Settings
from src.core.container import Container
from src.schemas.common import success_payload
from src.schemas.memory import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Liveness check")
async def health(
    request: Request, container: Container = Depends(get_container)
) -> dict:
    return success_payload(
        data={
            "status": "healthy",
            "version": container.settings.app_version,
            "environment": container.settings.app_env,
        },
        message="Application is running",
        request=request,
    )


@router.get("/ready", summary="Readiness check")
async def ready(
    request: Request, container: Container = Depends(get_container)
) -> JSONResponse:
    is_ready, status, components = await container.readiness()
    response = HealthResponse(
        status=status,
        version=container.settings.app_version,
        environment=container.settings.app_env,
        components=components,
    )
    payload = success_payload(
        data=response.model_dump(mode="json"),
        message="Service is ready" if is_ready else "Service is not ready",
        request=request,
    )
    return JSONResponse(status_code=200 if is_ready else 503, content=payload)


def register_root_route(app, settings: Settings) -> None:  # type: ignore[no-untyped-def]
    @app.get("/", include_in_schema=False)
    async def root(request: Request) -> dict:
        return success_payload(
            data={
                "name": settings.app_name,
                "version": settings.app_version,
                "environment": settings.app_env,
                "docs": settings.docs_url,
                "api": settings.api_v1_prefix,
            },
            request=request,
        )
